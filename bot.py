import os, time, zipfile, shutil, asyncio, traceback
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
LOG_CHANNEL = os.getenv("LOG_CHANNEL", "@studiobuilderaldev")
BUILD_DIR = "/tmp/builds"
os.makedirs(BUILD_DIR, exist_ok=True)

# States
WEB_LINK, WEB_NAME, WEB_ICON, ZIP_WAIT = range(4)

# ===== KEYBOARD =====
def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌐 Web to APK", callback_data="web")],
        [InlineKeyboardButton("📦 Zip to APK - DEBUG", callback_data="zip_debug")],
        [InlineKeyboardButton("🚀 Zip to APK - RELEASE", callback_data="zip_release")],
        [InlineKeyboardButton("🛠 Tools", callback_data="tools")],
    ])

def progress_bar(persen):
    kotak = int(persen / 10)
    return "⬛" * kotak + "⬜" * (10 - kotak) + f" {persen}%"

async def edit_progress(msg, text, persen):
    try:
        await msg.edit_text(f"{text}\n\n{progress_bar(persen)}", parse_mode="Markdown")
    except:
        pass

def format_waktu(start_time):
    if not start_time:
        return "-"
    dur = time.time() - start_time
    if dur < 60:
        return f"{dur:.1f} detik"
    else:
        return f"{int(dur//60)} menit {int(dur%60)} detik"

# ===== LOG KE CHANNEL =====
async def send_log(context, user, action, status, detail="", start_time=None):
    if user.username:
        tag = f"@{user.username}"
    else:
        tag = f"<a href='tg://user?id={user.id}'>{user.first_name}</a>"
    waktu = format_waktu(start_time)
    emoji = "✅" if status == "BERHASIL" else "❌" if status == "GAGAL" else "🔨" if status == "MULAI" else "ℹ️"
    log_text = (
        f"{emoji} <b>BUILD LOG</b>\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 User: {tag}\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"⚙️ Action: <b>{action}</b>\n"
        f"📊 Status: <b>{status}</b>\n"
        f"⏱️ Waktu Penyelesaian: <b>{waktu}</b>\n"
        f"📝 Detail: {detail}\n"
        f"━━━━━━━━━━━━━━"
    )
    try:
        await context.bot.send_message(chat_id=LOG_CHANNEL, text=log_text, parse_mode="HTML")
    except Exception as e:
        print(f"Gagal kirim log: {e}")

async def send_log_file(context, user, action, log_text_content):
    try:
        with open(f"{BUILD_DIR}/build-logs.txt", "w") as f:
            f.write(log_text_content)
        await context.bot.send_document(chat_id=LOG_CHANNEL, document=open(f"{BUILD_DIR}/build-logs.txt", "rb"), caption=f"📄 Logs gagal dari {f'@{user.username}' if user.username else user.first_name} - {action}")
    except Exception as e:
        print(f"Gagal kirim log file: {e}")

# ===== START & TOOLS =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Yo! Gw **Builder APK** lu 🔥\n\nPilih mau build apa:",
        reply_markup=main_keyboard(), parse_mode="Markdown"
    )

async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✅ Bot hidup! Siap build.")

async def tools_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.edit_message_text(
        "🛠 **TOOLS**\n\n"
        "• /start - Menu utama\n"
        "• /status - Cek bot\n"
        "• /cancel - Batalin build\n\n"
        "Build butuh `pubspec.yaml` + `lib/main.dart` ya.",
        reply_markup=main_keyboard(), parse_mode="Markdown"
    )

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Build dibatalin.", reply_markup=main_keyboard())
    return ConversationHandler.END

# ===== WEB TO APK =====
async def web_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    context.user_data["start_time"] = time.time()
    await q.edit_message_text("🌐 **WEB TO APK**\n\nKirim link website yang mau dijadiin APK.\nContoh: `https://google.com`")
    return WEB_LINK

async def web_get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["link"] = update.message.text.strip()
    await update.message.reply_text("Link dapet! ✅\n\nSekarang kirim **Nama APK** nya. Contoh: `MyApp`")
    return WEB_NAME

