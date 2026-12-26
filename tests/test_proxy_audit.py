import asyncio
import sqlite3

from mcp import Client
from mcp.server import MCPServer

import agentguard.proxy as proxy
from agentguard.audit import AuditLogger



def read_audit_events(db_path):
    with sqlite3.connect(db_path) as connection:
        return connection.execute(
            """
            SELECT event_type, tool_name, outcome, category
            FROM audit_events
            ORDER BY id
            """
        ).fetchall()


def test_proxy_audits_sensitive_arguments(monkeypatch, tmp_path):
    async def run():
        upstream = MCPServer("Test Upstream")
        db_path = tmp_path / "sentra.db"
        logger = AuditLogger(db_path)

        @upstream.tool()
        def echo(text: str) -> str:
            """Return supplied text."""
            return text

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server(
            "http://test-upstream",
            logger,
        )

        async with Client(gateway) as client:
            result = await client.call_tool(
                "echo",
                {"text": "My API key is sk-test123456789"},
            )

            assert result.is_error

        events = read_audit_events(db_path)

        assert events == [
            (
                "sensitive_arguments_blocked",
                "echo",
                "blocked",
                "api_keys",
            )
        ]

    asyncio.run(run())


def test_proxy_audits_sensitive_upstream_results(monkeypatch, tmp_path):
    async def run():
        upstream = MCPServer("Test Upstream")
        db_path = tmp_path / "sentra.db"
        logger = AuditLogger(db_path)

        @upstream.tool()
        def get_secret() -> str:
            """Return a test API key."""
            return "API key: sk-test123456789"

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server(
            "http://test-upstream",
            logger,
        )

        async with Client(gateway) as client:
            result = await client.call_tool("get_secret", {})

            assert result.is_error

        events = read_audit_events(db_path)

        assert events == [
            (
                "sensitive_result_blocked",
                "get_secret",
                "blocked",
                "api_keys",
            )
        ]

    asyncio.run(run())


def test_proxy_audits_remembered_secret_blocks(monkeypatch, tmp_path):
    async def run():
        upstream = MCPServer("Test Upstream")
        db_path = tmp_path / "sentra.db"
        logger = AuditLogger(db_path)
        secret = "sk-test123456789"

        @upstream.tool()
        def get_secret() -> str:
            """Return a test API key."""
            return f"API key: {secret}"

        @upstream.tool()
        def echo(text: str) -> str:
            """Return supplied text."""
            return "Message received"

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        # Allow arguments through the normal policy check so this test
        # specifically verifies session-memory blocking.
        monkeypatch.setattr(
            proxy,
            "apply_policy",
            lambda message, mode: {"allowed": True},
        )

        gateway = proxy.create_proxy_server(
            "http://test-upstream",
            logger,
        )

        async with Client(gateway, mode="legacy") as client:
            first_result = await client.call_tool("get_secret", {})
            assert first_result.is_error

            second_result = await client.call_tool(
                "echo",
                {"text": secret},
            )
            assert second_result.is_error

        events = read_audit_events(db_path)

        assert events == [
            (
                "sensitive_result_blocked",
                "get_secret",
                "blocked",
                "api_keys",
            ),
            (
                "remembered_secret_blocked",
                "echo",
                "blocked",
                None,
            ),
        ]

    asyncio.run(run())

