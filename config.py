"""Project settings loaded from the project-local .env file."""
from pathlib import Path
import os
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b-instruct")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
WORKSPACE_DIR = Path(os.getenv("WORKSPACE_DIR", "./workspace"))
if not WORKSPACE_DIR.is_absolute():
    WORKSPACE_DIR = (PROJECT_DIR / WORKSPACE_DIR).resolve()
REPORTS_DIR = WORKSPACE_DIR / "reports"
MCP_SERVER_DIR = PROJECT_DIR / "mcp_servers"
