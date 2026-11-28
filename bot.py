import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ContextTypes, filters
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("momen-downloader")

BOT_TOKEN = os.getenv("BOT_TOKEN")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "49"))

ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    "tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
    "instagram.com", "www.instagram.com",
    "facebook.com", "www.facebook.com", "m.facebook.com", "fb.watch",
}

TEXT = {
    "ar": {
        "welcome": "أهلاً بك في Downloader Pro 👋\nأرسل رابط فيديو عام من TikTok أو Instagram أو YouTube أو Facebook، وسأحاول تنزيله وإرساله لك.\n\nاكتب /mp3 لاستخراج الصوت، أو /language لتغيير اللغة.",
        "working": "⏳ جاري تجهيز الفيديو، انتظر قليلاً...",
        "audio": "🎵 جاري استخراج الصوت...",
        "bad": "❌ أرسل رابطاً صحيحاً من TikTok أو Instagram أو YouTube أو Facebook.",
        "fail": "تعذر تنزيل الرابط. قد يكون خاصاً أو محذوفاً أو غير مدعوم، أو يحتاج إلى تسجيل دخول.",
        "large": "حجم الملف أكبر من الحد المسموح لإرساله عبر البوت.",
        "language": "اختر اللغة:",
        "changed": "تم تغيير اللغة إلى العربية.",
        "help": "أرسل رابط فيديو. استخدم /mp3 للصوت، /video للفيديو، /language للغة.",
    },
    "en": {
        "welcome": "Welcome to Downloader Pro 👋\nSend a public video link from TikTok, Instagram, YouTube, or Facebook and I'll try to download it.\n\nUse /mp3 to extract audio or /language to change the language.",
        "working": "⏳ Downloading your video. Please wait...",
        "audio": "🎵 Extracting audio...",
        "bad": "❌ Send a valid link from TikTok, Instagram, YouTube, or Facebook.",
        "fail": "Couldn't download this link. It may be private, deleted, unsupported, or require login.",
        "large": "The file is larger than the bot's configured upload limit.",
        "language": "Choose a language:",
        "changed": "Language changed to English.",
        "help": "Send a video link. Use /mp3 for audio, /video for video, /language to change language.",
    },
}

def get_lang(context: ContextTypes.DEFAULT_TYPE) -> str:
    return context.user_data.get("lang", "ar")

def valid_video_url(value: str) -> bool:
    try:
        parsed = urlparse(value.strip())
        host = (parsed.hostname or "").lower()
        return parsed.scheme in ("http", "https") and any(
            host == domain or host.endswith("." + domain) for domain in ALLOWED_HOSTS
        )
    except Exception:
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        member = await context.bot.get_chat_member("@j9yvv", update.effective_user.id)
    if member.status not in ("member", "administrator", "creator"):
        await update.message.reply_text("اشترك بالقناة أولاً: https://t.me/j9yvv")
        return
lang = get_lang(context)
await update.message.reply_text(TEXT[lang]["welcome"])
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    await update.message.reply_text(TEXT[lang]["help"])

async def language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["العربية", "English"]]
    await update.message.reply_text(
        "اختر اللغة / Choose language:",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True),
    )

async def language_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = (update.message.text or "").strip().lower()
    if choice == "english":
        context.user_data["lang"] = "en"
        await update.message.reply_text(TEXT["en"]["changed"])
    elif choice == "العربية":
        context.user_data["lang"] = "ar"
        await update.message.reply_text(TEXT["ar"]["changed"])

async def set_mode(update: Update, context: ContextTypes.DEFAULT_TYPE, mode: str):
    context.user_data["mode"] = mode
    lang = get_lang(context)
    prompt = "أرسل رابط الفيديو الآن." if lang == "ar" else "Send the video link now."
    await update.message.reply_text(prompt)

async def mp3_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_mode(update, context, "audio")

async def video_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_mode(update, context, "video")

def download_media(url: str, folder: str, mode: str):
    output = str(Path(folder) / "%(title).80s.%(ext)s")
    options = {
        "outtmpl": output,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "socket_timeout": 25,
        "retries": 2,
        "fragment_retries": 2,
        "max_filesize": MAX_UPLOAD_MB * 1024 * 1024,
    }
    if mode == "audio":
        options.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    else:
        options["format"] = "best[ext=mp4]/best"
        options["merge_output_format"] = "mp4"

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        file_path = Path(ydl.prepare_filename(info))
        if mode == "audio":
            file_path = file_path.with_suffix(".mp3")
        elif not file_path.exists():
            candidates = list(Path(folder).glob("*"))
            media = [p for p in candidates if p.is_file() and p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"}]
            if media:
                file_path = max(media, key=lambda p: p.stat().st_mtime)
        if not file_path.exists():
            candidates = [p for p in Path(folder).iterdir() if p.is_file()]
            if candidates:
                file_path = max(candidates, key=lambda p: p.stat().st_mtime)
        return file_path, info

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    lang = get_lang(context)
    raw = (message.text or "").strip()
    match = re.search(r"https?://\S+", raw)
    url = match.group(0).rstrip(").,!?]") if match else ""

    if not valid_video_url(url):
        await message.reply_text(TEXT[lang]["bad"])
        return

    mode = context.user_data.pop("mode", "video")
    await message.reply_text(TEXT[lang]["audio"] if mode == "audio" else TEXT[lang]["working"])

    try:
        with tempfile.TemporaryDirectory(prefix="momen_dl_") as folder:
            path, info = await asyncio.to_thread(download_media, url, folder, mode)
            size_mb = path.stat().st_size / (1024 * 1024)
            if size_mb > MAX_UPLOAD_MB:
                await message.reply_text(TEXT[lang]["large"])
                return

            caption = (info.get("title") or "Downloaded by Downloader Pro")[:900]
            with path.open("rb") as media:
                if mode == "audio":
                    await message.reply_audio(audio=media, title=caption[:64])
                else:
                    await message.reply_video(video=media, caption=caption, supports_streaming=True)
    except Exception:
        log.exception("Download failed")
        await message.reply_text(TEXT[lang]["fail"])

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("language", language))
    app.add_handler(CommandHandler("mp3", mp3_cmd))
    app.add_handler(CommandHandler("video", video_cmd))
    app.add_handler(MessageHandler(filters.Regex(r"^(العربية|English)$"), language_choice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    log.info("Downloader Pro bot is starting...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
