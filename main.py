
import logging
from html import escape

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# =========================
# CONFIG
# =========================

# توکن جدید ربات را اینجا قرار بده
TOKEN = "9169969077:AAFJLO0MXznbVS4Ne0KFWXZLzn8U80b3aOQ"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# =========================
# GAME MODES
# =========================

GAMES = {
    "darts": {
        "name": "دارت",
        "emoji": "🎯",
        "rule": "عدد ۶",
        "win": lambda value: value == 6,
    },
    "football": {
        "name": "فوتبال",
        "emoji": "⚽",
        "rule": "گل",
        "win": lambda value: value in (4, 5),
    },
    "basketball": {
        "name": "بسکتبال",
        "emoji": "🏀",
        "rule": "گل",
        "win": lambda value: value in (4, 5),
    },
    "bowling": {
        "name": "بولینگ",
        "emoji": "🎳",
        "rule": "استرایک",
        "win": lambda value: value == 6,
    },
    "dice": {
        "name": "تاس",
        "emoji": "🎲",
        "rule": "عدد ۶",
        "win": lambda value: value == 6,
    },
}

# =========================
# MAIN MENU
# =========================

def game_menu():

    keyboard = [
        [
            InlineKeyboardButton(
                "🎯 دارت",
                callback_data="game_darts"
            ),
            InlineKeyboardButton(
                "⚽ فوتبال",
                callback_data="game_football"
            ),
        ],
        [
            InlineKeyboardButton(
                "🏀 بسکتبال",
                callback_data="game_basketball"
            ),
            InlineKeyboardButton(
                "🎳 بولینگ",
                callback_data="game_bowling"
            ),
        ],
        [
            InlineKeyboardButton(
                "🎲 تاس",
                callback_data="game_dice"
            ),
        ],
    ]

    return InlineKeyboardMarkup(keyboard)


# =========================
# START
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.effective_message.reply_text(
        "سلام! 🎮\n\n"
        "به ربات بازی گروهی خوش اومدی.\n\n"
        "برای شروع بازی داخل گروه دستور زیر رو بفرست:\n\n"
        "/game"
    )


# =========================
# START GAME
# =========================

async def game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat = update.effective_chat
    user = update.effective_user

    if chat.type not in ("group", "supergroup"):
        await update.effective_message.reply_text(
            "❌ این دستور فقط داخل گروه قابل استفاده است."
        )
        return

    pending = context.application.bot_data.setdefault(
        "pending_games", {}
    )

    pending[chat.id] = user.id

    await update.effective_message.reply_text(
        "🎮 چه بازی‌ای می‌خوای شروع کنی؟\n\n"
        "نوع بازی رو انتخاب کن:",
        reply_markup=game_menu()
    )


# =========================
# SELECT GAME
# =========================

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    if not query:
        return

    if not query.data or not query.data.startswith("game_"):
        await query.answer()
        return

    chat = query.message.chat

    if chat.type not in ("group", "supergroup"):
        await query.answer()
        return

    pending = context.application.bot_data.setdefault(
        "pending_games", {}
    )

    if pending.get(chat.id) != query.from_user.id:
        await query.answer(
            "❌ فقط شروع‌کننده بازی می‌تونه انتخاب کنه.",
            show_alert=True
        )
        return

    key = query.data.replace("game_", "", 1)

    if key not in GAMES:
        await query.answer()
        return

    await query.answer()

    mode = GAMES[key]

    games = context.application.bot_data.setdefault(
        "group_games", {}
    )

    games[chat.id] = {
        "mode": key,
        "active": True,
    }

    pending.pop(chat.id, None)

    await query.edit_message_text(
        f"🟢 بازی {mode['name']} شروع شد!\n\n"
        f"🎮 نوع بازی: {mode['emoji']} {mode['name']}\n"
        f"🏆 شرط برد: {mode['rule']}\n\n"
        "📨 حالا همه اعضا می‌تونن بازی مربوطه رو ارسال کنن.\n\n"
        "🥇 اولین نفری که شرط برد رو انجام بده برنده می‌شه!\n\n"
        "برای توقف بازی:\n"
        "/endgame"
    )


# =========================
# DICE HANDLER
# =========================

async def handle_dice(update: Update, context: ContextTypes.DEFAULT_TYPE):

    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user

    if not message or not message.dice:
        return

    if not chat or chat.type not in ("group", "supergroup"):
        return

    if not user or user.is_bot:
        return

    games = context.application.bot_data.setdefault(
        "group_games", {}
    )

    game = games.get(chat.id)

    if not game or not game["active"]:
        return

    mode = GAMES[game["mode"]]
    dice = message.dice

    # بررسی نوع ایموجی
    if dice.emoji != mode["emoji"]:
        return

    # بررسی نتیجه
    if not mode["win"](dice.value):
        return

    # بستن بازی
    games.pop(chat.id, None)

    # اعلام برنده
    await message.reply_text(
        "🏆 <b>برنده مشخص شد!</b>\n\n"
        f"🥇 برنده: {user.mention_html()}\n\n"
        f"🎮 بازی: {escape(mode['name'])} {mode['emoji']}\n"
        f"🎲 نتیجه: {dice.value}\n\n"
        f"✅ شرط برد: {escape(mode['rule'])}",
        parse_mode=ParseMode.HTML
    )


# =========================
# END GAME
# =========================

async def end_game(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat = update.effective_chat

    if not chat or chat.type not in ("group", "supergroup"):
        return

    try:
        member = await context.bot.get_chat_member(
            chat.id,
            update.effective_user.id
        )

        if member.status not in ("administrator", "creator"):
            await update.effective_message.reply_text(
                "❌ فقط مدیر گروه می‌تونه بازی رو متوقف کنه."
            )
            return

    except Exception:
        logger.exception("Admin check failed")
        await update.effective_message.reply_text(
            "❌ امکان بررسی دسترسی مدیر وجود ندارد."
        )
        return

    games = context.application.bot_data.setdefault(
        "group_games", {}
    )

    pending = context.application.bot_data.setdefault(
        "pending_games", {}
    )

    games.pop(chat.id, None)
    pending.pop(chat.id, None)

    await update.effective_message.reply_text(
        "⏹ بازی متوقف شد!"
    )


# =========================
# ERROR HANDLER
# =========================

async def error_handler(update, context):

    logger.error(
        "Update error: %s",
        context.error,
        exc_info=context.error
    )


# =========================
# MAIN
# =========================

def main():

    if not TOKEN or TOKEN == "توکن_جدید_ربات_اینجا":
        raise ValueError("توکن ربات را در قسمت CONFIG قرار بده.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("game", game_command))
    app.add_handler(CommandHandler("endgame", end_game))

    app.add_handler(CallbackQueryHandler(buttons))

    app.add_handler(
        MessageHandler(filters.Dice.ALL, handle_dice)
    )

    app.add_error_handler(error_handler)

    print("BOT STARTED SUCCESSFULLY!")

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