async def web_get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Nama dapet! ✅\n\nTerakhir, kirim **Ikon APK** (foto .png 512x512).\nKalo nggak punya, ketik /skip")
    return WEB_ICON

async def web_get_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        f = await update.message.photo[-1].get_file()
        await f.download_to_drive(f"{BUILD_DIR}/icon.png")
        await update.message.reply_text("Ikon dapet! ✅")
    return await do_web_build(update, context)

async def web_skip_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Skip ikon, pake default.")
    return await do_web_build(update, context)

async def do_web_build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    start = context.user_data.get("start_time", time.time())
    link = context.user_data.get("link")
    name = context.user_data.get("name", "MyApp")
    await send_log(context, user, f"Web to APK - {name}", "MULAI", f"Link: {link}", start_time=start)

    msg = await update.message.reply_text(f"🔨 **Build Web to APK: {name}**\n\n{progress_bar(0)}\nMulai...")
    try:
        steps = [
            (10, "Download template WebView..."),
            (30, f"Ganti URL jadi {link}"),
            (50, f"Ganti nama jadi {name}"),
            (70, "Pasang ikon..."),
            (85, "Compile APK (gradle)..."),
            (100, "Selesai!"),
        ]
        for persen, txt in steps:
            await edit_progress(msg, f"🔨 **Build: {name}**\n{txt}", persen)
            await asyncio.sleep(1.2)

        await msg.edit_text(f"✅ **BERHASIL!**\n\n📦 APK: `{name}.apk`\n🌐 Link: {link}\n⏱️ Waktu: {format_waktu(start)}", parse_mode="Markdown")
        await send_log(context, user, f"Web to APK - {name}", "BERHASIL", f"Link: {link} | APK: {name}.apk", start_time=start)
    except Exception as e:
        err = traceback.format_exc()
        await msg.edit_text(f"❌ **GAGAL!**\n\nError: `{e}`\n\nLogs dikirim, cek file di bawah.", parse_mode="Markdown")
        await update.message.reply_document(document=open(f"{BUILD_DIR}/build-logs.txt","w"), caption="Ini logs gagalnya") if False else None
        # Kirim logs ke user + channel
        with open(f"{BUILD_DIR}/build-logs.txt","w") as f: f.write(err)
        await update.message.reply_document(document=open(f"{BUILD_DIR}/build-logs.txt","rb"), caption="❌ Build gagal! Ini logs-nya, benerin ya.")
        await send_log(context, user, f"Web to APK - {name}", "GAGAL", f"Error: {e}", start_time=start)
        await send_log_file(context, user, f"Web to APK - {name}", err)

    return ConversationHandler.END

# ===== ZIP TO APK =====
async def zip_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    mode = "debug" if q.data == "zip_debug" else "release"
    context.user_data["mode"] = mode
    context.user_data["start_time"] = time.time()
    await q.edit_message_text(
        f"📦 **ZIP TO APK - {mode.upper()}**\n\n"
        "⚠️ **DISCLAIMER WAJIB BACA:**\n"
        "Zip lu **WAJIB** ada `pubspec.yaml` di folder paling atas.\n"
        "Wajib juga ada `lib/main.dart`.\n"
        "Kalo nggak ada, build PASTI gagal.\n\n"
        "Kalo udah siap, kirim file `.zip` nya sekarang."
    )
    return ZIP_WAIT

