"""Telegram side of the support bot. Run: python bot.py"""
import logging
import os

from anthropic import AsyncAnthropic
from dotenv import load_dotenv
from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from agent import SupportAgent
from store import ChatStore

log = logging.getLogger("support-bot")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hi! I'm the AI assistant for this course. What would you like to know?")


async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"This chat's ID is {update.effective_chat.id}")


async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    question = update.message.text
    store, agent = context.bot_data["store"], context.bot_data["agent"]

    reply = await agent.reply(question, store.history(chat_id))
    store.save_turn(chat_id, question, reply.text, reply.reason or None)
    await update.message.reply_text(reply.text)
    if reply.handoff:
        await notify_team(context, chat_id, question, reply.reason)


async def notify_team(context, chat_id, question, reason):
    team_chat = context.bot_data["team_chat_id"]
    if not team_chat:
        log.warning("Handoff saved, but TEAM_CHAT_ID is not set")
        return
    try:
        await context.bot.send_message(
            team_chat,
            f"Student question: {question[:2000]}\nReason: {reason[:500]}\n\nAnswer with:\n/reply {chat_id} your answer",
        )
    except TelegramError as error:
        log.error("Could not notify the team: %s", error)


async def team_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/reply <chat id> <text>, only from the team chat."""
    if update.effective_chat.id != context.bot_data["team_chat_id"]:
        return
    parts = update.message.text.split(maxsplit=2)
    if len(parts) < 3 or not parts[1].lstrip("-").isdigit():
        await update.message.reply_text("Use: /reply <chat id> <your answer>")
        return
    student, text = int(parts[1]), parts[2]
    try:
        await context.bot.send_message(student, f"Our team says: {text}")
    except TelegramError as error:
        await update.message.reply_text(f"Not sent: {error}")
        return
    context.bot_data["store"].save_team_reply(student, text)
    await update.message.reply_text("Sent.")


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its log lines contain the bot token

    app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()
    app.bot_data["store"] = ChatStore(os.getenv("DB_PATH", "chats.db"))
    app.bot_data["agent"] = SupportAgent(
        AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"]), os.getenv("CLAUDE_MODEL") or "claude-haiku-5-5"
    )
    app.bot_data["team_chat_id"] = int(os.getenv("TEAM_CHAT_ID") or 0)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", show_id))
    app.add_handler(CommandHandler("reply", team_reply))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE, answer))
    app.run_polling()


if __name__ == "__main__":
    main()
