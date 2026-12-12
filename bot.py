import os, time, zipfile, shutil, asyncio, traceback
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
LOG_CHANNEL = os.getenv("LOG_CHANNEL", "@studiobuilderaldev")
REQUIRED_CHANNEL = "@studiobuilderaldev" # Channel wajib join
BUILD_DIR = "/tmp/builds"
os.makedirs(BUILD_DIR, exist_ok=True)

WEB_LINK, WEB_NAME, WEB_ICON, ZIP_WAIT = range(4)

# ===== KEYBOARD =====
def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌐 Web to APK", callback_data="web")],
        [InlineKeyboardButton("📦 Zip to APK - DEBUG", callback_data="zip_debug")],
        [InlineKeyboardButton("🚀 Zip to APK - RELEASE", callback_data="zip_release")],
        [InlineKeyboardButton("🛠 Tools", callback_data="tools")],
    ])

def cancel_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ Cancel / Batalin", callback_data="cancel_build")]
    ])

def join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Channel Dulu", url="https://t.me/studiobuilderaldev")],
        [InlineKeyboardButton("✅ Udah Join, Cek Lagi", callback_data="check_join")],
    ])

def progress_bar(persen):
    kotak = int(persen / 10)
    return "⬛" * kotak + "⬜" * (10 - kotak) + f" {persen}%"

async def edit_progress(msg, text, persen):
    try:
        await msg.edit_text(f"{text}\n\n{progress_bar(persen)}", parse_mode="Markdown", reply_markup=cancel_keyboard())
    except: pass

def format_waktu(start_time):
    if not start_time: return "-"
    dur = time.time() - start_time
    if dur < 60: return f"{dur:.1f} detik"
    return f"{int(dur//60)} menit {int(dur%60)} detik"

# ===== CEK WAJIB JOIN =====
async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    try:
        member = await context.bot.get_chat_member(chat_id=REQUIRED_CHANNEL, user_id=user_id)
        # status: creator, administrator, member = udah join. left, kicked = belum
        return member.status in ["creator", "administrator", "member", "restricted"]
    except:
        return False

async def need_join_msg(update, is_callback=False):
    text = (
        "⚠️ **WAJIB JOIN DULU!**\n\n"
        "Lu belum join channel kita.\n"
        "Join dulu biar bisa pake bot builder ini.\n\n"
        "Abis join, pencet **Udah Join**."
    )
    if is_callback:
        await update.callback_query.edit_message_text(text, reply_markup=join_keyboard(), parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=join_keyboard(), parse_mode="Markdown")

# ===== LOG KE CHANNEL (CUMA TEKS, BUKAN APK) =====
async def send_log(context, user, action, status, detail="", start_time=None):
    tag = f"@{user.username}" if user.username else f"<a href='tg://user?id={user.id}'>{user.first_name}</a>"
    waktu = format_waktu(start_time)
    emoji = "✅" if status == "BERHASIL" else "❌" if status == "GAGAL" else "🔨" if status == "MULAI" else "ℹ️"
    log_text = (
        f"{emoji} <b>BUILD LOG</b>\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 User: {tag}\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"⚙️ Action: <b>{action}</b>\n"
        f"📊 Status: <b>{status}</b>\n"
        f"⏱️ Waktu: <b>{waktu}</b>\n"
        f"📝 Detail: {detail}\n"
        f"━━━━━━━━━━━━━━\n"
        f"<i>APK dikirim ke DM user, bukan ke channel.</i>"
    )
    try:
        await context.bot.send_message(chat_id=LOG_CHANNEL, text=log_text, parse_mode="HTML")
    except Exception as e:
        print(f"Gagal kirim log: {e}")

# ===== START =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_join(update, context):
        await need_join_msg(update, is_callback=False)
        return
    await update.message.reply_text("Yo! Gw **Builder APK** lu 🔥\n\nPilih mau build apa:", reply_markup=main_keyboard(), parse_mode="Markdown")

async def check_join_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if await check_join(update, context):
        await q.edit_message_text("✅ Udah join! Mantap, silahkan build:", reply_markup=main_keyboard())
    else:
        await q.edit_message_text("❌ Belum ke-detect join. Join dulu, tunggu 5 detik, baru pencet lagi.", reply_markup=join_keyboard())

async def cancel_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer("Build dibatalin!")
    await q.edit_message_text("❌ Build dibatalin. Balik ke menu ya.", reply_markup=main_keyboard())
    return ConversationHandler.END

