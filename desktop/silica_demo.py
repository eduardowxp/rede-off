"""Exemplo independente do Sílica 2.0. Simula reprodução, sem áudio ou rede."""
import math
import sys

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from silica_ui import GlassPanel, PlayPauseButton, SILVER, SOFT, slider, ui_font


class Wave(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(106)
        self.position = 0.36

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            width = self.width() - 14
            count = int(width / 5)
            for i in range(count):
                f = i / (count - 1)
                x = 7 + width * f
                h = 2 + math.sin(math.pi*f)**.65 * (8 + 19*math.sin(12*f)**2 + 6*math.sin(53*f))
                color = SILVER if f <= self.position else QColor(179, 194, 196, 104)
                p.setPen(QPen(color, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x, 40-h), QPointF(x, 40+h))
            slider(p, 7, self.width()-7, 93, self.position)


class Demo(GlassPanel):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sílica 2.0")
        self.setMinimumWidth(420)
        self.resize(490, 360)
        self.setStyleSheet("""
            QLabel { background:transparent }
            QPushButton#mode { color:#edf1f6; background:rgba(255,255,255,16);
                border:1px solid transparent; border-radius:16px; padding:7px 15px }
            QPushButton#mode:hover { background:rgba(255,255,255,28) }
            QPushButton#mode:focus { border-color:#edf1f6 }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 6)
        layout.setSpacing(8)

        def label(value, size, color=SOFT):
            widget = QLabel(value)
            widget.setFont(ui_font(size))
            widget.setStyleSheet(f"color:{color.name()}")
            return widget

        top = QHBoxLayout()
        top.addWidget(label("S Í L I C A    /    2.0", 13), 1)
        mode = QPushButton("Reduzir transparência")
        mode.setObjectName("mode")
        mode.setCheckable(True)
        mode.toggled.connect(self.change_mode)
        top.addWidget(mode)
        layout.addLayout(top)
        layout.addStretch()
        title = label("Maré baixa", 30, SILVER)
        title.setFont(ui_font(30, QFont.Weight.Light))
        layout.addWidget(title)
        layout.addWidget(label("Demonstração visual · sem áudio", 14))
        self.wave = Wave()
        layout.addWidget(self.wave)
        controls = QHBoxLayout()
        self.elapsed = label("1:12", 14)
        controls.addWidget(self.elapsed)
        controls.addStretch()
        self.play = PlayPauseButton()
        self.play.clicked.connect(self.toggle)
        controls.addWidget(self.play)
        controls.addStretch()
        controls.addWidget(label("3:20", 14))
        layout.addLayout(controls)
        self.clock = QTimer(self)
        self.clock.setInterval(100)
        self.clock.timeout.connect(self.tick)

    def toggle(self):
        self.play.set_playing(not self.play.playing)
        if self.play.playing:
            self.clock.start()
        else:
            self.clock.stop()

    def change_mode(self, dense):
        self.dense = dense
        self.sender().setText("Usar vidro padrão" if dense else "Reduzir transparência")
        self.update()

    def tick(self):
        self.wave.position = (self.wave.position + .0005) % 1
        minutes, seconds = divmod(int(self.wave.position * 200), 60)
        self.elapsed.setText(f"{minutes}:{seconds:02}")
        self.wave.update()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Demo()
    window.show()
    sys.exit(app.exec())
