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

# .env файлын жүктеу
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Логтарды баптау
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("multi-downloader-bot")

# Жүктеу қалтасы
DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

def build_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🎬 Видео (YT/FB/TikTok)", callback_data="help_video")],
            [InlineKeyboardButton("🎧 Аудио (MP3)", callback_data="help_audio")],
        ]
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Сәлем! 👋\n\n"
        "Мен **YouTube, Facebook және TikTok**-тан медиа жүктей аламын.\n\n"
        "**Қолдану тәртібі:**\n"
        "• Видео үшін: `v <сілтеме>`\n"
        "• Аудио үшін: `a <сілтеме>`\n\n"
        "Мысал:\n"
        "`v https://vt.tiktok.com/...`\n"
        "`v https://youtube.com/...`\n"
        "`v https://facebook.com/...`"
    )
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=build_main_keyboard())

async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "help_video":
        msg = "🎬 **Видео жүктеу:**\n`v <сілтеме>`\n\nМысал:\n`v https://facebook.com/watch/?v=123456`"
    else:
        msg = "🎧 **Аудио жүктеу:**\n`a <сілтеме>`\n\nМысал:\n`a https://youtube.com/watch?v=123456`"
    
    await query.message.reply_text(msg, parse_mode="Markdown")

async def download_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    parts = text.split(maxsplit=1)

    if len(parts) != 2 or parts[0].lower() not in {"v", "a"}:
        await update.message.reply_text(
            "❌ Қате формат!\n\n"
            "✅ Дұрыс формат:\n"
            "• Видео: `v сілтеме`\n"
            "• Аудио: `a сілтеме`\n\n"
            "Мысалы: `v https://facebook.com/...`",
            parse_mode="Markdown"
        )
        return

    mode, url = parts[0].lower(), parts[1]
    status_msg = await update.message.reply_text("⏳ Жүктелуде, сәл күте тұрыңыз...\n(Бұл 1-2 минутқа созылуы мүмкін)")

    # yt-dlp баптаулары - impersonate параметрін дұрыс форматта көрсету
    ydl_opts = {
        "outtmpl": str(DOWNLOAD_DIR / "%(title).50s_%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "extract_flat": False,
        # User-Agent жеткілікті, impersonate-ты алып тастаймыз
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # Қосымша заголовоктар
        "headers": {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
    }

    if mode == "v":
        # Видео үшін ең жақсы сапаны таңдау
        ydl_opts["format"] = "best[ext=mp4]/best"
        ydl_opts["merge_output_format"] = "mp4"
    else:
        # Аудио үшін MP3 конвертациясы
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]

    file_path = None
    try:
        # yt-dlp нұсқасын тексеру
        logger.info(f"Жүктеу басталды: {mode} | {url}")
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Ақпарат алу
            info = ydl.extract_info(url, download=False)
            
            if info is None:
                raise Exception("Видео ақпараты алынбады")
            
            video_title = info.get('title', 'Белгісіз')[:50]
            logger.info(f"Видео табылды: {video_title}")
            
            # Жүктеу
            await status_msg.edit_text(f"⏳ Жүктелуде: {video_title}...")
            
            # Нақты жүктеу
            info = ydl.extract_info(url, download=True)
            downloaded_file = ydl.prepare_filename(info)
            
            if mode == "a":
                # mp3-ке айналдыру
                file_path = Path(downloaded_file).with_suffix(".mp3")
                if not file_path.exists():
                    base = Path(downloaded_file).stem
                    for ext in ['.mp3', '.m4a', '.webm', '.opus']:
                        test_path = Path(DOWNLOAD_DIR / f"{base}{ext}")
                        if test_path.exists():
                            file_path = test_path
                            break
            else:
                file_path = Path(downloaded_file)
                if not file_path.exists():
                    base = Path(downloaded_file).stem
                    for ext in ['.mp4', '.webm', '.mkv', '.avi']:
                        test_path = Path(DOWNLOAD_DIR / f"{base}{ext}")
                        if test_path.exists():
                            file_path = test_path
                            break

        # Файлды тексеру
        if file_path and file_path.exists() and file_path.stat().st_size > 0:
            file_size_mb = file_path.stat().st_size / (1024 * 1024)
            
            # Telegram шектеуі - 50MB
            if file_size_mb > 50:
                await status_msg.delete()
                await update.message.reply_text(
                    f"⚠️ Файл тым үлкен ({file_size_mb:.1f}MB)!\n"
                    f"Telegram шектеуі - 50MB.\n"
                    f"Кішірек сападағы видео іздеп көріңіз."
                )
                return
            
            await status_msg.edit_text("📤 Жүктеу аяқталды! Файл жіберілуде...")
            
            # Файлды жіберу
            with open(file_path, "rb") as media:
                if mode == "v":
                    await update.message.reply_video(
                        video=media,
                        caption=f"✅ Видео дайын!\n🎬 {video_title}",
                        supports_streaming=True
                    )
                else:
                    await update.message.reply_audio(
                        audio=media,
                        title=video_title,
                        performer="YouTube/Facebook/TikTok",
                        caption="✅ Аудио дайын!"
                    )
            await status_msg.delete()
            logger.info(f"Жүктеу сәтті аяқталды: {file_path}")
        else:
            raise FileNotFoundError(f"Файл табылмады: {file_path}")

    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        logger.error(f"DownloadError: {error_msg}")
        
        if "facebook" in error_msg.lower():
            if "cookies" in error_msg.lower() or "login" in error_msg.lower():
                await update.message.reply_text(
                    "❌ **Facebook қатесі:** Бұл жеке видео немесе cookie қажет.\n\n"
                    "💡 Шешімдер:\n"
                    "1. Қоғамдық видеоларды қолданыңыз\n"
                    "2. Немесе cookie.txt файлын қосыңыз:\n"
                    "   - 'Get cookies.txt' кеңейтімін орнатыңыз\n"
                    "   - Facebook-қа кіріңіз\n"
                    "   - Cookie экспорттап, 'cookies.txt' деп сақтаңыз\n"
                    "   - Ботты қайта іске қосыңыз",
                    parse_mode="Markdown"
                )
            else:
                await update.message.reply_text(
                    f"❌ Facebook видеосын жүктеу мүмкін болмады.\n\n"
                    f"📌 Себеп: {error_msg[:150]}\n\n"
                    f"Кеңес: Басқа видеоны сынап көріңіз"
                )
        elif "tiktok" in error_msg.lower():
            await update.message.reply_text(
                "❌ TikTok видеосын жүктеу мүмкін болмады.\n\n"
                "💡 Себептер:\n"
                "• Видео жеке болуы мүмкін\n"
                "• Сілтеме қате болуы мүмкін\n"
                "• TikTok уақытша блоктауы мүмкін\n\n"
                "Басқа видеоны сынап көріңіз"
            )
        else:
            await update.message.reply_text(
                f"❌ Жүктеу мүмкін болмады.\n\n"
                f"Қате: {error_msg[:200]}\n\n"
                f"📌 Сілтемені тексеріңіз немесе басқа видеоны сынаңыз"
            )
    
    except Exception as exc:
        logger.exception("Күтпеген қате орын алды:")
        await update.message.reply_text(
            "❌ Техникалық қате орын алды.\n\n"
            "Келесі әрекеттерді орындаңыз:\n"
            "• Сілтемені қайта тексеріңіз\n"
            "• Басқа видео сынап көріңіз\n"
            "• Кейінірек қайталаңыз"
        )
    
    finally:
        # Уақытша файлды өшіру
        if file_path and file_path.exists():
            try:
                file_path.unlink()
                logger.info(f"Уақытша файл өшірілді: {file_path}")
            except Exception as e:
                logger.warning(f"Файлды өшіру мүмкін болмады: {e}")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Қателерді өңдеу"""
    logger.error(f"Update {update} caused error {context.error}")
    
    if update and update.effective_message:
        await update.effective_message.reply_text(
            "❌ Күтпеген қате орын алды. Әкімшіге хабарлаңыз."
        )

def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN табылмады! .env файлын тексеріңіз.")
        print("Мысал: BOT_TOKEN=8775404905:AAHaiQHXdwPPpWcAJzCV2u88Hoy6hPLZOC4")
        return

    # yt-dlp нұсқасын тексеру
    print(f"📦 yt-dlp нұсқасы: {yt_dlp.version.__version__}")
    
    # Facebook үшін ұсыныс
    print("\n💡 Facebook видеолары үшін ұсыныс:")
    print("1. Қоғамдық видеоларды қолданыңыз")
    print("2. Қажет болса cookie.txt файлын пайдаланыңыз")
    print()
    
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Қате өңдеуші
    app.add_error_handler(error_handler)
    
    # Командалар
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(help_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download_media))

    print("🚀 Бот қосылды... Күту режимі")
    print("=" * 50)
    app.run_polling()

if __name__ == "__main__":
    main()