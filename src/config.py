"""
config.py — Central configuration for Interview Copilot
All API keys are loaded from .env (never hardcoded).
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / ".env")


# ── API Keys ──────────────────────────────────────────────────────────────────
DEEPGRAM_API_KEY: str = os.getenv("DEEPGRAM_API_KEY", "")
OPENAI_API_KEY: str   = os.getenv("OPENAI_API_KEY", "")

# ── Server ────────────────────────────────────────────────────────────────────
WS_HOST: str  = "127.0.0.1"
WS_PORT: int  = 8765          # WebSocket server (browser mic → server)
HTTP_PORT: int = 8080          # FastAPI HTTP (control panel + status)

# ── STT (Deepgram) ────────────────────────────────────────────────────────────
DG_MODEL: str        = "nova-2"
DG_LANGUAGE: str     = "en-US"
DG_SAMPLE_RATE: int  = 16000
DG_ENCODING: str     = "linear16"
DG_CHANNELS: int     = 1
# Deepgram endpointing: fires transcript after N ms of silence
DG_ENDPOINTING_MS: int = 400    # Lower = faster, higher = fewer false fires

# ── LLM (OpenAI) ─────────────────────────────────────────────────────────────
LLM_MODEL: str        = "gpt-4o"
LLM_TEMPERATURE: float = 0.25
LLM_MAX_TOKENS: int   = 200

# Rolling context window: keep last N seconds of transcript
CONTEXT_WINDOW_SECONDS: int = 30

# Minimum chars in a transcript before sending to LLM (filters filler words)
MIN_TRANSCRIPT_LENGTH: int = 20

# ── Overlay (PyQt5 / Windows) ─────────────────────────────────────────────────
OVERLAY_WIDTH: int   = 460
OVERLAY_HEIGHT: int  = 280
OVERLAY_X: int       = -1        # -1 = auto-position top-right of primary screen
OVERLAY_Y: int       = 20
OVERLAY_OPACITY: float = 0.92    # 0.0–1.0

# Windows API constant for screen-capture exclusion
WDA_EXCLUDEFROMCAPTURE: int = 0x00000011

# ── Hotkeys ───────────────────────────────────────────────────────────────────
HOTKEY_TOGGLE_OVERLAY: str  = "ctrl+alt+g"
HOTKEY_PAUSE_STT: str       = "ctrl+alt+p"
HOTKEY_CLEAR_CONTEXT: str   = "ctrl+alt+c"

# ── Offline fallback ──────────────────────────────────────────────────────────
OFFLINE_STT_ENABLED: bool   = False   # Set True to enable Vosk fallback
VOSK_MODEL_PATH: str        = str(ROOT_DIR / "models" / "vosk-model-small-en-us")

# ── UI / Theming ──────────────────────────────────────────────────────────────
THEME = {
    "bg":           "rgba(15, 15, 20, 210)",
    "text":         "#E8F4FD",
    "accent":       "#00D4FF",
    "bullet":       "#7FFF7F",
    "dim":          "#888888",
    "border":       "rgba(0, 212, 255, 80)",
    "font_family":  "Segoe UI",
    "font_size_q":  13,
    "font_size_b":  14,
}
