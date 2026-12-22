"""Sílica para a estante e os leitores do Lêgal."""
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QSizePolicy, QStyle, QStyledItemDelegate

# O instalador coloca o módulo ao lado do aplicativo. No projeto ele é compartilhado.
if not Path(__file__).with_name("fosforo.py").is_file():
    sys.path.append(str(Path(__file__).resolve().parents[2] / "desktop"))
from fosforo import FloatingFrame
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QHBoxLayout, QWidget
from silica3 import ACCENTS, IconButton, STYLE, LIGHT_STYLE, component_style
from silica3.glass import Blur, album_light, cover_tints, glass

COVER_LIGHT = Qt.ItemDataRole.UserRole + 2


class BookFrame(FloatingFrame):
    def __init__(self, host):
        super().__init__(host)
        self.blur = Blur()

    def controls(self):
        box = QWidget(self)
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        host = self.window()
        for icon, name, action in (("minimize", "Minimizar", host.showMinimized),
                                   ("maximize", "Maximizar", self.toggle_size),
                                   ("close", "Fechar", host.close)):
            button = IconButton(icon, name)
            button.setObjectName("windowControl")
            button.clicked.connect(action)
            row.addWidget(button)
            if icon == "maximize":
                self.max_button = button
        return box

    def eventFilter(self, host, event):
        result = super().eventFilter(host, event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "max_button"):
            self.max_button.icon_key = "restore" if host.isMaximized() else "maximize"
            self.max_button.update()
        return result

    def paintEvent(self, event):
        host = self.window()
        m = 0 if host.isFullScreen() or host.isMaximized() else self.margin
        rect = QRectF(self.rect()).adjusted(m, m, -m, -m)
        radius = 32 if m else 0
        self.blur.apply(host, rect, radius, host.opaque)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            glass(painter, rect, radius, blurred=bool(self.blur.atom),
                  dense=self.blur.mode == "solid", light=host.light)


def stylesheet(light, name):
    ink, soft, base, rgb = (
        ("#203840", "#50636c", "#f6f8f7", "24,50,62") if light else
        ("#edf1f6", "#b6c2ca", "#202426", "230,240,250"))
    accent = ACCENTS[name][0 if light else 1]
    return (LIGHT_STYLE if light else STYLE) + component_style(light, name) + f"""
QStackedWidget, QListWidget#shelf, QListWidget#shelf > QWidget {{background:transparent; border:none; outline:none}}
QLabel#wordmark, QLabel#bookTitle {{font-size:20px; font-weight:600}}
QLabel#sectionHeading {{font-size:25px; font-weight:600}}
QLabel#mensagem, QLabel#counter {{color:{soft}; font-size:13px}}
QLabel#empty {{color:{soft}; padding:24px}}
QTabBar::tab {{color:{soft}; padding:8px 12px; border-bottom:2px solid transparent}}
QTabBar::tab:selected {{color:{ink}; border-bottom:2px solid {accent}}}
QTabBar::tab:hover, QMenu::item:selected {{background:rgba({rgb},20)}}
QPushButton {{padding:7px 10px}}
QPushButton#btnGold {{background:{ink}; color:{base}; padding:8px 15px}}
QPushButton#btnGold:hover {{background:{accent}}}
QLineEdit, QSpinBox, QComboBox {{border:1px solid rgba({rgb},54); padding:8px 12px; border-radius:15px; background:rgba({rgb},9)}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{border-color:{accent}}}
QMenu, QInputDialog, QComboBox QAbstractItemView {{background:{base}; color:{ink}}}
QMenu::item {{padding:8px 24px}}
QScrollArea#pdf, QScrollArea#pdf > QWidget > QWidget {{background:rgba({rgb},12); border:none}}
"""


