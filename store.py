"""Saves every chat in a small SQLite database."""
import sqlite3


class ChatStore:
    def __init__(self, path="chats.db"):
        self.db = sqlite3.connect(path)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                   id INTEGER PRIMARY KEY,
                   chat_id INTEGER NOT NULL,
                   role TEXT NOT NULL,
                   content TEXT NOT NULL,
                   handoff_reason TEXT,
                   created_at TEXT DEFAULT CURRENT_TIMESTAMP
               )"""
        )
        self.db.commit()

    def save_turn(self, chat_id, question, answer, handoff_reason=None):
        with self.db:  # both rows are saved, or neither
            self.db.execute(
                "INSERT INTO messages (chat_id, role, content) VALUES (?, 'user', ?)", (chat_id, question)
            )
            self.db.execute(
                "INSERT INTO messages (chat_id, role, content, handoff_reason) VALUES (?, 'assistant', ?, ?)",
                (chat_id, answer, handoff_reason),
            )

    def history(self, chat_id, turns=5):
        rows = self.db.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? AND role IN ('user', 'assistant') "
            "ORDER BY id DESC LIMIT ?",
            (chat_id, turns * 2),
        ).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def save_team_reply(self, chat_id, text):
        with self.db:
            self.db.execute("INSERT INTO messages (chat_id, role, content) VALUES (?, 'team', ?)", (chat_id, text))
