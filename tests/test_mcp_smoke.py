import asyncio

from mcp import Client
from mcp.server import MCPServer


def test_mcp_client_can_discover_and_call_tool():

    async def run_test():
        server = MCPServer("Sentra Test Server")

        @server.tool()
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

        async with Client(server) as client:

            tools = await client.list_tools()

            assert any(tool.name == "add" for tool in tools.tools)

            result = await client.call_tool(
                "add",
                {"a": 10, "b": 20}
            )

            assert not result.is_error
            assert any(
                item.text == "30"
                for item in result.content
                if hasattr(item, "text")
            )

    asyncio.run(run_test())