class Heading(QLabel):
    """Evita que um caminho ou título grande aumente a janela."""
    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.full = ""

    def setText(self, text):
        self.full = text
        self.setAccessibleName(text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        mode = Qt.TextElideMode.ElideMiddle if "/" in self.full else Qt.TextElideMode.ElideRight
        shown = self.fontMetrics().elidedText(self.full, mode, self.width())
        super().setText(shown)
        self.setToolTip(self.full if shown != self.full else "")


class ShelfDelegate(QStyledItemDelegate):
    """Capas, títulos e progresso com espaço reservado para duas linhas."""
    def sizeHint(self, option, index):
        return QSize(184, 284)

    def paint(self, p, option, index):
        data = index.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(option.rect.topLeft())
        w = option.rect.width()
        host = self.parent().window()
        accent = QColor(ACCENTS[host.accent][0 if host.light else 1])
        ink = QColor("#203840" if host.light else "#edf1f6")
        soft = QColor("#50636c" if host.light else "#b6c2ca")
        state = option.state
        selected = state & QStyle.StateFlag.State_Selected
        focus = state & QStyle.StateFlag.State_HasFocus
        hover = state & QStyle.StateFlag.State_MouseOver
        card = QRectF(5, 5, w-10, 274)
        if selected or hover or focus:
            fill = QColor(accent)
            fill.setAlpha(32 if selected else 16)
            p.setBrush(fill)
            p.setPen(QPen(accent, 1) if focus else Qt.PenStyle.NoPen)
            p.drawRoundedRect(card, 18, 18)
        tints = index.data(COVER_LIGHT)
        if tints:
            p.save()
            path = QPainterPath()
            path.addRoundedRect(card, 18, 18)
            p.setClipPath(path, Qt.ClipOperation.IntersectClip)
            p.setOpacity(.65)
            album_light(p, card, QPointF(w/2, 105), 132, tints)
            p.restore()
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if icon and not icon.isNull():
            icon.paint(p, (w-140)//2, 12, 140, 184, Qt.AlignmentFlag.AlignCenter)
        else:
            self._binding(p, w/2, QColor(ACCENTS[host.accent][1]), data["type"])
        font = QFont(option.font)
        font.setPixelSize(15)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(ink)
        metrics = p.fontMetrics()
        title = " ".join(data["title"].split())
        width = w - 32
        for row in range(2):
            line = title
            if metrics.horizontalAdvance(line) > width:
                if row == 0:
                    n = 1
                    while n < len(line) and metrics.horizontalAdvance(line[:n+1]) <= width:
                        n += 1
                    split = line.rfind(" ", 0, n+1)
                    n = split if split > 0 else n
                    line, title = line[:n], line[n:].lstrip()
                else:
                    line = metrics.elidedText(line, Qt.TextElideMode.ElideRight, width)
            else:
                title = ""
            p.drawText(QRectF(16, 201+row*20, width, 20), Qt.AlignmentFlag.AlignCenter, line)
            if not title:
                break
        font.setFamily("Liberation Mono")
        font.setPixelSize(12)
        font.setBold(False)
        p.setFont(font)
        p.setPen(accent if selected else soft)
        sub = index.data(Qt.ItemDataRole.DisplayRole).split("\n")[-1]
        p.drawText(QRectF(12, 245, w-24, 18), Qt.AlignmentFlag.AlignCenter,
                   p.fontMetrics().elidedText(sub, Qt.TextElideMode.ElideRight, w-24))
        if data.get("percent") is not None:
            p.fillRect(18, 268, w-36, 3, QColor("#cdd6d8" if host.light else "#48494c"))
            p.fillRect(18, 268, round((w-36)*max(0, min(1, data["percent"]))), 3, accent)
        p.restore()

    @staticmethod
    def _binding(p, center, accent, kind):
        p.save()
        p.translate(center, 104)
        p.scale(1.22, 1.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        cover = QLinearGradient(-54, -60, 54, 68)
        cover.setColorAt(0, QColor("#515257"))
        cover.setColorAt(1, QColor("#242529"))
        if kind == "folder":
            p.drawRoundedRect(QRectF(-55,-42,44,22), 5, 5)
            p.drawRoundedRect(QRectF(-55,-33,110,75), 6, 6)
            p.setBrush(QColor("#e9e5da"))
            p.drawRoundedRect(QRectF(-49,-28,98,60), 3, 3)
            p.setBrush(cover)
            p.setPen(QColor("#717276"))
            p.drawRoundedRect(QRectF(-55,-21,110,65), 6, 6)
            p.fillRect(-44,-10,28,4,accent)
        else:
            p.setBrush(QColor("#e0dccf"))
            p.drawRoundedRect(QRectF(-47,-68,96,138), 5, 5)
            p.setBrush(cover)
            p.setPen(QColor("#68696c"))
            p.drawRoundedRect(QRectF(-51,-71,98,137), 5, 5)
            p.fillRect(-44,-70,3,135,QColor("#202124"))
            p.fillRect(-40,-70,1,135,QColor("#6c6c70"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(accent)
            p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in
                                   [(19,-71),(33,-71),(33,-38),(26,-44),(19,-38)]]))
            p.setPen(QPen(accent, 1))
            p.drawLine(-26,-21,33,-21)
            p.drawLine(-26,19,33,19)
            font = QFont("serif")
            font.setPixelSize(16)
            p.setFont(font)
            p.drawText(QRectF(-28,-20,64,38), Qt.AlignmentFlag.AlignCenter, kind.upper())
        p.restore()
