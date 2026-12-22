"""Recursos do Tubee desktop."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "desktop"))
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QFrame
from fosforo import FloatingFrame, stylesheet as shared_stylesheet
from silica3.glass import SILVER, album_light


class GlassPanel(QFrame):
    """Navegação e acervo compartilham a mesma superfície da janela."""
    tints = None

    def paintEvent(self, event):
        if self.objectName() == "toolbar" or not self.tints:
            return
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            clip = QPainterPath()
            clip.addRoundedRect(rect, 22, 22)
            painter.setClipPath(clip)
            painter.fillRect(rect, QColor(25, 25, 27, 225))
            painter.setOpacity(.55)
            album_light(painter, rect, QPointF(150, 200), 480, self.tints)


def stylesheet():
    return shared_stylesheet(SILVER.name(), """
    QMainWindow, QWidget#browse, QStackedWidget, QScrollArea,
    QScrollArea > QWidget, QWidget#playerHeader, QWidget#queuePanel {
        background: transparent; border: none;
    }
    QLineEdit {background: rgba(15,15,18,105); border:1px solid rgba(245,245,248,56); border-radius:15px}
    QLineEdit:focus {border:1px solid @accent}
    QFrame#posterCard, QFrame#mediaCard, QFrame#queueCard, QFrame#episodeRow {
        background: rgba(255,255,255,12); border:1px solid rgba(255,255,255,22); border-radius:14px;
    }
    QPushButton {
        background: rgba(245,245,248,14); border: 1px solid transparent;
        border-radius: 17px; padding: 8px 12px; color: #e5e5e7;
    }
    QPushButton:hover { background: #3b3c41; border-color: transparent; color: white; }
    QPushButton:pressed { background: #45464c; padding: 8px 12px; }
    QPushButton#viewToggle[active="true"] {
        color: @accent; background: #393a3e; border-color: transparent;
    }
    QPushButton#btnGold, QPushButton#primario, QPushButton#btnPlay {
        background: @accent; color: #111315; border: 1px solid transparent;
    }
    QPushButton#btnGold:pressed, QPushButton#primario:pressed, QPushButton#btnPlay:pressed {
        background: @accent; padding: 8px 12px;
    }
    QPushButton:disabled { background: #242529; color: #929398; }
    QPushButton:focus, QPushButton#viewToggle:focus { border: 1px solid @accent; }
    QPushButton#btnGold:focus, QPushButton#primario:focus, QPushButton#btnPlay:focus {
        border: 1px solid #111315;
    }
    QLabel#sectionHeading {font-size:20px}
    QLabel#wordmark {font-size:21px}
    QFrame#mediaCard, QFrame#posterCard {background:transparent; border-color:transparent}
    QFrame#mediaCard:hover, QFrame#posterCard:hover {background:rgba(245,250,255,12); border-color:#718799}
    QPushButton#searchAction {background:transparent; color:#c6d5e1}
    QPushButton#searchAction:hover {background:#343b43}
    QPushButton#windowControl:hover { border-color: transparent; }
    """)


def player_controls():
    accent = SILVER.name()
    return f"""QWidget#playerControls {{
        background: rgba(24,24,26,220);
        border: none; border-radius: 19px;
    }}
    #playerControls QPushButton {{
        background: transparent; border: 1px solid transparent; border-radius: 16px;
        padding: 0; color: #c9cbcd; font-size: 14px; font-weight: 500;
    }}
    #playerControls QPushButton:hover {{ background: #37393e; }}
    #playerControls QPushButton:pressed {{ background: #484b50; padding: 0; }}
    #playerControls QPushButton:focus {{ border-color: {accent}; }}
    #playerControls QPushButton::menu-indicator {{ image: none; width: 0; }}
    #playerControls QLabel {{ font-size: 14px; color: #c3c4c7; }}
    #playerControls QSlider::groove:horizontal {{
        background: #56585c; height: 6px; border: none; border-radius: 3px;
    }}
    #playerControls QSlider::sub-page:horizontal {{
        background: {accent}; margin: 0; border-radius: 3px;
    }}
    #playerControls QSlider::handle:horizontal {{
        background: {accent}; width: 16px; margin: -5px 0; border: none; border-radius: 8px;
    }}
    #playerControls QSlider::handle:horizontal:hover {{ background: #ffffff; }}
    QMenu {{ background: #242529; padding: 6px; border: 1px solid #44464a; }}
    QMenu::item {{ padding: 7px 24px; }}
    QMenu::item:selected {{ background: #414349; }}
    """


def fmt_size(num_bytes: int) -> str:
    if not num_bytes or num_bytes <= 0:
        return ""
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            if unit in ("B", "KB"):
                return f"{int(round(val))} {unit}"
            return f"{val:.2f}".replace(".", ",") + f" {unit}"
        val /= 1024.0
    return ""


def fmt_duration_long(seconds: float) -> str:
    total = int(round(seconds or 0))
    if total <= 0:
        return ""
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m:02d}min" if m else f"{h}h"
    if m > 0:
        return f"{m} min {s:02d} s" if s and m < 60 else f"{m} min"
    return f"{s} s"


def fmt_duration_short(seconds: float) -> str:
    total = int(round(seconds or 0))
    if total <= 0:
        return ""
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


MEDIA_TYPE_LABELS = {
    "anime": "Anime",
    "serie": "Série",
    "filme": "Filme",
    "curso": "Curso",
    "outro": "Coleção",
}

STATUS_LABELS = {
    "assistindo": "Assistindo",
    "concluido": "Concluído",
    "na_fila": "Na fila",
    "pausado": "Pausado",
}

LANG_FLAGS = {
    "pt": "🇧🇷",
    "en": "🇺🇸",
    "ja": "🇯🇵",
    "es": "🇪🇸",
    "fr": "🇫🇷",
    "de": "🇩🇪",
    "it": "🇮🇹",
    "ko": "🇰🇷",
    "zh": "🇨🇳",
    "ru": "🇷🇺",
}
