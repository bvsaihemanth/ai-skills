"""Qwen tool-calling loop over dynamically discovered MCP tools."""
import json
import re
import urllib.error
import urllib.request
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, WORKSPACE_DIR
from hooks.hook_manager import HookManager
from mcp_client import MCPToolClient

MAX_ITERATIONS = 8

def _ollama_chat(messages: list[dict], tools: list[dict], num_predict: int = 768) -> dict:
    payload = {"model": OLLAMA_MODEL, "messages": messages, "tools": tools,
               "stream": False, "think": False,
               "options": {"num_predict": num_predict, "num_ctx": 8192}}
    req = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/chat", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Ollama returned HTTP {exc.code}. Check that the model is available.") from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("Could not reach Ollama at the configured URL.") from None

def _ollama_schema(name: str, description: str, schema: dict) -> dict:
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": schema or {"type": "object", "properties": {}}}}

def _arguments(call: dict) -> tuple[str, dict]:
    function = call.get("function", {})
    name = function.get("name", "")
    args = function.get("arguments", {})
    if isinstance(args, str):
        args = json.loads(args)
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    return name, args

async def run_research(request: str, history: list[dict] | None = None) -> dict:
    if not request.strip():
        raise ValueError("Enter a research request first.")
    history = history if history is not None else []
    save_requested = bool(re.search(r"\b(save|write|report|file)\b", request, re.I))
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    async with MCPToolClient() as client:
        hooks = HookManager(WORKSPACE_DIR, history)
        # Tool schemas come only from MCP discovery. Save requests are written after synthesis.
        available = {name: spec for name, spec in client.tools.items()
                     if not (save_requested and name == "write_file")}
        definitions = [_ollama_schema(name, spec["description"], spec["schema"])
                       for name, spec in available.items()]
        system = ("You are a careful research assistant. Use web_search for research questions, "
                  "then summarize the returned titles, URLs, and evidence. Use only discovered tools. "
                  "Do not invent facts or emit tool-call syntax as prose. Keep the answer concise.")
        messages = [{"role": "system", "content": system}, {"role": "user", "content": request}]
        last_text = ""
        for _ in range(MAX_ITERATIONS):
            response = _ollama_chat(messages, definitions)
            message = response.get("message", {})
            messages.append(message)
            last_text = message.get("content", "") or last_text
            calls = message.get("tool_calls") or []
            if not calls:
                break
            for call in calls:
                try:
                    name, args = _arguments(call)
                except (ValueError, json.JSONDecodeError) as exc:
                    name = call.get("function", {}).get("name", "unknown")
                    result_text = hooks.error(name, exc)
                    messages.append({"role": "tool", "name": name, "content": result_text})
                    continue
                try:
                    spec = available.get(name)
                    if spec is None:
                        raise ValueError(f"Unknown or unavailable MCP tool: {name}")
                    hooks.pre_execution(name, args, spec["schema"])
                    result_text = await client.call(name, args)
                    hooks.post_execution(name)
                except Exception as exc:
                    result_text = hooks.error(name or "unknown", exc)
                messages.append({"role": "tool", "name": name, "content": result_text})
        else:
            messages.append({"role": "user", "content": "Provide the best concise final response from the work completed so far."})
            final = _ollama_chat(messages, [], num_predict=700)
            last_text = final.get("message", {}).get("content", "") or last_text

        saved_path = None
        if save_requested:
            # Ask Qwen for the finished report, then pass it through filesystem MCP and hooks.
            summary_prompt = ("Using only the research results in this conversation, write a concise Markdown "
                             "report with key findings and source URLs. Do not write code or tool-call syntax. "
                             "If source URLs are present, cite them. Avoid unsupported claims.")
            summary = _ollama_chat(messages + [{"role": "user", "content": summary_prompt}],
                                   [], num_predict=1000)
            report = summary.get("message", {}).get("content", "").strip() or last_text.strip()
            if report.startswith("write_file("):
                report = last_text.strip() or "Research completed; no report text was returned by the model."
            write_args = {"path": "reports/research-summary.md", "content": report}
            write_spec = client.tools["write_file"]
            try:
                hooks.pre_execution("write_file", write_args, write_spec["schema"])
                await client.call("write_file", write_args)
                hooks.post_execution("write_file")
                saved_path = write_args["path"]
                last_text = report
            except Exception as exc:
                hooks.error("write_file", exc)
                raise RuntimeError("The research report could not be saved through the filesystem MCP server.") from exc

        answer = last_text.strip()
        if saved_path:
            answer = (answer + "\n\nSaved report: `" + saved_path + "`").strip()
        return {"answer": answer, "history": history,
                "tools": list(client.tools), "servers": ["filesystem", "research"]}
