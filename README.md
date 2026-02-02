# Real-Time Indian Concall Transcription & Insight Streaming

## 🎯 Assignment Overview

Build a prototype system that processes **Indian earnings/conference calls (concalls)** and generates **live insights while the call is happening**.

| Field | Details |
|-------|---------|
| **Role** | Voice AI Engineer |
| **Time Limit** | 3 Days |
| **Expected Effort** | 6–8 hours |

---

## 📋 Problem Statement

Your system should simulate or demonstrate:

- **Streaming audio transcription**
- **Real-time insight detection**
- **Live streaming of outputs**

---

## 🏗️ What You Need to Build

### 1. Streaming Transcription (Audio → Text)

- Use a short audio clip of an Indian concall (real or simulated)
- Process audio in chunks or near-real-time
- Convert speech to text using:
  - Open-source ASR (e.g., Whisper), or
  - Any speech API (free tier or mocked)

### 2. Real-Time Insight Detection

As transcript chunks arrive, generate:

- Rolling summaries
- Key financial signals (revenue, guidance, risks, outlook, etc.)
- Any insights relevant for equity research

### 3. Streaming Output

Stream results using:

- **FastAPI with SSE** (Server-Sent Events) - Primary method
- Console output for CLI mode

---

## 📁 Project Structure

```
voice_ai_assignment/
├── src/
│   ├── api/                    # FastAPI application
│   │   ├── main.py             # API endpoints & SSE streaming
│   │   └── schemas.py          # Pydantic models
│   ├── transcription/          # Audio → Text pipeline
│   │   └── transcriber.py      # Implement streaming transcription
│   ├── insights/               # Real-time insight detection
│   │   └── detector.py         # Implement insight extraction
│   ├── streaming/              # Output streaming mechanisms
│   │   └── streamer.py         # Console/WebSocket streamers
│   └── utils/                  # Shared utilities
│       └── audio_utils.py      # Audio processing helpers
├── data/
│   └── samples/                # Place sample audio files here
├── tests/
├── main.py                     # CLI entry point
├── pyproject.toml              # Dependencies (uv compatible)
├── Dockerfile                  # Production container
├── Dockerfile.dev              # Development container
├── docker-compose.yml          # Container orchestration
├── .env.example
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10, 3.11, or 3.12** (3.13 may work; 3.14 is not yet supported by Whisper's dependencies)
- **[uv](https://github.com/astral-sh/uv)** (recommended) or pip
- **Docker** (optional)

> **Recommended**: Use Python 3.12.12 with uv virtual environment for best compatibility.

```bash
uv python install 3.12
uv sync --python 3.12 --extra whisper --extra google
uv run --python 3.12 python main.py process "data/samples/your_audio.mp3" --chunk-duration 10
```

### Environment Setup

1. Copy `.env.example` to `.env` and set `GOOGLE_API_KEY` (Gemini 3 API key) for LLM rolling summaries
2. The app loads `.env` first, then `.env.example` as fallback, so you can keep the key in either file

---

### Option 1: Local Development with uv (Recommended)

```bash
# Install uv if you haven't
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone the repository
git clone <repository-url>
cd voice_ai_assignment

# Create uv virtual environment with Python 3.12.12 (recommended)
uv venv --python 3.12.12

# Activate the virtual environment
# Windows: .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate

# Install dependencies (core + Gemini 3 for insight summaries)
uv sync --extra google --extra whisper

# Copy env template and set your Gemini 3 API key
# Windows: copy .env.example .env
# Linux/Mac: cp .env.example .env
# Edit .env and set GOOGLE_API_KEY=your_gemini_3_api_key

# Run the FastAPI server
python main.py serve

# Or process an audio file locally (WAV, MP3, M4A, FLAC in data/samples/)
python main.py process "data/samples/your_audio.mp3" --chunk-duration 5

# Create a silent sample WAV for testing (optional)
python data/samples/create_sample_wav.py
python main.py process data/samples/sample.wav --chunk-duration 5
```

### Option 2: Docker

```bash
# Build and run production container
docker-compose up --build

# Or run development mode with hot reload
docker-compose --profile dev up dev
```

### Option 3: Traditional pip

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -e .
python main.py serve
```

---

## 🔌 API Endpoints

Once running, the API is available at `http://localhost:8000`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/docs` | GET | Interactive API documentation |
| `/health` | GET | Health check |
| `/upload` | POST | Upload audio file, returns job_id |
| `/stream/{job_id}` | GET | SSE stream of transcription & insights |
| `/status/{job_id}` | GET | Check job status |
| `/job/{job_id}` | DELETE | Cancel a job |

### SSE Event Types

When subscribing to `/stream/{job_id}`, you'll receive:

```
event: transcript
data: {"text": "...", "start_time": 0, "end_time": 5}

