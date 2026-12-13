"""Central configuration, filesystem paths, and model constants for Lumina AI backend."""

import os

# Prevent local Ollama traffic from being routed through any system HTTP proxy.
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

# Tavily API key (override with the TAVILY_API_KEY environment variable in production).
os.environ["TAVILY_API_KEY"] = os.getenv(
    "TAVILY_API_KEY",
    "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",
)

# Directory and storage paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "memory.db")
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
PHOTO_DIR = os.path.join(UPLOAD_DIR, "photos")
ENGINE_DIR = os.path.join(BASE_DIR, "engine")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PHOTO_DIR, exist_ok=True)

# Ollama local LLM configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
CHAT_MODEL = os.getenv("LUMINA_CHAT_MODEL", "llama3.2")
VISION_MODEL = os.getenv("LUMINA_VISION_MODEL", "llama3.2-vision")
EMBED_MODEL = os.getenv("LUMINA_EMBED_MODEL", "nomic-embed-text")
KEEP_ALIVE_SECONDS = 1800  # Keep models warm in memory for 30 minutes

# FastAPI server binding
API_HOST = "127.0.0.1"
API_PORT = 8080
