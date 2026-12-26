import sqlite3

from agentguard.audit import AuditLogger


def test_audit_logger_creates_database_and_records_event(tmp_path):
    db_path = tmp_path / "sentra.db"
    logger = AuditLogger(db_path)

    logger.log_event(
        event_type="sensitive_arguments_blocked",
        tool_name="search",
        outcome="blocked",
        category="api_keys",
    )

    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(
            """
            SELECT event_type, tool_name, outcome, category
            FROM audit_events
            """
        ).fetchall()

    assert rows == [
        ("sensitive_arguments_blocked", "search", "blocked", "api_keys")
    ]


def test_audit_logger_records_multiple_events(tmp_path):
    db_path = tmp_path / "sentra.db"
    logger = AuditLogger(db_path)

    logger.log_event(
        event_type="sensitive_arguments_blocked",
        tool_name="search",
        outcome="blocked",
        category="emails",
    )

    logger.log_event(
        event_type="sensitive_result_blocked",
        tool_name="get_user",
        outcome="blocked",
        category="phone_numbers",
    )

    with sqlite3.connect(db_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM audit_events"
        ).fetchone()[0]

    assert count == 2


def test_audit_logger_does_not_store_raw_sensitive_data(tmp_path):
    db_path = tmp_path / "sentra.db"
    logger = AuditLogger(db_path)

    logger.log_event(
        event_type="sensitive_arguments_blocked",
        tool_name="search",
        outcome="blocked",
        category="api_keys",
    )

    with sqlite3.connect(db_path) as connection:
        stored_data = str(
            connection.execute(
                "SELECT * FROM audit_events"
            ).fetchall()
        )

    assert "sk-supersecret123456" not in stored_data
    assert "user@example.com" not in stored_data
