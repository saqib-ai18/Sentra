import asyncio
import socket
import sqlite3

import uvicorn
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


def test_proxy_remembers_secrets_over_http(monkeypatch, tmp_path):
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

        # Keep the upstream connection in-process.
        # The gateway itself will be accessed over real HTTP.
        monkeypatch.setattr(
            proxy,
            "Client",
            lambda url: Client(upstream),
        )

        # Isolate session-memory behavior from normal policy blocking.
        monkeypatch.setattr(
            proxy,
            "apply_policy",
            lambda message, mode: {"allowed": True},
        )

        gateway = proxy.create_proxy_server(
            "http://test-upstream",
            logger,
        )

        app = gateway.streamable_http_app(
            streamable_http_path="/mcp",
        )

        # Reserve an available local port.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]

        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="error",
            )
        )

        server_task = asyncio.create_task(
            server.serve(sockets=[sock])
        )

        try:
            # Wait for the HTTP server to start.
            for _ in range(500):
                if server.started:
                    break

                if server_task.done():
                    await server_task
                    raise RuntimeError("HTTP server stopped unexpectedly")

                await asyncio.sleep(0.01)
            else:
                raise RuntimeError("HTTP server failed to start")

            # Connect through actual Streamable HTTP.
            async with Client(
                f"http://127.0.0.1:{port}/mcp",
                mode="legacy",
            ) as client:

                # First call: retrieve a secret.
                first_result = await client.call_tool(
                    "get_secret",
                    {},
                )

                assert first_result.is_error

                # Second call: attempt to send the remembered secret.
                second_result = await client.call_tool(
                    "echo",
                    {"text": secret},
                )

                assert second_result.is_error
                
                        # A separate HTTP client must have independent session memory.
            async with Client(
                f"http://127.0.0.1:{port}/mcp",
                mode="legacy",
            ) as second_client:

                independent_result = await second_client.call_tool(
                    "echo",
                    {"text": secret},
                )

                assert not independent_result.is_error   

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

        finally:
            server.should_exit = True
            await server_task
            sock.close()

    asyncio.run(run())