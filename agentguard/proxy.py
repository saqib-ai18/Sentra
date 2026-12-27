import json
import os
from contextlib import asynccontextmanager
from weakref import WeakKeyDictionary

from mcp import Client, server
from mcp.server.lowlevel import Server
from mcp.types import CallToolResult, TextContent
from mcp.server.transport_security import TransportSecuritySettings

from agentguard.audit import AuditLogger
from agentguard.detector import detect_sensitive_data
from agentguard.memory import SessionMemory
from agentguard.policy import apply_policy


MAX_PROXY_MESSAGE_BYTES = 1_000_000


def serialize_data(data):
    serialized = json.dumps(data, ensure_ascii=False, default=str)

    if len(serialized.encode("utf-8")) > MAX_PROXY_MESSAGE_BYTES:
        raise ValueError("Message exceeds maximum size")

    return serialized


def record_audit_event(audit_logger, event_type, tool_name, category=None):
    if audit_logger is None:
        return

    try:
        audit_logger.log_event(
            event_type=event_type,
            tool_name=tool_name,
            outcome="blocked",
            category=category,
        )
    except Exception:
        # Audit failures must not change security enforcement.
        pass


def create_proxy_server(upstream_url, audit_logger=None):
    if not isinstance(upstream_url, str) or not upstream_url.strip():
        raise ValueError("A valid upstream MCP URL is required")

    sessions = WeakKeyDictionary()

    @asynccontextmanager
    async def lifespan(server):
        async with Client(upstream_url) as upstream:
            yield {"upstream": upstream}

    async def list_tools(ctx, params):
        upstream = ctx.lifespan_context["upstream"]
        return await upstream.list_tools()

    async def call_tool(ctx, params):
        upstream = ctx.lifespan_context["upstream"]

        try:
            connection = ctx.session._connection
            memory = sessions.get(connection)

            if memory is None:
                memory = SessionMemory()
                sessions[connection] = memory

            arguments = params.arguments or {}
            serialized_arguments = serialize_data(arguments)

            # Inspect arguments before forwarding them.
            if memory.contains(serialized_arguments):
                record_audit_event(
                    audit_logger,
                    "remembered_secret_blocked",
                    params.name,
                )

                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked this call: previously detected sensitive data.",
                        )
                    ],
                )

            argument_policy = apply_policy(
                serialized_arguments,
                "block",
            )

            if not argument_policy["allowed"]:
                findings = detect_sensitive_data(serialized_arguments)

                for category, values in findings.items():
                    if values:
                        record_audit_event(
                            audit_logger,
                            "sensitive_arguments_blocked",
                            params.name,
                            category,
                        )

                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked this call: sensitive data detected in tool arguments.",
                        )
                    ],
                )

            # Forward the call to the upstream MCP server.
            result = await upstream.call_tool(
                params.name,
                arguments,
            )

            # Inspect the complete structured result.
            serialized_result = result.model_dump_json(by_alias=True)

            if len(serialized_result.encode("utf-8")) > MAX_PROXY_MESSAGE_BYTES:
                raise ValueError("Upstream result exceeds maximum size")

            findings = detect_sensitive_data(serialized_result)
            

            if any(findings.values()):
                # Record all detected categories before attempting memory storage.
                for category, values in findings.items():
                    if values:
                        record_audit_event(
                            audit_logger,
                            "sensitive_result_blocked",
                            params.name,
                            category,
                        )

                # Remember detected secrets when session memory permits.
                try:
                    for values in findings.values():
                        for secret in values:
                            memory.remember(secret)
                except RuntimeError:
                    # The result remains blocked even if memory storage fails.
                    pass

                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked the upstream result: sensitive data detected.",
                        )
                    ],
                )

            # Preserve the original MCP response.
            return result

        except (TypeError, ValueError):
            return CallToolResult(
                isError=True,
                content=[
                    TextContent(
                        type="text",
                        text="Sentra rejected the request because its contents were invalid or exceeded size limits.",
                    )
                ],
            )

    return Server(
        "Sentra Security Gateway",
        version="0.1.0",
        lifespan=lifespan,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )


def create_app():
    upstream_url = os.getenv("UPSTREAM_MCP_URL")

    if not upstream_url:
        raise RuntimeError("UPSTREAM_MCP_URL environment variable is required")

    db_path = os.getenv("SENTRA_DB_PATH", "sentra.db")
    audit_logger = AuditLogger(db_path)

    server = create_proxy_server(upstream_url, audit_logger)

    transport_security = TransportSecuritySettings(
    allowed_hosts=["sentra-kr6u.onrender.com"],
    )

    return server.streamable_http_app(
        streamable_http_path="/mcp",
        transport_security=transport_security,
    )
