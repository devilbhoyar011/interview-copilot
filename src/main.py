"""
main.py — Interview Copilot (UPGRADED)
New: Web Speech API bridge, resume endpoint, model switcher, session export.
"""

import asyncio
import json
import logging
import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Set

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from PyQt5.QtWidgets import QApplication
import keyboard

import config
from config import WS_HOST, HTTP_PORT, HOTKEY_TOGGLE_OVERLAY, HOTKEY_PAUSE_STT, HOTKEY_CLEAR_CONTEXT
import overlay as ov
from stt import create_stt
from llm import create_llm, set_resume, set_model, get_model, AVAILABLE_MODELS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("main")

STATIC_DIR = Path(__file__).parent.parent / "static"

# ── Session export log ────────────────────────────────────────────────────────
session_log: list = []   # [{time, question, suggestion}]

# ── App state ─────────────────────────────────────────────────────────────────
class AppState:
    is_paused: bool = False
    control_clients: Set = set()
    stt = None
    llm = None
    last_transcript: str = ""
    last_suggestion: str = ""

state = AppState()
_async_loop = None

# ── FastAPI ───────────────────────────────────────────────────────────────────
app = FastAPI(title="Interview Copilot v2")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/")
async def index():
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))

@app.get("/status")
async def status():
    return JSONResponse({
        "paused": state.is_paused,
        "model":  get_model(),
        "models": AVAILABLE_MODELS,
        "last_transcript": state.last_transcript[-120:],
        "last_suggestion": state.last_suggestion[:300],
        "session_entries": len(session_log),
    })

@app.post("/pause")
async def toggle_pause():
    state.is_paused = not state.is_paused
    ov.set_status("paused" if state.is_paused else "live")
    return {"paused": state.is_paused}

@app.post("/clear")
async def clear():
    if state.stt: state.stt.clear_context()
    ov.clear_overlay()
    session_log.clear()
    return {"ok": True}

@app.post("/resume")
async def upload_resume(data: dict):
    """Receive resume text from control panel, inject into LLM prompts."""
    text = data.get("text", "").strip()
    set_resume(text)
    logger.info("Resume set (%d chars)", len(text))
    return {"ok": True, "chars": len(text)}

@app.post("/model")
async def switch_model(data: dict):
    """Switch Ollama model at runtime."""
    model = data.get("model", "").strip()
    if not model:
        return {"error": "no model provided"}
    set_model(model)
    await broadcast({"type": "status", "text": f"model:{model}"})
    return {"ok": True, "model": model}

@app.get("/export")
async def export_session():
    """Download session Q&A as plain text."""
    if not session_log:
        return PlainTextResponse("No session data yet.")
    lines = [f"Interview Copilot Session — {datetime.now().strftime('%Y-%m-%d %H:%M')}\n{'='*60}\n"]
    for i, entry in enumerate(session_log, 1):
        lines.append(f"[{i}] {entry['time']}")
        lines.append(f"Q: {entry['question']}")
        lines.append(f"Suggestions:\n{entry['suggestion']}")
        lines.append("-" * 40)
    return PlainTextResponse("\n".join(lines), media_type="text/plain",
                             headers={"Content-Disposition": "attachment; filename=interview_session.txt"})

# ── WebSocket: Web Speech transcript bridge ───────────────────────────────────
@app.websocket("/transcript")
async def transcript_ws(websocket: WebSocket):
    """
    Browser sends JSON: {"text": "...", "final": true/false}
    Replaces /mic WebSocket — no audio bytes, just text.
    """
    await websocket.accept()
    logger.info("Transcript WS connected")
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            text     = data.get("text", "").strip()
            is_final = data.get("final", False)
            if text and state.stt:
                state.stt.receive_transcript(text, is_final)
    except WebSocketDisconnect:
        logger.info("Transcript WS disconnected")

