"""Live web search (Tavily) and 3-tier hybrid query router (Ollama vs. Tavily)."""

import json
import re

from langchain_core.messages import HumanMessage
from langchain_tavily import TavilySearch

search_tool = TavilySearch(
    max_results=3,
    search_depth="advanced",
    include_answer=True,
)


def live_web_search(query: str) -> str:
    """Query Tavily and format the summary answer plus top 3 snippets into clean text."""
    raw = search_tool.invoke({"query": query})
    if not raw:
        return "SEARCH FAILED: No data returned."
    if isinstance(raw, dict):
        parts = []
        if raw.get("answer"):
            parts.append(f"Summary Answer: {raw['answer']}")
        for item in raw.get("results", [])[:3]:
            title = item.get("title", "")
            content = (item.get("content", "") or "")[:500]
            url = item.get("url", "")
            parts.append(f"- {title} ({url}): {content}")
        return "\n".join(parts) if parts else json.dumps(raw)
    return str(raw)


# Tier 1: Personal memory / identity questions (always stay local).
PERSONAL_QUESTION_PATTERN = re.compile(
    r"\b(who am i|about myself|my favorite|my favourite|where do i live|what is my|what did i|remember my|do you remember)\b",
    re.IGNORECASE,
)

# Tier 2: Explicit real-time, release, or time-sensitive keywords (fast-trigger Tavily).
LIVE_QUERY_PATTERN = re.compile(
    r"\b("
    r"weather|temperature|forecast|humidity|rain|climate|aqi|"
    r"news|headline|headlines|latest|today|tonight|tomorrow|yesterday|"
    r"current|currently|right now|live score|live match|live news|live weather|live update|score|scores|match|won|winner|"
    r"price|prices|stock|stocks|bitcoin|crypto|exchange rate|currency|"
    r"trending|recent|recently|happening|election|"
    r"release|releasing|released|coming out|launch|launching|premiere|upcoming|box office|trailer|"
    r"when will|when does|when is|budget of|net worth|ceo of|president of|prime minister|"
    r"2025|2026|2027"
    r")\b",
    re.IGNORECASE,
)

# Tier 1b: Greetings, coding, and pure conceptual queries (fast-skip Tavily).
DIRECT_ONLY_PATTERN = re.compile(
    r"^\s*(hi|hello|hey|ok|okay|thanks|thank you|good morning|good evening|good night|how are you)\b|"
    r"\b(write a|write code|python|javascript|react|c\+\+|sql|algorithm|debug|fix this|explain|define|summarize)\b",
    re.IGNORECASE,
)


async def should_use_live_search(query: str, router_llm) -> bool:
    """Decide whether a query needs Tavily live web search or direct Ollama inference.

    Tier 1: Fast-skip personal memory, greetings, and coding/explanation queries.
    Tier 2: Fast-trigger explicit live/release/weather/news keywords.
    Tier 3: Ask the lightweight local `router_llm` (SEARCH vs DIRECT) for ambiguous queries.
    """
    if PERSONAL_QUESTION_PATTERN.search(query):
        return False
    if LIVE_QUERY_PATTERN.search(query):
        return True
    if DIRECT_ONLY_PATTERN.search(query) or len(query.strip().split()) <= 2:
        return False

    try:
        router_prompt = (
            "Decide whether the user query requires LIVE WEB SEARCH (Tavily) or DIRECT LLM KNOWLEDGE (Ollama).\n"
            "Use SEARCH for: recent/upcoming events, release dates, movies/shows, live weather, news, sports, prices, current officeholders, or post-2024 facts.\n"
            "Use DIRECT for: general knowledge, science, history, math, coding, creative writing, definitions, or user memory.\n"
            "Examples:\n"
            "- What is the capital of France? -> DIRECT\n"
            "- Write a poem about the ocean -> DIRECT\n"
            "- Who directed Dune Messiah? -> SEARCH\n"
            "- When will Doomsday release? -> SEARCH\n"
            f"Query: {query}\n"
            "Reply with ONLY SEARCH or DIRECT:"
        )
        decision = await router_llm.ainvoke([HumanMessage(content=router_prompt)])
        return "SEARCH" in str(decision.content).upper()
    except Exception:
        return False
