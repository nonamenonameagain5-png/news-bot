import os
import asyncio
import httpx
import xml.etree.ElementTree as ET
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Bot

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
SEND_HOUR = int(os.environ.get("SEND_HOUR", "6"))

CATEGORIES = [
    {
        "label": "เทคโนโลยี / AI",
        "emoji": "🤖",
        "feeds": [
            "https://feeds.feedburner.com/TechCrunch",
            "https://www.theverge.com/rss/index.xml",
        ],
    },
    {
        "label": "Formula 1",
        "emoji": "🏎️",
        "feeds": [
            "https://www.autosport.com/rss/f1/news/",
            "https://www.motorsport.com/rss/f1/news/",
        ],
    },
    {
        "label": "การเงิน / หุ้น",
        "emoji": "📈",
        "feeds": [
            "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
            "https://feeds.bloomberg.com/markets/news.rss",
        ],
    },
    {
        "label": "การเมืองโลก",
        "emoji": "🏛️",
        "feeds": [
            "https://feeds.bbci.co.uk/news/world/rss.xml",
            "https://rss.reuters.com/reuters/worldNews",
        ],
    },
]

async def fetch_rss(url: str) -> list[dict]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; NewsBot/1.0)"}
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        try:
            r = await client.get(url, headers=headers)
            r.raise_for_status()
        except Exception:
            return []

    try:
        root = ET.fromstring(r.text)
    except ET.ParseError:
        return []

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items = []

    # RSS 2.0
    for item in root.findall(".//item")[:3]:
        title = item.findtext("title", "").strip()
        desc  = item.findtext("description", "").strip()
        link  = item.findtext("link", "").strip()
        if title:
            items.append({"title": title, "desc": desc[:120] if desc else "", "link": link})

    # Atom
    if not items:
        for entry in root.findall(".//atom:entry", ns)[:3]:
            title = entry.findtext("atom:title", namespaces=ns, default="").strip()
            summary = entry.findtext("atom:summary", namespaces=ns, default="").strip()
            link_el = entry.find("atom:link", ns)
            link = link_el.get("href", "") if link_el is not None else ""
            if title:
                items.append({"title": title, "desc": summary[:120], "link": link})

    return items


async def build_category_message(cat: dict) -> str:
    all_items = []
    for feed_url in cat["feeds"]:
        items = await fetch_rss(feed_url)
        all_items.extend(items)
        if len(all_items) >= 3:
            break

    if not all_items:
        return f"{cat['emoji']} *{cat['label']}*\n\n⚠️ ไม่สามารถโหลดข่าวได้ในขณะนี้"

    lines = [f"{cat['emoji']} *{cat['label']}*\n"]
    for i, item in enumerate(all_items[:3], 1):
        title = item["title"].replace("*", "").replace("_", "")
        desc  = item["desc"].replace("*", "").replace("_", "")
        link  = item["link"]
        lines.append(f"*{i}. {title}*")
        if desc:
            lines.append(f"_{desc}..._")
        if link:
            lines.append(f"[อ่านต่อ]({link})")
        lines.append("")

    return "\n".join(lines).strip()


async def send_morning_news():
    bot = Bot(token=TELEGRAM_TOKEN)
    today = datetime.now().strftime("%d %B %Y")

    await bot.send_message(
        chat_id=CHAT_ID,
        text=f"🌅 *ข่าวประจำเช้า — {today}*\n━━━━━━━━━━━━━━━━━━━━",
        parse_mode="Markdown",
    )

    for cat in CATEGORIES:
        msg = await build_category_message(cat)
        await bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="Markdown",
                               disable_web_page_preview=True)
        await asyncio.sleep(1)

    await bot.send_message(
        chat_id=CHAT_ID,
        text="━━━━━━━━━━━━━━━━━━━━\n✅ ข่าวครบแล้วครับ มีวันที่ดีนะครับ! 😊",
    )
    print(f"[{datetime.now()}] ส่งข่าวเสร็จแล้ว")


async def main():
    print(f"Bot เริ่มทำงาน — จะส่งข่าวทุกวันตอน {SEND_HOUR}:00 น.")
    scheduler = AsyncIOScheduler(timezone="Asia/Bangkok")
    scheduler.add_job(send_morning_news, "cron", hour=SEND_HOUR, minute=0)
    scheduler.start()

    await send_morning_news()

    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())
