"""
stt.py — Web Speech API bridge (UPGRADED)
Zero cost. Zero API key. Uses browser's built-in speech recognition.
Works: Chrome, Edge (best). Firefox: partial. Safari: no.

Architecture:
  Browser Web Speech API → WebSocket → main.py → LLM
  (replaces Deepgram entirely)

Filler word filter: ignores "um", "uh", "okay so", etc.
Rolling 30s context buffer included.
"""

import logging
from collections import deque
from datetime import datetime, timedelta
from typing import Callable, Optional

from config import CONTEXT_WINDOW_SECONDS, MIN_TRANSCRIPT_LENGTH

logger = logging.getLogger("stt")

# ── Filler word filter ────────────────────────────────────────────────────────
FILLER_PHRASES = {
    "um", "uh", "hmm", "ah", "er", "okay", "okay so", "so um",
    "you know", "like", "right", "alright", "well", "let me think",
    "good question", "that's a good question", "great question",
    "so yeah", "yeah", "yes", "no", "okay thank you", "thank you",
}

def _is_filler(text: str) -> bool:
    cleaned = text.lower().strip().rstrip(".,!?")
    if len(cleaned) < MIN_TRANSCRIPT_LENGTH:
        return True
    if cleaned in FILLER_PHRASES:
        return True
    # All words are filler
    words = cleaned.split()
    if all(w in FILLER_PHRASES for w in words):
        return True
    return False


# ── Rolling context buffer ────────────────────────────────────────────────────
class TranscriptContext:
    def __init__(self, window_seconds: int = CONTEXT_WINDOW_SECONDS):
        self.window = window_seconds
        self._entries: deque = deque()

    def add(self, text: str) -> None:
        self._entries.append((datetime.now(), text))
        self._prune()

    def _prune(self) -> None:
        cutoff = datetime.now() - timedelta(seconds=self.window)
        while self._entries and self._entries[0][0] < cutoff:
            self._entries.popleft()

    def get_context(self) -> str:
        self._prune()
        return " ".join(t for _, t in self._entries)

    def clear(self) -> None:
        self._entries.clear()


# ── Web Speech STT (browser-side, server just receives text) ──────────────────
class WebSpeechSTT:
    """
    No Deepgram. No API key.
    Browser runs Web Speech API → sends final transcript text over WebSocket.
    This class receives that text, filters fillers, manages context.
    Audio bytes NOT used — browser does all STT locally.
    """

    def __init__(
        self,
        on_transcript: Callable[[str, str], None],
        on_error: Optional[Callable] = None,
        on_status: Optional[Callable] = None,
    ):
        self.on_transcript = on_transcript
        self.on_error   = on_error   or (lambda e: logger.error(e))
        self.on_status  = on_status  or (lambda s: logger.info(s))
        self.context    = TranscriptContext()
        self._paused    = False

    async def start(self) -> None:
        # No connection needed — browser handles STT
        self.on_status("connected")
        logger.info("Web Speech STT ready (browser-side recognition)")

    async def stop(self) -> None:
        self.on_status("disconnected")

    def receive_transcript(self, text: str, is_final: bool) -> None:
        """
        Called by main.py WebSocket handler when browser sends transcript.
        Replaces send_audio() from Deepgram version.
        """
        if self._paused:
            return

        text = text.strip()

        if not is_final:
            self.on_status(f"partial:{text}")
            return

        if _is_filler(text):
            logger.debug("Filtered filler: %s", text)
            return

        self.context.add(text)
        full_context = self.context.get_context()
        logger.info("Transcript: %s", text)
        self.on_transcript(text, full_context)

    def send_audio(self, audio_bytes: bytes) -> None:
        # No-op: Web Speech runs in browser, not server
        pass

    def clear_context(self) -> None:
        self.context.clear()

    def set_paused(self, paused: bool) -> None:
        self._paused = paused


def create_stt(on_transcript, on_error=None, on_status=None):
    logger.info("Using Web Speech API STT — zero cost, zero key")
    return WebSpeechSTT(on_transcript, on_error, on_status)
