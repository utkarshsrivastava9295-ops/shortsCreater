# YouTube to Shorts

Turn any YouTube video into a **vertical 9:16 short** (Facebook Reels / YouTube Shorts style) with a single click. Clean, animated web UI and optional AI-powered clip suggestion.

## What it does

- **Input:** Paste a YouTube video URL
- **Output:** A vertical short (1080×1920, max 60 seconds) with:
  - Center-crop to 9:16
  - Optional blurred background (professional look)
  - Same quality audio

Optional: use **OpenAI** (with your API key) to auto-suggest the best 60-second segment from longer videos.

**Batch mode (optional):** Choose a **number of clips** and **seconds per clip**. The app creates that many short clips from the video (e.g. 3 clips × 30 seconds), uses **AI captions** (OpenAI Whisper) for each, and packs them into a **ZIP** for download.

## Prerequisites

- **Node.js** 18+ (for frontend)
- **Python** 3.10+ (for backend)
- **FFmpeg** installed and on your `PATH`
- **yt-dlp** is installed via pip (see below)

## Quick start

### One-click launcher (Windows)

1. **First-time setup:** Install backend and frontend dependencies once:
   - Backend: `cd backend` → `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r requirements.txt`
   - Frontend: `cd frontend` → `npm install`
   - From project root (optional): `npm install` (for `npm run start`)
2. **Run the app:** Double-click **`launch.bat`** in the project root.  
   This opens two terminal windows (backend + frontend) and your browser at http://localhost:5173.

**Alternative (one terminal):** From the project root run `npm install` then `npm run start` to run both backend and frontend in one window.

---

### Manual start

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

Optional: create `backend/.env` for AI features (clip suggestion + batch captions):

```
OPENAI_API_KEY=sk-your-key
```

For **local AI** best-clip selection (no API key), install [Ollama](https://ollama.com), run e.g. `ollama run llama3.2`, then in `backend/.env`:

```
LOCAL_AI_BASE_URL=http://localhost:11434/v1
LOCAL_AI_MODEL=llama3.2
```

In the app, choose **Best-clip AI: Local (Ollama)** when creating a batch to use your local model.

Start the API:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**, paste a YouTube URL, click **Load**, then **Create short**. When the job completes, click **Download short**.

## Project structure

```
shorts2/
├── backend/           # FastAPI app
│   ├── app/
│   │   ├── main.py    # API routes, job queue
│   │   ├── config.py
│   │   └── services/
│   │       ├── youtube.py   # yt-dlp download & info
│   │       ├── converter.py # FFmpeg 9:16 conversion
│   │       └── ai_clip.py   # Optional OpenAI clip suggestion
│   ├── requirements.txt
│   └── uploads/       # Downloaded videos (created at runtime)
│   └── outputs/       # Generated shorts (created at runtime)
├── frontend/          # React + Vite + Tailwind + Framer Motion
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── components/
│   └── package.json
└── README.md
```

## API

- `POST /api/info?url=...` – Get video metadata (title, duration, thumbnail).
- `POST /api/create` – Body: `{ "url", "start_sec", "duration_sec", "use_blur_background", "use_ai_suggestion" }`. Returns `job_id`.
- `GET /api/job/{job_id}` – Poll job status; when `status === "completed"`, `download_url` is set.
- `GET /api/download/{job_id}` – Download the generated short (MP4).

## Tech stack

- **Backend:** FastAPI, yt-dlp, FFmpeg, optional OpenAI (gpt-4o-mini for clip suggestion).
- **Frontend:** React 18, Vite, Tailwind CSS 4, Framer Motion.

## Notes

- Shorts are limited to **60 seconds** (configurable in `backend/app/config.py`).
- FFmpeg must be available in your system `PATH`.
- For long videos, enable **Use AI suggestion** (and set `OPENAI_API_KEY`) to let the model pick a 60s segment.
