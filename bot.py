import os
import asyncio
import tempfile
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")

WELCOME = (
    "✨ Привет! Я бот для создания коротких видео из фотографий.\n\n"
    "Отправь мне фотографию — я сделаю вертикальное видео 9:16 "
    "с мягким движением камеры, подходящее для Stories/Reels.\n\n"
    "Позже сюда можно добавить AI-анимацию, музыку, текст и готовые "
    "мистические пресеты."
)

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎬 Сделать видео", callback_data="make_video")],
        [InlineKeyboardButton("🔮 Мистический стиль", callback_data="mystic")],
        [InlineKeyboardButton("ℹ️ Как это работает", callback_data="info")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME, reply_markup=menu())

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "info":
        await query.message.reply_text(
            "1. Нажми «Сделать видео».\n"
            "2. Отправь фото.\n"
            "3. Бот обработает его и вернёт MP4 9:16."
        )
    else:
        await query.message.reply_text("Хорошо ✨ Теперь отправь фотографию.")

async def make_video(image_path: Path, output_path: Path):
    # 5 секунд, вертикальный 1080x1920, мягкий zoom-in.
    # Требует установленного ffmpeg.
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        "zoompan=z='min(zoom+0.0008,1.08)':"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        "d=150:s=1080x1920:fps=30,"
        "format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1",
        "-i", str(image_path),
        "-vf", vf,
        "-t", "5",
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-movflags", "+faststart",
        str(output_path),
    ]
    process = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await process.communicate()
    if process.returncode != 0:
        raise RuntimeError(stderr.decode(errors="ignore")[-3000:])

async def photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    if not message.photo:
        return

    await message.reply_text("✨ Обрабатываю фото…")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        input_path = tmp / "input.jpg"
        output_path = tmp / "story.mp4"

        photo = message.photo[-1]
        tg_file = await context.bot.get_file(photo.file_id)
        await tg_file.download_to_drive(input_path)

        try:
            await make_video(input_path, output_path)
        except Exception:
            await message.reply_text(
                "Не получилось обработать фото. Проверь, что на сервере установлен FFmpeg."
            )
            return

        with output_path.open("rb") as video:
            await message.reply_video(
                video=video,
                caption="🎬 Готово! Вертикальное видео 9:16."
            )

def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN")

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.run_polling()

if __name__ == "__main__":
    main()