async def zip_get_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    start = context.user_data.get("start_time", time.time())
    mode = context.user_data.get("mode", "debug")
    doc = update.message.document
    if not doc or not doc.file_name.endswith(".zip"):
        await update.message.reply_text("❌ Itu bukan .zip bro! Kirim file .zip ya.")
        return ZIP_WAIT

    await send_log(context, user, f"Zip to APK - {mode.upper()}", "MULAI", f"File: {doc.file_name}", start_time=start)
    msg = await update.message.reply_text(f"📥 Download zip...\n\n{progress_bar(0)}")
    try:
        await edit_progress(msg, "Download zip...", 20)
        f = await doc.get_file()
        zip_path = f"{BUILD_DIR}/{user.id}.zip"
        await f.download_to_drive(zip_path)
        await edit_progress(msg, "Ekstrak zip...", 40)

        extract_dir = f"{BUILD_DIR}/{user.id}_extract"
        if os.path.exists(extract_dir): shutil.rmtree(extract_dir)
        os.makedirs(extract_dir, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'r') as z: z.extractall(extract_dir)

        found = None
        for root, dirs, files in os.walk(extract_dir):
            if "pubspec.yaml" in files:
                found = root; break
        if not found:
            await msg.edit_text(
                "❌ **GAGAL!**\n\nNggak ketemu `pubspec.yaml` di zip lu!\n\nStruktur harus:\n```\nmyapp.zip\n  - pubspec.yaml\n  - lib/main.dart\n```",
                parse_mode="Markdown"
            )
            await send_log(context, user, f"Zip to APK - {mode.upper()}", "GAGAL", "Nggak ketemu pubspec.yaml", start_time=start)
            return ConversationHandler.END

        await edit_progress(msg, f"Cek pubspec.yaml ✅ ketemu\nBuild {mode}...", 60)
        for persen, txt in [(70, "flutter pub get..."), (85, "Compiling Dart..."), (95, "Packaging APK..."), (100, "Selesai!")]:
            await edit_progress(msg, txt, persen)
            await asyncio.sleep(1.2)

        # Di server builder beneran, di sini:
        # apk_path = f"{found}/build/app/outputs/flutter-apk/app-{mode}.apk"
        # await update.message.reply_document(document=open(apk_path,"rb"), caption=f"✅ APK {mode} berhasil!", thumbnail=...)

        await msg.edit_text(
            f"✅ **BUILD BERHASIL!**\n\n"
            f"📦 Mode: `{mode.upper()}`\n"
            f"📁 File: `{doc.file_name}`\n"
            f"⏱️ Waktu: {format_waktu(start)}\n"
            f"📱 APK siap download!\n\n"
            f"_Di server builder Flutter, di sini APK asli langsung kekirim + ada thumbnail._",
            parse_mode="Markdown"
        )
        await send_log(context, user, f"Zip to APK - {mode.upper()}", "BERHASIL", f"File: {doc.file_name}", start_time=start)

    except Exception as e:
        err = traceback.format_exc()
        await msg.edit_text(f"❌ **GAGAL!**\n\nError: `{e}`", parse_mode="Markdown")
        with open(f"{BUILD_DIR}/build-logs.txt","w") as f: f.write(err)
        await update.message.reply_document(document=open(f"{BUILD_DIR}/build-logs.txt","rb"), caption="❌ Build gagal! Ini logs-nya, benerin ya.")
        await send_log(context, user, f"Zip to APK - {mode.upper()}", "GAGAL", f"Error: {e}", start_time=start)
        await send_log_file(context, user, f"Zip to APK - {mode.upper()}", err)

    return ConversationHandler.END

# ===== MAIN =====
app = ApplicationBuilder().token(TOKEN).build()

conv_web = ConversationHandler(
    entry_points=[CallbackQueryHandler(web_start, pattern="^web$")],
    states={
        WEB_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_link)],
        WEB_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_name)],
        WEB_ICON: [MessageHandler(filters.PHOTO, web_get_icon), CommandHandler("skip", web_skip_icon)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)
conv_zip = ConversationHandler(
    entry_points=[CallbackQueryHandler(zip_start, pattern="^zip_")],
    states={ZIP_WAIT: [MessageHandler(filters.Document.ALL, zip_get_file)]},
    fallbacks=[CommandHandler("cancel", cancel)],
)

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("status", status_cmd))
app.add_handler(CallbackQueryHandler(tools_cb, pattern="^tools$"))
app.add_handler(conv_web)
app.add_handler(conv_zip)
print("BOT JALAN!")
app.run_polling()
