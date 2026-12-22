"""Janelinhas de pergunta e de QR code."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
)

from . import tema, textos


def confirmar(parent, titulo, texto, sim="Continuar", nao="Agora não") -> bool:
    caixa = tema.Dialogo(parent, titulo)
    mensagem = QLabel(texto)
    mensagem.setTextFormat(Qt.TextFormat.PlainText)
    mensagem.setWordWrap(True)
    caixa.conteudo.addWidget(mensagem)
    acoes = QHBoxLayout()
    acoes.addStretch()
    cancelar = QPushButton(nao)
    cancelar.setDefault(True)
    cancelar.clicked.connect(caixa.reject)
    acoes.addWidget(cancelar)
    aceitar = QPushButton(sim, objectName="primario")
    aceitar.clicked.connect(caixa.accept)
    acoes.addWidget(aceitar)
    caixa.conteudo.addLayout(acoes)
    cancelar.setFocus()
    resultado = caixa.exec()
    caixa.deleteLater()
    return resultado == QDialog.DialogCode.Accepted


def pedir_nome(parent, existentes):
    """Pergunta o nome do aparelho. Devolve o nome pronto, ou None se a pessoa cancelou."""
    d = tema.Dialogo(parent, "Adicionar aparelho")
    lay = d.conteudo
    lay.setSpacing(10)
    lay.addWidget(QLabel("Como você quer chamar este aparelho?"))
    campo = QLineEdit()
    campo.setPlaceholderText("celular")
    lay.addWidget(campo)
    dica = QLabel("Ex.: celular, notebook, tablet-da-sala")
    dica.setStyleSheet(f"color: {tema.MUDO}; font-size: 12px;")
    lay.addWidget(dica)
    erro = QLabel()
    erro.setStyleSheet(f"color: {tema.VERMELHO};")
    erro.setWordWrap(True)
    lay.addWidget(erro)
    botoes = QHBoxLayout()
    botoes.addStretch(1)
    cancelar = QPushButton("Cancelar")
    criar = QPushButton("Criar")
    criar.setObjectName("primario")
    botoes.addWidget(cancelar)
    botoes.addWidget(criar)
    lay.addLayout(botoes)

    resultado = {}

    def tentar():
        nome = textos.normalizar_nome(campo.text())
        msg = textos.validar_nome(nome, set(existentes))
        if msg:
            erro.setText(msg)
            return
        resultado["nome"] = nome
        d.accept()

    cancelar.clicked.connect(d.reject)
    criar.clicked.connect(tentar)
    campo.setFocus()
    criar.setDefault(True)
    d.exec()
    d.deleteLater()
    return resultado.get("nome")


def mostrar_qr(parent, nome, conf):
    d = tema.Dialogo(parent, f"Ler no celular · {nome}")
    lay = d.conteudo
    try:
        from .qr import QrWidget
        lay.addWidget(QrWidget(conf), 0, Qt.AlignmentFlag.AlignHCenter)
    except ImportError:
        lay.addWidget(QLabel("Não consegui desenhar o QR code (falta o pacote 'segno'). "
                             "Rode de novo o instalar-gui.sh."))
    aviso = QLabel(textos.QR_AVISO)
    aviso.setWordWrap(True)
    aviso.setMaximumWidth(420)
    aviso.setStyleSheet(f"color: {tema.MUDO};")
    lay.addWidget(aviso)
    pronto = QPushButton("Pronto, já li")
    pronto.setObjectName("primario")
    pronto.clicked.connect(d.accept)
    lay.addWidget(pronto)
    d.exec()
    d.deleteLater()
