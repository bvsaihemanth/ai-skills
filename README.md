# AI Research & Task Assistant

A compact local research agent built with Qwen3:4B Instruct through Ollama, two real stdio MCP servers, Tavily Search, and a Streamlit interface.

## Architecture

```text
Browser (Streamlit)
       │ request / response
       ▼
Agent (Qwen3:4B via Ollama /api/chat)
       │ discovers schemas, selects tools, runs bounded loop
       ▼
Hook manager ── pre-check → MCP call → post/error log
       │
       ├── MCP client ── stdio ── Filesystem MCP server ── workspace/
       │                              read_file, write_file, list_files
       └── MCP client ── stdio ── Research MCP server ── Tavily Search API
                                              web_search
```

## What MCP is

The Model Context Protocol (MCP) is a standard for connecting an AI host to tools and context provided by separate servers. This project runs both local servers as child processes using stdio: the client sends JSON-RPC messages on a server's standard input and reads responses on standard output. The servers are independent of the Streamlit UI and agent.

## Servers, discovery, and calls

`mcp_servers/filesystem_server.py` exposes `read_file`, `write_file`, and `list_files`; every path is resolved beneath the configured workspace. `mcp_servers/research_server.py` exposes `web_search` and calls the modular Tavily integration. `mcp_client.py` starts both servers, initializes MCP sessions, calls `list_tools()` at runtime, and reads each tool's description and JSON input schema. The agent converts those discovered schemas to Ollama's native tool format; tool names and argument schemas are not copied into the agent.

Qwen chooses tools through Ollama's `/api/chat` tool-calling support. The agent feeds each result back to Qwen and repeats for at most eight turns. Errors from a tool are returned to the model so it can recover or explain the issue.

## Hooks

`HookManager` runs `pre_execution` before each call. It checks required/known arguments and types, and rejects absolute paths or paths that resolve outside the workspace. After a successful MCP response, `post_execution` records the tool and status. Exceptions run the error hook, which records a short error and returns a useful message to the model. The Streamlit page displays this execution history.

## Tavily

`integrations/tavily.py` sends a query to Tavily's Search API and returns only result titles, URLs, and content. The API key is loaded from this folder's `.env`, passed to the research server process, and never returned to the UI or included in logs. The integration is isolated so another search provider can be added separately.

## Setup and run

1. Install Python 3.11 or newer and Ollama. Pull a supported model if needed: `ollama pull qwen3:4b`.
2. Install dependencies: `python -m pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` (or use the existing `.env`) and set `TAVILY_API_KEY`. The other variables have working defaults.
4. Start Ollama: `ollama serve` (if it is not already running).
5. Run the UI from this directory: `python -m streamlit run main.py`.
6. Enter a request such as “Research RAG architectures, find recent information and save a summary.”

Reports are saved under `workspace/reports/`. Filesystem MCP refuses traversal and absolute paths, and the pre-execution hook independently checks file operations before MCP is called.
