"""Lumina AI FastAPI Backend — Entry point and HTTP API endpoints."""

import logging
import os
import shutil
import sqlite3
from typing import Optional

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from pydantic import BaseModel

from config import (
    API_HOST,
    API_PORT,
    CHAT_MODEL,
    DB_PATH,
    KEEP_ALIVE_SECONDS,
    OLLAMA_BASE_URL,
    UPLOAD_DIR,
    VISION_MODEL,
)
from memory import (
    add_to_long_term_memory,
    apply_followup_photo_label,
    get_cpp_intelligence,
    get_recent_history,
    get_saved_photos_summary,
    init_db,
    prepare_uploaded_photo,
    query_long_term_memory,
    save_photo_record,
    save_user_facts,
)
from prompts import build_live_search_prompt, build_system_prompt, build_vision_prompt
from search import live_web_search, should_use_live_search

# Initialize SQLite tables and default profile on startup
init_db()

app = FastAPI(
    title="Lumina AI Backend",
    description="Local-first AI assistant with multi-layer memory, vision/photo recall, and hybrid Tavily web search.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatInput(BaseModel):
    message: str
    image: Optional[str] = None


# Initialize local Ollama models (text chat, fast router classifier, and vision)
try:
    llm = ChatOllama(
        model=CHAT_MODEL,
        temperature=0,
        base_url=OLLAMA_BASE_URL,
        keep_alive=KEEP_ALIVE_SECONDS,
    )
    router_llm = ChatOllama(
        model=CHAT_MODEL,
        temperature=0,
        base_url=OLLAMA_BASE_URL,
        keep_alive=KEEP_ALIVE_SECONDS,
        num_predict=6,
    )
    vision_llm = ChatOllama(
        model=VISION_MODEL,
        temperature=0.0,
        base_url=OLLAMA_BASE_URL,
        keep_alive=KEEP_ALIVE_SECONDS,
    )
except Exception as e:
    logging.error(f"Failed to initialize Ollama models: {e}")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(content=b"", media_type="image/x-icon")


@app.get("/")
async def health_check():
    """Health check endpoint used to verify the backend server is live."""
    return {"status": "Lumina Backend is Live on 8080"}


@app.post("/chat")
async def chat(input_data: ChatInput):
    """Handle a user message (text and/or base64 image) through memory, routing, and Ollama inference."""
    user_message = input_data.message
    image_b64 = input_data.image
    steps = []

    # 1. Query long-term semantic memory (ChromaDB) and local C++ intelligence engine
    steps.append({"id": 1, "status": "Querying long-term memory...", "icon": "🗄️"})
    long_term_memory = query_long_term_memory(user_message, k=5)
    local_fact, _user_mood = get_cpp_intelligence(user_message)

    # 2. Load SQLite profile, saved facts, photo memory, and recent conversation history
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        save_user_facts(cursor, user_message)
        conn.commit()

        cursor.execute("SELECT key, value FROM profile")
        profile_rows = cursor.fetchall()
        profile_map = dict(profile_rows)
        user_name = profile_map.get("name", "Karthik")
        user_profile_text = "\n".join(f"- {k}: {v}" for k, v in profile_rows) or "No profile details saved."

        cursor.execute("SELECT fact FROM facts ORDER BY id DESC LIMIT 20")
        fact_rows = [row[0] for row in reversed(cursor.fetchall())]
        saved_facts_text = "\n".join(f"- {fact}" for fact in fact_rows) if fact_rows else "No additional facts saved yet."

        follow_up_photo_note = ""
        if not image_b64:
            follow_up_photo_note = apply_followup_photo_label(cursor, user_message, user_name)
            if follow_up_photo_note:
                conn.commit()

        saved_photos_text = get_saved_photos_summary(cursor)
        recent_history = get_recent_history(cursor, limit=12)

        system_prompt = build_system_prompt(
            user_name=user_name,
            user_profile_text=user_profile_text,
            saved_facts_text=saved_facts_text,
            saved_photos_text=saved_photos_text,
            local_fact=local_fact,
            long_term_memory=long_term_memory,
            follow_up_photo_note=follow_up_photo_note,
        )

        # 3. Route between Vision pipeline (image attached) and Text pipeline (local vs. Tavily search)
        photo_info = None
        used_live_search = False

        if image_b64:
            steps.append({"id": 2, "status": "Analyzing image & checking photo memory...", "icon": "👁️"})
            active_llm = vision_llm
            photo_info = prepare_uploaded_photo(cursor, image_b64, user_message, user_name)
            vision_prompt = build_vision_prompt(user_name, photo_info["matched_note"], saved_photos_text)
            content = [
                {"type": "text", "text": f"{vision_prompt}\nUser Question: {user_message}"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{photo_info['clean_b64']}"}},
            ]
            messages = [SystemMessage(content=system_prompt), *recent_history, HumanMessage(content=content)]
        else:
            steps.append({"id": 2, "status": "Checking local memory...", "icon": "🧠"})
            active_llm = llm
            if await should_use_live_search(user_message, router_llm):
                used_live_search = True
                steps.append({"id": 3, "status": "Searching the live web...", "icon": "🌐"})
                try:
                    search_result = live_web_search(user_message)
                except Exception as e:
                    logging.error(f"Tavily search error: {e}")
                    search_result = f"SEARCH FAILED: {e}"

                if search_result.startswith("SEARCH FAILED"):
                    messages = [SystemMessage(content=system_prompt), *recent_history, HumanMessage(content=user_message)]
                else:
                    steps.append({"id": 4, "status": "Synthesizing live answer...", "icon": "✨"})
                    augmented_prompt = build_live_search_prompt(user_message, search_result)
                    messages = [SystemMessage(content=system_prompt), *recent_history, HumanMessage(content=augmented_prompt)]
            else:
                messages = [SystemMessage(content=system_prompt), *recent_history, HumanMessage(content=user_message)]

        # 4. Run inference (with automatic text fallback if vision model is missing)
        steps.append({"id": len(steps) + 1, "status": "Analyzing request...", "icon": "🔍"})
        try:
            ai_msg = await active_llm.ainvoke(messages)
        except Exception as e:
            if image_b64 and ("not found" in str(e).lower() or "404" in str(e)):
                logging.warning(f"Vision model not found, falling back to text-only model: {e}")
                steps.append({"id": len(steps) + 1, "status": "Vision model not found, falling back to text...", "icon": "⚠️"})
                messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_message)]
                ai_msg = await llm.ainvoke(messages)
                ai_msg.content = (
                    "⚠️ *Image analysis is currently unavailable because the vision model ('llama3.2-vision') "
                    "is not installed on your system. I am responding using text-only context.*\n\n"
                    + str(ai_msg.content)
                )
            else:
                raise

        # 5. Persist interaction in SQLite (history + photos) and ChromaDB
        history_user_msg = user_message
        if photo_info is not None:
            caption_summary = str(ai_msg.content).replace("\n", " ").strip()[:500]
            photo_id = save_photo_record(cursor, photo_info, caption_summary)
            history_user_msg = f"[Shared Photo #{photo_id}] {user_message}"

        cursor.execute("INSERT INTO history (role, content) VALUES (?, ?)", ("user", history_user_msg))
        cursor.execute("INSERT INTO history (role, content) VALUES (?, ?)", ("bot", str(ai_msg.content)))
        conn.commit()

        if photo_info is not None:
            person_tag = photo_info["photo_label"] or "Unlabeled"
            add_to_long_term_memory(
                f"Shared Photo Memory (Person: {person_tag}) - User Asked: {user_message}\nLumina AI Described: {ai_msg.content}"
            )
        elif not used_live_search and "I do not have verified live data" not in str(ai_msg.content):
            add_to_long_term_memory(f"User Asked: {user_message}\nLumina AI Answered: {ai_msg.content}")

        return {"reply": str(ai_msg.content), "steps": steps}

    except Exception as e:
        logging.error(f"Chat Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Save an uploaded file to backend/uploads/."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"filename": file.filename, "status": "File indexed for analysis"}


if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
