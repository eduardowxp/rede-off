"""Preparação e recuperação do computador pelo perfil do HD."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import dialogos, tema
from ..widgets import PainelDetalhes


def texto(valor="", mudo=False):
    label = QLabel(valor)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if mudo:
        label.setStyleSheet(f"color:{tema.MUDO}")
    return label


class TelaRecuperacao(QWidget):
    abrir_aba = Signal(int)

    def __init__(self, cliente):
        super().__init__()
        self.cliente = cliente
        self.dados = None
        self.consultando = False
        self.opcoes = {}
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 12, 12, 12)
        raiz.setSpacing(12)
        topo = QHBoxLayout()
        topo.addWidget(tema.titulo("Recuperação"), 1)
        self.verificar = QPushButton("Conferir de novo")
        self.verificar.clicked.connect(self.ao_mostrar)
        topo.addWidget(self.verificar)
        raiz.addLayout(topo)
        self.resultado = texto()
        raiz.addWidget(self.resultado)

        def secao(nome):
            caixa = QFrame()
            caixa.setObjectName("cartao")
            layout = QVBoxLayout(caixa)
            layout.setContentsMargins(18, 14, 18, 14)
            titulo = texto(nome)
            titulo.setObjectName("tituloCartao")
            layout.addWidget(titulo)
            raiz.addWidget(caixa)
            return layout

        sistema = secao("Programas do sistema")
        self.sistema = texto()
        sistema.addWidget(self.sistema)
        self.lista = QVBoxLayout()
        sistema.addLayout(self.lista)
        self.instalar = QPushButton("Instalar selecionados")
        self.instalar.clicked.connect(self._instalar)
        sistema.addWidget(self.instalar, 0, Qt.AlignmentFlag.AlignLeft)
        perfil = secao("Perfil no HD")
        self.resumo = texto()
        perfil.addWidget(self.resumo)
        self.plano = texto(mudo=True)
        perfil.addWidget(self.plano)
        linha = QHBoxLayout()
        self.salvar = QPushButton("Guardar perfil atual")
        self.salvar.clicked.connect(self._salvar)
        self.aplicar = QPushButton("Recuperar serviços")
        self.aplicar.setObjectName("primario")
        self.aplicar.clicked.connect(self._aplicar)
        linha.addWidget(self.salvar)
        linha.addWidget(self.aplicar)
        linha.addStretch()
        perfil.addLayout(linha)
        perfil.addWidget(texto("Guarda a lista de serviços ligados e os caminhos das pastas. "
                              "Use Backup para os dados dos aplicativos e as chaves da VPN.", True))
        links = QHBoxLayout()
        for nome, indice in (("Pastas", 6), ("Backup", 3), ("Diagnóstico", 2)):
            b = QPushButton(nome)
            b.clicked.connect(lambda _, i=indice: self.abrir_aba.emit(i))
            links.addWidget(b)
        links.addStretch()
        raiz.addLayout(links)
        self.detalhes = PainelDetalhes(cliente)
        raiz.addWidget(self.detalhes)
        raiz.addStretch()
        cliente.ocupado_mudou.connect(self._botoes)
        cliente.terminou.connect(self._terminou)
        self._botoes()

    def ao_mostrar(self):
        if self.consultando:
            return
        self.consultando = True
        self.sistema.setText("Conferindo o computador…")
        self._botoes()
        self.cliente.consultar(["recuperar", "--json"], "conferir recuperação", self._receber)

    def _receber(self, dados, erro):
        self.consultando = False
        self.dados = dados
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.opcoes.clear()
        if not dados:
            self.sistema.setText(erro or "Não consegui consultar o sistema.")
            self.resumo.clear()
            self.plano.clear()
            self._botoes()
            return
        mgr = dados["gerenciador"]
        ok = [f["nome"] for f in dados["ferramentas"] if not f["falta"]]
        self.sistema.setText(f"{dados['sistema']}  ·  {mgr or 'Instalação manual'}\n"
                             + ("Disponíveis · " + ", ".join(ok) if ok else "Nenhuma ferramenta encontrada."))
        if dados.get("aviso"):
            self.lista.addWidget(texto(dados["aviso"], True))
        for f in dados["ferramentas"]:
            if not f["falta"]:
                continue
            nome = f["nome"] + (" (opcional para uso local)" if f["id"] in ("wg", "gpg") else "")
            if not f["pacote"]:
                self.lista.addWidget(texto(f"{nome} · Instale pelo gerenciador da distribuição.", True))
                continue
            c = QCheckBox(f"{nome} · {f['pacote']}")
            c.setChecked(f["id"] in ("podman", "compose"))
            self.opcoes[f["id"]] = c
            c.toggled.connect(self._botoes)
            self.lista.addWidget(c)
        p = dados["plano"]
        self.resumo.setText(("Perfil de " + p["data"].replace("T", " às ") + " · " + ", ".join(p["salvos"]))
                            if p else "Antes de formatar, ligue os serviços desejados e guarde o perfil.")
        linhas = [dados["erro"]] if dados["erro"] else []
        if dados["pronto"]:
            linhas.append("Ligados agora · " + (", ".join(dados["ativos"]) or "nenhum"))
        else:
            linhas.append("Confira o Podman e o Compose antes de ligar os serviços.")
        if p:
            if p["pagina"]:
                linhas.append("Falta ligar a página inicial.")
            if p["ligar"]:
                linhas.append("Para ligar · " + ", ".join(p["ligar"]))
            linhas.extend(f"{sid} · {k} → {v}" for sid, campos in p["restaurar"].items() for k, v in campos.items())
            linhas.extend(p["pendencias"])
        self.plano.setText("\n".join(linhas))
        self._botoes()

    def _botoes(self):
        livre = not self.cliente.ocupado and not self.consultando
        dados = self.dados or {}
        self.verificar.setEnabled(livre)
        self.instalar.setVisible(bool(self.opcoes))
        self.instalar.setEnabled(livre and any(c.isChecked() for c in self.opcoes.values()))
        self.salvar.setEnabled(livre and bool(dados.get("ativos")))
        plano = dados.get("plano") or {}
        self.aplicar.setEnabled(livre and bool(dados.get("pronto") and (plano.get("ligar") or plano.get("pagina"))))

    def _instalar(self):
        ids = [k for k, c in self.opcoes.items() if c.isChecked()]
        mgr = self.dados["gerenciador"]
        nomes = [f["pacote"] for f in self.dados["ferramentas"] if f["id"] in ids]
        msg = f"Instalar pelo {mgr} os pacotes {', '.join(nomes)} e suas dependências?"
        if mgr != "brew":
            msg += "\nO sistema pedirá autorização de administrador."
        if ids and dialogos.confirmar(self, "Instalar programas", msg, sim="Instalar"):
            self.cliente.executar(["instalar", "--pacotes", mgr, *ids], "instalar os programas selecionados")

    def _salvar(self):
        msg = "Guardar em lab/backup/recuperacao.json os caminhos locais e os serviços ligados?"
        msg += "\n" + ", ".join(self.dados["ativos"])
        if self.dados["plano"] or self.dados["erro"]:
            msg += "\nO perfil anterior será substituído."
        if dialogos.confirmar(self, "Guardar perfil", msg, sim="Guardar"):
            self.cliente.executar(["recuperar", "--salvar"], "guardar o perfil")

    def _aplicar(self):
        p = self.dados["plano"]
        msg = "Ligar " + ", ".join(p["ligar"]) + "? As configurações já preenchidas serão mantidas."
        if p["pagina"]:
            msg = "Ligar apenas a página inicial e manter os serviços atuais?"
        if p["restaurar"]:
            msg += "\nOs caminhos ausentes serão preenchidos conforme a prévia. Confira as pastas antes de continuar."
        if dialogos.confirmar(self, "Recuperar serviços", msg, sim="Recuperar"):
            self.cliente.executar(["recuperar", "--aplicar", p["revisao"]], "recuperar serviços")

    def _terminou(self, r):
        if r.args[:1] != ["recuperar"] and r.args[:2] != ["instalar", "--pacotes"]:
            return
        self.resultado.setText("Perfil guardado." if r.ok and "--salvar" in r.args else
                               "Operação concluída. Confira o estado abaixo." if r.ok else
                               "A operação não terminou. Confira os detalhes e tente novamente.")
        self.detalhes.mostrar(not r.ok)
        self.ao_mostrar()
