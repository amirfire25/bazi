
import os
import logging
from html import escape

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID", "@pv_utrux")
CHANNEL_LINK = os.getenv(
    "CHANNEL_LINK", "https://t.me/pv_utrux"
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GAMES = {
    "darts": {
        "name": "دارت",
        "emoji": "🎯",
        "rule": "عدد ۶",
        "win": lambda v: v == 6,
    },
    "football": {
        "name": "فوتبال",
        "emoji": "⚽",
        "rule": "گل",
        "win": lambda v: v in (4, 5),
    },
    "basketball": {
        "name": "بسکتبال",
        "emoji": "🏀",
        "rule": "گل",
        "win": lambda v: v in (4, 5),
    },
    "bowling": {
        "name": "بولینگ",
        "emoji": "🎳",
        "rule": "استرایک",
        "win": lambda v: v == 6,
    },
    "dice": {
        "name": "تاس",
        "emoji": "🎲",
        "rule": "عدد ۶",
        "win": lambda v: v == 6,
    },
}


async def check_join(user_id, context):
    try:
        member = await context.bot.get_chat_member(
            CHANNEL_ID, user_id
        )
        return member.status in (
            "member", "administrator", "creator"
        )
    except Exception:
        logger.exception("Membership check failed")
        return False


async def require_join(update, context):
    user = update.effective_user

    if user and await check_join(user.id, context):
        return True

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "📢 عضویت در کانال",
            url=CHANNEL_LINK
        )],
        [InlineKeyboardButton(
            "✅ بررسی عضویت",
            callback_data="check_join"
        )],
    ])

    text = "🔒 ابتدا عضو کانال شو و عضویتت را بررسی کن."

    if update.callback_query:
        await update.callback_query.edit_message_text(
            text, reply_markup=keyboard
        )
    elif update.effective_message:
        await update.effective_message.reply_text(
            text, reply_markup=keyboard
        )

    return False


def game_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎯 دارت", callback_data="game_darts"
            ),
            InlineKeyboardButton(
                "⚽ فوتبال", callback_data="game_football"
            ),
        ],
        [
            InlineKeyboardButton(
                "🏀 بسکتبال", callback_data="game_basketball"
            ),
            InlineKeyboardButton(
                "🎳 بولینگ", callback_data="game_bowling"
            ),
        ],
        [
            InlineKeyboardButton(
                "🎲 تاس", callback_data="game_dice"
            ),
        ],
    ])


async def start(update: Update, context):
    if not await require_join(update, context):
        return

    await update.message.reply_text(
        "سلام! 🎮\n\n"
        "برای شروع بازی داخل گروه دستور زیر را بفرست:\n"
        "/game"
    )


async def game_command(update: Update, context):
    chat = update.effective_chat

    if chat.type not in ("group", "supergroup"):
        await update.message.reply_text(
            "این دستور را داخل گروه بفرست."
        )
        return

    if not await require_join(update, context):
        return

    pending = context.application.bot_data.setdefault(
        "pending_games", {}
    )

    pending[chat.id] = update.effective_user.id

    await update.message.reply_text(
        "🎮 چه بازی‌ای می‌خوای؟",
        reply_markup=game_menu()
    )


async def end_game(update: Update, context):
    chat = update.effective_chat

    if chat.type not in ("group", "supergroup"):
        return

    member = await context.bot.get_chat_member(
        chat.id, update.effective_user.id
    )

    if member.status not in ("administrator", "creator"):
        await update.message.reply_text(
            "فقط مدیر گروه می‌تواند بازی را متوقف کند."
        )
        return

    games = context.application.bot_data.setdefault(
        "group_games", {}
    )

    games.pop(chat.id, None)

    await update.message.reply_text("⏹ بازی متوقف شد.")


async def buttons(update: Update, context):
    query = update.callback_query
    await query.answer()

    if query.data == "check_join":
        if await check_join(query.from_user.id, context):
            await query.edit_message_text(
                "✅ عضویت تأیید شد! حالا به گروه برو."
            )
        else:
            await query.answer(
                "هنوز عضو کانال نیستی!",
                show_alert=True
            )
        return

    if not query.data.startswith("game_"):
        return

    if not await require_join(update, context):
        return

    chat_id = query.message.chat.id
    pending = context.application.bot_data.setdefault(
        "pending_games", {}
    )

    if pending.get(chat_id) != query.from_user.id:
        await query.answer(
            "فقط شروع‌کننده بازی می‌تواند انتخاب کند.",
            show_alert=True
        )
        return

    key = query.data.replace("game_", "", 1)

    if key not in GAMES:
        return

    mode = GAMES[key]

    games = context.application.bot_data.setdefault(
        "group_games", {}
    )

    games[chat_id] = {
        "mode": key,
        "active": True,
    }

    pending.pop(chat_id, None)

    await query.edit_message_text(
        f"🟢 بازی {mode['name']} شروع شد!\n\n"
        f"ایموجی: {mode['emoji']}\n"
        f"شرط برد: {mode['rule']}\n\n"
        "همه هم‌زمان بازی کنید!\n"
        "اولین نفری که شرط برد را بزند برنده است.\n\n"
        "برای توقف: /endgame"
    )


async def handle_dice(update: Update, context):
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

    if dice.emoji != mode["emoji"]:
        return

    if not mode["win"](dice.value):
        return

    # بستن بازی پیش از اعلام نتیجه
    games.pop(chat.id, None)

    await message.reply_text(
        "🏆 <b>برنده مشخص شد!</b>\n\n"
        f"🥇 برنده: {user.mention_html()}\n"
        f"🎮 بازی: {escape(mode['name'])}\n"
        f"🎲 نتیجه: {dice.value}\n"
        f"✅ شرط برد: {escape(mode['rule'])}",
        parse_mode=ParseMode.HTML
    )


async def error_handler(update, context):
    logger.error(
        "Update error: %s", context.error,
        exc_info=context.error
    )


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN تنظیم نشده است.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("game", game_command))
    app.add_handler(CommandHandler("endgame", end_game))

    app.add_handler(CallbackQueryHandler(buttons))

    app.add_handler(
        MessageHandler(filters.ALL, handle_dice)
    )

    app.add_error_handler(error_handler)

    print("Bot is running...")

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
