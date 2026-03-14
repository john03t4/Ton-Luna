import json
import os
import logging
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    CallbackQueryHandler,
)

# ----------------------------
# CONFIG
# ----------------------------
BOT_TOKEN = "8286953760:AAGw2F8_Rf3D7KHGUwtHTqQFD6ey7o9ZhDE"  # Replace with your regenerated token
ADMIN_ID = 8473662465
ADMIN_GROUP = -1003715911033
CHANNEL_USERNAME = "VIVIPAY07"

REF_REWARD = 0.04
TASK_REWARD = 0.02
MIN_WITHDRAW = 0.2

DB = "database.json"

# ----------------------------
# LOGGING
# ----------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ----------------------------
# DATABASE
# ----------------------------
def load():
    if not os.path.exists(DB) or os.stat(DB).st_size == 0:
        data = {"users": {}}
        with open(DB, "w") as f:
            json.dump(data, f, indent=4)
        return data
    with open(DB) as f:
        return json.load(f)

def save(data):
    with open(DB, "w") as f:
        json.dump(data, f, indent=4)

def get_user(db, id):
    id = str(id)
    if id not in db["users"]:
        db["users"][id] = {
            "balance": 0,
            "referrals": 0,
            "telegram_task": False,
            "whatsapp_task": False
        }
    return db["users"][id]

# ----------------------------
# MENU
# ----------------------------
menu = ReplyKeyboardMarkup([
    ["💰 Balance","👥 Referral"],
    ["📋 Tasks","💸 Withdraw"]
], resize_keyboard=True)

# ----------------------------
# COMMANDS
# ----------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load()
    user_id = str(update.effective_user.id)
    user = get_user(db, user_id)

    if context.args:
        ref = context.args[0]
        if ref != user_id and ref in db["users"]:
            db["users"][ref]["balance"] += REF_REWARD
            db["users"][ref]["referrals"] += 1

    save(db)
    await update.message.reply_text(
        """🌙 Welcome to Ton Luna

Invite friends and complete tasks to earn TON.

Referral reward: 0.04 TON
Task reward: 0.02 TON
Minimum withdraw: 0.2 TON
""",
        reply_markup=menu
    )

async def balance(update: Update, context):
    db = load()
    user = get_user(db, update.effective_user.id)
    await update.message.reply_text(
        f"""💰 Balance

{user["balance"]} TON

Referrals: {user["referrals"]}
"""
    )

async def referral(update: Update, context):
    link = f"https://t.me/{context.bot.username}?start={update.effective_user.id}"
    await update.message.reply_text(
        f"""👥 Your Referral Link

{link}

Earn 0.04 TON per referral"""
    )

async def tasks(update: Update, context):
    keyboard = [
        [InlineKeyboardButton("Join Telegram", url=f"https://t.me/{CHANNEL_USERNAME}")],
        [InlineKeyboardButton("Verify Telegram Task", callback_data="verify_tg")],
        [InlineKeyboardButton("Join WhatsApp", url="https://chat.whatsapp.com/ElXeBRsqrFw5Pm19zKvilk")]
    ]
    await update.message.reply_text(
        """📋 Tasks

1️⃣ Join Telegram channel  
2️⃣ Verify Telegram automatically  

3️⃣ Join WhatsApp group  
Send screenshot after joining.
""",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def verify_telegram(update: Update, context):
    query = update.callback_query
    user_id = query.from_user.id

    member = await context.bot.get_chat_member(f"@{CHANNEL_USERNAME}", user_id)
    db = load()
    user = get_user(db, user_id)

    if member.status in ["member", "administrator", "creator"]:
        if not user["telegram_task"]:
            user["telegram_task"] = True
            user["balance"] += TASK_REWARD
            save(db)
            await query.answer()
            await query.message.reply_text("✅ Telegram task verified\nReward: 0.02 TON")
        else:
            await query.answer("Already completed")
    else:
        await query.answer("❌ You must join the channel first")

async def withdraw(update: Update, context):
    await update.message.reply_text("Send your TON wallet address")
    context.user_data["wallet"] = True

async def handle_photo(update: Update, context):
    if update.effective_user.id == ADMIN_ID:
        return
    db = load()
    user = get_user(db, update.effective_user.id)
    if user["whatsapp_task"]:
        await update.message.reply_text("Task already completed")
        return
    photo = update.message.photo[-1].file_id
    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("✅ Accept", callback_data=f"accept_{user_id}"),
         InlineKeyboardButton("❌ Decline", callback_data=f"decline_{user_id}")]
    ]
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo,
        caption=f"WhatsApp Task Submission\nUser: {user_id}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    await update.message.reply_text("📤 Screenshot submitted for review")

async def admin_decision(update: Update, context):
    query = update.callback_query
    data = query.data
    db = load()
    if "accept" in data:
        user_id = data.split("_")[1]
        user = get_user(db, user_id)
        user["whatsapp_task"] = True
        user["balance"] += TASK_REWARD
        save(db)
        await context.bot.send_message(user_id, "✅ WhatsApp task approved\nReward: 0.02 TON added")
        await query.edit_message_caption("Task Approved")
    if "decline" in data:
        user_id = data.split("_")[1]
        await context.bot.send_message(user_id, "❌ WhatsApp task declined")
        await query.edit_message_caption("Task Declined")

async def text_handler(update: Update, context):
    text = update.message.text
    db = load()
    user = get_user(db, update.effective_user.id)
    
    # Wallet processing
    if context.user_data.get("wallet"):
        wallet = text
        if user["balance"] < MIN_WITHDRAW:
            await update.message.reply_text("❌ Minimum withdraw is 0.2 TON")
        else:
            amount = user["balance"]
            user["balance"] = 0
            save(db)
            await context.bot.send_message(
                chat_id=ADMIN_GROUP,
                text=f"🚨 Withdrawal Request\nUser: {update.effective_user.id}\nAmount: {amount} TON\nWallet: {wallet}"
            )
            await update.message.reply_text("✅ Withdrawal request sent")
        context.user_data["wallet"] = False
        return

    if text == "💰 Balance":
        await balance(update, context)
    elif text == "👥 Referral":
        await referral(update, context)
    elif text == "📋 Tasks":
        await tasks(update, context)
    elif text == "💸 Withdraw":
        await withdraw(update, context)

# ----------------------------
# BOT INIT
# ----------------------------
app = ApplicationBuilder().token(BOT_TOKEN).connect_timeout(30).read_timeout(30).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
app.add_handler(CallbackQueryHandler(verify_telegram, pattern="verify_tg"))
app.add_handler(CallbackQueryHandler(admin_decision))

print("🌙 Ton Luna Bot Started...")
app.run_polling(drop_pending_updates=True)