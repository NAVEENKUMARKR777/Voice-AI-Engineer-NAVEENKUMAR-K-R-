"""
Real-Time Insight Detection Module

Rule-based extraction of financial signals (revenue, guidance, risk, outlook)
with optional Gemini for rolling summaries when GOOGLE_API_KEY is set.
"""

import os
import warnings
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from src.transcription.transcriber import TranscriptChunk


class InsightType(Enum):
    """Types of financial insights to detect."""

    REVENUE = "revenue"
    GUIDANCE = "guidance"
    RISK = "risk"
    OUTLOOK = "outlook"
    GROWTH = "growth"
    MARGIN = "margin"
    MARKET_SHARE = "market_share"
    COMPETITION = "competition"
    REGULATION = "regulation"
    OTHER = "other"


class Sentiment(Enum):
    """Sentiment classification for insights."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


@dataclass
class Insight:
    """Represents a detected insight."""

    type: InsightType
    text: str
    confidence: float = 1.0
    sentiment: Sentiment = Sentiment.NEUTRAL
    source_text: str = ""
    timestamp: float = 0.0


@dataclass
class InsightResult:
    """Result of insight detection for a transcript chunk."""

    chunk: TranscriptChunk
    insights: List[Insight] = field(default_factory=list)
    rolling_summary: str = ""
    metrics: dict = field(default_factory=dict)


# Keywords/phrases for rule-based detection (Indian concall context)
_REVENUE_PATTERNS = re.compile(
    r"\b(revenue|revenues|top ?line|sales|crore|crores|cr\b|inr|rs\.?|rupees?|"
    r"quarterly|q[1-4]|yoy|y-o-y|year[- ]over[- ]year|turnover)\b",
    re.I,
)
_GUIDANCE_PATTERNS = re.compile(
    r"\b(guidance|outlook|expect|expected|forecast|projection|target|"
    r"we expect|we believe|we see|forward|looking ahead|next quarter|fy)\b",
    re.I,
)
_RISK_PATTERNS = re.compile(
    r"\b(risk|risks|challenge|challenges|headwind|headwinds|uncertainty|"
    r"concern|concerns|pressure|volatility|slowdown|downturn|caution)\b",
    re.I,
)
_GROWTH_PATTERNS = re.compile(
    r"\b(growth|grew|growing|expand|expansion|increase|increased|"
    r"percent|%|bps|basis points|improvement|strong|momentum)\b",
    re.I,
)
_MARGIN_PATTERNS = re.compile(
    r"\b(margin|margins|ebitda|operating margin|gross margin|net margin|"
    r"profit|profits|earnings|eps|opex|capex)\b",
    re.I,
)
_MARKET_PATTERNS = re.compile(
    r"\b(market share|market share gains|competition|competitor|competitive|"
    r"industry|sector|demand|supply)\b",
    re.I,
)
_REGULATION_PATTERNS = re.compile(
    r"\b(regulation|regulatory|compliance|sebi|rbi|government|policy)\b",
    re.I,
)
_NEGATIVE_SENTIMENT = re.compile(
    r"\b(decline|declined|down|lower|weak|miss|missed|below|drop|fall|loss|negative)\b",
    re.I,
)
_POSITIVE_SENTIMENT = re.compile(
    r"\b(beat|above|strong|improve|improved|gain|growth|higher|positive|robust)\b",
    re.I,
)


def _sentiment(text: str) -> Sentiment:
    if _NEGATIVE_SENTIMENT.search(text) and not _POSITIVE_SENTIMENT.search(text):
        return Sentiment.NEGATIVE
    if _POSITIVE_SENTIMENT.search(text):
        return Sentiment.POSITIVE
    return Sentiment.NEUTRAL


def _extract_snippet(text: str, match_start: int, window: int = 80) -> str:
    start = max(0, match_start - window // 2)
    end = min(len(text), start + window)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


class InsightDetector:
    """
    Real-time insight detection from transcript chunks.

    Uses rule-based keyword extraction always; optionally uses Gemini
    for rolling summaries when GOOGLE_API_KEY is set.
    """

    def __init__(self, use_llm: bool = True):
        self.use_llm = use_llm and bool(os.getenv("GOOGLE_API_KEY"))
        self.conversation_history: List[TranscriptChunk] = []
        self.all_insights: List[Insight] = []
        self.current_summary: str = ""
        self._gemini_model = None
        if self.use_llm:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", category=FutureWarning)
                    import google.genai as genai
                client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
                model_name = os.getenv("LLM_MODEL", "gemini-3-flash")
                self._gemini_client = client
                self._model_name = model_name
            except Exception:
                self.use_llm = False

    async def analyze(self, chunk: TranscriptChunk) -> InsightResult:
        """Analyze a transcript chunk and extract insights."""
        self.conversation_history.append(chunk)
        insights = self._extract_insights_rule_based(chunk)
        self.all_insights.extend(insights)

        if self.use_llm and self._gemini_client:
            self.current_summary = await self._update_summary_llm(chunk)
        else:
            self.current_summary = self._update_summary_rules(chunk)

        metrics = self._extract_metrics(chunk.text)

        return InsightResult(
            chunk=chunk,
            insights=insights,
            rolling_summary=self.current_summary,
            metrics=metrics,
        )

    def _extract_insights_rule_based(self, chunk: TranscriptChunk) -> List[Insight]:
        """Rule-based detection of financial signals."""
        text = chunk.text
        if not text or len(text) < 10:
            return []

        results: List[Insight] = []
        seen: set = set()

        def add(type_: InsightType, m, snippet: str):
            key = (type_.value, snippet[:60])
            if key in seen:
                return
            seen.add(key)
            results.append(
                Insight(
                    type=type_,
                    text=snippet,
                    confidence=0.85,
                    sentiment=_sentiment(snippet),
                    source_text=text[:200],
                    timestamp=chunk.start_time,
                )
            )

        for m in _REVENUE_PATTERNS.finditer(text):
            add(InsightType.REVENUE, m, _extract_snippet(text, m.start()))
        for m in _GUIDANCE_PATTERNS.finditer(text):
            add(InsightType.GUIDANCE, m, _extract_snippet(text, m.start()))
        for m in _RISK_PATTERNS.finditer(text):
            add(InsightType.RISK, m, _extract_snippet(text, m.start()))
        for m in _GROWTH_PATTERNS.finditer(text):
            add(InsightType.GROWTH, m, _extract_snippet(text, m.start()))
        for m in _MARGIN_PATTERNS.finditer(text):
            add(InsightType.MARGIN, m, _extract_snippet(text, m.start()))
        for m in _MARKET_PATTERNS.finditer(text):
            add(InsightType.MARKET_SHARE, m, _extract_snippet(text, m.start()))
        for m in _REGULATION_PATTERNS.finditer(text):
            add(InsightType.REGULATION, m, _extract_snippet(text, m.start()))

        return results

    def _update_summary_rules(self, chunk: TranscriptChunk) -> str:
        """Build a rolling summary from recent chunks (no LLM)."""
        recent = self.conversation_history[-5:]  # last 5 chunks
        parts = [c.text.strip() for c in recent if c.text.strip()]
        if not parts:
            return self.current_summary
        combined = " ".join(parts)
        if len(combined) > 500:
            combined = combined[-500:] + "..."
        return combined

    async def _update_summary_llm(self, chunk: TranscriptChunk) -> str:
        """Use Gemini 3 to produce a concise rolling summary."""
        if not self._gemini_client:
            return self._update_summary_rules(chunk)

        recent = self.conversation_history[-5:]
        context = "\n".join(
            f"[{c.start_time:.0f}s] {c.text}" for c in recent if c.text.strip()
        )
        prompt = f"""You are summarizing an Indian earnings/conference call in real time.
