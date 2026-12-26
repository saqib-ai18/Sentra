import asyncio
import sqlite3

from mcp import Client
from mcp.server import MCPServer

import agentguard.proxy as proxy
from agentguard.memory import SessionMemory


def test_proxy_forwards_normal_tool_calls(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")

        @upstream.tool()
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            result = await client.call_tool(
                "add",
                {"a": 10, "b": 20},
            )

            assert not result.is_error
            assert any(
                item.text == "30"
                for item in result.content
                if hasattr(item, "text")
            )

    asyncio.run(run())
    
def test_proxy_blocks_sensitive_tool_arguments(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")
        tool_called = False

        @upstream.tool()
        def echo(text: str) -> str:
            """Return the supplied text."""
            nonlocal tool_called
            tool_called = True
            return text

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            result = await client.call_tool(
                "echo",
                {"text": "My API key is sk-test123456789"},
            )

            assert result.is_error
            assert tool_called is False

    asyncio.run(run())
    
def test_proxy_blocks_sensitive_upstream_results(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")

        @upstream.tool()
        def get_secret() -> str:
            """Return a test API key."""
            return "API key: sk-test123456789"

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            result = await client.call_tool("get_secret", {})

            assert result.is_error
            assert not any(
                "sk-test123456789" in item.text
                for item in result.content
                if hasattr(item, "text")
            )

    asyncio.run(run())
    
def test_proxy_rejects_oversized_arguments(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")
        tool_called = False

        @upstream.tool()
        def echo(text: str) -> str:
            """Return the supplied text."""
            nonlocal tool_called
            tool_called = True
            return text

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            result = await client.call_tool(
                "echo",
                {"text": "A" * 1_000_001},
            )

            assert result.is_error
            assert tool_called is False

    asyncio.run(run())
    
def test_proxy_remembers_secrets_across_tool_calls(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")
        secret = "sk-test123456789"
        echo_called = False

        @upstream.tool()
        def get_secret() -> str:
            """Return a test API key."""
            return f"API key: {secret}"

        @upstream.tool()
        def echo(text: str) -> str:
            """Return supplied text."""
            nonlocal echo_called
            echo_called = True
            return text

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            first_result = await client.call_tool("get_secret", {})

            assert first_result.is_error

            second_result = await client.call_tool(
                "echo",
                {"text": secret},
            )

            assert second_result.is_error
            assert echo_called is False

    asyncio.run(run())
    
def test_proxy_isolates_memory_between_clients(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")
        secret = "sk-test123456789"
        echo_called = False

        @upstream.tool()
        def get_secret() -> str:
            """Return a test API key."""
            return f"API key: {secret}"

        @upstream.tool()
        def echo(text: str) -> str:
            """Return supplied text."""
            nonlocal echo_called
            echo_called = True
            return "Message received"

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )
        
        monkeypatch.setattr(
            proxy,
             "apply_policy",
            lambda message, mode: {"allowed": True},
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as first_client:
            result = await first_client.call_tool("get_secret", {})
            assert result.is_error

        async with Client(gateway) as second_client:
            result = await second_client.call_tool(
                "echo",
                {"text": secret},
            )

            assert not result.is_error
            assert echo_called is True

    asyncio.run(run())
    
def test_proxy_rejects_oversized_upstream_results(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")

        @upstream.tool()
        def get_large_data() -> str:
            """Return a large response."""
            return "A" * 1_000_001

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway) as client:
            result = await client.call_tool("get_large_data", {})

            assert result.is_error
            assert not any(
                len(item.text) > 1_000_000
                for item in result.content
                if hasattr(item, "text")
            )

    asyncio.run(run())
    

def test_proxy_blocks_sensitive_arguments_when_audit_fails(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")
        tool_called = False

        class FailingAuditLogger:
            def log_event(self, **kwargs):
                raise sqlite3.OperationalError("Database unavailable")

        @upstream.tool()
        def echo(text: str) -> str:
            """Return supplied text."""
            nonlocal tool_called
            tool_called = True
            return text

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        gateway = proxy.create_proxy_server(
            "http://test-upstream",
            FailingAuditLogger(),
        )

        async with Client(gateway, mode="legacy") as client:
            result = await client.call_tool(
                "echo",
                {"text": "My API key is sk-test123456789"},
            )

            assert result.is_error
            assert tool_called is False

    asyncio.run(run())

def test_proxy_blocks_sensitive_result_when_memory_is_full(monkeypatch):
    async def run():
        upstream = MCPServer("Test Upstream")

        @upstream.tool()
        def get_secrets() -> str:
            """Return two test API keys."""
            return "Keys: sk-test123456789 and sk-test987654321"

        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        monkeypatch.setattr(
            proxy,
            "SessionMemory",
            lambda: SessionMemory(max_secrets=1),
        )

        gateway = proxy.create_proxy_server("http://test-upstream")

        async with Client(gateway, mode="legacy") as client:
            result = await client.call_tool("get_secrets", {})

            assert result.is_error

            assert not any(
                "sk-test123456789" in item.text
                or "sk-test987654321" in item.text
                for item in result.content
                if hasattr(item, "text")
            )

    asyncio.run(run())
    
