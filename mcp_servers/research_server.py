"""Research MCP server exposing Tavily search over stdio."""
from mcp.server.fastmcp import FastMCP
from integrations.tavily import search

mcp = FastMCP("web-research")

@mcp.tool()
def web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Search the web with Tavily; returns result titles, URLs, and content."""
    return search(query, max_results)

if __name__ == "__main__":
    mcp.run(transport="stdio")
