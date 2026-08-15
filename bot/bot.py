import logging
from datetime import datetime, timedelta
from typing import Dict

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ============================================================
# CONFIGURATION
# ============================================================

BOT_TOKEN = "8883820915:AAH60W4nECiiAq7aoUaJXrcFD0s0T0XMeog"

REFERRAL_REWARD = 5
MIN_WITHDRAWAL = 50
DAILY_BONUS = 2
DAILY_BONUS_COOLDOWN = timedelta(hours=24)

# Temporary in-memory storage
users: Dict[int, dict] = {}

# Logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# ============================================================
# USER MANAGEMENT
# ============================================================

def create_user(user_id: int, first_name: str = "User"):
    """Create a user if they don't already exist."""

    if user_id not in users:
        users[user_id] = {
            "first_name": first_name,
            "balance": 0,
            "referrals": 0,
            "referred_by": None,
            "daily_bonus": None,
            "withdrawals": [],
        }


def get_user(user_id: int):
    """Return user data, creating it if necessary."""

    create_user(user_id)
    return users[user_id]


# ============================================================
# KEYBOARDS
# ============================================================

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("💰 Balance", callback_data="balance"),
            InlineKeyboardButton("👥 Referral", callback_data="referral"),
        ],
        [
            InlineKeyboardButton("🎁 Daily Bonus", callback_data="daily"),
            InlineKeyboardButton("💸 Withdraw", callback_data="withdraw"),
        ],
        [
            InlineKeyboardButton("ℹ️ How to Earn", callback_data="earn"),
        ],
    ])


