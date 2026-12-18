# Course Support Bot

A Telegram bot that answers course questions with Claude, using only the facts in `faq.md`. If the answer isn't there, it passes the question to a person, who replies from Telegram.

Built by Mayuri Parkhe with Claude as a coding assistant.

## Run it

1. Create a bot with @BotFather in Telegram and copy the token.
2. Install: `python -m venv venv`, activate it, then `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Telegram token and Anthropic API key.
4. Start it: `python bot.py`
5. Send `/id` to the bot, put the number in `TEAM_CHAT_ID` in `.env`, and restart. Unanswered questions now come to you.

With Docker: `docker build -t support-bot .` then `docker run --env-file .env -v botdata:/data -e DB_PATH=/data/chats.db support-bot`

## How it works

- `bot.py`: Telegram messages, team alerts and the `/reply` command
- `agent.py`: the Claude call, the rules and the handoff tool
- `store.py`: chat history in SQLite
- `faq.md`: sample course facts, replace with your own

Claude either answers in text or calls the `handoff_to_human` tool. A failed API call or a cut-off answer also becomes a handoff, so a student always gets a reply.

## Tests

`pip install pytest` then `pytest`. The tests use a stand-in for Claude and Telegram, so they need no keys.

## Limits

- One bot process and one SQLite file: fine for a small course, not for thousands of students at once.
- Chats are stored as plain text. Tell students, and agree how long you keep them.
