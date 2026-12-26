import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class AuditLogger:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self._initialize_database()

    def _initialize_database(self):
        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    category TEXT
                )
                """
            )
            connection.commit()
        finally:
            connection.close()

    def log_event(self, event_type, tool_name, outcome, category=None):
        timestamp = datetime.now(timezone.utc).isoformat()

        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute(
                """
                INSERT INTO audit_events (
                    timestamp,
                    event_type,
                    tool_name,
                    outcome,
                    category
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (timestamp, event_type, tool_name, outcome, category),
            )
            connection.commit()
        finally:
            connection.close()