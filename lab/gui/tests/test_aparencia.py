"""Testes da interface sem iniciar serviços ou alterar as preferências reais."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from lab.gui.internet_off import app, tema


class AparenciaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.addCleanup(self.qt.setPalette, self.qt.palette())
        self.addCleanup(self.qt.setStyleSheet, self.qt.styleSheet())
        tema.aplicar(self.qt)
        self.cliente = app.LabClient(self.pasta / "lab" / "lab")
        self.cliente.status = Mock()
        self.cliente.consultar = Mock()
        self.cliente.executar = Mock()

    def janela(self):
        janela = app.Janela(self.cliente, False, app.Config(self.pasta / "config.json"))
        janela.timer.stop()
        self.addCleanup(janela.close)
        janela.show()
        janela._recebeu(dict(gateway="running", vpn=dict(configurada=True, ativa=True),
                             servicos=[dict(id="tubee", nome="Tubee", estado="running"),
                                       dict(id="wiki", nome="Wiki", estado="exited")]), None)
        self.qt.processEvents()
        return janela

    def test_navegacao(self):
        w = self.janela()
        for width, height in [(1100, 760), (640, 500), (980, 700)]:
            w.resize(width, height)
            self.qt.processEvents()
            self.assertEqual(w.seletor.isVisible(), width == 640)
            for i in range(9):
                if w.seletor.isVisible():
                    w.seletor.activated.emit(w.seletor.findData(i))
                else:
                    w._grupo.button(i).click()
                self.qt.processEvents()
                self.assertTrue(w.telas[i].isVisible())
                self.assertEqual(w.seletor.currentData(), i)
                self.assertEqual(w._grupo.checkedId(), i)
                self.assertEqual(w.pilha.currentWidget().horizontalScrollBar().maximum(), 0)
        self.cliente.executar.assert_not_called()

    def test_silica_e_estados(self):
        w = self.janela()
        self.assertEqual(w.palette().highlight().color(), tema.SILVER)
        for botao in w.findChildren(QPushButton):
            self.assertNotIn("Aparência", botao.text() + botao.toolTip())
        self.assertEqual(w.inicio.resumo.text(), "1 de 2 serviços ligados")
        self.assertTrue(w.inicio.cartoes["tubee"].btn_ligar.isChecked())
        self.assertFalse(w.inicio.cartoes["wiki"].btn_ligar.isChecked())
        self.assertIn(tema.VERDE, w.inicio.cartoes["tubee"].luz.styleSheet())
        self.assertIn(tema.AMARELO, w.inicio.cartoes["wiki"].luz.styleSheet())
        self.cliente.executar.assert_not_called()

    def test_troca_da_lista_oculta_cartoes_antigos(self):
        w = self.janela()
        anterior = w.inicio.cartoes["tubee"]
        w.inicio.mostrar_status(dict(servicos=[dict(id="legal", nome="Lêgal", estado="running")]))
        self.assertTrue(anterior.isHidden())
        self.assertEqual(list(w.inicio.cartoes), ["legal"])
        self.cliente.executar.assert_not_called()

    def test_interruptor_aguarda_confirmacao(self):
        tela = self.janela().inicio
        controle = tela.cartoes["wiki"].btn_ligar
        controle.click()
        self.assertEqual(self.cliente.executar.call_args.args[0], ["up", "wiki"])
        self.assertFalse(controle.isChecked())
        tela._ocupado_mudou(True)
        self.assertFalse(controle.isEnabled())
        tela.mostrar_status(dict(servicos=[dict(id="wiki", nome="Wiki", estado="running")]))
        tela._ocupado_mudou(False)
        self.assertTrue(tela.cartoes["wiki"].btn_ligar.isChecked())
        tela.mostrar_falha_status("Sem conexão")
        self.assertFalse(tela.cartoes)

    def test_preferencias_visuais(self):
        w = self.janela()
        w._ir_para(5)
        w.configuracoes.claro.click()
        w.configuracoes.vidro.click()
        w.configuracoes.cores.select(2)
        preferencias = app.Config(w.config.caminho)
        self.assertTrue(preferencias.get("claro"))
        self.assertTrue(preferencias.get("vidro"))
        self.assertEqual(preferencias.get("destaque"), "Malva")
        self.assertEqual(w.pilha.currentIndex(), 5)
        self.assertIn(tema.VERDE, w.inicio.cartoes["tubee"].luz.styleSheet())
        self.cliente.executar.assert_not_called()

    def test_senha_do_cofre(self):
        from lab.gui.internet_off.telas.cofres import _Senha
        w = self.janela()
        d = _Senha("tubee", "Tubee", "definido", w)
        d.show()
        self.qt.processEvents()
        self.assertTrue(d.windowFlags() & Qt.WindowType.FramelessWindowHint)
        d.campo.setText("teste-01")
        d.confirmacao.setText("teste-02")
        d._confirmar()
        self.assertTrue(d.erro.isVisible())
        d.reject()
        self.assertEqual(d.campo.text(), "")
        self.assertEqual(d.confirmacao.text(), "")
        self.cliente.executar.assert_not_called()

    def test_cancelar_confirmacao(self):
        from PySide6.QtCore import QTimer
        w = self.janela()
        QTimer.singleShot(20, lambda: QTest.keyClick(self.qt.activeModalWidget(), Qt.Key.Key_Return))
        w.inicio.desligar_tudo()
        self.cliente.executar.assert_not_called()

    def test_acoes_do_servico(self):
        tela = self.janela().inicio
        tela.executar_acao = Mock()
        servico = dict(id="pirata", nome="Rádio Pirata", configuravel=True, estado="exited")
        tela.mostrar_status(dict(gateway="running", servicos=[servico]))
        cartao = tela.cartoes["pirata"]
        self.assertTrue(cartao.btn_abrir.isHidden())
        configurar = next(a for a in cartao.btn_mais.menu().actions() if a.text() == "Configurar")
        configurar.trigger()
        self.assertEqual(tela.executar_acao.call_args.args[2]["id"], "configurar")
        cartao.atualizar(dict(servico, estado="running"), True, False)
        self.assertFalse(cartao.btn_abrir.isHidden())

    def test_fechar_para_bandeja(self):
        w = self.janela()
        w.tem_bandeja = True
        w.config.set("fechar_para_bandeja", True)
        w.aviso_bandeja = Mock()
        self.assertEqual(w.grab().toImage().pixelColor(0, 0).alpha(), 0)
        buttons = {b.accessibleName(): b for b in w.findChildren(tema.IconButton, "windowControl")}
        buttons["Fechar"].click()
        self.assertFalse(w.isVisible())
        w.aviso_bandeja.assert_called_once()
        w.mostrar()
        self.assertTrue(w.isVisible())
        w.pode_fechar = True
        self.cliente.executar.assert_not_called()

    def test_clique_preserva_aba_sem_contorno_de_teclado(self):
        w = self.janela()
        botao = w._grupo.button(5)
        QTest.mouseClick(botao, Qt.MouseButton.LeftButton)
        self.qt.processEvents()
        self.assertTrue(botao.isChecked())
        self.assertFalse(botao.hasFocus())
        self.assertTrue(w.configuracoes.isVisible())

    def test_uso_local_sem_vpn_e_diagnostico(self):
        w = self.janela()
        w._recebeu(dict(gateway="running", vpn=dict(configurada=False, ativa=False),
                        servicos=[dict(id="pirata", nome="Rádio Pirata", estado="running")]), None)
        self.assertEqual(w.pilha.currentIndex(), 0)
        self.assertTrue(w.inicio.btn_copiar.isHidden())
        self.assertTrue(w.inicio.cartoes["pirata"].btn_abrir.isEnabled())
        w.inicio.mostrar_falha_status("erro")
        w.inicio.btn_diagnostico.click()
        self.assertEqual(w.pilha.currentIndex(), 2)
        self.assertEqual(self.cliente.consultar.call_args.args[0], ["doctor", "--json"])
        self.cliente.executar.assert_not_called()

    def test_sem_compose_abre_recuperacao_sem_instalar(self):
        w = self.janela()
        w._recebeu(None, "Falta o compose.")
        self.assertEqual(w.pilha.currentIndex(), 8)
        self.assertEqual(self.cliente.consultar.call_args.args[0], ["recuperar", "--json"])
        self.cliente.executar.assert_not_called()

    def test_recuperacao_seleciona_somente_programas_ausentes(self):
        from unittest.mock import patch
        from lab.gui.internet_off import dialogos
        w = self.janela()
        w._ir_para(8)
        tela = w.recuperacao
        tela._receber(dict(sistema="Mint", gerenciador="apt", ativos=["pirata"], pronto=True,
                           erro="", plano=None, ferramentas=[
                               dict(id="podman", nome="Podman", pacote="podman", falta=False),
                               dict(id="wg", nome="WireGuard", pacote="wireguard-tools", falta=True)]), "")
        self.assertFalse(tela.instalar.isEnabled())
        self.assertTrue(tela.salvar.isEnabled())
        self.assertFalse(tela.aplicar.isEnabled())
        tela.opcoes["wg"].click()
        with patch.object(dialogos, "confirmar", return_value=False):
            tela.instalar.click()
        self.cliente.executar.assert_not_called()
        with patch.object(dialogos, "confirmar", return_value=True):
            tela.instalar.click()
        self.assertEqual(self.cliente.executar.call_args.args[0], ["instalar", "--pacotes", "apt", "wg"])
