"""Componentes compartilhados do Sílica 3.0."""
from PySide6.QtCore import Qt, QEvent, QSettings
from .controls import IconButton
from .components import ACCENTS, Button, Choice, Confirm, Field, Navigation, Notice, Progress, Slider, component_style
from PySide6.QtWidgets import (QApplication, QLabel, QPushButton, QVBoxLayout,
                               QHBoxLayout, QWidget)
from .glass import GlassPanel, PlayPauseButton, ui_font

UNIT = 8
RADIUS = 32
STYLE = """
QWidget {color:#edf1f6; background:transparent; font-size:15px}
QLabel#title {font-size:26px; font-weight:600}
QLabel#heading {font-size:17px; font-weight:600}
QLabel#hint {font-size:14px; color:#b6c2ca}
QPushButton {border:1px solid transparent; border-radius:17px; padding:7px 14px}
QPushButton:hover {background:rgba(255,255,255,20)}
QPushButton:checked {background:rgba(255,255,255,32)}
QPushButton#switch {color:#bdc8cd; background:rgba(255,255,255,12)}
QPushButton#switch:hover {border-color:#89989b}
QPushButton:focus, QPushButton#switch:focus {border-color:#edf1f6}
QPushButton:disabled {color:#81898e}
QPlainTextEdit {border:1px solid transparent; border-radius:16px;
 padding:16px; font-family:monospace; font-size:18px; selection-background-color:#375861}
QPlainTextEdit:focus {border-color:#667578}
QWidget#row {border-top:1px solid rgba(255,255,255,24)}
QScrollBar:vertical {width:8px; background:transparent}
QScrollBar::handle:vertical {background:#647077; border-radius:4px; min-height:28px}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0}
"""


LIGHT_STYLE = STYLE + """
QWidget {color:#1c3037}
QLabel#hint {color:#465b63}
QPushButton:hover {background:rgba(23,52,62,16)}
QPushButton:checked {background:rgba(23,52,62,26)}
QPushButton#switch {color:#394f58; background:rgba(23,52,62,14)}
QPushButton#switch:hover {border-color:#637880}
QPushButton:focus, QPushButton#switch:focus {border-color:#244851}
QPushButton:disabled {color:#748189}
QPlainTextEdit {selection-color:#ffffff; selection-background-color:#315b67}
QWidget#row {border-top:1px solid rgba(23,52,62,29)}
QScrollBar::handle:vertical {background:#84969c}
"""


def application():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setFont(ui_font(15))
    return app


def label(text, role="body"):
    widget = QLabel(text)
    widget.setObjectName(role)
    return widget


