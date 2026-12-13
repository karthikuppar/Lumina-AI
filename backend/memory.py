"""Multi-layer memory management: SQLite (profile, facts, history, photos), ChromaDB, and C++ engine bridge."""

import base64
import hashlib
import os
import platform
import re
import sqlite3
import subprocess
from datetime import datetime
from typing import Optional

from langchain_chroma import Chroma
from langchain_core.messages import AIMessage, HumanMessage
from langchain_ollama import OllamaEmbeddings

from config import CHROMA_PATH, DB_PATH, EMBED_MODEL, ENGINE_DIR, KEEP_ALIVE_SECONDS, OLLAMA_BASE_URL, PHOTO_DIR

# ---------------------------------------------------------------------------
# Vector Database (Long-Term Semantic Memory via ChromaDB + Ollama Embeddings)
# ---------------------------------------------------------------------------
embeddings = OllamaEmbeddings(
    model=EMBED_MODEL,
    base_url=OLLAMA_BASE_URL,
    keep_alive=KEEP_ALIVE_SECONDS,
)
vector_db = Chroma(persist_directory=CHROMA_PATH, embedding_function=embeddings)


def add_to_long_term_memory(text: str) -> None:
    """Index a conversation turn or visual memory into ChromaDB."""
    vector_db.add_texts([text])


def query_long_term_memory(query: str, k: int = 5) -> str:
    """Retrieve the top-k semantically related memories from ChromaDB."""
    try:
        past_context = vector_db.similarity_search(query, k=k)
        return "\n".join(doc.page_content for doc in past_context) or "No prior related memories found."
    except Exception:
        return "No prior related memories found."


# ---------------------------------------------------------------------------
# SQLite Schema Initialization & C++ Local Engine Bridge
# ---------------------------------------------------------------------------
def init_db() -> None:
    """Initialize SQLite tables and seed default user profile fields."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS profile (key TEXT PRIMARY KEY, value TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY AUTOINCREMENT, fact TEXT UNIQUE, created_at TEXT)")
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_hash TEXT UNIQUE,
            person_name TEXT,
            caption TEXT,
            file_path TEXT,
            created_at TEXT
        )
        """
    )
    cursor.execute("INSERT OR IGNORE INTO profile (key, value) VALUES ('name', 'Karthik')")
    cursor.execute("INSERT OR REPLACE INTO profile (key, value) VALUES ('academic_status', 'Final-year student')")
    cursor.execute("INSERT OR REPLACE INTO profile (key, value) VALUES ('field', 'AIML (Artificial Intelligence and Machine Learning) student')")
    cursor.execute("INSERT OR REPLACE INTO profile (key, value) VALUES ('role', 'Final-year AIML student & Developer of Lumina AI')")
    cursor.execute("INSERT OR REPLACE INTO profile (key, value) VALUES ('tech', 'C++, React, FastAPI, Ollama')")
    conn.commit()
    conn.close()


def get_cpp_intelligence(query_key: str) -> tuple[str, str]:
    """Query the compiled C++ search_engine binary for local facts and sentiment vibe."""
    try:
        ext = ".exe" if platform.system() == "Windows" else ""
        exe_path = os.path.join(ENGINE_DIR, f"search_engine{ext}")
        result = subprocess.run(
            [exe_path, query_key],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
            cwd=ENGINE_DIR,
        )
        raw = result.stdout.strip()
        if "|" in raw:
            vibe, fact = raw.split("|", 1)
            return fact.strip(), vibe.strip()
        return (raw or "No local facts found."), "NEUTRAL"
    except Exception as e:
        return f"No data found. Error: {e}", "NEUTRAL"


# ---------------------------------------------------------------------------
# Conversation History & Dynamic User Fact Extraction
# ---------------------------------------------------------------------------
NOISY_HISTORY_MARKERS = (
    "I do not have verified live data",
    '{"name": "Search"',
    "**PHASE 1: CLASSIFICATION**",
    "not a facial recognition expert",
    "don't have the capability to store or access personal photos",
)

