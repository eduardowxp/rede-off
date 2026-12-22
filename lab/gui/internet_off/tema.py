"""Sílica 3.0 para a central da Rede Off."""
from pathlib import Path
import sys

from PySide6.QtCore import QRectF, Qt, QEvent
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel,
                               QWidget, QVBoxLayout)
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette

sys.path.append(str(Path(__file__).resolve().parents[3] / "desktop"))
from fosforo import FloatingFrame
from silica3 import ACCENTS, IconButton, STYLE, LIGHT_STYLE, component_style
from silica3.glass import Blur, SILVER, glass


class Moldura(FloatingFrame):
    def __init__(self, janela):
        super().__init__(janela)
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
        janela = self.window()
        m = 0 if janela.isFullScreen() or janela.isMaximized() else self.margin
        rect = QRectF(self.rect()).adjusted(m, m, -m, -m)
        radius = 32 if m else 0
        self.blur.apply(janela, rect, radius, not janela.config.get("vidro"))
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            glass(painter, rect, radius, dense=self.blur.mode == "solid",
                  light=CLARO, blurred=bool(self.blur.atom))


class Dialogo(QDialog):
    """Janela modal de conteúdo variável com fechamento integrado."""
    def __init__(self, parent, titulo):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("dialogo")
        self.setFixedWidth(min(532, self.screen().availableGeometry().width()))
        box = QVBoxLayout(self)
        box.setContentsMargins(44, 32, 44, 42)
        box.setSpacing(16)
        top = QHBoxLayout()
        nome = QLabel(titulo, objectName="heading")
        nome.setTextFormat(Qt.TextFormat.PlainText)
        nome.setWordWrap(True)
        top.addWidget(nome, 1)
        fechar = IconButton("close", "Fechar")
        fechar.clicked.connect(self.reject)
        top.addWidget(fechar)
        box.addLayout(top)
        self.conteudo = QVBoxLayout()
        self.conteudo.setSpacing(12)
        box.addLayout(self.conteudo)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            glass(painter, QRectF(self.rect()).adjusted(13, 13, -13, -18),
                  28, dense=True, light=CLARO)


CORES = {
    "TEXTO": ("#edf1f6", "#1c3037"),
    "MUDO": ("#b6c2ca", "#465b63"),
    "VERDE": ("#91d9bc", "#146650"),
    "AMARELO": ("#e6bf88", "#82521e"),
    "CINZA": ("#abb5bd", "#536771"),
    "VERMELHO": ("#ffaaa7", "#a82d34"),
}
DESTAQUE = "Ardósia"
CLARO = False
TEXTO, MUDO, VERDE, AMARELO, CINZA, VERMELHO = (pair[0] for pair in CORES.values())
ACENTO = VERDE
COR_ESTADO = {"ligado": VERDE, "parado": AMARELO, "nunca": CINZA}