class Window(GlassPanel):
    def __init__(self, title, *, dense=False, maximize=True, minimize=True, light=False,
                 theme_switch=False, opacity_switch=False, app_id=None, accent="Ardósia"):
        super().__init__(dense=dense, radius=RADIUS)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setMouseTracking(True)
        self.setWindowTitle(title)
        self.preferences = QSettings("Silica", app_id) if app_id else None
        self.accent = accent
        self.density_choice = None
        if self.preferences is not None:
            stored = self.preferences.value("appearance/accent", accent)
            if stored in ACCENTS:
                self.accent = stored
            light = self.preferences.value("appearance/light", light, type=bool)
            if self.preferences.contains("appearance/opaque"):
                self.density_choice = self.preferences.value("appearance/opaque", type=bool)
        self.theme_button = None
        self.density = None
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(15, 8, 15, 18)
        self.body.setSpacing(2 * UNIT)
        self.titlebar = QWidget()
        bar = QHBoxLayout(self.titlebar)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(4)
        self.caption = label(title, "heading")
        self.caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.windowTitleChanged.connect(self.caption.setText)
        bar.addWidget(self.caption, 1)
        self.header = QHBoxLayout()
        self.header.setSpacing(4)
        bar.addLayout(self.header)
        self.minimize_button = IconButton("minimize", "Minimizar")
        self.maximize_button = IconButton("maximize", "Maximizar")
        self.close_button = IconButton("close", "Fechar")
        self.allow_maximize = maximize
        self.minimize_button.setParent(self)
        self.maximize_button.setParent(self)
        self.minimize_button.setHidden(not minimize)
        self.maximize_button.setHidden(not maximize)
        if minimize:
            bar.addWidget(self.minimize_button)
        if maximize:
            bar.addWidget(self.maximize_button)
        bar.addWidget(self.close_button)
        self.minimize_button.clicked.connect(self.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_size)
        self.close_button.clicked.connect(self.close)
        self.body.addWidget(self.titlebar)
        if theme_switch:
            self.theme_button = IconButton("sun", "Usar tema claro")
            self.theme_button.clicked.connect(lambda: self.set_light(not self.light))
            self.header.addWidget(self.theme_button)
        if opacity_switch:
            self.density = IconButton("contrast", "Desativar transparência")
            self.density.setCheckable(True)
            self.density.clicked.connect(self.set_dense)
            self.header.addWidget(self.density)
        self.set_light(light, remember=False)
        self.apply_density_default(dense)

    def _save(self, key, value):
        if self.preferences is not None:
            self.preferences.setValue("appearance/" + key, value)
            self.preferences.sync()

    def set_accent(self, name):
        if name not in ACCENTS:
            raise ValueError(name)
        self.accent = name
        self._save("accent", name)
        self.set_light(self.light, remember=False)

    def set_light(self, enabled, *, remember=True):
        if remember:
            self._save("light", enabled)
        self.light = bool(enabled)
        self.setStyleSheet((LIGHT_STYLE if self.light else STYLE) + component_style(self.light, self.accent) + self.extra_style())
        if self.theme_button:
            if self.light:
                self.theme_button.describe("moon", "Usar tema escuro")
            else:
                self.theme_button.describe("sun", "Usar tema claro")
        self.update()

    def extra_style(self):
        """Estilos locais reaplicados a cada alteração da paleta."""
        return ""

    def toggle_size(self):
        if self.allow_maximize:
            self.showNormal() if self.isMaximized() else self.showMaximized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            if self.isMaximized() or self.isFullScreen():
                self.setContentsMargins(17, 17, 17, 14)
                self.maximize_button.describe("restore", "Restaurar")
            else:
                self.setContentsMargins(30, 30, 30, 32)
                self.maximize_button.describe("maximize", "Maximizar")

    def edges(self, pos):
        edge = Qt.Edge(0)
        if not self.isMaximized() and not self.isFullScreen():
            if pos.x() < 19:
                edge |= Qt.Edge.LeftEdge
            elif pos.x() >= self.width()-19:
                edge |= Qt.Edge.RightEdge
            if pos.y() < 19:
                edge |= Qt.Edge.TopEdge
            elif pos.y() >= self.height()-24:
                edge |= Qt.Edge.BottomEdge
        return edge

    def mouseMoveEvent(self, event):
        edge = self.edges(event.position())
        e, c = Qt.Edge, Qt.CursorShape
        if edge in (e.LeftEdge, e.RightEdge):
            self.setCursor(c.SizeHorCursor)
        elif edge in (e.TopEdge, e.BottomEdge):
            self.setCursor(c.SizeVerCursor)
        elif edge:
            diagonal = edge in (e.TopEdge | e.LeftEdge, e.BottomEdge | e.RightEdge)
            self.setCursor(c.SizeFDiagCursor if diagonal else c.SizeBDiagCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self.edges(event.position())
            if edge and self.windowHandle().startSystemResize(edge):
                return
            if not edge and event.position().y() <= self.titlebar.geometry().bottom():
                if self.windowHandle().startSystemMove():
                    return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton and not self.edges(event.position())
                and event.position().y() <= self.titlebar.geometry().bottom()):
            self.toggle_size()
            return
        super().mouseDoubleClickEvent(event)

    def set_dense(self, enabled):
        self.density_choice = bool(enabled)
        self._save("opaque", enabled)
        self.apply_density_default(enabled)

    def apply_density_default(self, default):
        self.dense = default if self.density_choice is None else self.density_choice
        if self.density is not None:
            self.density.setChecked(self.dense)
            action = "Ativar transparência" if self.dense else "Desativar transparência"
            self.density.describe("contrast", action)
        self.update()


class Switch(QPushButton):
    def __init__(self, title, active=False):
        super().__init__()
        self.setObjectName("switch")
        self.setAccessibleName(title)
        self.setMinimumWidth(112)
        self.setCheckable(True)
        self.toggled.connect(self._caption)
        self.setChecked(active)
        self._caption(active)

    def _caption(self, enabled):
        self.setText("Ligado" if enabled else "Desligado")


class ServiceRow(QWidget):
    def __init__(self, title, description, active=False):
        super().__init__()
        self.setObjectName("row")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 12, 8, 12)
        details = QVBoxLayout()
        details.setSpacing(4)
        details.addWidget(label(title, "heading"))
        hint = label(description, "hint")
        hint.setWordWrap(True)
        details.addWidget(hint)
        line.addLayout(details, 1)
        self.toggle = Switch(title, active)
        line.addWidget(self.toggle)
