"""Discover and call tools from two local MCP servers via stdio."""
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from config import PROJECT_DIR, MCP_SERVER_DIR, TAVILY_API_KEY

class MCPToolClient:
    def __init__(self):
        self.stack = AsyncExitStack()
        self.sessions = {}
        self.tools = {}

    async def __aenter__(self):
        server_env = {"PYTHONPATH": str(PROJECT_DIR), "PYTHONUNBUFFERED": "1"}
        if TAVILY_API_KEY:
            server_env["TAVILY_API_KEY"] = TAVILY_API_KEY
        for server, filename in (("filesystem", "filesystem_server.py"), ("research", "research_server.py")):
            params = StdioServerParameters(command=sys.executable,
                args=[str(MCP_SERVER_DIR / filename)], env=server_env)
            read, write = await self.stack.enter_async_context(stdio_client(params))
            session = await self.stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self.sessions[server] = session
            result = await session.list_tools()
            for tool in result.tools:
                if tool.name in self.tools:
                    raise RuntimeError(f"Duplicate MCP tool name: {tool.name}")
                schema = tool.inputSchema
                if hasattr(schema, "model_dump"):
                    schema = schema.model_dump(by_alias=True, exclude_none=True)
                self.tools[tool.name] = {"server": server, "description": tool.description or "",
                                         "schema": schema}
        return self

    async def __aexit__(self, *exc):
        await self.stack.aclose()

    async def call(self, name: str, arguments: dict):
        if name not in self.tools:
            raise ValueError(f"Unknown MCP tool: {name}")
        result = await self.sessions[self.tools[name]["server"]].call_tool(name, arguments)
        if result.isError:
            message = "\n".join(getattr(item, "text", "") for item in result.content)
            raise RuntimeError(message or f"MCP tool {name} returned an error.")
        chunks = []
        for item in result.content:
            if hasattr(item, "text"):
                chunks.append(item.text)
            else:
                chunks.append(str(item))
        return "\n".join(chunks)
