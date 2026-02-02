"""
Streaming Output Module

Implement your output streaming mechanism here.

Requirements:
- Stream results in real-time as they are generated
- Support at least one of: console, SSE, or WebSocket
"""

from abc import ABC, abstractmethod
from typing import Optional

from src.insights.detector import InsightResult, InsightType, Sentiment
from src.transcription.transcriber import TranscriptChunk


def _insight_type_style(insight_type: InsightType) -> str:
    """Return Rich style for insight type."""
    styles = {
        InsightType.REVENUE: "bold green",
        InsightType.GROWTH: "green",
        InsightType.GUIDANCE: "cyan",
        InsightType.OUTLOOK: "cyan",
        InsightType.RISK: "bold red",
        InsightType.MARGIN: "blue",
        InsightType.MARKET_SHARE: "magenta",
        InsightType.REGULATION: "yellow",
        InsightType.COMPETITION: "yellow",
    }
    return styles.get(insight_type, "dim")


def _sentiment_style(sentiment: Sentiment) -> str:
    """Return Rich style for sentiment."""
    return {"positive": "green", "negative": "red", "neutral": "dim"}.get(
        sentiment.value, "dim"
    )


class BaseStreamer(ABC):
    """Abstract base class for streaming output."""

    @abstractmethod
    async def stream(
        self,
        chunk: TranscriptChunk,
        insights: Optional[InsightResult] = None,
    ) -> None:
        """Stream a transcript chunk and its insights."""
        pass

    @abstractmethod
    async def stream_summary(self, summary: str) -> None:
        """Stream a summary update."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Clean up resources."""
        pass


class ConsoleStreamer(BaseStreamer):
    """
    Stream output to console with Rich formatting: panels, colors, progress.
    """

    def __init__(self, use_rich: bool = True):
        self.use_rich = use_rich
        self._chunk_count = 0
        self._console = None
        if use_rich:
            try:
                from rich.console import Console
                from rich.panel import Panel
                from rich.rule import Rule
                from rich.text import Text
                from rich.table import Table
                self._console = Console()
            except Exception:
                self.use_rich = False

    def _format_time(self, seconds: float) -> str:
        """Format seconds as MM:SS."""
        m = int(seconds) // 60
        s = int(seconds) % 60
        return f"{m:02d}:{s:02d}"

    async def stream(
        self,
        chunk: TranscriptChunk,
        insights: Optional[InsightResult] = None,
    ) -> None:
        """Stream transcript and insights to console with Rich formatting."""
        self._chunk_count += 1

        if self.use_rich and self._console:
            await self._stream_rich(chunk, insights)
        else:
            await self._stream_plain(chunk, insights)

    async def _stream_plain(
        self,
        chunk: TranscriptChunk,
        insights: Optional[InsightResult] = None,
    ) -> None:
        """Fallback plain text output (no Rich)."""
        sep = "-" * 50
        ts = f"[{chunk.start_time:.0f}s - {chunk.end_time:.0f}s]"
        print(f"\n{sep}\n{ts} Transcript:\n\"{chunk.text}\"")
        if insights:
            if insights.insights:
                print("\nInsights:")
                for i in insights.insights:
                    print(f"  - [{i.type.value.upper()}] {i.text}")
            if insights.rolling_summary:
                print(f"\nSummary: {insights.rolling_summary}")
        print(sep)

    async def _stream_rich(
        self,
        chunk: TranscriptChunk,
        insights: Optional[InsightResult] = None,
    ) -> None:
        """Rich-formatted output: panels, colors, time range."""
        from rich.console import Group
        from rich.panel import Panel
        from rich.rule import Rule
        from rich.table import Table

        c = self._console
        time_range = f"{self._format_time(chunk.start_time)} - {self._format_time(chunk.end_time)}"
        title = f"Segment {self._chunk_count}  [dim]({time_range})[/dim]"

        # Transcript panel
        transcript_text = (chunk.text or "(silence or inaudible)").strip()
        if len(transcript_text) > 400:
            transcript_text = transcript_text[:397] + "..."
        body_parts = [Panel(transcript_text, title="[bold]Transcript[/bold]", border_style="blue")]

        # Insights table
        if insights and insights.insights:
            table = Table(show_header=True, header_style="bold", box=None)
            table.add_column("Type", style="dim", width=12)
            table.add_column("Insight", style="white")
            table.add_column("Sentiment", width=10)
            for i in insights.insights:
                type_style = _insight_type_style(i.type)
                sent_style = _sentiment_style(i.sentiment)
                snippet = (i.text[:120] + "...") if len(i.text) > 120 else i.text
                table.add_row(
                    f"[{type_style}]{i.type.value.upper()}[/]",
                    snippet,
                    f"[{sent_style}]{i.sentiment.value}[/]",
                )
            body_parts.append(Panel(table, title="[bold]Insights[/bold]", border_style="green"))

        # Rolling summary: only show when it adds value (e.g. from Gemini, not mock concatenation)
        if insights and insights.rolling_summary:
            summary = insights.rolling_summary.strip()
            is_mock = "(Install whisper" in summary or "(silence or inaudible)" in summary
            if not is_mock and len(summary) > 10:
                if len(summary) > 350:
                    summary = summary[:347] + "..."
                body_parts.append(Panel(summary, title="[bold]Rolling summary[/bold]", border_style="dim"))

        group = Group(*body_parts)
        c.print(Rule(title=title, style="cyan"))
        c.print(group)

    async def stream_summary(self, summary: str) -> None:
        """Stream final summary in a prominent panel."""
        text = (summary or "").strip()
        is_mock = "(Install whisper" in text or "(silence or inaudible)" in text
        if is_mock or len(text) < 10:
            text = (
                "No LLM summary (set GOOGLE_API_KEY for Gemini summaries). "
                "Install whisper for real transcription: uv sync --extra whisper"
            )
        if self.use_rich and self._console:
            from rich.panel import Panel
            from rich.rule import Rule
            self._console.print()
            self._console.print(Rule(title="Final summary", style="green"))
            if len(text) > 800:
                text = text[:797] + "..."
            self._console.print(Panel(text, border_style="green", padding=(1, 2)))
            self._console.print()
        else:
            sep = "=" * 50
            print(f"\n{sep}\nFINAL SUMMARY\n{sep}\n{text}\n{sep}\n")

    async def close(self) -> None:
        """Clean up (no-op for console)."""
        pass


