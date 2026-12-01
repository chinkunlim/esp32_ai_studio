"""Tests for the MCP server (in-process client: no network, no subprocess)."""

from __future__ import annotations

import asyncio
import unittest

from mcp import Client

from esp32_ai_studio.config.settings import AppConfig
from esp32_ai_studio.entrypoints.mcp_server import build_mcp_server


class McpTest(unittest.TestCase):
    """The MCP tools that AI agents call."""

    def test_greet_tool(self) -> None:
        """Agents see the `greet` tool and get the same greeting as the HTTP API."""

        async def call() -> tuple[list[str], object]:
            """List the tools and call `greet`.

            Returns:
                Tool names and the structured result.
            """
            async with Client(build_mcp_server(AppConfig(app_env="test"))) as client:
                names = [tool.name for tool in (await client.list_tools()).tools]
                result = await client.call_tool("greet", {"user_name": "Ann"})
                return names, result.structured_content

        names, result = asyncio.run(call())
        self.assertIn("greet", names)
        self.assertEqual(result, {"result": "Hello, Ann!"})


if __name__ == "__main__":
    unittest.main()