PERSONAL_FACT_PATTERN = re.compile(
    r"\b(i am|i'm|my name is|call me|my favorite|my favourite|i like|i love|i live|i study|i work|i have|remember that|remember my|don't forget|my birthday|my hobby|my hobbies|my college|my project)\b",
    re.IGNORECASE,
)

QUESTION_START_PATTERN = re.compile(
    r"^\s*(who|what|where|when|why|how|can you|could you|tell me|do you|are you|is there|did i)\b",
    re.IGNORECASE,
)

SELF_PHOTO_PATTERN = re.compile(
    r"\b(this is me|that is me|that's me|it is me|it's me|my photo|my pic|my picture|my image|myself|remember my photo|remember this photo|save my photo|save this photo|i am in this)\b",
    re.IGNORECASE,
)

NAMED_PHOTO_PATTERN = re.compile(
    r"\b(?:this is|that is|that's|he is|she is|his name is|her name is|name is)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)",
)


def save_user_facts(cursor: sqlite3.Cursor, user_message: str) -> None:
    """Persist personal statements shared by the user into SQLite facts/profile."""
    text = user_message.strip()
    if not text or text.endswith("?") or QUESTION_START_PATTERN.match(text):
        return
    name_match = re.search(r"\b(?:my name is|call me)\s+([A-Za-z][A-Za-z\s]{1,30})", text, re.IGNORECASE)
    if name_match:
        new_name = name_match.group(1).strip().rstrip(".,!")
        if new_name and len(new_name.split()) <= 3:
            cursor.execute("INSERT OR REPLACE INTO profile (key, value) VALUES ('name', ?)", (new_name,))
    if PERSONAL_FACT_PATTERN.search(text):
        cursor.execute(
            "INSERT OR IGNORE INTO facts (fact, created_at) VALUES (?, ?)",
            (text, datetime.now().isoformat(timespec="seconds")),
        )


def get_recent_history(cursor: sqlite3.Cursor, limit: int = 12) -> list:
    """Return balanced recent (HumanMessage, AIMessage) pairs from SQLite history."""
    cursor.execute("SELECT role, content FROM history ORDER BY id DESC LIMIT ?", (limit,))
    rows = list(reversed(cursor.fetchall()))
    msgs = []
    i = 0
    while i < len(rows):
        role, content = rows[i]
        if role == "user" and i + 1 < len(rows) and rows[i + 1][0] == "bot":
            bot_content = rows[i + 1][1]
            if content and bot_content and not any(m in bot_content for m in NOISY_HISTORY_MARKERS):
                msgs.append(HumanMessage(content=content))
                msgs.append(AIMessage(content=bot_content))
            i += 2
            continue
        i += 1
    return msgs


# ---------------------------------------------------------------------------
# Photo Memory (SHA-256 Hashing, Disk Persistence & Person Labeling)
# ---------------------------------------------------------------------------
def clean_base64_image(image_b64: str) -> tuple[str, bytes]:
    """Strip any data-URI prefix and decode base64 image bytes."""
    raw_b64 = image_b64.strip()
    if "," in raw_b64 and raw_b64.lower().startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    return raw_b64, base64.b64decode(raw_b64)


def detect_photo_person_label(user_message: str, user_name: str) -> Optional[str]:
    """Infer whether the user is identifying themselves or another named person in a photo."""
    if SELF_PHOTO_PATTERN.search(user_message):
        return user_name
    if user_name.lower() in user_message.lower() and not QUESTION_START_PATTERN.match(user_message):
        return user_name
    match = NAMED_PHOTO_PATTERN.search(user_message)
    if match:
        candidate = match.group(1).strip()
        if candidate.lower() not in {"this", "that", "here", "there", "lumina"}:
            return candidate
    return None


def get_saved_photos_summary(cursor: sqlite3.Cursor) -> str:
    """Format the 10 most recent saved photos for prompt context."""
    cursor.execute("SELECT id, person_name, caption, created_at FROM photos ORDER BY id DESC LIMIT 10")
    rows = cursor.fetchall()
    if not rows:
        return "No photos have been saved yet."
    return "\n".join(
        f"- Photo #{pid} ({person or 'Unlabeled person/scene'}, {created_at}): {caption}"
        for pid, person, caption, created_at in rows
    )


