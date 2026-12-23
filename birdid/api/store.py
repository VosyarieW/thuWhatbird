"""Expiring anonymous sessions. Use one connection per transaction."""
import json
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from ..dialogue.state import State


class SessionStore:
    def __init__(self, path="sessions.sqlite3", ttl=86400, capacity=5000):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl
        self.capacity = capacity
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS sessions "
                       "(id TEXT PRIMARY KEY, data TEXT, expires REAL, revision INTEGER)")
            db.execute("CREATE INDEX IF NOT EXISTS expiry ON sessions(expires)")

    def create(self):
        sid = uuid.uuid4().hex
        now = time.time()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            db.execute("DELETE FROM sessions WHERE id IN "
                       "(SELECT id FROM sessions ORDER BY expires DESC LIMIT -1 OFFSET ?)",
                       (self.capacity - 1,))
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, 0)",
                       (sid, json.dumps(State().to_dict()), now + self.ttl))
        return sid

    def get(self, sid):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT data, revision FROM sessions WHERE id=? AND expires>?",
                             (sid, time.time())).fetchone()
        return {**json.loads(row[0]), "revision": row[1]} if row else None

    def set(self, sid, state, revision):
        # Avoid holding a DB lock while the model processes the message.
        now = time.time()
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute(
                "UPDATE sessions SET data=?, expires=?, revision=revision+1 "
                "WHERE id=? AND revision=? AND expires>?",
                (json.dumps(state, ensure_ascii=False), now + self.ttl, sid, revision, now))
            return result.rowcount == 1

    def delete(self, sid, revision):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(
                "DELETE FROM sessions WHERE id=? AND revision=? AND expires>?",
                (sid, revision, time.time())).rowcount == 1
