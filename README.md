# Telegram Channel Auto-Poster Comic Bot 🤖📱

An automated Telegram bot that posts scheduled comics (images, captions, and PDF/CBZ download files) to your Telegram Channel 1–2 times per day.

---

## 🛠️ Step-by-Step Setup Guide

### Step 1: Create your Telegram Bot
1. Open Telegram and search for **[@BotFather](https://t.me/BotFather)**.
2. Send `/newbot` and follow the instructions to set a name and username for your bot.
3. Copy the **HTTP API Token** provided (e.g. `7123456789:AAFg...`).

---

### Step 2: Make the Bot an Admin in your Channel
1. Open your Telegram Channel where you want comics posted.
2. Go to **Channel Settings** > **Administrators** > **Add Administrator**.
3. Search for your bot's username and add it.
4. Make sure the permission **"Post Messages"** is enabled.

---

### Step 3: Configure Environment Variables
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and insert your details:
   - `TELEGRAM_BOT_TOKEN`: The API token from BotFather.
   - `TELEGRAM_CHANNEL_ID`: Your channel handle (e.g., `@my_comic_channel`) or numerical ID (e.g., `-100123456789`).
   - `COMICS_DIR`: `./comics`

---

### Step 4: Organize Your Comic Content
Create subfolders inside `./comics/` for each comic you want to post.

Example folder structure:
```
comics/
├── My_Lover_Is_My_Sons_Friend/
│   ├── cover.jpg               # Cover preview image
│   ├── info.txt                # Optional custom caption / hashtags
│   └── part1.pdf               # Downloadable file(s)
└── The_Mayor_Comic/
    ├── cover.jpg
    ├── info.txt
    ├── Part1.pdf
    └── Part2.pdf
```

---

### Step 5: Install & Run
1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the bot:
   ```bash
   python bot.py
   ```

The bot will automatically post a comic 10 seconds after starting, and then repeat twice a day (every 6 hours by default). It tracks posted comics in `posted_comics.json` so no duplicates are posted!

---

## ⚡ Automated 6-Hour Cloud Hosting (GitHub Actions)

This project includes a ready-to-run GitHub Actions workflow that executes `python bot.py --once` **every 6 hours**:

1. Push this project to a **Private GitHub Repository**.
2. Go to **Settings > Secrets and variables > Actions** and add:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHANNEL_ID`
   - `TELEGRAM_VIP_CHANNEL_ID`
   - `VIP_CHANNEL_LINK`
3. Go to **Settings > Actions > General > Workflow permissions** and select **"Read and write permissions"** (enables committing `posted_comics.json` history back to the repo).
4. Run manually at any time under **Actions > Scheduled Comic Auto-Poster > Run workflow**, or let it post automatically every 6 hours!