def estilos(claro, cor):
    accent = ACCENTS[cor][0 if claro else 1]
    base = "#f3f7f7" if claro else "#1b1e20"
    rgb = "25,55,65" if claro else "240,250,255"
    selected = ACCENTS[cor][0]
    return (LIGHT_STYLE if claro else STYLE) + component_style(claro, cor) + f"""
    QDialog, QToolTip, QAbstractItemView {{background:{base}; color:{TEXTO}}}
    QDialog#dialogo, QScrollArea, QStackedWidget {{background:transparent; border:none}}
    QMenu::separator {{height:1px; background:rgba({rgb},35); margin:4px 8px}}
    QComboBox, QPlainTextEdit {{background:rgba({rgb},12); border:1px solid rgba({rgb},48);
      border-radius:12px; padding:8px 12px; selection-background-color:{selected}; selection-color:white}}
    QComboBox:focus, QPlainTextEdit:focus {{border-color:{accent}}}
    QComboBox QAbstractItemView {{selection-background-color:{selected}; selection-color:white}}
    QPlainTextEdit {{font:14px "Liberation Mono"}}
    QLabel#tituloPainel {{font-size:26px; font-weight:600}}
    QLabel#tituloCartao {{font-size:16px; font-weight:600}}
    QLabel#rotulo {{font-size:11px; letter-spacing:1px; color:{MUDO}; padding:10px 10px 5px}}
    QLabel#etiquetaEstado {{font-size:14px}}
    QFrame#cartao, QFrame#caixa {{background:rgba({rgb},9); border:1px solid rgba({rgb},20); border-radius:16px}}
    QFrame#servico {{border-top:1px solid rgba({rgb},26)}}
    QFrame#servico:hover {{background:rgba({rgb},8)}}
    QFrame#aviso {{background:rgba(190,64,64,16); border:1px solid {VERMELHO}; border-radius:14px}}
    QPushButton {{background:rgba({rgb},14); padding:7px 12px}}
    QPushButton:hover {{background:rgba({rgb},27)}}
    QPushButton:disabled {{background:rgba({rgb},6);color:{CINZA}}}
    QPushButton#primario {{background:{TEXTO}; color:{base};font-weight:600}}
    QPushButton#primario:hover {{background:{accent}}}
    QPushButton#primario:disabled {{background:rgba({rgb},13); color:{CINZA}}}
    QPushButton#primario:focus {{border:2px dashed {base}; padding:6px 11px}}
    QPushButton#aba {{background:transparent;text-align:left; padding:8px 12px; color:{MUDO}}}
    QPushButton#aba:hover {{background:rgba({rgb},15); color:{TEXTO}}}
    QPushButton#aba:checked {{background:rgba({rgb},26);color:{TEXTO};font-weight:600}}
    QPushButton#link, QPushButton#mais {{background:transparent; color:{MUDO}; padding:6px 8px}}
    QPushButton#link:hover, QPushButton#mais:hover {{color:{TEXTO}; background:rgba({rgb},15)}}
    QPushButton#mais {{font-size:20px; padding:2px 6px}}
    QPushButton#mais::menu-indicator {{image:none; width:0}}
    QCheckBox, QRadioButton {{spacing:8px; padding:4px 0}}
    QCheckBox::indicator, QRadioButton::indicator {{width:16px;height:16px;
      border:1px solid {CINZA};border-radius:5px;background:{base}}}
    QRadioButton::indicator {{border-radius:9px}}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{background:{accent};border:3px double {base}}}
    QCheckBox:disabled, QRadioButton:disabled {{color:{CINZA}}}
    QProgressBar {{max-height:6px; min-height:6px}}
    """


def aplicar(app, config=None):
    global DESTAQUE, CLARO, ACENTO, TEXTO, MUDO, VERDE, AMARELO, CINZA, VERMELHO
    anterior = CLARO
    CLARO = bool(config and config.get("claro"))
    cor = config.get("destaque") if config else None
    if cor not in ACCENTS:
        cor = "Ardósia"
    DESTAQUE = cor
    TEXTO, MUDO, VERDE, AMARELO, CINZA, VERMELHO = (pair[CLARO] for pair in CORES.values())
    ACENTO = VERDE
    COR_ESTADO.update(ligado=VERDE, parado=AMARELO, nunca=CINZA)
    if anterior != CLARO:
        # Atualiza apenas cores locais de textos já exibidos, sem recriar páginas.
        for widget in app.allWidgets():
            local = widget.styleSheet()
            html = widget.text() if isinstance(widget, QLabel) and "<span style=" in widget.text() and widget.textFormat() != Qt.TextFormat.PlainText else ""
            for pair in CORES.values():
                local = local.replace(pair[anterior], pair[CLARO])
                html = html.replace("color:" + pair[anterior], "color:" + pair[CLARO])
            if local != widget.styleSheet():
                widget.setStyleSheet(local)
            if html and html != widget.text():
                widget.setText(html)
    paleta = app.palette()
    paleta.setColor(QPalette.ColorRole.Highlight, QColor(TEXTO))
    paleta.setColor(QPalette.ColorRole.HighlightedText, QColor("#edf1f6" if CLARO else "#111315"))
    if paleta != app.palette():
        app.setPalette(paleta)
    qss = estilos(CLARO, cor)
    if app.styleSheet() != qss:
        app.setStyleSheet(qss)


def titulo(texto):
    rotulo = QLabel(texto)
    rotulo.setObjectName("tituloPainel")
    return rotulo


def fonte_mono(tamanho: int = 14, negrito: bool = False) -> QFont:
    f = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    f.setPointSize(max(8, int(tamanho * 0.75)))
    f.setBold(negrito)
    return f


def logo_html(px: int = 24) -> str:
    return (
        f'<span style="font-size:{px}px; font-weight:600; color:{TEXTO};">internet'
        f'<span style="color:{TEXTO};">_</span></span>'
    )


def icone_app() -> QIcon:
    return QIcon(str(Path(__file__).with_name("internet-off.svg")))
