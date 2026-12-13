# Lumina AI — Backend

FastAPI backend powering local Ollama inference, multi-layer persistent memory, photo identification, C++ local fact lookup, and hybrid Tavily web search.

## Module Breakdown

| File | Responsibility |
| :--- | :--- |
| `main.py` | FastAPI app (`/` health check, `/chat` orchestration, `/upload` file endpoint) and Ollama model initialization (`llm`, `router_llm`, `vision_llm`). |
| `config.py` | Filesystem paths (`DB_PATH`, `CHROMA_PATH`, `UPLOAD_DIR`, `PHOTO_DIR`), proxy bypass (`NO_PROXY`), `TAVILY_API_KEY`, model IDs, and server port (`8080`). |
| `memory.py` | SQLite initialization (`profile`, `history`, `facts`, `photos`), ChromaDB vector search (`nomic-embed-text`), photo SHA-256 hashing/storage, dynamic fact extraction, and `search_engine.exe` C++ bridge. |
| `search.py` | `live_web_search()` using `TavilySearch` and the 3-tier `should_use_live_search()` router (fast-skip personal/coding, fast-trigger live keywords, LLM classifier fallback). |
| `prompts.py` | Prompt templates: `build_system_prompt()`, `build_vision_prompt()`, and `build_live_search_prompt()`. |
| `engine/` | C++ helper (`search.cpp` → `search_engine.exe`) reading `knowledge.txt` for static local facts and sentiment vibe. |

## Persistent Storage (`memory.db` & `chroma_db/`)

- **`profile` (`key`, `value`)**: Core user identity (`name`, `academic_status`, `field`, `role`, `tech`).
- **`facts` (`id`, `fact`, `created_at`)**: Personal statements automatically extracted from chat messages and labeled photos.
- **`history` (`id`, `role`, `content`)**: Full conversation log; the last 12 balanced messages are replayed into every `/chat` call.
- **`photos` (`id`, `image_hash`, `person_name`, `caption`, `file_path`, `created_at`)**: Uploaded images stored in `uploads/photos/` with SHA-256 hash and visual description for re-identification.
- **`chroma_db/`**: Long-term semantic vector store indexed with `nomic-embed-text`.

## Running the Backend

From the repository root (with `.venv` created and dependencies installed):

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd backend
..\.venv\Scripts\python.exe main.py
```

The server listens on `http://127.0.0.1:8080` and connects to Ollama at `http://localhost:11434`.
