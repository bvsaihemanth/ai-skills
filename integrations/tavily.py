"""Small Tavily REST client; API credentials are never included in errors."""
import json
import urllib.error
import urllib.request
from config import TAVILY_API_KEY

class TavilyError(RuntimeError):
    pass

def search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    if not TAVILY_API_KEY:
        raise TavilyError("TAVILY_API_KEY is missing. Add it to the project .env file.")
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")
    body = json.dumps({"api_key": TAVILY_API_KEY, "query": query.strip(),
                       "max_results": max(1, min(int(max_results), 10)),
                       "search_depth": "basic", "include_answer": False}).encode()
    req = urllib.request.Request("https://api.tavily.com/search", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise TavilyError(f"Tavily search failed (HTTP {exc.code}). Check the key and try again.") from None
    except (urllib.error.URLError, TimeoutError):
        raise TavilyError("Could not reach Tavily. Check the network connection and try again.") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise TavilyError("Tavily returned an unreadable response.") from None
    return [{"title": str(x.get("title", "")), "url": str(x.get("url", "")),
             "content": str(x.get("content", ""))}
            for x in data.get("results", [])]
