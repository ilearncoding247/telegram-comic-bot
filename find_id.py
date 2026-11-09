import asyncio
import os
import sys
from dotenv import load_dotenv
from telegram import Bot

load_dotenv()
token = os.getenv("TELEGRAM_BOT_TOKEN")

async def main():
    bot = Bot(token=token)
    me = await bot.get_me()
    print("=" * 60)
    print(f"🤖 Bot Username: @{me.username}")
    print("📡 Listening for activity in your Telegram Channel...")
    print("👉 Action Required: Post or edit ANY message in your channel now.")
    print("=" * 60)

    offset = None
    # Poll for 300 seconds (5 minutes)
    for i in range(300):
        try:
            updates = await bot.get_updates(offset=offset, timeout=2)
            for u in updates:
                offset = u.update_id + 1
                chat = u.effective_chat
                if chat:
                    print("\n" + "=" * 60)
                    print(f"🎉 SUCCESS! CHANNEL DETECTED!")
                    print(f"Channel Name: {chat.title}")
                    print(f"Exact Channel ID: {chat.id}")
                    print("=" * 60 + "\n")
                    
                    # Update .env automatically
                    env_path = ".env"
                    lines = []
                    if os.path.exists(env_path):
                        with open(env_path, "r", encoding="utf-8") as f:
                            lines = f.readlines()
                    
                    new_lines = []
                    found_key = False
                    for line in lines:
                        if line.startswith("TELEGRAM_CHANNEL_ID="):
                            new_lines.append(f"TELEGRAM_CHANNEL_ID={chat.id}\n")
                            found_key = True
                        else:
                            new_lines.append(line)
                    if not found_key:
                        new_lines.append(f"TELEGRAM_CHANNEL_ID={chat.id}\n")
                            
                    with open(env_path, "w", encoding="utf-8") as f:
                        f.writelines(new_lines)
                    print(f"✅ Updated .env with TELEGRAM_CHANNEL_ID={chat.id}")
                    return
        except Exception as e:
            pass
        await asyncio.sleep(1)

    print("\nNo channel post detected. Run 'python find_id.py' when ready.")

if __name__ == "__main__":
    asyncio.run(main())