# ── WebSocket: Control panel updates ──────────────────────────────────────────
@app.websocket("/updates")
async def updates_ws(websocket: WebSocket):
    await websocket.accept()
    state.control_clients.add(websocket)
    try:
        while True:
            await asyncio.sleep(25)
            await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        state.control_clients.discard(websocket)

async def broadcast(msg: dict) -> None:
    dead = set()
    for client in state.control_clients:
        try:    await client.send_json(msg)
        except: dead.add(client)
    state.control_clients -= dead

# ── Callbacks ─────────────────────────────────────────────────────────────────
def on_transcript(text: str, context: str) -> None:
    if state.is_paused: return
    state.last_transcript = text
    ov.push_question(text)
    asyncio.run_coroutine_threadsafe(broadcast({"type": "transcript", "text": text}), _async_loop)
    if state.llm:
        state.llm.get_suggestion_sync(text, context)

def on_stt_status(status: str) -> None:
    if status.startswith("partial:"):
        asyncio.run_coroutine_threadsafe(broadcast({"type": "partial", "text": status[8:]}), _async_loop)
    else:
        ov.set_status(status)

def on_suggestion(bullets: str) -> None:
    state.last_suggestion = bullets
    ov.push_bullets(bullets)
    # Log to session
    session_log.append({
        "time":       datetime.now().strftime("%H:%M:%S"),
        "question":   state.last_transcript,
        "suggestion": bullets,
    })
    asyncio.run_coroutine_threadsafe(broadcast({"type": "suggestion", "text": bullets}), _async_loop)

def on_stream_token(token: str) -> None:
    ov.push_stream_token(token)
    asyncio.run_coroutine_threadsafe(broadcast({"type": "token", "text": token}), _async_loop)

# ── Hotkeys ───────────────────────────────────────────────────────────────────
def register_hotkeys() -> None:
    try:
        keyboard.add_hotkey(HOTKEY_TOGGLE_OVERLAY, ov.toggle_overlay)
        keyboard.add_hotkey(HOTKEY_PAUSE_STT, lambda: asyncio.run_coroutine_threadsafe(
            _do_pause(), _async_loop))
        keyboard.add_hotkey(HOTKEY_CLEAR_CONTEXT, lambda: asyncio.run_coroutine_threadsafe(
            _do_clear(), _async_loop))
        logger.info("Hotkeys: %s | %s | %s", HOTKEY_TOGGLE_OVERLAY, HOTKEY_PAUSE_STT, HOTKEY_CLEAR_CONTEXT)
    except Exception as e:
        logger.warning("Hotkeys failed (try run as admin): %s", e)

async def _do_pause() -> None:
    state.is_paused = not state.is_paused
    ov.set_status("paused" if state.is_paused else "live")

async def _do_clear() -> None:
    if state.stt: state.stt.clear_context()
    ov.clear_overlay()

# ── Async server ──────────────────────────────────────────────────────────────
async def async_main() -> None:
    global _async_loop
    _async_loop = asyncio.get_event_loop()

    state.stt = create_stt(on_transcript=on_transcript, on_error=lambda e: logger.error(e), on_status=on_stt_status)
    state.llm = create_llm(on_suggestion=on_suggestion, on_stream_token=on_stream_token)

    await state.stt.start()
    ov.set_status("connected")

    server = uvicorn.Server(uvicorn.Config(app, host=WS_HOST, port=HTTP_PORT, log_level="warning", loop="asyncio"))
    logger.info("Control panel → http://localhost:%d", HTTP_PORT)
    await server.serve()

# ── Entry point ───────────────────────────────────────────────────────────────
def main() -> None:
    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)

    overlay_window = ov.GhostOverlay()
    overlay_window.show()

    register_hotkeys()
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{HTTP_PORT}")).start()

    def run_async():
        global _async_loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        _async_loop = loop
        loop.run_until_complete(async_main())

    threading.Thread(target=run_async, daemon=True, name="AsyncServer").start()
    sys.exit(qt_app.exec_())

if __name__ == "__main__":
    main()




# QT_QPA_PLATFORM=xcb python src/main.py