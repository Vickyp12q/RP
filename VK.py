import random, string, os, json
from datetime import datetime
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, filters,
    ConversationHandler, ContextTypes, CallbackQueryHandler
)

# ====== CONFIG ======
OWNER_TELEGRAM_ID = 6127576279
APPROVAL_FILE = "approved_users.json"
BOT_TOKEN = "7925081549:AAFbOatPlgt2mZhqLCTnNoYumE0ZlK6reHw"
GMAIL, METHOD = range(2)
# ====================

# --- Helpers ---
def _now(): return datetime.utcnow().isoformat()+"Z"

def load_data():
    if not os.path.exists(APPROVAL_FILE):
        data = {"approved": [], "pending": {}}
        save_data(data)
    with open(APPROVAL_FILE) as f: return json.load(f)

def save_data(data): 
    with open(APPROVAL_FILE,"w") as f: json.dump(data,f,indent=2)

def is_approved(uid): 
    data = load_data(); return str(uid) in data["approved"]

def add_pending(user, gmail):
    data = load_data()
    data["pending"][str(user.id)] = {
        "name": user.full_name, "gmail": gmail, "time": _now()
    }
    save_data(data)

async def notify_owner(context,user,gmail):
    kb = [[
        InlineKeyboardButton("✅ Approve",callback_data=f"approve|{user.id}"),
        InlineKeyboardButton("❌ Reject",callback_data=f"reject|{user.id}")
    ]]
    txt = (f"📩 *New Gmail Submitted*\n\n"
           f"👤 {user.full_name}\n"
           f"🆔 `{user.id}`\n"
           f"📧 `{gmail}`\n"
           f"⏱️ {_now()}")
    await context.bot.send_message(chat_id=OWNER_TELEGRAM_ID,text=txt,
                                   parse_mode="Markdown",reply_markup=InlineKeyboardMarkup(kb))

# --- Approval handling ---
async def approval_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query; await query.answer()
    if query.from_user.id != OWNER_TELEGRAM_ID:
        await query.edit_message_text("❌ Only owner can do this.")
        return
    action, uid = query.data.split("|",1)
    data = load_data()
    pending = data["pending"].pop(uid,None)
    if not pending:
        await query.edit_message_text("⚠️ Already handled or not found.")
        return

    if action=="approve":
        data["approved"].append(uid)
        await context.bot.send_message(
            chat_id=int(uid),
            text="✅ Tumhara Gmail approve ho gaya! Ab methods use kar sakte ho.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("Dot Method • .",callback_data="dot"),
                InlineKeyboardButton("Plus Method • +",callback_data="plus")
            ]])
        )
        await query.edit_message_text(f"✅ Approved user {uid}")
    else:
        await context.bot.send_message(chat_id=int(uid),
            text="❌ Tumhara Gmail reject kar diya gaya hai. Dobara try karo.")
        await query.edit_message_text(f"❌ Rejected user {uid}")

    save_data(data)

# --- Variations ---
def random_str(n=5): return ''.join(random.choices(string.ascii_lowercase,k=n))
def dot_variations(g):
    local, domain = g.split('@')
    out=set()
    for i in range(1,len(local)):
        for j in range(i+1,len(local)+1):
            out.add(local[:i]+"."+local[i:j]+"."+local[j:]+"@"+domain)
            if len(out)>=30: break
        if len(out)>=30: break
    return list(out)
def plus_variations(g): 
    local,domain=g.split('@')
    return [f"{local}+{random_str()}@{domain}" for _ in range(30)]

# --- Bot Logic ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb=[[InlineKeyboardButton("🚀 Send Gmail",callback_data="send_gmail")]]
    if update.effective_user.id==OWNER_TELEGRAM_ID:
        kb.append([InlineKeyboardButton("📜 All Gmail List (Owner)",callback_data="owner_list")])
    kb.append([InlineKeyboardButton("❌ Cancel",callback_data="cancel")])
    await update.message.reply_text("👋 Welcome!\nSend Gmail for approval.",reply_markup=InlineKeyboardMarkup(kb))

async def send_gmail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    await q.message.reply_text("📧 Enter your Gmail (example@gmail.com):")
    return GMAIL

async def handle_gmail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    gmail=update.message.text.strip()
    u=update.effective_user
    if not gmail.endswith("@gmail.com"):
        await update.message.reply_text("❌ Only Gmail addresses allowed.")
        return GMAIL

    if is_approved(u.id):
        await update.message.reply_text(
            "✅ Already approved user.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("Dot Method • .",callback_data="dot"),
                InlineKeyboardButton("Plus Method • +",callback_data="plus")
            ]])
        )
        return METHOD
    else:
        add_pending(u,gmail)
        await notify_owner(context,u,gmail)
        await update.message.reply_text("📨 Gmail submitted — waiting for owner approval.")
        return ConversationHandler.END

async def methods(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    u=q.from_user
    if not is_approved(u.id):
        await q.message.reply_text("⚠️ Pehle approval lo. /start se Gmail bhejo.")
        return
    gmail=None
    data=load_data()
    for uid,info in data.get("pending",{}).items():
        if uid==str(u.id): gmail=info["gmail"]
    if not gmail:
        gmail="unknown@gmail.com"
    res=(dot_variations(gmail) if q.data=="dot" else plus_variations(gmail))
    msg="\n".join(res)
    await q.message.reply_text(msg)

async def owner_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    if q.from_user.id!=OWNER_TELEGRAM_ID:
        await q.message.reply_text("❌ Not for you.")
        return
    data=load_data()
    txt="📜 *Approved Users:*\n"+"\n".join(data["approved"])
    await q.message.reply_text(txt or "No data.",parse_mode="Markdown")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    await q.message.reply_text("❌ Cancelled. Use /start.")
    return ConversationHandler.END

# --- Run ---
def main():
    app=ApplicationBuilder().token(BOT_TOKEN).build()
    conv=ConversationHandler(
        entry_points=[
            CommandHandler("start",start),
            CallbackQueryHandler(send_gmail,pattern="^send_gmail$")
        ],
        states={
            GMAIL:[MessageHandler(filters.TEXT & ~filters.COMMAND,handle_gmail)]
        },
        fallbacks=[CallbackQueryHandler(cancel,pattern="^cancel$")]
    )
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(methods,pattern="^(dot|plus)$"))
    app.add_handler(CallbackQueryHandler(owner_list,pattern="^owner_list$"))
    app.add_handler(CallbackQueryHandler(approval_action,pattern="^(approve|reject)\\|"))
    print("🤖 Bot running with secure approval system...")
    app.run_polling()

if __name__=="__main__": main()