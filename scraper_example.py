"""
Comic Scraper & Auto-Downloader Helper (Template)
--------------------------------------------------
This script demonstrates how you can automatically scrape comic titles, covers,
and downloadable PDFs/files from comic sites (like EroVault or similar web sources)
and populate the `./comics` directory for the bot to publish automatically.
"""

import os
import requests
from bs4 import BeautifulSoup
from pathlib import Path

COMICS_DIR = Path("./comics")

def download_file(url: str, dest_path: Path):
    """Utility to download image or pdf files."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, stream=True, headers={"User-Agent": "Mozilla/5.0"})
    if response.status_code == 200:
        with open(dest_path, "wb") as f:
            for chunk in response.iter_content(1024 * 64):
                f.write(chunk)
        print(f"Downloaded: {dest_path.name}")
    else:
        print(f"Failed to download {url}")

def process_comic_page(comic_url: str):
    """
    Example parser for comic web pages.
    Customize the CSS selectors below for your target comic source.
    """
    print(f"Fetching comic page: {comic_url}")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    res = requests.get(comic_url, headers=headers)
    if res.status_code != 200:
        print("Failed to reach website.")
        return

    soup = BeautifulSoup(res.text, "html.parser")

    # Example generic meta extraction:
    og_title = soup.find("meta", property="og:title")
    title = og_title["content"] if og_title else "Sample Comic Title"
    
    # Sanitize title for directory name
    folder_name = "".join([c for c in title if c.isalnum() or c in (" ", "_", "-")]).strip()
    comic_folder = COMICS_DIR / folder_name
    comic_folder.mkdir(parents=True, exist_ok=True)

    # 1. Download Cover
    og_image = soup.find("meta", property="og:image")
    if og_image and og_image.get("content"):
        cover_url = og_image["content"]
        download_file(cover_url, comic_folder / "cover.jpg")

    # 2. Save Description / Info
    info_txt = comic_folder / "info.txt"
    if not info_txt.exists():
        caption_content = f"🔥 **{title}** 🔞\n\nDirect Download Below 👇"
        info_txt.write_text(caption_content, encoding="utf-8")

    print(f"Comic saved to: {comic_folder}")

if __name__ == "__main__":
    COMICS_DIR.mkdir(parents=True, exist_ok=True)
    print("Scraper template ready.")
