import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

LAB = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(LAB), *sys.path]):
    import recuperacao as rec
    import pacotes


class Perfis(unittest.TestCase):
    @patch("pacotes.shutil.which", return_value="/usr/bin/falso")
    def test_perfis(self, which):
        for id_, like, esperado in (("linuxmint", "ubuntu debian", "apt"),
                                    ("ubuntu", "", "apt"), ("fedora", "", "dnf"),
                                    ("arch", "", "pacman"), ("bazzite", "fedora", "brew"),
                                    ("outra", "", None)):
            self.assertEqual(pacotes.detectar({"ID": id_, "ID_LIKE": like}), esperado)
        self.assertEqual(pacotes.detectar({"ID": "fedora"}, True), "brew")
        self.assertFalse(pacotes.comando("brew", ["wg"]))
        self.assertFalse(pacotes.comando("apt", ["--outra-opcao"]))
        self.assertFalse(pacotes.comando("outro", ["podman"]))
        which.return_value = None
        self.assertIsNone(pacotes.detectar({"ID": "fedora"}))

    def test_instalacao_seletiva(self):
        with patch.object(sys, "path", [str(LAB), *sys.path]):
            fn = runpy.run_path(str(LAB / "lab"))["cmd_instalar"]
        admin = Mock(return_value=0)
        with patch.dict(fn.__globals__, ferramentas_faltando=Mock(side_effect=[["wg", "compose"], ["compose"]]),
                        como_admin=admin, gerenciador_pacotes=lambda: "apt", ok=Mock(), say=Mock()):
            fn(["--pacotes", "apt", "wg"])
        self.assertEqual(admin.call_args.args[0][-1], ["apt-get", "install", "-y", "--no-remove", "wireguard-tools"])
        admin.reset_mock()
        with patch.dict(fn.__globals__, ferramentas_faltando=lambda: ["wg"], fail=Mock(),
                        como_admin=admin, gerenciador_pacotes=lambda: "dnf"), self.assertRaises(SystemExit):
            fn(["--pacotes", "apt", "wg"])
        admin.assert_not_called()


class Recuperacao(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.arquivo = self.root / "lab/backup/recuperacao.json"
        self.pastas = {k: self.root / k for k in ("pirata", "tubee")}
        for p in self.pastas.values():
            p.mkdir()
        self.musicas = self.root / "Minha coleção"
        self.musicas.mkdir()
        self.env = self.pastas["pirata"] / ".env"
        self.env.write_text(f"MUSIC_PATH={self.musicas}\nPIN=segredo\n")
        rec.salvar(self.arquivo, self.root, ["pirata", "tubee"])
        self.perfil = rec.ler(self.arquivo)

    def plano(self, ativos=()):
        return rec.plano(self.root, self.perfil, self.pastas, ativos)

    def test_restaurar_so_ausentes(self):
        self.assertNotIn("segredo", self.arquivo.read_text())
        self.assertEqual(self.arquivo.stat().st_mode & 0o777, 0o600)
        self.env.write_text("PIN=atual\nMUSIC_PATH=\n")
        p = self.plano()
        self.assertEqual(p["ligar"], ["pirata"])
        self.assertIn("TUBEE_VIDEOS", p["pendencias"][0])
        rec.aplicar(p, self.pastas, p["revisao"])
        self.assertEqual(self.env.read_text(), f"PIN=atual\nMUSIC_PATH={self.musicas}\n")
        self.assertFalse(self.plano(["pirata"])["ligar"])

    def test_nao_substitui_pasta_nova(self):
        self.env.write_text(f"MUSIC_PATH={self.root}\n")
        self.assertFalse(self.plano()["restaurar"])
        self.assertEqual(self.plano()["ligar"], ["pirata"])

    def test_revalida_antes_de_gravar(self):
        self.env.unlink()
        p = self.plano()
        self.musicas.rmdir()
        with self.assertRaises(ValueError):
            rec.aplicar(self.plano(), self.pastas, p["revisao"])
        self.assertFalse(self.env.exists())

    def test_perfil_invalido(self):
        self.perfil["pastas"]["pirata"]["MUSIC_PATH"] = "pasta\nOUTRA=1"
        self.arquivo.write_text(json.dumps(self.perfil))
        with self.assertRaises(ValueError):
            rec.ler(self.arquivo)
        with self.assertRaises(ValueError):
            rec.salvar(self.arquivo, self.root, [])

    def test_fluxo_completo_com_motor_simulado(self):
        with patch.object(sys, "path", [str(LAB), *sys.path]):
            fn = runpy.run_path(str(LAB / "lab"))["cmd_recuperar"]
        servicos = [dict(id=k, dir=v, containers=[k]) for k, v in self.pastas.items()]
        ps = Mock(return_value=Mock(returncode=0, stdout="pirata\ntubee\n"))
        emitir, ligar, pagina = Mock(), Mock(), Mock()
        with patch.dict(fn.__globals__, ROOT=self.root, BACKUP_DIR=self.arquivo.parent,
                        find_services=lambda: servicos, ferramentas_faltando=lambda: ["wg"],
                        ENGINE="podman", subprocess=Mock(run=ps), say=emitir, ok=Mock(),
                        cmd_up=ligar, start_gateway=pagina):
            fn(["--salvar"])
            self.env.unlink()
            ps.return_value.stdout = ""
            fn(["--json"])
            plano = json.loads(emitir.call_args.args[0])["plano"]
            fn(["--aplicar", plano["revisao"]])
            ligar.assert_called_once_with(["pirata"])
            self.assertEqual(self.env.read_text(), f"MUSIC_PATH={self.musicas}\n")
            ps.return_value.stdout = "pirata\ntubee\n"
            fn(["--json"])
            plano = json.loads(emitir.call_args.args[0])["plano"]
            fn(["--aplicar", plano["revisao"]])
            pagina.assert_called_once_with()
            self.assertEqual(ligar.call_count, 1)