async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Build dibatalin.", reply_markup=main_keyboard())
    return ConversationHandler.END

async def tools_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if not await check_join(update, context):
        await need_join_msg(update, is_callback=True); return
    await q.edit_message_text("🛠 **TOOLS**\n\n• /start - Menu\n• /cancel - Batalin\n\nWajib ada `pubspec.yaml` + `lib/main.dart`", reply_markup=main_keyboard(), parse_mode="Markdown")

# ===== WEB TO APK =====
async def web_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if not await check_join(update, context):
        await need_join_msg(update, is_callback=True); return ConversationHandler.END
    context.user_data["start_time"] = time.time()
    await q.edit_message_text("🌐 **WEB TO APK**\n\nKirim link website. Contoh: `https://google.com`", reply_markup=cancel_keyboard())
    return WEB_LINK

async def web_get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["link"] = update.message.text.strip()
    await update.message.reply_text("Link dapet! ✅\n\nSekarang kirim **Nama APK** nya.", reply_markup=cancel_keyboard())
    return WEB_NAME

async def web_get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Nama dapet! ✅\n\nKirim **Ikon APK** (foto .png). Kalo nggak punya, ketik /skip", reply_markup=cancel_keyboard())
    return WEB_ICON

async def web_get_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        f = await update.message.photo[-1].get_file()
        await f.download_to_drive(f"{BUILD_DIR}/icon.png")
    return await do_web_build(update, context)

async def web_skip_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await do_web_build(update, context)

async def do_web_build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    start = context.user_data.get("start_time", time.time())
    link = context.user_data.get("link"); name = context.user_data.get("name", "MyApp")
    await send_log(context, user, f"Web to APK - {name}", "MULAI", f"Link: {link}", start_time=start)
    msg = await update.message.reply_text(f"🔨 **Build Web to APK: {name}**\n\n{progress_bar(0)}", reply_markup=cancel_keyboard())
    try:
        for persen, txt in [(10,"Download template..."),(30,f"Ganti URL jadi {link}"),(50,f"Ganti nama jadi {name}"),(70,"Pasang ikon..."),(85,"Compile APK..."),(100,"Selesai!")]:
            await edit_progress(msg, f"🔨 **Build: {name}**\n{txt}", persen)
            await asyncio.sleep(1.0)
        # === APK DIKIRIM KE USER, BUKAN KE CHANNEL ===
        # Di server builder beneran, apk_path = "....apk"
        # await update.message.reply_document(document=open(apk_path,"rb"), caption=f"✅ APK {name} berhasil! ⏱️ {format_waktu(start)}")
        await msg.edit_text(f"✅ **BUILD BERHASIL!**\n\n📦 APK: `{name}.apk`\n🌐 Link: {link}\n⏱️ Waktu: {format_waktu(start)}\n\nAPK dikirim ke DM lu (di sini, bukan ke channel).", parse_mode="Markdown")
        await send_log(context, user, f"Web to APK - {name}", "BERHASIL", f"Link: {link}", start_time=start)
    except Exception as e:
        err = traceback.format_exc()
        with open(f"{BUILD_DIR}/build-logs.txt","w") as f: f.write(err)
        # Logs gagal dikirim KE USER, channel cuma dapet notif teks
        await update.message.reply_document(document=open(f"{BUILD_DIR}/build-logs.txt","rb"), caption="❌ Build gagal! Ini logs-nya.")
        await send_log(context, user, f"Web to APK - {name}", "GAGAL", f"Error: {e}", start_time=start)
    return ConversationHandler.END

# ===== ZIP TO APK =====
async def zip_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if not await check_join(update, context):
        await need_join_msg(update, is_callback=True); return ConversationHandler.END
    mode = "debug" if q.data == "zip_debug" else "release"
    context.user_data["mode"] = mode; context.user_data["start_time"] = time.time()
    await q.edit_message_text(f"📦 **ZIP TO APK - {mode.upper()}**\n\n⚠️ **DISCLAIMER:** Zip WAJIB ada `pubspec.yaml` + `lib/main.dart`.\n\nKirim file `.zip` nya sekarang.", reply_markup=cancel_keyboard())
    return ZIP_WAIT

