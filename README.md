# 🎯 Interview Copilot

Real-time AI interview assistant with ghost overlay — **invisible to Zoom/Teams screen capture**.

```
Mic → Deepgram Live WS → GPT-4o → PyQt5 Ghost Overlay
      (~200ms)           (~800ms)    (WDA_EXCLUDEFROMCAPTURE)
```

---

## ⚡ Quick Start (Windows)

### First-time Setup
```
1. Double-click setup.bat
2. Fill in .env with your API keys (Notepad will open automatically)
3. Save .env and close Notepad
```

### Launch
```
Double-click start.bat
```

That's it. The ghost overlay appears top-right. Control panel opens in your browser.

---

## 🔑 Getting API Keys

| Key | Source | Cost |
|-----|--------|------|
| `DEEPGRAM_API_KEY` | [console.deepgram.com](https://console.deepgram.com) | **Free** — 200 hrs/month |
| `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com/api-keys) | ~$0.01 per question |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Browser (localhost:8080)                                    │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Control Panel (index.html)                          │   │
│  │  getUserMedia → ScriptProcessor → WebSocket /mic     │   │
│  │  WebSocket /updates ← live transcript + suggestions  │   │
│  └─────────────────────────────────────────────────────┘   │
└──────────────────┬──────────────────────────────────────────┘
                   │ PCM-16LE audio chunks (WebSocket)
┌──────────────────▼──────────────────────────────────────────┐
│  main.py — FastAPI + asyncio orchestrator                   │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │   stt.py     │    │   llm.py     │    │  overlay.py   │  │
│  │  Deepgram    │───▶│  GPT-4o      │───▶│  PyQt5 Ghost  │  │
│  │  Live WS     │    │  Streaming   │    │  Window       │  │
│  │  ~200ms STT  │    │  ~800ms LLM  │    │  WDA_EXCLUDE  │  │
│  └──────────────┘    └──────────────┘    └───────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### File Structure
```
interview-copilot/
├── src/
│   ├── main.py       — FastAPI server + orchestrator + hotkeys
│   ├── overlay.py    — PyQt5 ghost window (Windows capture exclusion)
│   ├── stt.py        — Deepgram Live streaming STT + context buffer
│   ├── llm.py        — GPT-4o streaming suggestions
│   └── config.py     — All settings + constants
├── static/
│   └── index.html    — Control panel (mic capture + live display)
├── setup.bat         — One-click Windows installer
├── start.bat         — One-click launcher
├── interview_copilot.spec  — PyInstaller build config
├── requirements.txt
└── .env.example
```

---

## 🖥️ Ghost Overlay

The overlay runs as a PyQt5 frameless window with:

- **`WDA_EXCLUDEFROMCAPTURE` (0x11)** — Windows API that tells the DWM compositor to exclude this window from all screen capture APIs
- Works with: Zoom, Teams, Google Meet, OBS, Windows+Shift+S, PrintScreen
- **Drag** the title bar to reposition
- **Resize** with SIZE+ / SIZE− buttons

### Overlay Controls
| Button | Action |
|--------|--------|
| PAUSE | Stops STT processing (overlay stays visible) |
| CLEAR | Clears context and suggestions |
| SIZE+ | Increase overlay size |
| SIZE− | Decrease overlay size |
| ✕ | Hide overlay (use Ctrl+Alt+G to show again) |

---

## ⌨️ Hotkeys

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+G` | Toggle overlay visibility |
| `Ctrl+Alt+P` | Pause / Resume STT |
| `Ctrl+Alt+C` | Clear context window |

---

## ⏱️ Latency Breakdown

| Stage | Time | Notes |
|-------|------|-------|
| Browser mic chunk → server | ~10ms | WebSocket over localhost |
| Deepgram Live endpointing | ~200–400ms | After sentence-ending silence |
| GPT-4o first token | ~300–500ms | Streaming; overlay updates in real time |
| GPT-4o full response | ~800–1200ms | 3–4 bullets |
| **Total (question → bullets)** | **~1–1.5s** | ✅ Under 2s target |

---

## 📦 Building .exe

```batch
call venv\Scripts\activate
pyinstaller interview_copilot.spec
```

Output: `dist\InterviewCopilot\InterviewCopilot.exe`

To distribute:
1. Zip the entire `dist\InterviewCopilot\` folder
2. User unzips it, drops their `.env` in the same folder as the `.exe`
3. Double-click `InterviewCopilot.exe`

---

## 🔌 Offline / No API Key Mode

**No API keys?** The app runs in demo mode:
- STT is disabled (no Deepgram key) — mic still captured but not transcribed
- LLM shows template responses per question type (technical / behavioral / system design)

**Full offline STT (Vosk):**
1. Download a Vosk model: https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
2. Unzip to `models/vosk-model-small-en-us-0.15/`
3. In `.env`: `OFFLINE_STT_ENABLED=true`
4. Uncomment `vosk` in `requirements.txt`, reinstall

---

## 🧪 Testing Checklist

### Basic functionality
- [ ] `setup.bat` completes without errors
- [ ] `start.bat` opens overlay + control panel
- [ ] Status badge shows `● LIVE`
- [ ] Clicking mic button starts audio capture (waveform appears)

### STT
- [ ] Speak 5+ words → transcript appears in control panel within 2s
- [ ] Partial transcripts appear while speaking
- [ ] `Ctrl+Alt+P` pauses transcript updates

### LLM
- [ ] After transcript fires → suggestion appears within 1.5s
- [ ] Bullets start with `•`
- [ ] Streaming tokens appear in real-time (not all at once)
- [ ] Latency badge shows ms in control panel

### Ghost Overlay
- [ ] Overlay visible top-right of screen
- [ ] Overlay shows question + bullets
- [ ] **Zoom test**: start a Zoom screen share → overlay NOT visible in shared screen
- [ ] **Teams test**: start a Teams screen share → overlay NOT visible
- [ ] Drag overlay to new position
- [ ] `Ctrl+Alt+G` hides and shows overlay

### Hotkeys
- [ ] `Ctrl+Alt+G` toggles overlay while Zoom is focused
- [ ] `Ctrl+Alt+C` clears context + overlay text
- [ ] `Ctrl+Alt+P` toggles pause (status badge updates)

### Edge cases
- [ ] Disconnect internet → STT shows "DISCONNECTED", reconnects in ~2s
- [ ] Background noise → short non-sentences filtered (MIN_TRANSCRIPT_LENGTH=20)
- [ ] Fast question → previous in-flight LLM request cancelled, new one starts

---

## ⚙️ Configuration Reference

Edit `src/config.py` to tune behavior:

| Setting | Default | Description |
|---------|---------|-------------|
| `DG_ENDPOINTING_MS` | 400 | Silence duration before transcript fires (ms) |
| `CONTEXT_WINDOW_SECONDS` | 30 | Rolling transcript history for LLM context |
| `MIN_TRANSCRIPT_LENGTH` | 20 | Minimum chars to trigger LLM (filters filler words) |
| `LLM_MAX_TOKENS` | 200 | Maximum tokens in suggestion (controls bullet count) |
| `OVERLAY_OPACITY` | 0.92 | Overlay transparency (0.0–1.0) |
| `OVERLAY_WIDTH/HEIGHT` | 460×280 | Default overlay size |

---

## 🚨 Known Limitations

1. **WDA_EXCLUDEFROMCAPTURE**: Works on Windows 10 21H2+ and Windows 11. Older Windows 10 builds (pre-2021) use `WDA_MONITOR (0x1)` which only excludes from PrintScreen, not from Zoom. The code handles this gracefully.

2. **Zoom "Advanced Screen Share"** (shares a specific application window): This mode can potentially capture the overlay if the user accidentally selects it. Standard "Share Screen" / "Share Desktop" is excluded correctly.

3. **Phone overlay**: Android `SYSTEM_ALERT_WINDOW` (overlay) is heavily restricted on Android 12+ and requires user to grant special permission manually. iOS has no overlay API. Not recommended for production use.

4. **Corporate networks**: If your company's firewall blocks WebSocket connections, the mic WS (localhost) still works fine since it never leaves the machine. The Deepgram and OpenAI connections do require outbound HTTPS/WSS on port 443.

---

## 📞 Troubleshooting

**Overlay not visible?**
→ Check your screen's display scaling. With 150% scaling, the overlay may appear off-screen. Press `Ctrl+Alt+G` twice to reset, then drag it into position.

**"Hotkey registration failed"?**
→ Run `start.bat` as Administrator, or use the control panel pause/clear buttons instead.

**High latency (>2s)?**
→ Check `DG_ENDPOINTING_MS` in config.py. Higher = fewer false fires but slower. Set to 300 for faster response.

**STT fires on background noise?**
→ Increase `MIN_TRANSCRIPT_LENGTH` to 30–40. Or use a directional mic / headset.
