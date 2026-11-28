"""
PROJECT NEXUS — Web Search Engine (Tra mạng thời gian thực)
Tìm kiếm DuckDuckGo miễn phí (không cần API key) + trích xuất văn bản sạch,
tối ưu token trước khi đưa vào ngữ cảnh AI.
"""
from __future__ import annotations
import re
import urllib.request
from dataclasses import dataclass
from typing import Optional


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


class WebSearchEngine:
    """Real-time web search & token-efficient page reader for PROJECT NEXUS."""

    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        """Search the web via DuckDuckGo."""
        results: list[SearchResult] = []
        try:
            from ddgs import DDGS
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append(SearchResult(
                        title=r.get("title", ""),
                        url=r.get("href", ""),
                        snippet=r.get("body", ""),
                    ))
        except Exception as e:
            results.append(SearchResult(
                title="SearchError",
                url="",
                snippet=f"Không thể tìm kiếm: {e}",
            ))
        return results

    def fetch_page_text(self, url: str, max_chars: int = 2400) -> str:
        """Fetch a webpage and strip HTML tags to save tokens."""
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            # Strip scripts, styles, and HTML tags
            clean = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.DOTALL | re.IGNORECASE)
            clean = re.sub(r"<[^>]+>", " ", clean)
            clean = re.sub(r"\s+", " ", clean).strip()
            return clean[:max_chars]
        except Exception as e:
            return f"[FetchError: {e}]"

    def format_context(self, query: str, max_results: int = 4) -> str:
        """Return compact, cited web context ready for LLM prompt injection."""
        hits = self.search(query, max_results=max_results)
        if not hits:
            return "[WebSearch: Không có kết quả]"
        lines = [f"[KẾT QUẢ TRA MẠNG CHO: {query}]"]
        for i, h in enumerate(hits, 1):
            lines.append(f"{i}. {h.title}\n   URL: {h.url}\n   Tóm tắt: {h.snippet}")
        return "\n".join(lines)