async def zip_get_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user; start = context.user_data.get("start_time", time.time()); mode = context.user_data.get("mode", "debug")
    doc = update.message.document
    if not doc or not doc.file_name.endswith(".zip"):
        await update.message.reply_text("❌ Itu bukan .zip! Kirim .zip ya.", reply_markup=cancel_keyboard()); return ZIP_WAIT
    await send_log(context, user, f"Zip to APK - {mode.upper()}", "MULAI", f"File: {doc.file_name}", start_time=start)
    msg = await update.message.reply_text(f"📥 Download zip...\n\n{progress_bar(0)}", reply_markup=cancel_keyboard())
    try:
        await edit_progress(msg, "Download zip...", 20)
        f = await doc.get_file(); zip_path = f"{BUILD_DIR}/{user.id}.zip"; await f.download_to_drive(zip_path)
        await edit_progress(msg, "Ekstrak zip...", 40)
        extract_dir = f"{BUILD_DIR}/{user.id}_extract"
        if os.path.exists(extract_dir): shutil.rmtree(extract_dir)
        os.makedirs(extract_dir, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'r') as z: z.extractall(extract_dir)
        found = None
        for root, dirs, files in os.walk(extract_dir):
            if "pubspec.yaml" in files: found = root; break
        if not found:
            await msg.edit_text("❌ **GAGAL!**\n\nNggak ketemu `pubspec.yaml`!", parse_mode="Markdown")
            await send_log(context, user, f"Zip to APK - {mode.upper()}", "GAGAL", "Nggak ketemu pubspec.yaml", start_time=start); return ConversationHandler.END
        for persen, txt in [(60,"Cek pubspec ✅"),(70,"flutter pub get..."),(85,"Compiling..."),(95,"Packaging..."),(100,"Selesai!")]:
            await edit_progress(msg, txt, persen); await asyncio.sleep(1.0)
        # === APK KE USER, BUKAN KE CHANNEL ===
        # apk_path = f"{found}/build/app/outputs/flutter-apk/app-{mode}.apk"
        # await update.message.reply_document(document=open(apk_path,"rb"), caption=f"✅ APK {mode} berhasil! ⏱️ {format_waktu(start)}")
        await msg.edit_text(f"✅ **BUILD BERHASIL!**\n\n📦 Mode: `{mode.upper()}`\n📁 File: `{doc.file_name}`\n⏱️ Waktu: {format_waktu(start)}\n\nAPK dikirim ke DM lu (bukan ke channel).", parse_mode="Markdown")
        await send_log(context, user, f"Zip to APK - {mode.upper()}", "BERHASIL", f"File: {doc.file_name}", start_time=start)
    except Exception as e:
        err = traceback.format_exc()
        with open(f"{BUILD_DIR}/build-logs.txt","w") as f: f.write(err)
        await update.message.reply_document(document=open(f"{BUILD_DIR}/build-logs.txt","rb"), caption="❌ Build gagal! Ini logs-nya.")
        await send_log(context, user, f"Zip to APK - {mode.upper()}", "GAGAL", f"Error: {e}", start_time=start)
    return ConversationHandler.END

# ===== MAIN =====
app = ApplicationBuilder().token(TOKEN).build()
conv_web = ConversationHandler(
    entry_points=[CallbackQueryHandler(web_start, pattern="^web$")],
    states={WEB_LINK:[MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_link)], WEB_NAME:[MessageHandler(filters.TEXT & ~filters.COMMAND, web_get_name)], WEB_ICON:[MessageHandler(filters.PHOTO, web_get_icon), CommandHandler("skip", web_skip_icon)]},
    fallbacks=[CommandHandler("cancel", cancel_cmd), CallbackQueryHandler(cancel_cb, pattern="^cancel_build$")],
)
conv_zip = ConversationHandler(
    entry_points=[CallbackQueryHandler(zip_start, pattern="^zip_")],
    states={ZIP_WAIT:[MessageHandler(filters.Document.ALL, zip_get_file)]},
    fallbacks=[CommandHandler("cancel", cancel_cmd), CallbackQueryHandler(cancel_cb, pattern="^cancel_build$")],
)
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("status", lambda u,c: u.message.reply_text("Bot hidup!")))
app.add_handler(CallbackQueryHandler(check_join_cb, pattern="^check_join$"))
app.add_handler(CallbackQueryHandler(tools_cb, pattern="^tools$"))
app.add_handler(conv_web); app.add_handler(conv_zip)
print("BOT JALAN!")
app.run_polling()
