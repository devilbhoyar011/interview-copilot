# interview_copilot.spec
# Build: pyinstaller interview_copilot.spec
# Output: dist/InterviewCopilot.exe (~80-95MB with Qt bundled)

import sys
from pathlib import Path

block_cipher = None

# Collect all data files
added_files = [
    # Static control panel
    ("static", "static"),
    # .env.example (user copies to .env)
    (".env.example", "."),
]

a = Analysis(
    ["src/main.py"],
    pathex=[str(Path(".").resolve())],
    binaries=[],
    datas=added_files,
    hiddenimports=[
        # PyQt5
        "PyQt5",
        "PyQt5.QtCore",
        "PyQt5.QtGui",
        "PyQt5.QtWidgets",
        "PyQt5.sip",
        # Deepgram
        "deepgram",
        "deepgram.clients",
        "deepgram.clients.listen",
        "websockets",
        # OpenAI
        "openai",
        "openai.resources",
        "httpx",
        # FastAPI/Uvicorn
        "fastapi",
        "uvicorn",
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        # Misc
        "keyboard",
        "dotenv",
        "anyio",
        "anyio._backends._asyncio",
        "starlette",
        "starlette.staticfiles",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "numpy",
        "PIL",
        "cv2",
        "pandas",
        "jupyter",
        "IPython",
        "notebook",
        "pytest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="InterviewCopilot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,       # Keep console for debug output; set False for silent launch
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon="assets/icon.ico",   # Uncomment when icon is added
    version_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="InterviewCopilot",
)

# ── Build instructions ────────────────────────────────────────────────────────
# 1. Activate venv:      call venv\Scripts\activate
# 2. Build:              pyinstaller interview_copilot.spec
# 3. Output:             dist\InterviewCopilot\InterviewCopilot.exe
# 4. Distribute:         zip the dist\InterviewCopilot\ folder
#    Users put .env in same folder as the .exe
