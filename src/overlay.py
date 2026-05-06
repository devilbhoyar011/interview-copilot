"""
overlay.py — PyQt5 ghost overlay window
Applies WDA_EXCLUDEFROMCAPTURE so Zoom/Teams cannot capture it.
Runs in the main Qt thread; receives updates via Qt signals (thread-safe).
"""

import ctypes
import logging
import platform
import sys
from typing import Optional

from PyQt5.QtCore import (
    Qt, QTimer, pyqtSignal, QObject, QPoint, QSize, pyqtSlot
)
from PyQt5.QtGui import (
    QColor, QFont, QPainter, QPainterPath, QScreen, QCursor
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSizePolicy, QGraphicsDropShadowEffect
)

from config import (
    OVERLAY_WIDTH, OVERLAY_HEIGHT, OVERLAY_X, OVERLAY_Y,
    OVERLAY_OPACITY, WDA_EXCLUDEFROMCAPTURE, THEME
)

logger = logging.getLogger("overlay")
IS_WINDOWS = platform.system() == "Windows"


# ── Signal Bridge (thread-safe communication) ──────────────────────────────────

class OverlayBridge(QObject):
    """
    Qt signals that can be emitted from any thread.
    The overlay connects to these to receive updates safely.
    """
    update_question_signal  = pyqtSignal(str)
    update_bullets_signal   = pyqtSignal(str)
    stream_token_signal     = pyqtSignal(str)
    set_status_signal       = pyqtSignal(str)   # "live" | "paused" | "connecting"
    toggle_visibility_signal = pyqtSignal()
    clear_signal             = pyqtSignal()

bridge = OverlayBridge()


# ── Draggable Title Bar ────────────────────────────────────────────────────────

class TitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos: Optional[QPoint] = None
        self.setFixedHeight(32)
        self.setCursor(Qt.SizeAllCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.window().frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos:
            self.window().move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ── Main Overlay Window ────────────────────────────────────────────────────────

class GhostOverlay(QWidget):
    """
    Frameless, always-on-top, semi-transparent overlay.
    Invisible to Zoom/Teams/OBS via SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE).
    """

    def __init__(self):
        super().__init__()
        self._stream_buffer = ""
        self._is_streaming = False
        self._capture_excluded = False

        self._setup_window()
        self._build_ui()
        self._apply_capture_exclusion()
        self._connect_signals()
        self._position_top_right()

    # ── Window Setup ───────────────────────────────────────────────────────────

    def _setup_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint |   # Always on top
            Qt.FramelessWindowHint     |   # No title bar / borders
            Qt.Tool                    |   # Hidden from taskbar
            Qt.WindowDoesNotAcceptFocus    # Don't steal focus from interview app
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowOpacity(OVERLAY_OPACITY)
        self.resize(OVERLAY_WIDTH, OVERLAY_HEIGHT)

    def _apply_capture_exclusion(self) -> None:
        """Apply WDA_EXCLUDEFROMCAPTURE — makes window invisible to screen capture APIs."""
        if not IS_WINDOWS:
            logger.info("Screen capture exclusion: Windows only — skipped on %s", platform.system())
            return
        try:
            hwnd = int(self.winId())
            result = ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
            if result:
                self._capture_excluded = True
                logger.info("✓ WDA_EXCLUDEFROMCAPTURE applied (HWND: %d)", hwnd)
                self._update_status_label("🔴 LIVE  •  invisible to screen share")
            else:
                error_code = ctypes.GetLastError()
                logger.warning("SetWindowDisplayAffinity failed: error %d", error_code)
        except Exception as e:
            logger.error("Capture exclusion failed: %s", e)

    def _position_top_right(self) -> None:
        """Auto-position top-right of primary screen if OVERLAY_X == -1."""
        if OVERLAY_X == -1:
            screen: QScreen = QApplication.primaryScreen()
            geo = screen.availableGeometry()
            x = geo.right() - OVERLAY_WIDTH - 20
            y = OVERLAY_Y
        else:
            x, y = OVERLAY_X, OVERLAY_Y
        self.move(x, y)

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Title bar
        title_bar = self._make_title_bar()
        layout.addWidget(title_bar)

        # Content area
        content = QWidget()
        content.setObjectName("content")
        content.setStyleSheet(f"""
            QWidget#content {{
                background-color: {THEME['bg']};
                border: 1px solid {THEME['border']};
                border-top: none;
                border-bottom-left-radius: 10px;
                border-bottom-right-radius: 10px;
            }}
        """)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(14, 10, 14, 12)
        content_layout.setSpacing(6)

        # Question label
        self.question_label = QLabel("Waiting for question...")
        self.question_label.setWordWrap(True)
        self.question_label.setStyleSheet(f"""
            color: {THEME['dim']};
            font-family: '{THEME['font_family']}';
            font-size: {THEME['font_size_q']}px;
            font-style: italic;
            padding-bottom: 4px;
            border-bottom: 1px solid rgba(255,255,255,20);
        """)
        content_layout.addWidget(self.question_label)

        # Bullets label
        self.bullets_label = QLabel("")
        self.bullets_label.setWordWrap(True)
        self.bullets_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.bullets_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.bullets_label.setStyleSheet(f"""
            color: {THEME['text']};
            font-family: '{THEME['font_family']}';
            font-size: {THEME['font_size_b']}px;
            line-height: 160%;
            padding: 4px 0px;
        """)
        content_layout.addWidget(self.bullets_label, stretch=1)

        # Button row
        btn_row = self._make_button_row()
        content_layout.addWidget(btn_row)

        layout.addWidget(content, stretch=1)

    def _make_title_bar(self) -> QWidget:
        bar = TitleBar(self)
        bar.setStyleSheet(f"""
            background-color: rgba(10, 10, 15, 220);
            border-top-left-radius: 10px;
            border-top-right-radius: 10px;
            border: 1px solid {THEME['border']};
            border-bottom: none;
        """)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 0, 8, 0)

        # Status dot + text
        self.status_label = QLabel("● CONNECTING")
        self.status_label.setStyleSheet(f"""
            color: {THEME['accent']};
            font-family: '{THEME['font_family']}';
            font-size: 11px;
            font-weight: bold;
            letter-spacing: 1px;
        """)
        layout.addWidget(self.status_label)
        layout.addStretch()

        # Timer label
        self.timer_label = QLabel("00:00")
        self.timer_label.setStyleSheet(f"""
            color: {THEME['dim']};
            font-family: 'Courier New';
            font-size: 11px;
        """)
        layout.addWidget(self.timer_label)
        layout.addSpacing(8)

        # Close button
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet("""
            QPushButton { background: rgba(220,50,50,150); color: white; border-radius: 10px;
                          font-size: 10px; border: none; }
            QPushButton:hover { background: rgba(220,50,50,220); }
        """)
        close_btn.clicked.connect(self.hide)
        layout.addWidget(close_btn)

        # Session timer
        self._elapsed = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick_timer)
        self._timer.start(1000)

        return bar

    def _make_button_row(self) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(6)

        btn_style = f"""
            QPushButton {{
                background: rgba(255,255,255,15);
                color: {THEME['dim']};
                border: 1px solid rgba(255,255,255,30);
                border-radius: 4px;
                font-family: '{THEME['font_family']}';
                font-size: 11px;
                padding: 3px 10px;
            }}
            QPushButton:hover {{
                background: rgba(255,255,255,30);
                color: white;
            }}
        """

        for label, slot in [("PAUSE", self._toggle_pause), ("CLEAR", self._clear),
                              ("SIZE+", self._size_up),   ("SIZE−", self._size_down)]:
            btn = QPushButton(label)
            btn.setStyleSheet(btn_style)
            btn.clicked.connect(slot)
            layout.addWidget(btn)

        layout.addStretch()
        return row

    def _update_status_label(self, text: str) -> None:
        if hasattr(self, "status_label"):
            self.status_label.setText(text)

    # ── Signal Connections ─────────────────────────────────────────────────────

    def _connect_signals(self) -> None:
        bridge.update_question_signal.connect(self._on_update_question)
        bridge.update_bullets_signal.connect(self._on_update_bullets)
        bridge.stream_token_signal.connect(self._on_stream_token)
        bridge.set_status_signal.connect(self._on_set_status)
        bridge.toggle_visibility_signal.connect(self._toggle_visibility)
        bridge.clear_signal.connect(self._clear)

    @pyqtSlot(str)
    def _on_update_question(self, text: str) -> None:
        short = text[:80] + ("…" if len(text) > 80 else "")
        self.question_label.setText(f'Q: "{short}"')
        self.question_label.setStyleSheet(
            self.question_label.styleSheet().replace(THEME["dim"], THEME["accent"])
        )
        # Start streaming mode
        self._stream_buffer = ""
        self._is_streaming = True
        self.bullets_label.setText("...")

    @pyqtSlot(str)
    def _on_stream_token(self, token: str) -> None:
        """Show tokens as they stream in."""
        if self._is_streaming:
            self._stream_buffer += token
            self.bullets_label.setText(self._stream_buffer)

    @pyqtSlot(str)
    def _on_update_bullets(self, text: str) -> None:
        """Final complete response — replace streaming buffer."""
        self._is_streaming = False
        self._stream_buffer = ""
        # Colorize • bullets
        html_lines = []
        for line in text.split("\n"):
            if line.startswith("• "):
                rest = line[2:]
                html_lines.append(
                    f'<span style="color:{THEME["bullet"]}">• </span>'
                    f'<span style="color:{THEME["text"]}">{rest}</span>'
                )
            else:
                html_lines.append(f'<span style="color:{THEME["dim"]}">{line}</span>')
        self.bullets_label.setText("<br>".join(html_lines))

    @pyqtSlot(str)
    def _on_set_status(self, status: str) -> None:
        status_map = {
            "live":         f'<span style="color:#FF4444">●</span> LIVE  •  invisible to screen share',
            "paused":       f'<span style="color:#FFAA00">●</span> PAUSED',
            "connecting":   f'<span style="color:{THEME["accent"]}">●</span> CONNECTING',
            "disconnected": f'<span style="color:#FF4444">●</span> DISCONNECTED — retrying',
            "connected":    f'<span style="color:#44FF44">●</span> LIVE  •  invisible to screen share',
        }
        self.status_label.setText(status_map.get(status, status))

    # ── Button Handlers ────────────────────────────────────────────────────────

    _paused = False

    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        bridge.set_status_signal.emit("paused" if self._paused else "live")

    def _clear(self) -> None:
        self.question_label.setText("Waiting for question...")
        self.bullets_label.setText("")
        self._stream_buffer = ""

    def _size_up(self) -> None:
        w, h = self.width(), self.height()
        self.resize(min(w + 40, 800), min(h + 30, 600))

    def _size_down(self) -> None:
        w, h = self.width(), self.height()
        self.resize(max(w - 40, 300), max(h - 30, 180))

    @pyqtSlot()
    def _toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def _tick_timer(self) -> None:
        self._elapsed += 1
        m, s = divmod(self._elapsed, 60)
        self.timer_label.setText(f"{m:02d}:{s:02d}")

    # ── Override paint to get rounded corners ──────────────────────────────────

    def paintEvent(self, event) -> None:
        # Background is handled by child widgets; no-op here keeps transparency
        pass


# ── Public API used by main.py ────────────────────────────────────────────────

def push_question(text: str) -> None:
    """Thread-safe: update the question line."""
    bridge.update_question_signal.emit(text)

def push_bullets(text: str) -> None:
    """Thread-safe: set the final bullet points."""
    bridge.update_bullets_signal.emit(text)

def push_stream_token(token: str) -> None:
    """Thread-safe: append a streaming token."""
    bridge.stream_token_signal.emit(token)

def set_status(status: str) -> None:
    """Thread-safe: update status indicator."""
    bridge.set_status_signal.emit(status)

def toggle_overlay() -> None:
    """Thread-safe: show/hide the overlay."""
    bridge.toggle_visibility_signal.emit()

def clear_overlay() -> None:
    """Thread-safe: clear content."""
    bridge.clear_signal.emit()
