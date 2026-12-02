"""Filesystem MCP server, confined to WORKSPACE_DIR."""
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from config import WORKSPACE_DIR

WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
mcp = FastMCP("workspace-filesystem")

def safe_path(path: str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        raise ValueError("Use a relative path inside the workspace.")
    resolved = (WORKSPACE_DIR / candidate).resolve()
    try:
        resolved.relative_to(WORKSPACE_DIR.resolve())
    except ValueError:
        raise ValueError("Access denied: path must stay inside the workspace.") from None
    return resolved

@mcp.tool()
def read_file(path: str) -> str:
    """Read a UTF-8 text file by workspace-relative path."""
    target = safe_path(path)
    if not target.is_file():
        raise FileNotFoundError(f"File not found in workspace: {path}")
    return target.read_text(encoding="utf-8")

@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Write UTF-8 text to a workspace-relative path, creating directories."""
    target = safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Saved {path} ({len(content)} characters)."

@mcp.tool()
def list_files(path: str = ".") -> list[str]:
    """List files recursively under a workspace-relative directory."""
    target = safe_path(path)
    if not target.is_dir():
        raise NotADirectoryError(f"Directory not found in workspace: {path}")
    return [p.relative_to(WORKSPACE_DIR).as_posix() for p in sorted(target.rglob("*")) if p.is_file()]

if __name__ == "__main__":
    mcp.run(transport="stdio")
