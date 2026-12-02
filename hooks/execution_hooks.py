"""Pre, post, and error hooks used around every MCP tool call."""
from datetime import datetime, timezone
from pathlib import Path
import json
import logging

logger = logging.getLogger("agent.tools")

class ToolHooks:
    def __init__(self, workspace: Path, history: list[dict]):
        self.workspace = workspace.resolve()
        self.history = history

    def pre_execution(self, name: str, args: dict, schema: dict) -> None:
        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be an object.")
        props = schema.get("properties", {})
        required = schema.get("required", [])
        missing = [key for key in required if key not in args]
        unknown = [key for key in args if key not in props]
        if missing or unknown:
            raise ValueError(f"Invalid arguments for {name}; missing={missing}, unknown={unknown}.")
        for key, value in args.items():
            expected = props.get(key, {}).get("type")
            if expected == "string" and not isinstance(value, str):
                raise ValueError(f"Argument {key} must be text.")
            if expected == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
                raise ValueError(f"Argument {key} must be an integer.")
        if name in {"read_file", "write_file", "list_files"}:
            path = args.get("path", ".")
            if not isinstance(path, str) or Path(path).is_absolute():
                raise PermissionError("Blocked unauthorized file path.")
            resolved = (self.workspace / path).resolve()
            try:
                resolved.relative_to(self.workspace)
            except ValueError:
                raise PermissionError("Blocked unauthorized file path outside the workspace.") from None

    def _record(self, name: str, status: str, detail: str = "") -> None:
        event = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "tool": name, "status": status, "detail": detail[:300]}
        self.history.append(event)
        logger.info("Tool %s: %s", name, status)

    def post_execution(self, name: str) -> None:
        self._record(name, "success")

    def error(self, name: str, exc: Exception) -> str:
        self._record(name, "error", f"{type(exc).__name__}: {exc}")
        return f"Tool {name} failed: {exc}"