class SSEStreamer(BaseStreamer):
    """
    Stream output via Server-Sent Events.
    
    TODO: Implement if you want to support web-based clients.
    
    This requires setting up a FastAPI server with SSE endpoints.
    """
    
    def __init__(self, port: int = 8000):
        self.port = port
        # TODO: Initialize FastAPI app and SSE mechanism
        
    async def stream(
        self, 
        chunk: TranscriptChunk, 
        insights: Optional[InsightResult] = None
    ) -> None:
        """Stream via SSE."""
        # TODO: Implement SSE streaming
        # 
        # Example with sse-starlette:
        # 
        # from sse_starlette.sse import EventSourceResponse
        # 
        # async def event_generator():
        #     data = {
        #         "type": "transcript",
        #         "chunk": asdict(chunk),
        #         "insights": asdict(insights) if insights else None,
        #     }
        #     yield {"data": json.dumps(data)}
        
        raise NotImplementedError("TODO: Implement SSE streaming")
    
    async def stream_summary(self, summary: str) -> None:
        """Stream summary via SSE."""
        raise NotImplementedError("TODO: Implement SSE summary streaming")
    
    async def close(self) -> None:
        """Clean up SSE resources."""
        raise NotImplementedError("TODO: Implement SSE cleanup")


class WebSocketStreamer(BaseStreamer):
    """
    Stream output via WebSocket.
    
    TODO: Implement if you want bidirectional communication.
    """
    
    def __init__(self, port: int = 8000):
        self.port = port
        # TODO: Initialize WebSocket server
        
    async def stream(
        self, 
        chunk: TranscriptChunk, 
        insights: Optional[InsightResult] = None
    ) -> None:
        """Stream via WebSocket."""
        raise NotImplementedError("TODO: Implement WebSocket streaming")
    
    async def stream_summary(self, summary: str) -> None:
        """Stream summary via WebSocket."""
        raise NotImplementedError("TODO: Implement WebSocket summary streaming")
    
    async def close(self) -> None:
        """Clean up WebSocket resources."""
        raise NotImplementedError("TODO: Implement WebSocket cleanup")