def apply_followup_photo_label(cursor: sqlite3.Cursor, user_message: str, user_name: str) -> str:
    """Allow a text follow-up (e.g. 'it is me karthik') to label the most recently shared photo."""
    follow_up_label = detect_photo_person_label(user_message, user_name)
    if not follow_up_label:
        return ""
    photo_keywords = ("photo", "pic", "picture", "image", "that's me", "that is me", "it is me", "it's me")
    if not any(word in user_message.lower() for word in photo_keywords):
        return ""

    cursor.execute("SELECT id, caption FROM photos ORDER BY id DESC LIMIT 1")
    last_photo = cursor.fetchone()
    if not last_photo:
        return ""

    pid, last_caption = last_photo
    cursor.execute("UPDATE photos SET person_name = ? WHERE id = ?", (follow_up_label, pid))
    cursor.execute(
        "INSERT OR IGNORE INTO facts (fact, created_at) VALUES (?, ?)",
        (f"{follow_up_label}'s saved photo (#{pid}): {last_caption}", datetime.now().isoformat(timespec="seconds")),
    )
    return f"\n[SYSTEM NOTE: Photo #{pid} has now been saved and labeled as {follow_up_label}.]"


def prepare_uploaded_photo(
    cursor: sqlite3.Cursor, image_b64: str, user_message: str, user_name: str
) -> dict:
    """Hash, persist to disk, and look up an uploaded photo in the SQLite photos table."""
    clean_b64, img_bytes = clean_base64_image(image_b64)
    image_hash = hashlib.sha256(img_bytes).hexdigest()
    photo_path = os.path.join(PHOTO_DIR, f"{image_hash[:16]}.jpg")
    with open(photo_path, "wb") as f:
        f.write(img_bytes)

    cursor.execute("SELECT id, person_name, caption FROM photos WHERE image_hash = ?", (image_hash,))
    matched_photo = cursor.fetchone()
    photo_label = detect_photo_person_label(user_message, user_name)

    matched_note = "No exact previous copy of this image was found in photo memory."
    if matched_photo:
        m_id, m_person, m_caption = matched_photo
        known_name = photo_label or m_person or "Previously shared photo"
        matched_note = (
            f"EXACT PHOTO MATCH FOUND (Photo #{m_id}): Person/Subject = '{known_name}'. "
            f"Previously saved description: {m_caption}"
        )
        if not photo_label and m_person:
            photo_label = m_person

    return {
        "clean_b64": clean_b64,
        "image_hash": image_hash,
        "photo_path": photo_path,
        "matched_photo": matched_photo,
        "photo_label": photo_label,
        "matched_note": matched_note,
    }


def save_photo_record(
    cursor: sqlite3.Cursor,
    photo_info: dict,
    caption_summary: str,
) -> int:
    """Insert or update a photo entry in SQLite photos + facts after vision analysis."""
    now_iso = datetime.now().isoformat(timespec="seconds")
    matched = photo_info["matched_photo"]
    photo_label = photo_info["photo_label"]

    if matched:
        final_label = photo_label or matched[1]
        cursor.execute(
            "UPDATE photos SET person_name = ?, caption = ?, file_path = ? WHERE image_hash = ?",
            (final_label, caption_summary, photo_info["photo_path"], photo_info["image_hash"]),
        )
        photo_id = matched[0]
    else:
        cursor.execute(
            "INSERT INTO photos (image_hash, person_name, caption, file_path, created_at) VALUES (?, ?, ?, ?, ?)",
            (photo_info["image_hash"], photo_label, caption_summary, photo_info["photo_path"], now_iso),
        )
        photo_id = cursor.lastrowid

    if photo_label:
        cursor.execute(
            "INSERT OR IGNORE INTO facts (fact, created_at) VALUES (?, ?)",
            (f"{photo_label}'s saved photo (#{photo_id}): {caption_summary}", now_iso),
        )
    return photo_id
