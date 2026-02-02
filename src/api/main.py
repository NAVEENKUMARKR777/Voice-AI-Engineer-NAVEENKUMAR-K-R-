"""
FastAPI Application for Real-Time Concall Transcription & Insight Streaming

This module provides REST API and SSE endpoints for:
- Uploading and processing audio files
- Streaming transcription results
- Streaming insights in real-time
"""

import asyncio
import json
import os
from pathlib import Path
from typing import AsyncGenerator

from dotenv import load_dotenv

# Load env so API has GOOGLE_API_KEY etc. when run via uvicorn
load_dotenv(".env")
load_dotenv(".env.example")

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from src.api.schemas import HealthResponse, ProcessingStatus

# Create FastAPI app
app = FastAPI(
    title="Concall Transcription & Insight Streaming",
    description="Real-time Indian conference call transcription and insight extraction",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for processing status (use Redis in production)
processing_jobs: dict[str, ProcessingStatus] = {}


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(status="healthy", version="0.1.0")


@app.post("/upload")
async def upload_audio(file: UploadFile = File(...)):
    """
    Upload an audio file for processing.
    
    Returns a job_id that can be used to stream results.
    Supported: WAV, MP3, M4A, FLAC.
    """
    # Validate file type (WAV, MP3, M4A, FLAC)
    allowed_types = ["audio/wav", "audio/mpeg", "audio/mp4", "audio/x-m4a", "audio/flac"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {allowed_types}"
        )
    
    # Save uploaded file
    upload_dir = Path("data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    import uuid
    job_id = str(uuid.uuid4())
    file_path = upload_dir / f"{job_id}_{file.filename}"
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # Initialize job status
    processing_jobs[job_id] = ProcessingStatus(
        job_id=job_id,
        status="queued",
        file_path=str(file_path),
        progress=0.0,
    )
    
    return {"job_id": job_id, "status": "queued", "message": "File uploaded successfully"}


@app.get("/stream/{job_id}")
async def stream_results(job_id: str):
    """
    Stream transcription and insights via Server-Sent Events (SSE).

    Subscribe to this endpoint to receive real-time updates as the audio is processed.

    Event types:
    - status: Job status update
    - transcript: New transcript chunk
    - insight: New insight(s) detected
    - summary: Rolling summary update
    - complete: Processing finished
    - error: Processing error
    """
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = processing_jobs[job_id]
    file_path = Path(job.file_path) if job.file_path else None
    if not file_path or not file_path.exists():
        async def err_gen():
            yield {
                "event": "error",
                "data": json.dumps({"error": "Uploaded file not found"}),
            }
        return EventSourceResponse(err_gen())

    chunk_duration = float(os.getenv("CHUNK_DURATION_SECONDS", "5"))

    async def event_generator() -> AsyncGenerator[dict, None]:
        from src.transcription.transcriber import StreamingTranscriber
        from src.insights.detector import InsightDetector

        job.status = "processing"
        yield {
            "event": "status",
            "data": json.dumps({"status": "processing", "message": "Starting transcription..."}),
        }

        transcriber = StreamingTranscriber(model_name=os.getenv("WHISPER_MODEL", "base"))
        detector = InsightDetector()
        chunk_count = 0

        try:
            async for chunk in transcriber.process_audio(file_path, chunk_duration):
                chunk_count += 1
                yield {
                    "event": "transcript",
                    "data": json.dumps({
                        "text": chunk.text,
                        "start_time": chunk.start_time,
                        "end_time": chunk.end_time,
                    }),
                }

                result = await detector.analyze(chunk)
                if result.insights:
                    for insight in result.insights:
                        yield {
                            "event": "insight",
                            "data": json.dumps({
                                "type": insight.type.value,
                                "text": insight.text,
                                "sentiment": insight.sentiment.value,
                            }),
                        }
                if result.rolling_summary:
                    yield {
                        "event": "summary",
                        "data": json.dumps({"summary": result.rolling_summary}),
                    }

                job.progress = min(99.0, chunk_count * 10.0)  # approximate

            summary = detector.get_final_summary()
            job.status = "completed"
            job.progress = 100.0
            yield {
                "event": "complete",
                "data": json.dumps({
                    "status": "completed",
                    "final_summary": summary,
                    "total_insights": len(detector.get_key_insights()),
                }),
            }
        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)}),
            }

    return EventSourceResponse(event_generator())


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    """Get the current status of a processing job."""
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = processing_jobs[job_id]
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
    }


@app.delete("/job/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a processing job."""
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = processing_jobs[job_id]
    job.status = "cancelled"
    
    # Clean up file if exists
    if job.file_path and Path(job.file_path).exists():
        Path(job.file_path).unlink()
    
    del processing_jobs[job_id]
    
    return {"message": "Job cancelled successfully"}


# CLI mode - can also run from command line
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
