"""Controles lineares do cabeçalho."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtWidgets import QToolButton


class IconButton(QToolButton):
    def __init__(self, icon, caption):
        super().__init__()
        self.setFixedSize(36, 36)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.describe(icon, caption)

    def describe(self, icon, caption):
        self.icon_key = icon
        self.setAccessibleName(caption)
        self.setToolTip(caption)
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            ink = self.palette().buttonText().color()
            p.setPen(ink if self.hasFocus() else Qt.PenStyle.NoPen)
            bg = QColor(ink)
            bg.setAlpha(36 if self.isDown() or self.isChecked() else 0)
            if self.underMouse():
                bg.setAlpha(26)
                if self.icon_key == "close":
                    bg = QColor("#ad3941")
                    ink = QColor("white")
            p.setBrush(bg)
            p.drawEllipse(QRectF(1, 1, 34, 34))
            p.setPen(QPen(ink, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if self.icon_key == "close":
                p.drawLine(12,12,24,24)
                p.drawLine(12,24,24,12)
            elif self.icon_key == "minimize":
                p.drawLine(11,18,25,18)
            elif self.icon_key == "maximize":
                p.drawRoundedRect(12,12,12,12,2,2)
            elif self.icon_key == "restore":
                p.drawRoundedRect(11,15,10,10,2,2)
                p.drawLine(15,11,25,11)
                p.drawLine(25,11,25,21)
            elif self.icon_key == "sun":
                p.translate(18, 18)
                p.drawEllipse(QPointF(), 4, 4)
                for _ in range(8):
                    p.drawLine(0, 7, 0, 9)
                    p.rotate(45)
            elif self.icon_key == "moon":
                from PySide6.QtGui import QPainterPath
                moon = QPainterPath()
                moon.addEllipse(QRectF(10, 10, 16, 16))
                cut = QPainterPath()
                cut.addEllipse(QRectF(15, 6, 15, 15))
                p.drawPath(moon.subtracted(cut))
            elif self.icon_key == "contrast":
                p.drawEllipse(10,10,16,16)
                p.setBrush(ink)
                p.drawPie(10,10,16,16,90*16,180*16)
