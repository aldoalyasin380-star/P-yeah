import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Yo! Gw bot build APK Flutter lu. Kirim /build buat mulai build.")

async def build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Siap, gw lempar ke GitHub buat di-build... Tungguin ya.")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot hidup, RAM aman! 🔥")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("build", build))
app.add_handler(CommandHandler("status", status))
print("BOT JALAN!")
app.run_polling()
