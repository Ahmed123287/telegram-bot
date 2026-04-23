import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
import sqlite3
import asyncio

TOKEN = os.getenv("TOKEN")
OWNER_ID = 7698424088

conn = sqlite3.connect("crm.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    message TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS banned (
    user_id INTEGER PRIMARY KEY
)
""")

conn.commit()

def add_user(uid):
    cursor.execute("INSERT OR IGNORE INTO users VALUES (?)", (uid,))
    conn.commit()

def is_banned(uid):
    cursor.execute("SELECT 1 FROM banned WHERE user_id=?", (uid,))
    return cursor.fetchone() is not None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    add_user(user.id)

    if user.id == OWNER_ID:
        keyboard = [
            [InlineKeyboardButton("📩 الرسائل", callback_data="msgs")],
            [InlineKeyboardButton("📊 الإحصائيات", callback_data="stats")]
        ]

        await update.message.reply_text(
            "👑 CRM Panel",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    await update.message.reply_text("👋 ابعت رسالتك للدعم")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if q.data == "msgs":
        cursor.execute("SELECT user_id, message FROM messages ORDER BY id DESC LIMIT 10")
        msgs = cursor.fetchall()

        for uid, msg in msgs:
            try:
                user = await context.bot.get_chat(uid)
                name = user.first_name
                username = f"@{user.username}" if user.username else "No username"
            except:
                name = "Unknown"
                username = "No username"

            keyboard = [[InlineKeyboardButton("↩️ رد", callback_data=f"reply_{uid}")]]

            await q.message.reply_text(
                f"👤 {name}\n🔗 {username}\n🆔 {uid}\n\n💬 {msg}",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

    elif q.data == "stats":
        cursor.execute("SELECT COUNT(*) FROM users")
        users = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM messages")
        msgs = cursor.fetchone()[0]

        await q.message.reply_text(f"👥 {users} مستخدم\n💬 {msgs} رسالة")

    elif q.data.startswith("reply_"):
        uid = q.data.split("_")[1]
        context.user_data["reply_to"] = uid
        await q.message.reply_text("✍️ اكتب الرد الآن")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    text = update.message.text

    if user.id == OWNER_ID:
        if "reply_to" in context.user_data:
            uid = context.user_data["reply_to"]

            await context.bot.send_message(
                chat_id=int(uid),
                text=f"📩 رد الإدارة:\n\n{text}"
            )

            del context.user_data["reply_to"]
            await update.message.reply_text("✅ تم الإرسال")
        return

    if is_banned(user.id):
        return

    add_user(user.id)

    cursor.execute(
        "INSERT INTO messages (user_id, message) VALUES (?, ?)",
        (user.id, text)
    )
    conn.commit()

    await update.message.reply_text("✅ تم الاستلام")

app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

async def main():
    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    print("🚀 Bot running...")
    await asyncio.Event().wait()

asyncio.run(main())
