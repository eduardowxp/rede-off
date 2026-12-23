"""Controles de formulário, navegação e retorno visual para janelas Sílica."""
from PySide6.QtGui import QPainter, QColor
from PySide6.QtCore import Qt, Signal, QTimer, QPropertyAnimation
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel,
    QLineEdit, QMenu, QProgressBar, QPushButton, QSlider, QVBoxLayout, QWidget,
    QGraphicsOpacityEffect)


# Traço claro, traço escuro, texto ativo claro/escuro e fundos dos interruptores.
ACCENTS = {
    "Ardósia": ("#465e73", "#b2c5d5", "#304c62", "#c0d1df", "71,103,133,36", "153,185,212,32"),
    "Grafite": ("#50585d", "#c3c9cd", "#323c42", "#d3dadd", "53,66,73,32", "192,204,210,32"),
    "Malva": ("#72576e", "#d2b9d1", "#613e5b", "#dec6db", "136,86,131,31", "213,156,205,32"),
    "Verde": ("#146650", "#93e5c1", "#075841", "#95ebc2", "16,145,104,32", "105,220,165,26"),
}


def component_style(light, name="Ardósia"):
    ink, base, error = (
        ("#203840", "#f3f7f7", "#a82d34") if light else
        ("#edf1f6", "#202426", "#ffaaa7"))
    palette = ACCENTS[name]
    accent, active, fill = palette[0 if light else 1::2]
    selection = palette[0]
    rgb = "25,55,65" if light else "240,250,255"
    return f"""
    QPushButton#switch:checked {{color:{active}; background:rgba({fill})}}
    QPlainTextEdit {{selection-color:white;selection-background-color:{selection}}}
    QLineEdit, QPushButton#choice {{
        background:rgba({rgb},14); border:1px solid rgba({rgb},48);
        border-radius:12px; padding:9px 12px; selection-background-color:{selection};
        selection-color:white; placeholder-text-color:rgba({rgb},170)
    }}
    QLineEdit:focus, QPushButton#choice:focus, QPushButton#choice:hover {{border-color:{ink}}}
    QPushButton#primary {{background:{ink};color:{base};padding:8px 18px}}
    QPushButton#primary:hover, QPushButton#primary:pressed {{background:{accent}}}
    QPushButton#primary:focus {{border:2px dashed {base};padding:7px 17px}}
    QPushButton#primary:disabled {{background:rgba({rgb},22);color:rgba({rgb},150)}}
    QPushButton#nav {{text-align:left; border-radius:12px}}
    QMenu {{background:{base};color:{ink};border:1px solid rgba({rgb},48)}}
    QMenu {{padding:6px}}
    QMenu::item {{padding:8px 18px;border-radius:8px}}
    QMenu::item:selected {{background:rgba({rgb},32)}}
    QSlider::groove:horizontal, QProgressBar {{background:rgba({rgb},40);height:6px;border:0;border-radius:3px}}
    QSlider::sub-page:horizontal {{height:6px; background:{accent}; border-radius:3px}}
    QProgressBar::chunk {{background:{accent};border-radius:3px}}
    QSlider::handle:horizontal {{background:{ink};width:16px;margin:-5px 0;border-radius:8px}}
    QSlider::handle:horizontal:focus {{background:{accent};border:2px solid {ink};width:12px}}
    QLabel#failure {{color:{error}}}
    QLabel#success {{color:{accent}}}
    """


class Button(QPushButton):
    def __init__(self, text, *, primary=False):
        super().__init__(text)
        if primary:
            self.setObjectName("primary")


class Field(QLineEdit):
    def __init__(self, name, placeholder="", *, search=False):
        super().__init__()
        self.setAccessibleName(name)
        self.setPlaceholderText(placeholder or name)
        self.setClearButtonEnabled(search)


class Choice(Button):
    changed = Signal(int)

    def __init__(self, name, items):
        super().__init__("")
        self.setObjectName("choice")
        self.setAccessibleName(name)
        self.options = QMenu(self)
        for i, text in enumerate(items):
            self.options.addAction(text).triggered.connect(lambda _, n=i: self.select(n))
        self.select(0)
        self.clicked.connect(self.open_menu)

    def open_menu(self):
        self.options.setMinimumWidth(self.width())
        self.options.popup(self.mapToGlobal(self.rect().bottomLeft()))

    def select(self, index):
        self.index = index
        self.setText(self.options.actions()[index].text() + "    ▾")
        self.changed.emit(index)


class Navigation(QWidget):
    selected = Signal(int)

    def __init__(self, names):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.group = QButtonGroup(self)
        for i, name in enumerate(names):
            button = Button(name)
            button.setObjectName("nav")
            button.setCheckable(True)
            self.group.addButton(button, i)
            layout.addWidget(button)
        layout.addStretch()
        self.group.idClicked.connect(self.selected)


class Slider(QSlider):
    def __init__(self, name, value=50):
        super().__init__(Qt.Orientation.Horizontal)
        self.setAccessibleName(name)
        self.setRange(0, 100)
        self.setValue(value)
        self.setMinimumHeight(32)


class Progress(QProgressBar):
    def __init__(self, name):
        super().__init__()
        self.setAccessibleName(name)
        self.setTextVisible(False)
        self.setFixedHeight(6)
        self.update_value(0)

    def update_value(self, percent=None):
        self.setRange(0, 0 if percent is None else 100)
        if percent is not None:
            self.setValue(percent)


class Notice(QLabel):
    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.effect = QGraphicsOpacityEffect(self)
        self.effect.setOpacity(1)
        self.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setDuration(160)
        self.fade.setStartValue(0.25)
        self.fade.setEndValue(1.)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.clear)

    def display(self, text, *, error=False, timeout=0):
        self.timer.stop()
        self.setObjectName("failure" if error else "success")
        self.style().unpolish(self)
        self.style().polish(self)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)
        self.fade.stop()
        self.fade.start()
        if timeout:
            self.timer.start(timeout)


class Confirm(QDialog):
    def __init__(self, parent, title, message, action):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.setObjectName("confirm")
        box = QVBoxLayout(self)
        box.setContentsMargins(28, 24, 28, 24)
        box.setSpacing(16)
        heading = QLabel(title)
        heading.setObjectName("heading")
        box.addWidget(heading)
        info = QLabel(message)
        info.setWordWrap(True)
        box.addWidget(info)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = Button("Cancelar")
        cancel.clicked.connect(self.reject)
        cancel.setDefault(True)
        buttons.addWidget(cancel)
        self.confirm = Button(action, primary=True)
        self.confirm.clicked.connect(self.accept)
        buttons.addWidget(self.confirm)
        box.addLayout(buttons)
        self.setMinimumWidth(340)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            ink = self.palette().windowText().color()
            ink.setAlpha(55)
            painter.setPen(ink)
            painter.setBrush(QColor("#f3f7f7" if ink.lightness() < 128 else "#202426"))
            painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 22, 22)
