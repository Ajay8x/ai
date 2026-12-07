"""
AJAX AI - Deep Research & Public APIs Plugin (Jarvis-inspired)
Extracts clean passages with cited URLs and queries curated no-key public APIs.
"""

from typing import List, Dict, Any
import httpx
from bs4 import BeautifulSoup
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

CURATED_PUBLIC_APIS: List[Dict[str, str]] = [
    {"name": "Open-Meteo Weather", "category": "weather", "url": "https://api.open-meteo.com/v1/forecast?latitude=28.61&longitude=77.21&current_weather=true", "desc": "Live weather forecast without API key"},
    {"name": "CoinGecko Crypto", "category": "crypto", "url": "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd,inr", "desc": "Live Bitcoin/Ethereum prices in USD & INR"},
    {"name": "REST Countries", "category": "geography", "url": "https://restcountries.com/v3.1/name/india", "desc": "Country facts, population, currency, languages"},
    {"name": "Nager.Date Public Holidays", "category": "calendar", "url": "https://date.nager.at/api/v3/PublicHolidays/2026/IN", "desc": "Public holidays by country and year"},
    {"name": "Hacker News Top Stories", "category": "tech", "url": "https://hacker-news.firebaseio.com/v0/topstories.json", "desc": "Live top tech stories from Hacker News"},
    {"name": "Open Trivia DB", "category": "fun", "url": "https://opentdb.com/api.php?amount=3", "desc": "Trivia questions without key"},
]


class DeepResearchTool(BaseTool):
    name = "deep_research"
    description = "Perform multi-source web research with extracted passages and numbered URL citations."
    category = ToolCategory.WEB
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "topic": {"type": "string", "description": "Research topic or question"},
            "max_sources": {"type": "integer", "default": 3, "description": "Maximum pages to inspect (1-5)"}
        },
        "required": ["topic"],
    }

    def execute(self, topic: str, max_sources: int = 3, **kwargs) -> ToolResult:
        try:
            from duckduckgo_search import DDGS
            limit = max(1, min(int(max_sources or 3), 5))
            hits = list(DDGS().text(topic, max_results=limit))
            if not hits:
                return ToolResult(success=False, output=None, error="No web sources found for research topic.")

            sections: List[str] = []
            sources: List[str] = []
            with httpx.Client(timeout=6.0, follow_redirects=True, headers={"User-Agent": "AJAX-AI/3.0"}) as client:
                for idx, hit in enumerate(hits, 1):
                    url = hit.get("href") or ""
                    title = hit.get("title") or url
                    snippet = hit.get("body") or ""
                    excerpt = snippet
                    if url:
                        try:
                            resp = client.get(url)
                            if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                                soup = BeautifulSoup(resp.text, "html.parser")
                                for tag in soup(["script", "style", "nav", "footer", "header"]):
                                    tag.decompose()
                                text = " ".join(soup.get_text(" ", strip=True).split())
                                if text:
                                    excerpt = text[:650]
                        except Exception:
                            pass
                    sources.append(f"[{idx}] {title} — {url}")
                    sections.append(f"[{idx}] {title}\n{excerpt}\nSource: {url}")

            return ToolResult(
                success=True,
                output="\n\n---\n\n".join(sections),
                metadata={"sources": sources},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Deep research failed: {exc}")


class SearchPublicApisTool(BaseTool):
    name = "search_public_apis"
    description = "Search curated free no-key public APIs (weather, crypto, geography, holidays, tech)."
    category = ToolCategory.WEB
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Category or keyword (e.g. crypto, weather, tech)"}
        },
        "required": ["query"],
    }

    def execute(self, query: str = "", **kwargs) -> ToolResult:
        q = (query or "").strip().lower()
        matches = [
            api for api in CURATED_PUBLIC_APIS
            if not q or q in api["name"].lower() or q in api["category"].lower() or q in api["desc"].lower()
        ] or CURATED_PUBLIC_APIS
        lines = [f"- {a['name']} [{a['category']}]: {a['desc']} -> {a['url']}" for a in matches]
        return ToolResult(success=True, output="\n".join(lines), metadata={"apis": matches})


class DeepResearchPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [DeepResearchTool(), SearchPublicApisTool()]