event: insight
data: {"type": "revenue", "text": "...", "sentiment": "positive"}

event: summary
data: {"summary": "Rolling summary..."}

event: complete
data: {"status": "completed", "final_summary": "..."}
```

---

## 🖥️ CLI Usage

```bash
# Start the server
python main.py serve --port 8000 --reload

# Process audio file (WAV, MP3, M4A, FLAC)
python main.py process "data/samples/your_audio.mp3" --chunk-duration 5

# Show help
python main.py --help

# Show version
python main.py version
```

---

## ✅ Technical Constraints

- **Primary language:** Python (scripts only)
- No Jupyter or notebook-based solutions
- Code must run in a local IDE
- Use clean, modular code

---

## 📝 What I Built

### Summary

A working prototype that:

1. **Streaming transcription** – Loads an audio file (WAV, MP3, M4A, FLAC), splits it into fixed-duration chunks (e.g. 5s), and transcribes each chunk with **faster-whisper** (or openai-whisper fallback). A **hallucination filter** replaces mixed-script/nonsense output with "(unclear or inaudible)". If Whisper is not installed, the pipeline still runs in "mock" mode (placeholder text per chunk) so you can test the rest without ASR.

2. **Real-time insight detection** – As each transcript chunk is produced, a **rule-based detector** looks for Indian concall–relevant signals: revenue/crores/INR, guidance/outlook, risks/headwinds, growth/margins, market share, regulation. **Gemini 3 Flash** is used for rolling summaries when `GOOGLE_API_KEY` is set (in `.env` or `.env.example`).

3. **Streaming output** – **CLI**: console output with transcript + insights + rolling summary per chunk and a final summary. **API**: upload a file, then subscribe to `/stream/{job_id}` via **SSE** to receive `transcript`, `insight`, `summary`, and `complete` events in real time.

---

### High-Level Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Audio file or  │     │  Chunk-based     │     │  Insight        │
│  upload         │────▶│  Whisper ASR     │────▶│  Detector       │
│  (WAV/MP3/M4A)  │     │  (or mock)       │     │  (rules + LLM)  │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
        │                           │                     │
        │                           │                     │
        ▼                           ▼                     ▼
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  audio_utils    │     │  TranscriptChunk │     │  ConsoleStreamer│
│  load / chunk   │     │  (text, times)   │     │  or SSE stream  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
```

#### Component Details

**transcription/transcriber.py**
- `StreamingTranscriber` uses `audio_utils.load_audio` and `split_into_chunks`
- Runs **faster-whisper** (or openai-whisper) in a thread pool per chunk
- Yields `TranscriptChunk` objects with hallucination filtering
- Replaces mixed-script/nonsense text with "(unclear or inaudible)"
- No streaming microphone input yet; "streaming" means chunk-by-chunk processing

**insights/detector.py**
- `InsightDetector` maintains a short history of chunks
- Runs regex-based rules for:
  - Revenue/guidance/risk/growth/margin/market/regulation
  - Simple sentiment analysis
- Optionally calls **Gemini 3 Flash** for rolling summaries when `GOOGLE_API_KEY` is set

**streaming/streamer.py**
- `ConsoleStreamer` prints each chunk + insights + summary
- API uses the same pipeline and emits SSE events from the same flow

---

### How Streaming Is Handled

#### File-based "streaming"
The audio file is split into fixed-length chunks (default 5s). Each chunk is transcribed and then passed to the insight detector; results are emitted immediately. The output stream is live relative to chunk completion, even though the input is a file.

#### CLI Mode
The `process` command is async:
```python
async for chunk in transcriber.process_audio(...):
    result = await detector.analyze(chunk)
    await streamer.stream(chunk, result)
```
No buffering; each chunk is printed as soon as it's ready.

#### SSE Mode
For `GET /stream/{job_id}`, the server runs the same pipeline (transcriber → detector) and yields SSE events inside an async generator:
- `transcript`
- `insight`
- `summary`
- `complete`

Clients see events as each chunk is processed.

#### Live Calls (Future)
For true live audio (e.g. WebRTC/RTMP), the design would be:
- Buffer incoming bytes into segments of `chunk_duration` (or use a VAD)
- Feed those segments into the same chunk-based Whisper path and insight detector
- `process_audio_stream` is stubbed for that extension

---

### Assumptions and Tradeoffs

**Audio**
- Input is a single file (WAV, FLAC, MP3, M4A via pydub)
- Mono, 16 kHz float32 for Whisper; conversion/resampling is done in `audio_utils`

