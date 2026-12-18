import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import bot
from agent import HANDOFF_TEXT, SupportAgent
from store import ChatStore

TEAM = 999


def make_agent(content=None, error=None, stop_reason="end_turn"):
    create = AsyncMock(return_value=NS(content=content, stop_reason=stop_reason), side_effect=error)
    return SupportAgent(NS(messages=NS(create=create)), "test-model", ROOT / "faq.md"), create


def text(value):
    return [NS(type="text", text=value)]


def handoff(reason):
    return [NS(type="tool_use", input={"reason": reason})]


def make_chat(agent, store, message, chat_id=1):
    update = NS(effective_chat=NS(id=chat_id), message=NS(text=message, reply_text=AsyncMock()))
    context = NS(bot=NS(send_message=AsyncMock()), bot_data={"agent": agent, "store": store, "team_chat_id": TEAM})
    return update, context


def test_answer_is_sent_and_saved():
    agent, create = make_agent(text("It starts on 1 February 2027."))
    store = ChatStore(":memory:")
    update, context = make_chat(agent, store, "When does it start?")
    asyncio.run(bot.answer(update, context))
    update.message.reply_text.assert_awaited_once_with("It starts on 1 February 2027.")
    context.bot.send_message.assert_not_awaited()
    assert [m["role"] for m in store.history(1)] == ["user", "assistant"]
    assert "1 February 2027" in create.await_args.kwargs["system"]


def test_unknown_question_goes_to_team():
    agent, _ = make_agent(handoff("Refund request"))
    update, context = make_chat(agent, ChatStore(":memory:"), "I want my money back")
    asyncio.run(bot.answer(update, context))
    update.message.reply_text.assert_awaited_once_with(HANDOFF_TEXT)
    team_chat, message = context.bot.send_message.await_args.args
    assert team_chat == TEAM and "Refund request" in message and "/reply 1" in message


def test_api_failure_becomes_handoff():
    agent, _ = make_agent(error=RuntimeError("down"))
    reply = asyncio.run(agent.reply("Hi"))
    assert reply.handoff and reply.text == HANDOFF_TEXT


def test_cut_off_answer_becomes_handoff():
    agent, _ = make_agent(text("The price is"), stop_reason="max_tokens")
    assert asyncio.run(agent.reply("Price?")).handoff


def test_history_is_per_student_and_limited():
    store = ChatStore(":memory:")
    for i in range(8):
        store.save_turn(1, f"q{i}", f"a{i}")
    store.save_turn(2, "other", "student")
    store.save_team_reply(1, "hello")
    history = store.history(1)
    assert len(history) == 10
    assert history[0] == {"role": "user", "content": "q3"}
    assert history[-1] == {"role": "assistant", "content": "a7"}


def test_only_team_chat_can_reply():
    store = ChatStore(":memory:")
    update, context = make_chat(None, store, "/reply 1 Hello there", chat_id=5)
    asyncio.run(bot.team_reply(update, context))
    context.bot.send_message.assert_not_awaited()
    update, context = make_chat(None, store, "/reply 1 Hello there", chat_id=TEAM)
    asyncio.run(bot.team_reply(update, context))
    context.bot.send_message.assert_awaited_once_with(1, "Our team says: Hello there")