# ============================================================
# START COMMAND
# ============================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    is_new_user = user_id not in users

    create_user(user_id, user.first_name)

    # --------------------------------------------------------
    # Referral handling
    # Example:
    # /start ref_123456789
    # --------------------------------------------------------

    if is_new_user and context.args:
        referral_code = context.args[0]

        if referral_code.startswith("ref_"):
            try:
                referrer_id = int(referral_code.replace("ref_", ""))

                # Prevent self-referral
                if referrer_id != user_id and referrer_id in users:

                    # Make sure this user hasn't already been referred
                    if users[user_id]["referred_by"] is None:

                        users[user_id]["referred_by"] = referrer_id

                        users[referrer_id]["balance"] += REFERRAL_REWARD
                        users[referrer_id]["referrals"] += 1

                        try:
                            await context.bot.send_message(
                                chat_id=referrer_id,
                                text=(
                                    "🎉 *New Referral!*\n\n"
                                    f"Someone joined using your referral link.\n"
                                    f"💰 You earned ₹{REFERRAL_REWARD}!"
                                ),
                                parse_mode="Markdown",
                            )
                        except Exception:
                            logger.exception(
                                "Could not notify referrer %s",
                                referrer_id,
                            )

            except ValueError:
                logger.warning("Invalid referral code: %s", referral_code)

    # --------------------------------------------------------
    # Welcome message
    # --------------------------------------------------------

    welcome_text = (
        f"👋 *Welcome, {user.first_name}!*\n\n"
        "💰 Earn money by inviting friends.\n"
        f"👥 Earn *₹{REFERRAL_REWARD}* for every successful referral.\n"
        f"🎁 Claim a daily bonus of *₹{DAILY_BONUS}*.\n"
        f"💸 Withdraw when your balance is above *₹{MIN_WITHDRAWAL}*.\n\n"
        "Choose an option below to get started."
    )

    await update.message.reply_text(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# BALANCE
# ============================================================

async def show_balance(query, user_id: int):
    user = get_user(user_id)

    text = (
        "💰 *Your Balance*\n\n"
        f"💵 Balance: ₹{user['balance']}\n"
        f"👥 Successful Referrals: {user['referrals']}\n\n"
        f"Minimum withdrawal: ₹{MIN_WITHDRAWAL}+"
    )

    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# REFERRAL
# ============================================================

async def show_referral(query, user_id: int, context):
    user = get_user(user_id)

    bot_username = (await context.bot.get_me()).username

    referral_link = (
        f"https://t.me/{bot_username}?start=ref_{user_id}"
    )

    text = (
        "👥 *Your Referral Program*\n\n"
        f"Invite your friends and earn ₹{REFERRAL_REWARD} "
        "for every successful referral.\n\n"
        f"👥 Total Referrals: {user['referrals']}\n"
        f"💰 Balance: ₹{user['balance']}\n\n"
        "*Your Referral Link:*\n"
        f"`{referral_link}`\n\n"
        "Share this link with your friends."
    )

    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# DAILY BONUS
# ============================================================

async def claim_daily_bonus(query, user_id: int):
    user = get_user(user_id)

    now = datetime.utcnow()
    last_claim = user["daily_bonus"]

    if last_claim is not None:
        time_since_claim = now - last_claim

        if time_since_claim < DAILY_BONUS_COOLDOWN:
            remaining = DAILY_BONUS_COOLDOWN - time_since_claim

            hours = int(remaining.total_seconds() // 3600)
            minutes = int(
                (remaining.total_seconds() % 3600) // 60
            )

            text = (
                "⏳ *Daily Bonus Already Claimed*\n\n"
                f"Come back in approximately "
                f"*{hours}h {minutes}m*."
            )

            await query.answer(
                "Daily bonus is not available yet.",
                show_alert=True,
            )

            await query.edit_message_text(
                text,
                parse_mode="Markdown",
                reply_markup=main_keyboard(),
            )
            return

    user["balance"] += DAILY_BONUS
    user["daily_bonus"] = now

    text = (
        "🎉 *Daily Bonus Claimed!*\n\n"
        f"💰 You received ₹{DAILY_BONUS}.\n"
        f"💵 New Balance: ₹{user['balance']}"
    )

    await query.answer("Daily bonus claimed! 🎁")

    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# WITHDRAW
# ============================================================

async def show_withdraw(query, user_id: int):
    user = get_user(user_id)

    if user["balance"] <= MIN_WITHDRAWAL:
        remaining = MIN_WITHDRAWAL + 1 - user["balance"]

        text = (
            "💸 *Withdrawal*\n\n"
            f"Your current balance: ₹{user['balance']}\n\n"
            f"Minimum balance required: above ₹{MIN_WITHDRAWAL}\n"
            f"You need at least ₹{remaining} more."
        )

        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=main_keyboard(),
        )
        return

    # Demo withdrawal handling
    withdrawal_amount = user["balance"]

    user["withdrawals"].append({
        "amount": withdrawal_amount,
        "status": "pending",
        "created_at": datetime.utcnow(),
    })

    # Reset balance after withdrawal request
    user["balance"] = 0

    text = (
        "✅ *Withdrawal Request Submitted!*\n\n"
        f"💰 Amount: ₹{withdrawal_amount}\n"
        "📌 Status: Pending\n\n"
        "Your withdrawal request has been recorded."
    )

    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# HOW TO EARN
# ============================================================

async def show_earnings(query, user_id: int):
    text = (
        "💡 *How to Earn*\n\n"
        f"👥 *1. Refer Friends*\n"
        f"Earn ₹{REFERRAL_REWARD} for every new user "
        "who joins through your referral link.\n\n"
        f"🎁 *2. Daily Bonus*\n"
        f"Claim ₹{DAILY_BONUS} once every 24 hours.\n\n"
        "💸 *3. Withdraw*\n"
        f"Withdraw your earnings once your balance is above "
        f"₹{MIN_WITHDRAWAL}."
    )

    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_keyboard(),
    )


# ============================================================
# CALLBACK HANDLER
# ============================================================

async def button_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id

    try:
        if query.data == "balance":
            await show_balance(query, user_id)

        elif query.data == "referral":
            await show_referral(
                query,
                user_id,
                context,
            )

        elif query.data == "daily":
            await claim_daily_bonus(
                query,
                user_id,
            )

        elif query.data == "withdraw":
            await show_withdraw(
                query,
                user_id,
            )

        elif query.data == "earn":
            await show_earnings(
                query,
                user_id,
            )

    except Exception:
        logger.exception(
            "Error handling button for user %s",
            user_id,
        )

        try:
            await query.edit_message_text(
                "❌ Something went wrong. Please try again.",
                reply_markup=main_keyboard(),
            )
        except Exception:
            pass


# ============================================================
# ERROR HANDLER
# ============================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    logger.error(
        "Exception while processing update:",
        exc_info=context.error,
    )


# ============================================================
# MAIN
# ============================================================

def main():
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        raise ValueError(
            "Please add your Telegram BotFather token "
            "to BOT_TOKEN."
        )

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    # Commands
    application.add_handler(
        CommandHandler("start", start)
    )

    # Inline buttons
    application.add_handler(
        CallbackQueryHandler(button_handler)
    )

    # Error handling
    application.add_error_handler(error_handler)

    logger.info("Referral earning bot started.")

    # Poll Telegram for updates
    application.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()