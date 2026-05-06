import logging
import os
from pathlib import Path
from turtle import update

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
import yt_dlp

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("video-bot")
DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)


def build_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🎬 Видео жүктеу", callback_data="help_video")],
            [InlineKeyboardButton("🎧 Аудио (MP3) жүктеу", callback_data="help_audio")],
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Сәлем! 👋\n\n"
        "Мен YouTube және басқа да қолдау көрсетілетін платформалардан файл жүктей аламын.\n\n"
        "Қолдану тәртібі:\n"
        "• Видео үшін: `v <сілтеме>`\n"
        "• Аудио үшін: `a <сілтеме>`\n\n"
        "Мысал:\n"
        "`v https://www.youtube.com/watch?v=...`\n"
        "`a https://www.youtube.com/watch?v=...`"
    )
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=build_main_keyboard())


async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "help_video":
        await query.message.reply_text(
            "🎬 Видео жүктеу үшін хабарламаға:\n"
            "`v <сілтеме>`\n\n"
            "Мысалы: `v https://youtu.be/...`",
            parse_mode="Markdown",
        )
    elif query.data == "help_audio":
        await query.message.reply_text(
            "🎧 MP3 аудио жүктеу үшін хабарламаға:\n"
            "`a <сілтеме>`\n\n"
            "Мысалы: `a https://youtu.be/...`",
            parse_mode="Markdown",
        )


async def download_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    parts = text.split(maxsplit=1)

    if len(parts) != 2 or parts[0].lower() not in {"v", "a"}:
        await update.message.reply_text(
            "Қате формат 😕\n\n/start командасын басып, дұрыс үлгіні қолданыңыз."
        )
        return

    mode, url = parts[0].lower(), parts[1]
    await update.message.reply_text("⏳ Жүктеу басталды, күте тұрыңыз...")

    output_template = str(DOWNLOAD_DIR / "%(id)s.%(ext)s")
    ydl_opts = {
        "outtmpl": output_template,
        "noplaylist": True,
        "quiet": True,
    }

    if mode == "v":
        ydl_opts["format"] = "mp4/best"
    else:
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]

    file_path = None
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            downloaded = ydl.prepare_filename(info)

        if mode == "a":
            file_path = Path(downloaded).with_suffix(".mp3")
        else:
            file_path = Path(downloaded)

        if not file_path.exists():
            raise FileNotFoundError(f"Жүктелген файл табылмады: {file_path}")

        with file_path.open("rb") as media:
            if mode == "v":
                await update.message.reply_video(video=media)
            else:
                await update.message.reply_audio(audio=media)
        await update.message.reply_text("✅ Дайын!")

    except Exception as exc:
        logger.exception("Жүктеу қатесі: %s", exc)
        await update.message.reply_text(
            "❌ Жүктеу сәтсіз аяқталды. Сілтемені тексеріп, қайта көріңіз."
        )
    finally:
        if file_path and file_path.exists():
            file_path.unlink(missing_ok=True)


def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN табылмады. .env файлын тексеріңіз.")
        print("❌ BOT_TOKEN табылмады. Бот іске қосылмады.")
        return

    logger.info("Ботты іске қосу басталды...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(help_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download_media))

    try:
        logger.info("✅ Бот сәтті іске қосылды. Күтудемін...")
        print("✅ Бот іске қосылды және хабарламаларды қабылдауға дайын.")
        app.run_polling()
    except Exception as exc:
        logger.exception("Бот іске қосылмады: %s", exc)
        print(f"❌ Бот іске қосылмады: {exc}")


if __name__ == "__main__":
    main()