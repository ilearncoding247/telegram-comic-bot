import os
import re
import json
import logging
import shutil
import requests
from pathlib import Path
from urllib.parse import quote, unquote
from bs4 import BeautifulSoup
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

COMICS_DIR = Path(os.getenv("COMICS_DIR", "./comics"))

HEADERS_BASE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://gedecomix.com/"
}

def sanitize_folder_name(name: str) -> str:
    """Sanitize comic title for safe directory name."""
    clean = re.sub(r'[\\/*?:"<>|]', "", name)
    return clean.strip().replace(" ", "_")

def clean_comic_title(raw_title: str) -> str:
    """Clean site prefix/suffix from extracted titles."""
    title = re.sub(r"^Read\s+", "", raw_title, flags=re.IGNORECASE)
    title = re.sub(r"\s+Free\s*-?\s*Online\s*\|?.*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*Hentai Comic.*$", "", title, flags=re.IGNORECASE)
    return title.strip()

def html_escape(text: str) -> str:
    """Helper to escape HTML special characters."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )

def images_to_pdf(image_paths: list, output_pdf_path: Path) -> bool:
    """Convert list of downloaded page images into an optimized multi-page PDF story (<50MB for Telegram API)."""
    valid_images = []
    for p in image_paths:
        try:
            img = Image.open(p)
            # Resize if large to keep PDF under Telegram 50MB limit
            if img.width > 1600 or img.height > 1600:
                img.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            if img.mode != "RGB":
                img = img.convert("RGB")
            valid_images.append(img)
        except Exception as e:
            logger.warning(f"Could not open image {p}: {e}")

    if not valid_images:
        return False

    try:
        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        valid_images[0].save(
            output_pdf_path, save_all=True, append_images=valid_images[1:], quality=80, optimize=True
        )
        file_size_mb = output_pdf_path.stat().st_size / (1024 * 1024)
        logger.info(f"✅ Generated Full PDF ({len(valid_images)} pages, {file_size_mb:.1f} MB): {output_pdf_path.name}")
        return True
    except Exception as e:
        logger.error(f"Failed to save PDF {output_pdf_path}: {e}")
        return False
    finally:
        for im in valid_images:
            try:
                im.close()
            except Exception:
                pass
        valid_images.clear()

def download_single_page(args):
    img_url, img_file = args
    if img_file.exists() and img_file.stat().st_size > 1000:
        return img_file

    from urllib.parse import urlparse
    domain = urlparse(img_url).netloc
    req_headers = HEADERS_BASE.copy()
    if domain:
        req_headers["Referer"] = f"https://{domain}/"

    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.get(img_url, headers=req_headers, timeout=15)
            if res.status_code != 200:
                proxy_url = f"https://pics.filmvault.xyz/proxy?url={quote(img_url)}"
                res = requests.get(proxy_url, headers=req_headers, timeout=20)

            if res.status_code == 200 and len(res.content) > 1000:
                img_file.write_bytes(res.content)
                return img_file
        except Exception as e:
            if attempt == max_attempts:
                logger.warning(f"Error downloading {img_url} after {max_attempts} attempts: {e}")
            import time
            time.sleep(1)
    return None

def scrape_full_comic_by_title(comic_title: str) -> bool:
    """
    Scrapes the FULL comic story (all chapters & pages) using EroVault API.
    Compiles all pages into complete PDF files inside ./comics/<folder_name>/
    """
    clean_name = clean_comic_title(comic_title)
    logger.info(f"Scraping full comic story for: '{clean_name}'")

    api_url = f"https://erovault.xyz/api/hentai/details/{quote(comic_title)}"
    try:
        res = requests.get(api_url, headers=HEADERS_BASE, timeout=15)
        if res.status_code != 200:
            logger.error(f"API Error {res.status_code} for {api_url}")
            return False
        data = res.json()
        if not isinstance(data, list) or not data:
            logger.error("Empty data from API.")
            return False
        comic_info = data[0]
    except Exception as e:
        logger.error(f"Error calling details API: {e}")
        return False

    folder_name = sanitize_folder_name(clean_name)
    comic_folder = COMICS_DIR / folder_name

    if comic_folder.exists():
        existing_pdfs = list(comic_folder.glob("*.pdf"))
        if existing_pdfs:
            logger.info(f"Full comic '{clean_name}' already downloaded.")
            return True

    comic_folder.mkdir(parents=True, exist_ok=True)

    chapters = comic_info.get("chapters", [])
    if not chapters:
        logger.warning(f"No chapters found for {clean_name}")
        return False

    total_images_all = sum(len(ch.get("images", [])) for ch in chapters)
    logger.info(f"'{clean_name}' has {len(chapters)} chapters and {total_images_all} pages total.")

    # If comic is an absurdly massive compilation / series (> 250 pages, e.g. 954 pages!), skip it immediately
    if total_images_all > 250:
        logger.warning(f"'{clean_name}' has {total_images_all} pages (>250 max limit). Skipping to next comic...")
        return False

    # Cap to max 3 chapters, and cap any single chapter to max 90 images (Part 1 + Part 2 for Telegram)
    capped = []
    p_count = 0
    for ch in chapters:
        if len(capped) >= 3 or p_count >= 150:
            break
        images = ch.get("images", [])
        if len(images) > 90:
            logger.info(f"Chapter {ch.get('chapterNumber')} has {len(images)} pages. Capping chapter to 90 pages.")
            ch["images"] = images[:90]
        capped.append(ch)
        p_count += len(ch["images"])

    chapters = capped
    logger.info(f"Final plan: {len(chapters)} chapters ({p_count} pages) for '{clean_name}'.")

    tags = comic_info.get("metadata", {}).get("tags", [])
    tag_str = ", ".join(tags) if isinstance(tags, list) else str(tags)
    info_text = (
        f"🔥 <b>{html_escape(clean_name)}</b> 🔞\n\n"
        f"🏷️ <b>Tags</b>: {html_escape(tag_str)}\n"
        f"📖 <b>Total Chapters</b>: {len(chapters)}\n\n"
        f"<i>Download full story PDF below 👇</i>"
    )
    (comic_folder / "info.txt").write_text(info_text, encoding="utf-8")

    all_pdfs_created = []

    # Scrape chapters in parallel
    for ch in chapters:
        ch_num = ch.get("chapterNumber", 1)
        images = ch.get("images", [])
        logger.info(f"Downloading Chapter {ch_num} ({len(images)} pages) in parallel...")

        temp_dir = comic_folder / f"temp_ch_{ch_num}"
        temp_dir.mkdir(exist_ok=True)

        download_tasks = []
        for img in images:
            img_url = img.get("original_src") or img.get("r2_url")
            if not img_url:
                continue
            page_num = img.get("pageNumberInChapter", len(download_tasks) + 1)
            img_file = temp_dir / f"page_{page_num:03d}.jpg"
            download_tasks.append((img_url, img_file))

        # Download pages concurrently with bounded workers
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(download_single_page, download_tasks))
            ch_page_files = [r for r in results if r and r.exists()]

        ch_page_files.sort(key=lambda p: p.name)

        # Set cover image from page 1
        if ch_num == 1 and ch_page_files:
            try:
                shutil.copy(ch_page_files[0], comic_folder / "cover.jpg")
            except Exception:
                pass

        # Split large chapters into parts of ~45 pages to stay under Telegram 50MB limit
        chunk_size = 45
        if ch_page_files:
            if len(ch_page_files) > chunk_size:
                for chunk_idx in range(0, len(ch_page_files), chunk_size):
                    sub_files = ch_page_files[chunk_idx : chunk_idx + chunk_size]
                    part_num = (chunk_idx // chunk_size) + 1
                    pdf_filename = f"{folder_name}_Ch{ch_num}_Part{part_num}.pdf"
                    pdf_path = comic_folder / pdf_filename
                    if images_to_pdf(sub_files, pdf_path):
                        all_pdfs_created.append(pdf_path)
            else:
                pdf_filename = f"{folder_name}_Part_{ch_num}.pdf" if len(chapters) > 1 else f"{folder_name}.pdf"
                pdf_path = comic_folder / pdf_filename
                if images_to_pdf(ch_page_files, pdf_path):
                    all_pdfs_created.append(pdf_path)

        # Cleanup temp directory
        try:
            shutil.rmtree(temp_dir)
        except Exception:
            pass

    return len(all_pdfs_created) > 0

def fetch_trending_comics(limit: int = 3, posted_history: set = None) -> int:
    """Scrapes full-length unposted trending comics from EroVault homepage."""
    if posted_history is None:
        try:
            with open("posted_comics.json", "r", encoding="utf-8") as f:
                posted_history = set(json.load(f))
        except Exception:
            posted_history = set()

    url = "https://erovault.xyz"
    logger.info(f"Fetching trending comics list from {url}...")
    try:
        res = requests.get(url, headers=HEADERS_BASE, timeout=15)
        logger.info(f"Homepage response HTTP {res.status_code}")
        if res.status_code != 200:
            logger.error(f"Failed to fetch homepage: HTTP {res.status_code} - Body: {res.text[:300]}")
            return 0
    except Exception as e:
        logger.error(f"Error requesting homepage: {e}")
        return 0

    soup = BeautifulSoup(res.text, "html.parser")
    links = soup.find_all("a", href=re.compile(r"/comics1/"))

    unique_titles = []
    for l in links:
        href = l["href"]
        title_slug = unquote(href.split("/comics1/")[-1])
        if title_slug and title_slug not in unique_titles:
            unique_titles.append(title_slug)

    logger.info(f"Found {len(unique_titles)} comic titles on homepage.")

    count = 0
    for title_slug in unique_titles:
        if count >= limit:
            break
        clean_name = clean_comic_title(title_slug)
        folder_name = sanitize_folder_name(clean_name)
        if folder_name in posted_history:
            continue
        comic_folder = COMICS_DIR / folder_name
        if comic_folder.exists() and list(comic_folder.glob("*.pdf")):
            continue

        try:
            success = scrape_full_comic_by_title(title_slug)
            if success:
                count += 1
            else:
                logger.warning(f"Could not complete comic '{clean_name}'. Blacklisting from queue so it never blocks again...")
                if comic_folder.exists():
                    shutil.rmtree(comic_folder, ignore_errors=True)
                posted_history.add(folder_name)
                try:
                    with open("posted_comics.json", "w", encoding="utf-8") as f:
                        json.dump(list(posted_history), f, indent=2)
                except Exception:
                    pass
        except Exception as err:
            logger.error(f"Error scraping '{clean_name}': {err}. Blacklisting from queue...")
            if comic_folder.exists():
                shutil.rmtree(comic_folder, ignore_errors=True)
            posted_history.add(folder_name)
            try:
                with open("posted_comics.json", "w", encoding="utf-8") as f:
                    json.dump(list(posted_history), f, indent=2)
            except Exception:
                pass

    return count

if __name__ == "__main__":
    COMICS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Starting Full Story Scraper...")
    fetched = fetch_trending_comics(limit=2)
    logger.info(f"Successfully scraped {fetched} full story comics into {COMICS_DIR.resolve()}")
