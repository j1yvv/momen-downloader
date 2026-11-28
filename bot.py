import os
import asyncio
import logging
import tempfile
from pathlib import Path

import yt_dlp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.getenv("REQUIRED_CHANNEL", "@j9yvv")
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/j9yvv")
MAX_UPLOAD_MB = 49
AUDIO_USERS = set()


def subscription_buttons():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 اشترك بالقناة", url=CHANNEL_URL)],
        [InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check")]
    ])


async def subscribed(update, context):
    try:
        member = await context.bot.get_chat_member(
            CHANNEL, update.effective_user.id
        )
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False


async def check_access(update, context):
    if await subscribed(update, context):
        return True

    await update.effective_message.reply_text(
        "🔒 اشترك بالقناة أولاً ثم اضغط تحقق.",
        reply_markup=subscription_buttons()
    )
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update, context):
        return

    await update.message.reply_text(
        "أهلاً بك في Downloader Pro 🚀\n"
        "أرسل رابط فيديو عام لتحميله.\n"
        "اكتب /audio لاستخراج الصوت MP3."
    )


async def check_button(update, context):
    query = update.callback_query
    await query.answer()

    if await subscribed(update, context):
        await query.message.reply_text("✅ تم التحقق! أرسل الرابط الآن.")
    else:
        await query.message.reply_text(
            "لم يظهر اشتراكك بعد. اشترك ثم اضغط تحقق.",
            reply_markup=subscription_buttons()
        )


async def audio_command(update, context):
    if not await check_access(update, context):
        return

    AUDIO_USERS.add(update.effective_user.id)
    await update.message.reply_text("أرسل رابط الفيديو لاستخراج MP3 🎵")


async def help_command(update, context):
    if not await check_access(update, context):
        return

    await update.message.reply_text(
        "/start بدء البوت\n"
        "/audio استخراج الصوت MP3\n"
        "/help المساعدة"
    )


def download_video(url, audio=False):
    folder = tempfile.mkdtemp()
    options = {
        "outtmpl": f"{folder}/%(title).60s.%(ext)s",
        "noplaylist": True,
        "quiet": True,
        "max_filesize": MAX_UPLOAD_MB * 1024 * 1024,
    }

    if audio:
        options.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    else:
        options.update({
            "format": "best[ext=mp4]/best",
            "merge_output_format": "mp4",
        })

    with yt_dlp.YoutubeDL(options) as downloader:
        downloader.download([url])

    files = list(Path(folder).glob("*"))
    if not files:
        raise Exception("Download failed")

    return str(max(files, key=lambda p: p.stat().st_size))


async def handle_link(update, context):
    if not await check_access(update, context):
        return

    url = update.message.text.strip()

    if not url.startswith(("https://", "http://")):
        await update.message.reply_text("أرسل رابطاً صحيحاً.")
        return

    audio = update.effective_user.id in AUDIO_USERS
    AUDIO_USERS.discard(update.effective_user.id)

    message = await update.message.reply_text("⏳ جاري التحميل...")
    path = None

    try:
        path = await asyncio.to_thread(download_video, url, audio)

        if os.path.getsize(path) > MAX_UPLOAD_MB * 1024 * 1024:
            raise Exception("File too large")

        with open(path, "rb") as file:
            if audio:
                await update.message.reply_audio(audio=file)
            else:
                await update.message.reply_video(
                    video=file, supports_streaming=True
                )

        await message.edit_text("✅ تم التحميل بنجاح.")

    except Exception:
        await message.edit_text(
            "تعذر التحميل. تأكد أن الرابط عام ومدعوم وجرب رابطاً آخر."
        )

    finally:
        if path:
            try:
                Path(path).unlink(missing_ok=True)
                Path(path).parent.rmdir()
            except OSError:
                pass


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("audio", audio_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(check_button, pattern="^check$"))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link)
    )

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()