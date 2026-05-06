"""
llm.py — Ollama local LLM (UPGRADED)
New: resume injection, model switcher, smarter prompts.
Zero cost. Zero API key.
"""

import asyncio
import json
import logging
from typing import Callable, Optional

import httpx

logger = logging.getLogger("llm")

OLLAMA_URL = "http://localhost:11434/api/generate"

# Default model — changeable at runtime via set_model()
OLLAMA_MODEL = "phi3.5:3.8b-mini-instruct-q4_K_M"

# ── Resume context (injected into every prompt) ───────────────────────────────
_resume_text: str = ""

def set_resume(text: str) -> None:
    global _resume_text
    _resume_text = text.strip()
    logger.info("Resume loaded (%d chars)", len(_resume_text))

def get_resume() -> str:
    return _resume_text

def set_model(model: str) -> None:
    global OLLAMA_MODEL
    OLLAMA_MODEL = model
    logger.info("Ollama model switched to: %s", model)

def get_model() -> str:
    return OLLAMA_MODEL

# ── Available models to show in UI ───────────────────────────────────────────
AVAILABLE_MODELS = [
    {"id": "phi3.5:mini",   "label": "Phi 3.5 Mini (2.5GB) — recommended"},
    {"id": "llama3.2:3b",   "label": "Llama 3.2 3B (3GB)"},
    {"id": "gemma2:2b",     "label": "Gemma 2 2B (2GB) — lightest"},
    {"id": "qwen2.5:3b",    "label": "Qwen 2.5 3B (3GB)"},
    {"id": "llama3.1:8b",   "label": "Llama 3.1 8B (8GB) — best quality"},
]

# ── Prompt builder ────────────────────────────────────────────────────────────
BASE_PROMPT = """You are an elite technical interview coach.
Give EXACTLY 3-4 bullet points the candidate should say.

STRICT FORMAT — no exceptions:
• [direct answer / definition, max 15 words]
• [concrete example or use-case]
• [edge case, trade-off, or complexity]
• [pro tip or follow-up the interviewer will love — optional]

NO preamble. NO "Here are some points". ONLY lines starting with •."""

BEHAVIORAL_KEYWORDS    = ["tell me about","describe a time","give an example","strengths","weakness","walk me through","about yourself"]
SYSTEM_DESIGN_KEYWORDS = ["design a","design an","build a","architect","scale","distributed","microservice"]

def _detect_type(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in BEHAVIORAL_KEYWORDS):    return "BEHAVIORAL"
    if any(k in lower for k in SYSTEM_DESIGN_KEYWORDS): return "SYSTEM DESIGN"
    return "TECHNICAL"

def _build_prompt(latest: str, context: str) -> str:
    parts = [BASE_PROMPT]

    if _resume_text:
        parts.append(f"\n[CANDIDATE RESUME CONTEXT]:\n{_resume_text[:800]}")

    if context and context != latest:
        earlier = context.replace(latest, "").strip()
        if earlier:
            parts.append(f"\n[RECENT CONVERSATION]: {earlier[-300:]}")

    q_type = _detect_type(latest)
    parts.append(f"\n[{q_type} QUESTION]: {latest}")
    return "\n".join(parts)


# ── Main LLM class ─────────────────────────────────────────────────────────────
class OllamaLLM:
    def __init__(self, on_suggestion, on_stream_token=None, on_error=None):
        self.on_suggestion   = on_suggestion
        self.on_stream_token = on_stream_token or (lambda t: None)
        self.on_error        = on_error or (lambda e: logger.error(e))
        self._pending: Optional[asyncio.Task] = None

    async def get_suggestion(self, latest_text: str, full_context: str) -> None:
        if self._pending and not self._pending.done():
            self._pending.cancel()
        self._pending = asyncio.create_task(self._stream(latest_text, full_context))

    def get_suggestion_sync(self, latest_text: str, full_context: str) -> None:
        loop = asyncio.get_event_loop()
        asyncio.run_coroutine_threadsafe(
            self.get_suggestion(latest_text, full_context), loop
        )

    async def _stream(self, latest_text: str, full_context: str) -> None:
        prompt  = _build_prompt(latest_text, full_context)
        payload = {
            "model":  OLLAMA_MODEL,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": 0.2,
                "num_predict": 220,
                "stop": ["\n\n\n", "Question:", "USER:"],
            },
        }

        full_response = ""
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                async with client.stream("POST", OLLAMA_URL, json=payload) as resp:
                    if resp.status_code != 200:
                        raise ConnectionError(f"Ollama {resp.status_code} — is 'ollama serve' running?")
                    async for line in resp.aiter_lines():
                        if not line: continue
                        data  = json.loads(line)
                        token = data.get("response", "")
                        full_response += token
                        self.on_stream_token(token)
                        if data.get("done"): break

            self.on_suggestion(self._clean(full_response))

        except asyncio.CancelledError:
            pass
        except httpx.ConnectError:
            msg = "• Ollama not running!\n• Open CMD → ollama serve\n• Then restart app"
            self.on_suggestion(msg)
        except Exception as e:
            self.on_suggestion(f"• Error: {str(e)[:100]}")

    @staticmethod
    def _clean(text: str) -> str:
        out = []
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line: continue
            if line.startswith(("- ", "* ")): line = "• " + line[2:]
            elif line.startswith(("–", "—")):  line = "• " + line[1:].strip()
            out.append(line)
        return "\n".join(out)


def create_llm(on_suggestion, on_stream_token=None, on_error=None):
    logger.info("Ollama LLM ready (model: %s)", OLLAMA_MODEL)
    return OllamaLLM(on_suggestion, on_stream_token, on_error)