**ASR**
- **faster-whisper** (or openai-whisper) is run per chunk (no cross-chunk context)
- Smaller chunks give lower latency but can hurt accuracy at boundaries; 5s is a compromise
- Requires Python 3.10–3.13 for the whisper extra (onnxruntime has no 3.14 wheel)
- If the whisper extra is not installed, mock mode avoids hard failure

**Insights**
- Rule-based logic is tuned for Indian concall vocabulary (crores, INR, YoY, guidance, etc.)
- Can miss nuance and context; **Gemini 3 Flash** improves summary quality when `GOOGLE_API_KEY` is set

**API**
- Job state and uploaded files are in-memory (single process)
- No auth, no rate limits; suitable for a prototype only

---

### What I Would Improve With More Time

1. **Speaker diarization**
   - Integrate pyannote or similar to label "Management" vs "Analyst"
   - Attach speaker to `TranscriptChunk` and insights

2. **Live audio path**
   - Implement `process_audio_stream` with a ring buffer and optional VAD
   - Add API that accepts a live stream (e.g. WebSocket) instead of upload-only

3. **Faster Whisper**
   - This project already uses **faster-whisper** by default
   - Optional GPU via `device="cuda"`

4. **Structured outputs**
   - LLM for insights with a fixed schema (e.g. revenue figure, guidance range, risk list)
   - Instead of free-form summary only

5. **Indian accents / Hinglish**
   - Try Whisper with `language="hi"` or a dedicated multilingual model
   - Tune hallucination heuristics for mixed scripts

6. **Persistence**
   - Store jobs and transcripts in a DB
   - Allow resuming and replay of past runs

---

## 🎁 Bonus Features Implemented

| Feature | Status | Description |
|---------|--------|-------------|
| ✅ **Sentiment Analysis** | Implemented | Positive/negative/neutral classification for insights |
| ✅ **Indian Financial Terms** | Implemented | Support for crore, lakh, rupees terminology |
| ✅ **Multiple Output Formats** | Implemented | Console + SSE streaming |
| ✅ **Latest Gemini 3 Flash** | Implemented | State-of-the-art LLM enhancement |
| ✅ **Comprehensive Error Handling** | Implemented | Graceful fallback mechanisms |
| ✅ **UV Virtual Environment** | Implemented | Optimized Python 3.12.12 setup |
| ✅ **Modern SDK Integration** | Implemented | Updated to google-genai package |

---

## 📊 Evaluation Criteria

We'll evaluate:

- ✓ Understanding of real-time systems
- ✓ Handling of messy, domain-specific audio
- ✓ Quality and usefulness of extracted insights
- ✓ Code structure, readability, and fundamentals
- ✓ Ownership and clarity of reasoning

### What we DON'T expect

- Perfect transcription accuracy
- Fully live market or audio integrations
- Production-grade infrastructure

---

## 📬 Submission Instructions

1. Complete your implementation
2. Update this README with your documentation
3. Ensure your repository is public
4. Email your submission to: **team@investkode.ai**
   - **Subject:** `Assignment Submission – Voice AI Engineer – [Your Name]`
   - **Include:** Link to your GitHub repository

---

## 📚 Resources & Technologies

| Technology | Description | Link |
|------------|-------------|------|
| **OpenAI Whisper** | Speech-to-text transcription | [GitHub](https://github.com/openai/whisper) |
| **Faster Whisper** | Optimized Whisper implementation | [GitHub](https://github.com/guillaumekln/faster-whisper) |
| **Google Gemini 3 Flash** | Latest AI model for insights | [Docs](https://ai.google.dev/gemini-api/docs) |
| **Google Gen AI SDK** | Modern Python client | [GitHub](https://github.com/google-gemini/genai-python) |
| **FastAPI SSE** | Real-time streaming | [GitHub](https://github.com/sysid/sse-starlette) |
| **uv Package Manager** | Fast Python environment management | [GitHub](https://github.com/astral-sh/uv) |
| **Python 3.12.12** | Recommended Python version | [Download](https://www.python.org/downloads/release/python-31212/) |

---

## Screenshots

![alt text](<Screenshot 2026-02-02 062321.png>) 
![alt text](<Screenshot 2026-02-02 062334.png>) 
![alt text](<Screenshot 2026-02-02 062503.png>) 
![alt text](<Screenshot 2026-02-02 062556.png>)

---

## 🤝 Support

For questions or issues:

- Open an issue in the repository
- Contact: team@investkode.ai

---

## 📄 License

This project is provided as an assignment template. Please check with Investkode for specific licensing terms.

---

**Good luck! 🚀**