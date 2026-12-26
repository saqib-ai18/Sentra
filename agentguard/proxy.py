import json
import os
from contextlib import asynccontextmanager
from weakref import WeakKeyDictionary

from mcp import Client
from mcp.server.lowlevel import Server
from mcp.types import (
    CallToolResult,
    TextContent,
)

from agentguard.detector import detect_sensitive_data
from agentguard.memory import SessionMemory
from agentguard.policy import apply_policy


MAX_PROXY_MESSAGE_BYTES = 1_000_000


def serialize_data(data):
    serialized = json.dumps(data, ensure_ascii=False, default=str)

    if len(serialized.encode("utf-8")) > MAX_PROXY_MESSAGE_BYTES:
        raise ValueError("Message exceeds maximum size")

    return serialized


def create_proxy_server(upstream_url):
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
                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked this call: previously detected sensitive data."
                        )
                    ],
                )

            argument_policy = apply_policy(
                serialized_arguments,
                "block",
            )

            if not argument_policy["allowed"]:
                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked this call: sensitive data detected in tool arguments."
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
                for values in findings.values():
                    for secret in values:
                        memory.remember(secret)

                return CallToolResult(
                    isError=True,
                    content=[
                        TextContent(
                            type="text",
                            text="Sentra blocked the upstream result: sensitive data detected."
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
                        text="Sentra rejected the request because its contents were invalid or exceeded size limits."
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

    server = create_proxy_server(upstream_url)

    return server.streamable_http_app(
        streamable_http_path="/mcp",
    )
