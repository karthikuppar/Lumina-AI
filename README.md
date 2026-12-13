# Lumina AI

Lumina AI is a local-first, multimodal personal AI assistant built with a **React + Vite** frontend, a **FastAPI** backend, a **C++ local reasoning/sentiment helper**, **Ollama** local models (`llama3.2`, `llama3.2-vision`, `nomic-embed-text`), **SQLite + ChromaDB** persistent memory, and **Tavily** live web search.

---

## Key Features

- **Local LLM & Vision Inference (Works Offline):** Runs `llama3.2` for text chat and `llama3.2-vision` for image/document analysis via Ollama (`http://localhost:11434`).
- **3-Tier Hybrid Query Router (`Ollama` vs. `Tavily`):**
  1. **Fast-Skip (`Ollama` only):** Personal memory questions, greetings, and coding/math prompts stay local.
  2. **Fast-Trigger (`Tavily + Ollama`):** Time-sensitive queries (weather, news, release dates, scores, prices) search the live web immediately.
  3. **LLM Intent Classifier Fallback:** Ambiguous open-world questions are classified (`SEARCH` vs. `DIRECT`) by a fast local router model before answering.
- **Multi-Layer Persistent Memory:**
  - **SQLite (`backend/memory.db`):** Stores `profile`, `facts`, `history` (last 12 messages replayed on every request), and `photos` (SHA-256 hash + person label + visual description).
  - **ChromaDB (`backend/chroma_db`):** Stores semantic embeddings (`nomic-embed-text`) for long-term recall.
  - **Photo Memory & Identification:** Remembers photos you label (`"this is my photo"` / `"it is me"`), recognizes exact re-uploads by SHA-256 hash, and compares visual descriptions across new uploads.
- **Voice Input & Output:** Browser Speech Recognition (mic dictation) and Speech Synthesis (spoken replies), plus Markdown + syntax-highlighted code blocks.

---

## System Architecture & Data Flow

```mermaid
flowchart LR
    UI["Frontend (React + Vite :5173)"] -->|"POST /chat { message, image }"| API["Backend (FastAPI :8080)"]

    subgraph Backend Modules
        API --> MEM["memory.py (SQLite + ChromaDB + C++ Engine)"]
        API --> SEARCH["search.py (3-Tier Hybrid Router)"]
        API --> PROMPTS["prompts.py (System / Vision / Live Prompts)"]
    end

    MEM -->|"local facts & vibe"| CPP["engine/search_engine.exe (C++)"]
    MEM -->|"profile, facts, history, photos"| SQL["memory.db (SQLite)"]
    MEM -->|"embeddings & vector recall"| VDB["chroma_db (ChromaDB)"]

    SEARCH -->|"Path B: Live Web"| TAV["Tavily Search API"]
    API -->|"Path A / Synthesis"| OLL["Ollama (:11434) - llama3.2 & nomic-embed-text"]
    API -->|"Image Attached"| VIS["Ollama (:11434) - llama3.2-vision"]
```

---

## Repository Structure

```text
Lumina-AI-main/
├── start_lumina.bat            # One-click Windows launcher (Backend :8080 + Frontend :5173)
├── README.md                   # Project overview, architecture, and setup guide
├── backend/
│   ├── main.py                 # FastAPI app & /chat, /upload endpoints
│   ├── config.py               # Paths, env defaults (NO_PROXY, TAVILY_API_KEY), model names
│   ├── memory.py               # SQLite tables, ChromaDB vector store, photo memory & C++ bridge
│   ├── search.py               # Tavily wrapper & 3-tier hybrid query router
│   ├── prompts.py              # System, vision, and live-search prompt builders
│   ├── requirements.txt        # Python dependencies
│   ├── README.md               # Backend module & schema documentation
│   └── engine/
│       ├── search.cpp          # C++ sentiment ("vibe") & local fact lookup source
│       ├── search_engine.exe   # Compiled Windows binary
│       └── knowledge.txt       # Static local knowledge base read by search.cpp
└── frontend/
    ├── index.html              # HTML entry point
    ├── package.json            # React, Vite, Tailwind, Axios, Framer Motion, Markdown deps
    ├── README.md               # Frontend component & hook documentation
    └── src/
        ├── App.jsx             # Root state, chat threads, localStorage sync, /chat flow
        ├── services/
        │   └── chatService.js  # Axios client calling POST http://localhost:8080/chat
        ├── layout/             # Header, Sidebar (multi-chat), AnimatedBackground
        ├── components/
        │   ├── Chat/           # ChatWindow, MessageBubble, ThinkingSteps, WelcomeScreen
        │   ├── Input/          # InputBar, MicButton, FilePreview
        │   └── UI/             # Lightbox, LoaderDots
        ├── hooks/              # useAutoScroll, useSpeechRecognition, useSpeechSynthesis
        └── utils/
            └── fileUtils.js    # Image File -> base64 converter
```

---

## Prerequisites

- **Python 3.10–3.13** (3.11 recommended)
- **Node.js 18+** and `npm`
- **Ollama** installed and running locally with these models pulled:
  ```powershell
  ollama pull llama3.2
  ollama pull llama3.2-vision
  ollama pull nomic-embed-text
  ```
- *(Optional)* `TAVILY_API_KEY` environment variable for live web search (a default dev key is configured in `backend/config.py`).

---

## Setup & Running Locally

### 1. Backend Setup (FastAPI on port `8080`)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd backend
..\.venv\Scripts\python.exe main.py
```
Backend will be live at `http://127.0.0.1:8080` (`GET /` returns `{"status": "Lumina Backend is Live on 8080"}`).

### 2. Frontend Setup (Vite + React on port `5173`)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

### Quick Launch (Windows)
After installing dependencies once, double-click **`start_lumina.bat`** (make sure Ollama is running).

---

## API Reference

| Method | Endpoint | Request | Response |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | — | `{"status": "Lumina Backend is Live on 8080"}` |
| `POST` | `/chat` | `{"message": "...", "image": "<base64 \| null>"}` | `{"reply": "...", "steps": [{"id", "status", "icon"}]}` |
| `POST` | `/upload` | Multipart `file` | `{"filename": "...", "status": "File indexed for analysis"}` |

---

## Offline vs. Online Behavior

| Capability | Offline (No Internet) | Online |
| :--- | :--- | :--- |
| General chat, coding, math | ✅ Works (`llama3.2` local) | ✅ Works |
| Profile, facts, chat & photo memory | ✅ Works (SQLite + ChromaDB local) | ✅ Works |
| Image OCR & photo recognition | ✅ Works (`llama3.2-vision` local) | ✅ Works |
| Live web queries (weather, news, releases) | ⚠️ Graceful fallback to local model | ✅ Works (`Tavily + llama3.2`) |
| Browser voice-to-text mic (Chrome) | ⚠️ Depends on browser speech service | ✅ Works |
