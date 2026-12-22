"""Entrada de PIN da Rede Off com os controles compartilhados do Sílica."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout
from silica3 import LIGHT_STYLE, Button, Field, IconButton, STYLE, component_style
from silica3.glass import SILVER, glass



def lock_icon(opened=False, light=False):
    pixmap = QPixmap(72, 72)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as p:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(3, 3)
        p.setPen(QPen(QColor("#203840") if light else SILVER, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawRoundedRect(QRectF(4, 10, 16, 11), 2.5, 2.5)
        p.drawLine(12, 14, 12, 17)
        p.drawLine(7, 10, 7, 7)
        p.drawArc(QRectF(7, 2, 10, 10), 0, 180*16)
        if not opened:
            p.drawLine(17, 7, 17, 10)
    return QIcon(pixmap)


class VaultDialog(QDialog):
    submitted = Signal(str)

    def __init__(self, parent, title, *, light=False, accent="Ardósia"):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.light = light
        self.busy = False
        colors = ""
        if light:
            colors = """
            QLabel#vaultError {color:#a82d34}
            QPushButton#primary:disabled {color:#53656e;background:#d5dfe3}
            """
        self.setStyleSheet((LIGHT_STYLE if light else STYLE) + component_style(light, accent) + """
            QDialog {background:transparent}
            QLabel#vaultTitle {font-size:22px; font-weight:600}
            QLabel#vaultError {color:#ffb6ad; font-size:14px}
            QLineEdit {font-size:19px; padding:10px 14px; border-radius:13px}
            QPushButton#primary:disabled {color:#a9b7c4; background:#303941}
        """ + colors)
        box = QVBoxLayout(self)
        box.setContentsMargins(45, 36, 45, 46)
        box.setSpacing(0)
        top = QHBoxLayout()
        top.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(lock_icon(light=light).pixmap(24,24))
        top.addWidget(icon)
        top.addWidget(QLabel(self.windowTitle(), objectName="vaultTitle"), 1)
        self.close_button = close = IconButton("close", "Fechar")
        close.clicked.connect(self.reject)
        top.addWidget(close)
        box.addLayout(top)
        box.addSpacing(22)
        prompt = QLabel("Digite o PIN para abrir o cofre.")
        box.addWidget(prompt)
        box.addSpacing(10)
        self.pin = Field("PIN do cofre")
        self.pin.setPlaceholderText("")
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        prompt.setBuddy(self.pin)
        box.addWidget(self.pin)
        self.error = QLabel(objectName="vaultError")
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setWordWrap(True)
        self.error.setContentsMargins(0, 10, 0, 0)
        self.error.hide()
        box.addWidget(self.error)
        box.addSpacing(24)
        actions = QHBoxLayout()
        actions.addStretch()
        self.cancel = cancel = Button("Cancelar")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        self.submit = Button("Abrir cofre", primary=True)
        self.submit.setDefault(True)
        self.submit.setEnabled(False)
        self.submit.clicked.connect(self.try_unlock)
        self.pin.textChanged.connect(lambda text: self.submit.setEnabled(bool(text)))
        actions.addWidget(self.submit)
        box.addLayout(actions)
        self.setFixedWidth(min(484, parent.screen().availableGeometry().width()))
        self.pin.setFocus()

    def try_unlock(self):
        if not self.pin.text():
            return
        if self.busy:
            return
        pin = self.pin.text()
        self.pin.clear()
        self.error.hide()
        self.set_busy(True)
        self.submitted.emit(pin)

    def set_busy(self, active):
        self.busy = active
        self.submit.setText("Abrindo…" if active else "Abrir cofre")
        for widget in (self.pin, self.close_button, self.cancel):
            widget.setEnabled(not active)

    def complete(self, error=""):
        self.set_busy(False)
        if error:
            self.error.setText(error)
            self.error.show()
            self.adjustSize()
            self.pin.setFocus()
        else:
            self.accept()

    def reject(self):
        if not self.busy:
            super().reject()

    def done(self, result):
        self.pin.clear()
        super().done(result)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            glass(p, QRectF(self.rect()).adjusted(13, 13, -13, -18), 28, dense=True, light=self.light)
