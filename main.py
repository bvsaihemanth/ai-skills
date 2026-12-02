"""Streamlit UI for the MCP research assistant."""
import asyncio
import logging
import urllib.error
import urllib.request
import streamlit as st
from agent import run_research
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, WORKSPACE_DIR
from mcp_client import MCPToolClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
st.set_page_config(page_title="AI Research Assistant", page_icon="🔎", layout="centered")
st.title("AI Research & Task Assistant")
st.caption(f"Qwen model: {OLLAMA_MODEL} · MCP over local stdio")

def ollama_status():
    try:
        with urllib.request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=2) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False

col1, col2 = st.columns(2)
col1.metric("Ollama", "Connected" if ollama_status() else "Unavailable")
if st.button("Check MCP servers"):
    try:
        state = asyncio.run(_probe())
        st.session_state["mcp_state"] = state
    except Exception as exc:
        st.session_state["mcp_state"] = f"Unavailable: {exc}"
col2.metric("MCP servers", st.session_state.get("mcp_state", "Not checked"))

async def _probe():
    async with MCPToolClient() as client:
        return f"Connected · {len(client.tools)} tools discovered"

request = st.text_area("What should I research?", height=120,
    placeholder="Research RAG architectures, find recent information and save a summary.")
if st.button("Run Research", type="primary", use_container_width=True):
    if not request.strip():
        st.warning("Enter a research request first.")
    else:
        history = []
        with st.spinner("Researching with Qwen and MCP tools…"):
            try:
                result = asyncio.run(run_research(request, history))
                st.session_state["answer"] = result["answer"]
                st.session_state["history"] = result["history"]
                st.session_state["mcp_state"] = f"Connected · {len(result['tools'])} tools discovered"
            except Exception as exc:
                st.error(str(exc))

if st.session_state.get("answer"):
    st.subheader("Agent response")
    st.markdown(st.session_state["answer"])
    st.subheader("Tool execution history")
    events = st.session_state.get("history", [])
    if events:
        st.dataframe(events, use_container_width=True, hide_index=True)
    else:
        st.info("No tools were executed.")
    st.subheader("Research reports")
    reports = WORKSPACE_DIR / "reports"
    saved = sorted(reports.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True) if reports.exists() else []
    if saved:
        selected = saved[0]
        st.caption(f"Latest report: {selected.relative_to(WORKSPACE_DIR).as_posix()}")
        st.download_button("Download report", selected.read_bytes(), file_name=selected.name, mime="text/markdown")
        with st.expander("View report"):
            st.markdown(selected.read_text(encoding="utf-8"))
