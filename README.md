# Downloader Pro — Telegram Bot

A Telegram video downloader bot for public links from TikTok, Instagram, YouTube, and Facebook. Includes Arabic/English messages and MP3 extraction.

## Deploy on Railway

1. Upload all files in this repository to GitHub.
2. In Railway, create a service from this GitHub repository.
3. Add a variable named `BOT_TOKEN` and paste your bot token as its value.
4. Deploy. Railway uses the included `Dockerfile` and installs FFmpeg automatically.

Optional variable:
- `MAX_UPLOAD_MB` (default: `49`)

## Bot commands

- `/start` — welcome message
- `/video` — download the next link as video
- `/mp3` — extract audio from the next link
- `/language` — choose Arabic or English
- `/help` — help

## Notes

- Use only public links and content you have permission to download.
- Private, deleted, login-restricted, DRM-protected, or unsupported links may fail.
- Telegram's upload limits and the source site's restrictions may prevent some downloads.
- Never put your bot token in source files or publish it in GitHub. Store it only as Railway's `BOT_TOKEN` variable.
