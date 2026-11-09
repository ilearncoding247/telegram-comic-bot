import requests
import json
import re
from pathlib import Path
from PIL import Image

COMICS_DIR = Path("./comics")

def clean_title(raw_title: str) -> str:
    title = re.sub(r"^Read\s+", "", raw_title, flags=re.IGNORECASE)
    title = re.sub(r"\s+Free\s*-?\s*Online\s*\|?.*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*Hentai Comic.*$", "", title, flags=re.IGNORECASE)
    return title.strip()

def images_to_pdf(image_paths: list, output_pdf_path: Path) -> bool:
    valid_images = []
    for p in image_paths:
        try:
            img = Image.open(p)
            if img.mode != "RGB":
                img = img.convert("RGB")
            valid_images.append(img)
        except Exception as e:
            print(f"Error opening image {p}: {e}")

    if not valid_images:
        return False

    try:
        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        valid_images[0].save(
            output_pdf_path, save_all=True, append_images=valid_images[1:]
        )
        print(f"Generated PDF with {len(valid_images)} pages: {output_pdf_path.name}")
        return True
    except Exception as e:
        print(f"Error creating PDF {output_pdf_path}: {e}")
        return False

def scrape_full_comic(comic_title: str):
    print(f"\nFetching FULL comic details for: '{comic_title}'")
    api_url = f"https://erovault.xyz/api/hentai/details/{requests.utils.quote(comic_title)}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    res = requests.get(api_url, headers=headers, timeout=15)
    if res.status_code != 200:
        print(f"Failed to fetch API: HTTP {res.status_code}")
        return False

    data = res.json()
    if not isinstance(data, list) or not data:
        print("Empty API response.")
        return False

    comic_info = data[0]
    raw_title = comic_info.get("title") or comic_title
    clean_name = clean_title(raw_title)
    
    folder_name = re.sub(r'[\\/*?:"<>|]', "", clean_name).replace(" ", "_")
    comic_folder = COMICS_DIR / folder_name
    comic_folder.mkdir(parents=True, exist_ok=True)

    # 1. Download Cover Image
    chapters = comic_info.get("chapters", [])
    if not chapters:
        print("No chapters found.")
        return False

    headers_dl = {"User-Agent": "Mozilla/5.0", "Referer": "https://erovault.xyz/"}

    # Save metadata info.txt
    tags = comic_info.get("metadata", {}).get("tags", [])
    tag_str = ", ".join(tags) if isinstance(tags, list) else str(tags)
    info_text = (
        f"🔥 **{clean_name}** 🔞\n\n"
        f"🏷️ **Tags**: {tag_str}\n"
        f"📚 **Total Chapters**: {len(chapters)}\n\n"
        f"Download full story PDF below 👇"
    )
    (comic_folder / "info.txt").write_text(info_text, encoding="utf-8")

    # 2. Iterate Chapters & Download All Page Images
    all_pdfs_created = []
    
    for ch in chapters[:3]: # Scrape up to 3 chapters per comic package
        ch_num = ch.get("chapterNumber", 1)
        images = ch.get("images", [])
        print(f"Chapter {ch_num}: Found {len(images)} pages.")
        
        temp_img_dir = comic_folder / f"temp_ch_{ch_num}"
        temp_img_dir.mkdir(exist_ok=True)
        
        ch_page_files = []
        for img in images:
            img_url = img.get("original_src") or img.get("r2_url")
            if not img_url:
                continue
            
            page_num = img.get("pageNumberInChapter", len(ch_page_files) + 1)
            img_path = temp_img_dir / f"page_{page_num:03d}.jpg"
            
            try:
                img_res = requests.get(img_url, headers=headers_dl, timeout=10)
                if img_res.status_code == 200:
                    img_path.write_bytes(img_res.content)
                    ch_page_files.append(img_path)
            except Exception as e:
                print(f"Error downloading page {page_num}: {e}")

        # Save cover image from 1st page
        if ch_num == 1 and ch_page_files and not (comic_folder / "cover.jpg").exists():
            import shutil
            shutil.copy(ch_page_files[0], comic_folder / "cover.jpg")

        # Compile pages into Chapter PDF
        if ch_page_files:
            ch_pdf_name = f"{folder_name}_Part_{ch_num}.pdf" if len(chapters) > 1 else f"{folder_name}.pdf"
            pdf_path = comic_folder / ch_pdf_name
            if images_to_pdf(ch_page_files, pdf_path):
                all_pdfs_created.append(pdf_path)

    print(f"Finished scraping comic '{clean_name}'. Created {len(all_pdfs_created)} PDF files!")
    return True

if __name__ == "__main__":
    scrape_full_comic("Forbidden Desire 11-31 – Remake [Crazydad3D]")
