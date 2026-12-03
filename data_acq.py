"""Data acquisition layer - the local SQLite database.

Every MQTT message that passes through the system is stored in one table:

    messages(id, ts, topic, payload)

SQLite = a whole database in one file (parking.db), no server needed,
built into Python. A new connection is opened per call, so it is safe to use
from the MQTT thread and from the GUI.
"""

import os
import sqlite3
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'parking.db')


def _connect():
    return sqlite3.connect(DB_FILE)


def init_db():
    """Create the table if it does not exist yet."""
    with _connect() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS messages (
                           id      INTEGER PRIMARY KEY AUTOINCREMENT,
                           ts      TEXT NOT NULL,
                           topic   TEXT NOT NULL,
                           payload TEXT NOT NULL)''')


def save_message(topic, payload):
    """Store one MQTT message with the current time."""
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with _connect() as con:
        con.execute('INSERT INTO messages (ts, topic, payload) VALUES (?, ?, ?)',
                    (ts, topic, payload))


def last_messages(limit=50, topic_like='%'):
    """Newest messages first: list of (ts, topic, payload)."""
    with _connect() as con:
        return con.execute('SELECT ts, topic, payload FROM messages '
                           'WHERE topic LIKE ? ORDER BY id DESC LIMIT ?',
                           (topic_like, limit)).fetchall()


def count_messages():
    with _connect() as con:
        return con.execute('SELECT COUNT(*) FROM messages').fetchone()[0]