Recent transcript chunks:

{context}

In 2-4 sentences, summarize the key points so far: revenue/metrics mentioned, guidance or outlook, risks, and tone. Be concise."""

        import asyncio

        def _generate() -> str:
            try:
                resp = self._gemini_client.models.generate_content(
                    model=self._model_name,
                    contents=prompt,
                )
                if resp and hasattr(resp, 'text') and resp.text:
                    return resp.text.strip()
                elif resp and hasattr(resp, 'candidates') and resp.candidates:
                    return resp.candidates[0].content.parts[0].text.strip()
                return ""
            except Exception:
                return ""

        try:
            loop = asyncio.get_event_loop()
            text = await loop.run_in_executor(None, _generate)
            if text:
                return text
        except Exception:
            pass
        return self._update_summary_rules(chunk)

    def _extract_metrics(self, text: str) -> dict:
        """Extract numeric metrics (e.g. percentages) from text."""
        metrics = {}
        # e.g. "15%", "15 percent", "500 crores"
        pct = re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)", text, re.I)
        if pct:
            metrics["percentages"] = [float(x) for x in pct]
        crores = re.findall(r"(\d+(?:\.\d+)?)\s*(?:crore|crores|\bcr\b)", text, re.I)
        if crores:
            metrics["crores"] = [float(x) for x in crores]
        return metrics

    def get_final_summary(self) -> str:
        """Final summary of the entire call (use rolling summary at end)."""
        return self.current_summary or "No transcript content to summarize."

    def get_key_insights(self) -> List[Insight]:
        """Return all insights detected so far."""
        return self.all_insights
