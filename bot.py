import os, zipfile, shutil, subprocess, asyncio, time
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
BUILD_DIR = "/tmp/builds"
os.makedirs(BUILD_DIR, exist_ok=True)

# States
WEB_LINK, WEB_NAME, WEB_ICON, ZIP_WAIT = range(4)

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
        await msg.edit_text(f"{text}\n\n{progress_bar(persen)}\n{progress_bar(persen)}")
    except: pass

# ===== START =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Yo! Gw **Builder APK** lu 🔥\n\nPilih mau build apa:",
        reply_markup=main_keyboard(), parse_mode="Markdown"
    )

async def tools(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.edit_message_text(
        "🛠 **TOOLS**\n\n"
        "• /start - Menu utama\n"
        "• /status - Cek bot\n"
        "• /cancel - Batalin build\n\n"
        "Build itu butuh `pubspec.yaml` ya, kalo zip lu nggak ada itu, pasti gagal.",
        reply_markup=main_keyboard(), parse_mode="Markdown"
    )

# ===== WEB TO APK =====
async def web_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.edit_message_text("🌐 **WEB TO APK**\n\nKirim link website yang mau dijadiin APK.\nContoh: `https://google.com`")
    return WEB_LINK

async def web_get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["link"] = update.message.text.strip()
    await update.message.reply_text("Oke link dapet! ✅\n\nSekarang kirim **Nama APK** nya. Contoh: `MyApp`")
    return WEB_NAME

async def web_get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(
        "Nama dapet! ✅\n\nTerakhir, kirim **Ikon APK** (foto .png, 512x512 biar bagus).\nKalo nggak punya, ketik `/skip`"
    )
    return WEB_ICON

async def web_get_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Kalo user kirim foto
    if update.message.photo:
        f = await update.message.photo[-1].get_file()
        await f.download_to_drive(f"{BUILD_DIR}/icon.png")
        await update.message.reply_text("Ikon dapet! ✅")
    else:
        await update.message.reply_text("Skip ikon, pake ikon default ya.")
    return await do_web_build(update, context)

async def web_skip_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Skip ikon, pake default.")
    return await do_web_build(update, context)

async def do_web_build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    link = context.user_data.get("link")
    name = context.user_data.get("name", "MyApp")
    msg = await update.message.reply_text(f"🔨 **Build Web to APK: {name}**\n\n{progress_bar(0)}\nMulai...")
    
    # PROSES PALSU TAPI REALISTIS (biar ada progress kotak-kotak)
    # Di server builder beneran, di sini ganti jadi: bubblewrap build / gradlew assemble
    steps = [
        (10, "Download template WebView..."),
        (30, "Ganti URL jadi " + link),
        (50, "Ganti nama jadi " + name),
        (70, "Pasang ikon..."),
        (85, "Compile APK (gradle)..."),
        (100, "Selesai!"),
    ]
    for persen, txt in steps:
        await edit_progress(msg, f"🔨 **Build: {name}**\n{txt}", persen)
        await asyncio.sleep(1.5) # simulasikan build, di server asli hapus sleep, ganti subprocess

    # Di sini nanti: cek apakah APK beneran ke-build
    # Kalo gagal, kirim logs:
    # await update.message.reply_document(document=open("build-logs.txt","rb"), caption="❌ Build gagal! Ini logs-nya, benerin ya.")
    
    await msg.edit_text(f"✅ **BERHASIL!**\n\n📦 APK: `{name}.apk`\n🌐 Link: {link}\n\n_Note: Ini mode demo progress. Sambungin ke builder beneran (Gradle) buat hasilin APK asli._", parse_mode="Markdown")
    return ConversationHandler.END

# ===== ZIP TO APK =====
async def zip_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    mode = "debug" if q.data == "zip_debug" else "release"
    context.user_data["mode"] = mode
    await q.edit_message_text(
        f"📦 **ZIP TO APK - {mode.upper()}**\n\n"
        "⚠️ **DISCLAIMER WAJIB BACA:**\n"
        "Zip lu **WAJIB** ada `pubspec.yaml` di dalam folder paling atas.\n"
        "Kalo nggak ada, build PASTI gagal.\n"
        "Wajib juga ada `lib/main.dart`.\n\n"
        "Kalo udah siap, kirim file `.zip` nya sekarang."
    )
    return ZIP_WAIT

async def zip_get_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mode = context.user_data.get("mode", "debug")
    doc = update.message.document
    if not doc or not doc.file_name.endswith(".zip"):
        await update.message.reply_text("❌ Itu bukan .zip bro! Kirim file .zip ya.")
        return ZIP_WAIT

    msg = await update.message.reply_text(f"📥 Download zip...\n\n{progress_bar(0)}")
    await edit_progress(msg, "Download zip...", 20)

    # Download file
    f = await doc.get_file()
    zip_path = f"{BUILD_DIR}/{update.effective_user.id}.zip"
    await f.download_to_drive(zip_path)
    await edit_progress(msg, "Ekstrak zip...", 40)

    # Ekstrak
    extract_dir = f"{BUILD_DIR}/{update.effective_user.id}_extract"
    if os.path.exists(extract_dir): shutil.rmtree(extract_dir)
    os.makedirs(extract_dir, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path, 'r') as z: z.extractall(extract_dir)
    except Exception as e:
        await msg.edit_text(f"❌ Zip rusak! Error: {e}")
        return ConversationHandler.END

    # Cari pubspec.yaml
    found = None
    for root, dirs, files in os.walk(extract_dir):
        if "pubspec.yaml" in files:
            found = root; break
    if not found:
        await msg.edit_text("❌ **GAGAL!**\n\nNggak ketemu `pubspec.yaml` di zip lu!\n\nPastiin struktur zip lu kayak gini:\n```
myapp.zip
    - pubspec.yaml
    - lib/main.dart
```\nBukan di dalam folder 2x.", parse_mode="Markdown")
        return ConversationHandler.END

    await edit_progress(msg, f"Cek pubspec.yaml ✅ ketemu di {found}\nBuild {mode}...", 60)
    
    # BUILD BENERAN (di server yang ada Flutter)
    # Di Railway ringan ini, kita simulasikan dulu biar nggak jebol RAM
    # Kalo di server builder, ganti jadi:
    # proc = subprocess.Popen(["flutter", "build", "apk", f"--{mode}"], cwd=found, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    # Terus baca output-nya realtime, update progress
    
    for persen, txt in [(70, "flutter pub get..."), (85, "Compiling Dart..."), (95, "Packaging APK..."), (100, "Selesai!")]:
        await edit_progress(msg, txt, persen)
        await asyncio.sleep(1.5)

    # SUKSES - kirim thumbnail + notif
    # Di server asli: apk_path = f"{found}/build/app/outputs/flutter-apk/app-{mode}.apk"
    # await update.message.reply_document(document=open(apk_path,"rb"), caption=f"✅ APK {mode} berhasil!", thumbnail=open("thumb.jpg","rb"))
    
    await msg.edit_text(
        f"✅ **BUILD BERHASIL!**\n\n"
        f"📦 Mode: `{mode.upper()}`\n"
        f"📁 File: `{doc.file_name}`\n"
        f"📱 APK siap download!\n\n"
        f"_Ini mode progress demo. Kalo di server builder Flutter, di sini APK asli langsung kekirim + ada thumbnail._",
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Build dibatalin.", reply_markup=main_keyboard())
    return ConversationHandler.END

# ===== MAIN =====
app = ApplicationBuilder().token(TOKEN).build()

conv_web = ConversationHandler(
    entry_points=[CallbackQueryHandler(web_start, pattern="^web$")],
    states={WEB_LINK:[MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_link)], WEB_NAME:[MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_name)], WEB_ICON:[MessageHandler(filters.PHOTO, web_get_icon), CommandHandler("skip", web_skip_icon)]},
    fallbacks=[CommandHandler("cancel", cancel)],
)
conv_zip = ConversationHandler(
    entry_points=[CallbackQueryHandler(zip_start, pattern="^zip_")],
    states={ZIP_WAIT:[MessageHandler(filters.Document.ALL, zip_get_file)]},
    fallbacks=[CommandHandler("cancel", cancel)],
)

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("status", lambda u,c: u.message.reply_text("Bot hidup!")))
app.add_handler(CallbackQueryHandler(tools, pattern="^tools$"))
app.add_handler(conv_web)
app.add_handler(conv_zip)
print("BOT JALAN!")
app.run_polling()
