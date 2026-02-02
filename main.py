#!/usr/bin/env python3
"""
Real-Time Indian Concall Transcription & Insight Streaming

CLI entry point for the application.
Supports both CLI processing and starting the FastAPI server.
"""

import asyncio
import os
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console

# Load environment variables (.env takes precedence; .env.example as fallback)
load_dotenv(".env")
load_dotenv(".env.example")

# CLI app
cli = typer.Typer(
    name="concall",
    help="Real-Time Concall Transcription & Insight Streaming",
    add_completion=False,
)
console = Console()


@cli.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Host to bind to"),
    port: int = typer.Option(8000, "--port", "-p", help="Port to bind to"),
    reload: bool = typer.Option(False, "--reload", "-r", help="Enable hot reload"),
):
    """Start the FastAPI server."""
    import uvicorn
    
    console.print(f"[bold green]Starting server on {host}:{port}[/bold green]")
    console.print("[dim]API docs available at /docs[/dim]")
    
    uvicorn.run(
        "src.api.main:app",
        host=host,
        port=port,
        reload=reload,
    )


@cli.command()
def process(
    audio: Path = typer.Argument(..., help="Path to the audio file to process"),
    chunk_duration: float = typer.Option(
        float(os.getenv("CHUNK_DURATION_SECONDS", "5")),
        "--chunk-duration", "-c",
        help="Duration of each audio chunk in seconds"
    ),
    output: str = typer.Option(
        "console",
        "--output", "-o",
        help="Output method: console, json"
    ),
):
    """
    Process an audio file locally (CLI mode).
    
    This runs the transcription and insight pipeline directly,
    outputting results to the console.
    """
    if not audio.exists():
        console.print(f"[bold red]Error:[/bold red] Audio file not found: {audio}")
        raise typer.Exit(1)

    try:
        from rich.panel import Panel
        from rich.table import Table
        from rich.rule import Rule
    except Exception:
        Panel = Table = Rule = None

    if Panel and Table:
        table = Table(show_header=False, box=None, padding=(0, 1))
        table.add_column(style="dim", width=18)
        table.add_column(style="white")
        table.add_row("Audio file", str(audio))
        table.add_row("Chunk duration", f"{chunk_duration}s")
        table.add_row("Output", output)
        console.print()
        console.print(Rule(title="Concall Transcription & Insight Streaming", style="blue"))
        console.print(Panel(table, title="[bold]Config[/bold]", border_style="blue", padding=(0, 1)))
        console.print()
    else:
        console.print("[bold blue]" + "=" * 60 + "[/bold blue]")
        console.print("[bold]Real-Time Concall Transcription & Insight Streaming[/bold]")
        console.print(f"[dim]Audio:[/dim] {audio}  [dim]Chunk:[/dim] {chunk_duration}s  [dim]Output:[/dim] {output}")
        console.print("[bold blue]" + "=" * 60 + "[/bold blue]\n")

    asyncio.run(_process_audio(audio, chunk_duration, output))


async def _process_audio(audio_path: Path, chunk_duration: float, output: str):
    """Process audio file asynchronously: transcribe in chunks, detect insights, stream output."""
    from src.transcription.transcriber import StreamingTranscriber
    from src.insights.detector import InsightDetector
    from src.streaming.streamer import ConsoleStreamer

    transcriber = StreamingTranscriber()
    detector = InsightDetector()
    streamer = ConsoleStreamer()

    async for chunk in transcriber.process_audio(audio_path, chunk_duration):
        result = await detector.analyze(chunk)
        await streamer.stream(chunk, result)

    summary = detector.get_final_summary()
    await streamer.stream_summary(summary)
    await streamer.close()

    console.print("[bold green]Done.[/bold green] Processed all segments.")


@cli.command()
def version():
    """Show version information."""
    console.print("[bold]Concall Transcription[/bold] v0.1.0")


if __name__ == "__main__":
    cli()
