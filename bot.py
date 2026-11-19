import os
import sys
import random
import json
import html
import logging
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot
from telegram.ext import ApplicationBuilder, ContextTypes

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import scraper

load_dotenv(override=True)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Suppress noisy HTTP poll log spam from httpx & telegram
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
raw_channel = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

# Convert numeric channel string to int if applicable
if raw_channel.startswith("-") or raw_channel.isdigit():
    CHANNEL_ID = int(raw_channel)
else:
    CHANNEL_ID = raw_channel

raw_vip_channel = os.getenv("TELEGRAM_VIP_CHANNEL_ID", "").strip()
if raw_vip_channel.startswith("-") or raw_vip_channel.isdigit():
    VIP_CHANNEL_ID = int(raw_vip_channel)
else:
    VIP_CHANNEL_ID = raw_vip_channel if raw_vip_channel else None

VIP_CHANNEL_LINK = os.getenv("VIP_CHANNEL_LINK", "").strip()

COMICS_DIR = Path(os.getenv("COMICS_DIR", "./comics"))
POSTED_LOG_FILE = Path("posted_comics.json")

def load_posted_history() -> set:
    if POSTED_LOG_FILE.exists():
        try:
            with open(POSTED_LOG_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception as e:
            logger.error(f"Error loading posted history: {e}")
    return set()

def save_posted_history(history: set):
    try:
        with open(POSTED_LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(list(history), f, indent=2)
    except Exception as e:
        logger.error(f"Error saving posted history: {e}")

def is_comic_ready(folder: Path) -> bool:
    """Check if a comic folder has completed downloading and compiling at least one document (.pdf, .cbz, etc.)."""
    if not folder.is_dir():
        return False
    doc_files = []
    for ext in ["*.pdf", "*.cbz", "*.cbr", "*.zip"]:
        doc_files.extend(folder.glob(ext))
    return len(doc_files) > 0

async def post_random_comic(context: ContextTypes.DEFAULT_TYPE):
    """Pick an unposted comic folder from COMICS_DIR and publish to CHANNEL_ID & VIP_CHANNEL_ID."""
    if not COMICS_DIR.exists():
        COMICS_DIR.mkdir(parents=True, exist_ok=True)

    posted = load_posted_history()
    all_comic_folders = [p for p in COMICS_DIR.iterdir() if p.is_dir()]
    ready_unposted = [p for p in all_comic_folders if p.name not in posted and is_comic_ready(p)]

    # Option B: Auto Scraper Integration
    if not ready_unposted:
        logger.info("No ready unposted comics found in local queue! Running Auto-Scraper for NEW comics...")
        try:
            fetch_limit = 1 if "--once" in sys.argv else int(os.getenv("SCRAPER_FETCH_LIMIT", "2"))
            new_count = scraper.fetch_trending_comics(limit=fetch_limit, posted_history=posted)
            logger.info(f"Auto-Scraper finished. Fetched {new_count} new comics.")
            all_comic_folders = [p for p in COMICS_DIR.iterdir() if p.is_dir()]
            ready_unposted = [p for p in all_comic_folders if p.name not in posted and is_comic_ready(p)]
        except Exception as e:
            logger.error(f"Auto-Scraper error: {e}")

    if not ready_unposted:
        logger.error("❌ No ready unposted comics available to publish! (Queue is empty and scraper found 0 new comics).")
        sys.exit(1)

    selected_comic = random.choice(ready_unposted)
    logger.info(f"Preparing to post comic: {selected_comic.name}")

    # Look for cover photo
    cover_file = None
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
        covers = list(selected_comic.glob(ext))
        if covers:
            cover_file = covers[0]
            break

    # Look for document files (.pdf, .cbz, .cbr, .zip)
    doc_files = []
    for ext in ["*.pdf", "*.cbz", "*.cbr", "*.zip"]:
        doc_files.extend(selected_comic.glob(ext))
    doc_files.sort()

    if not doc_files:
        logger.warning(f"Aborting post for '{selected_comic.name}': No document/PDF files found.")
        return

    total_docs = len(doc_files)
    clean_name = selected_comic.name.replace("_", " ").title()
    safe_title = html.escape(clean_name)
    
    # Read tags if available
    info_file = selected_comic / "info.txt"
    custom_caption = ""
    if info_file.exists():
        custom_caption = info_file.read_text(encoding="utf-8").strip()

    # Build Main Channel Caption
    if custom_caption and "VVIP" in custom_caption:
        caption_main = custom_caption
    else:
        caption_main = f"🔥 <b>{safe_title}</b> 🔞\n\n"
        if total_docs > 1:
            caption_main += f"📖 <i>Download Part 1 PDF below 👇</i>\n\n"
            caption_main += f"🔒 <b>Episode 2 - {total_docs} posted in our VVIP channel 👇</b>\n"
        else:
            caption_main += f"📖 <i>Download PDF below 👇</i>\n\n"
            caption_main += f"💎 <b>Join our VVIP Channel for exclusive comics 👇</b>\n"
        if VIP_CHANNEL_LINK:
            caption_main += f"{VIP_CHANNEL_LINK}"

    # Build VIP Channel Caption
    caption_vip = (
        f"🔥 <b>{safe_title}</b> 🔞 <i>(VVIP Exclusive Full Story)</i>\n\n"
        f"📖 <i>Download all {total_docs} PDF Parts below 👇</i>"
    )

    try:
        # ==========================================
        # 1. POST TO MAIN (FREE) CHANNEL
        # ==========================================
        logger.info(f"📢 Posting Part 1 to MAIN Channel {CHANNEL_ID}...")
        if cover_file and cover_file.exists():
            with open(cover_file, "rb") as photo:
                await context.bot.send_photo(
                    chat_id=CHANNEL_ID,
                    photo=photo,
                    caption=caption_main,
                    parse_mode="HTML",
                    has_spoiler=True,
                    read_timeout=120,
                    write_timeout=120,
                    connect_timeout=60
                )
        else:
            await context.bot.send_message(
                chat_id=CHANNEL_ID,
                text=caption_main,
                parse_mode="HTML",
                read_timeout=120,
                write_timeout=120,
                connect_timeout=60
            )

        # Send ONLY Part 1 to Main Channel
        part1_doc = doc_files[0]
        file_mb = part1_doc.stat().st_size / (1024 * 1024)
        logger.info(f"📤 Uploading Part 1 to MAIN Channel: '{part1_doc.name}' ({file_mb:.2f} MB)...")
        with open(part1_doc, "rb") as document:
            await context.bot.send_document(
                chat_id=CHANNEL_ID,
                document=document,
                filename=part1_doc.name,
                read_timeout=300,
                write_timeout=300,
                connect_timeout=60
            )
        logger.info(f"✅ Main Channel post completed successfully.")

        # ==========================================
        # 2. POST TO VVIP (PAID) CHANNEL
        # ==========================================
        if VIP_CHANNEL_ID:
            logger.info(f"💎 Posting ALL {total_docs} Parts to VVIP Channel {VIP_CHANNEL_ID}...")
            try:
                if cover_file and cover_file.exists():
                    with open(cover_file, "rb") as photo:
                        await context.bot.send_photo(
                            chat_id=VIP_CHANNEL_ID,
                            photo=photo,
                            caption=caption_vip,
                            parse_mode="HTML",
                            has_spoiler=True,
                            read_timeout=120,
                            write_timeout=120,
                            connect_timeout=60
                        )
                else:
                    await context.bot.send_message(
                        chat_id=VIP_CHANNEL_ID,
                        text=caption_vip,
                        parse_mode="HTML",
                        read_timeout=120,
                        write_timeout=120,
                        connect_timeout=60
                    )

                for idx, doc in enumerate(doc_files, start=1):
                    file_mb = doc.stat().st_size / (1024 * 1024)
                    logger.info(f"📤 Uploading Part {idx}/{total_docs} to VVIP Channel: '{doc.name}' ({file_mb:.2f} MB)...")
                    with open(doc, "rb") as document:
                        await context.bot.send_document(
                            chat_id=VIP_CHANNEL_ID,
                            document=document,
                            filename=doc.name,
                            read_timeout=300,
                            write_timeout=300,
                            connect_timeout=60
                        )
                    logger.info(f"✅ VVIP Part {idx}/{total_docs} uploaded successfully.")
                    if idx < total_docs:
                        await asyncio.sleep(2)
            except Exception as vip_err:
                logger.error(f"⚠️ Error posting to VVIP Channel: {vip_err}")

        # Mark as posted
        posted.add(selected_comic.name)
        save_posted_history(posted)
        print("=" * 60)
        logger.info(f"🎉 SUCCESS! Fully posted '{selected_comic.name}' (Main + VVIP Channel)")
        print("=" * 60)

    except Exception as e:
        logger.error(f"❌ FAILED TO POST '{selected_comic.name}': {e}")

def main():
    if not BOT_TOKEN or BOT_TOKEN == "your_bot_token_from_botfather":
        logger.error("❌ ERROR: TELEGRAM_BOT_TOKEN is missing or not set!")
        sys.exit(1)

    if not CHANNEL_ID or CHANNEL_ID == "@your_channel_username":
        logger.error("❌ ERROR: TELEGRAM_CHANNEL_ID is missing or not set!")
        sys.exit(1)

    print("=" * 60)
    print(f"🤖 Starting Telegram Comic Auto-Poster Bot...")
    print(f"📢 Target Channel ID: {CHANNEL_ID}")
    print(f"🌐 Content Source: Option B (Auto-Scraper / EroVault)")
    print("=" * 60)

    application = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .read_timeout(300)
        .write_timeout(300)
        .connect_timeout(60)
        .build()
    )

    # Check for --once flag to run a single post on demand and exit
    if "--once" in sys.argv:
        logger.info("Running single-post mode (--once)...")

        async def run_once():
            await application.initialize()
            await post_random_comic(application)
            await application.shutdown()

        asyncio.run(run_once())
        logger.info("Done! Exiting single-post mode.")
        return

    interval_hours = int(os.getenv("POST_INTERVAL_HOURS", "6"))
    post_interval_seconds = interval_hours * 3600

    job_queue = application.job_queue
    if job_queue:
        job_queue.run_repeating(post_random_comic, interval=post_interval_seconds, first=3)
        logger.info(f"Bot active! Posts every {interval_hours} hours.")

    application.run_polling()

if __name__ == "__main__":
    main()
