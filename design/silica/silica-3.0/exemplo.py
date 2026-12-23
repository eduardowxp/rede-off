"""Exemplo independente do Sílica 3.1. Simula reprodução, sem áudio ou rede."""
if __name__ == "__main__":
    from ambiente import iniciar
    iniciar()

import math
import sys

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from silica3.glass import slider, EFFECTS
from silica3 import Window, ServiceRow, application, label, PlayPauseButton
from silica3 import ACCENTS, Switch, Button, Choice, Confirm, Field, Navigation, Notice, Progress, Slider
from PySide6.QtWidgets import QStackedWidget, QPlainTextEdit, QScrollArea


class Wave(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(106)
        self.position = 0.36

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            width = self.width() - 14
            count = max(2, int(width / 5))
            ink = self.palette().windowText().color()
            muted = QColor(ink)
            muted.setAlpha(104)
            for i in range(count):
                f = i / (count - 1)
                x = 7 + width * f
                h = 2 + math.sin(math.pi*f)**.65 * (8 + 19*math.sin(12*f)**2 + 6*math.sin(53*f))
                color = ink if f <= self.position else muted
                p.setPen(QPen(color, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x, 40-h), QPointF(x, 40+h))
            slider(p, 7, self.width()-7, 93, self.position, ink=ink)


class Gallery(Window):
    def __init__(self, app_id="galeria"):
        super().__init__("Sílica 3.1", theme_switch=True, opacity_switch=True, app_id=app_id)
        self.resize(820, 580)
        sections = [("Serviços", self.services), ("Editor", self.editor),
                    ("Player", self.player), ("Formulário", self.preferences_page),
                    ("Transferência", self.transfer_page), ("Aparência", self.appearance)]
        names = [name for name, _ in sections]
        self.compact = Choice("Seção", names)
        self.body.addWidget(self.compact)
        main = QHBoxLayout()
        main.setSpacing(28)
        self.body.addLayout(main, 1)
        self.nav = Navigation(names)
        self.group = self.nav.group
        main.addWidget(self.nav)
        self.pages = QStackedWidget()
        main.addWidget(self.pages, 1)
        for _, setup in sections:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 8, 0, 0)
            layout.setSpacing(16)
            setup(layout)
            self.pages.addWidget(page)
        self.nav.selected.connect(self.select)
        self.compact.changed.connect(self.select)
        self.select(0)
        self.group.button(0).setFocus()
        self.footer = label("Demonstração local  ·  Só a aparência é salva", "hint")
        self.body.addWidget(self.footer)
        self.setMinimumWidth(480)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 720
        self.footer.setVisible(not narrow)
        self.nav.setVisible(not narrow)
        self.compact.setVisible(narrow)

    def select(self, index):
        if self.compact.index != index:
            self.compact.blockSignals(True)
            self.compact.select(index)
            self.compact.blockSignals(False)
        self.group.button(index).setChecked(True)
        self.pages.setCurrentIndex(index)
        self.apply_density_default(index == 1)

    def services(self, layout):
        top = QHBoxLayout()
        top.addWidget(label("Serviços da rede", "title"), 1)
        self.count = label("", "hint")
        top.addWidget(self.count)
        layout.addLayout(top)
        self.search = Field("Pesquisar serviços", "Pesquisar serviços", search=True)
        self.search.textChanged.connect(self.filter_services)
        layout.addWidget(self.search)
        self.empty = label("Nenhum serviço encontrado. Tente outro nome.", "hint")
        self.empty.setWordWrap(True)
        self.empty.hide()
        layout.addWidget(self.empty)
        scroll = QScrollArea()
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        content = QWidget()
        rows = QVBoxLayout(content)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        self.rows = []
        for title, hint in [("Tubee", "Meus vídeos"), ("Downloads", "Baixar vídeos e áudios"),
                            ("Rádio Pirata", "Minhas músicas"), ("Salvos", "Leitura offline"),
                            ("Teletransporte", "Transferência de arquivos entre aparelhos"),
                            ("wiki_", "Wikipédia offline")]:
            row = ServiceRow(title, hint, len(self.rows) < 2)
            self.rows.append(row)
            rows.addWidget(row)
            row.toggle.toggled.connect(self.refresh)
        rows.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)
        self.refresh()

    def filter_services(self, text):
        query = text.strip().casefold()
        for row in self.rows:
            row.setVisible(query in row.toggle.accessibleName().casefold())
        self.empty.setVisible(all(row.isHidden() for row in self.rows))

    def refresh(self):
        active = sum(row.toggle.isChecked() for row in self.rows)
        self.count.setText(f"{active} de {len(self.rows)} ligados")

    def sync_effect(self):
        self.effects.blockSignals(True)
        self.effects.select(list(EFFECTS).index(self.blur.choice))
        self.effects.blockSignals(False)

    def appearance(self, layout):
        layout.setSpacing(7)
        layout.addWidget(label("Cor de destaque", "title"))
        names = list(ACCENTS)
        self.colors = Choice("Cor de destaque", names)
        self.colors.select(names.index(self.accent))
        self.colors.changed.connect(lambda i: self.set_accent(names[i]))
        layout.addWidget(self.colors)
        layout.addWidget(label("Fundo global · Ctrl+Alt+Shift+G", "hint"))
        self.effects = Choice("Efeito do Sílica", list(EFFECTS.values()))
        self.effects.select(list(EFFECTS).index(self.blur.choice))
        self.effects.changed.connect(lambda i: self.blur.choose(list(EFFECTS)[i]))
        self.blur.bus.changed.connect(self.sync_effect)
        layout.addWidget(self.effects)
        layout.addStretch()
        line = QHBoxLayout()
        line.addWidget(label("Exemplo de interruptor"), 1)
        line.addWidget(Switch("Exemplo de interruptor", True))
        layout.addLayout(line)
        layout.addWidget(Slider("Exemplo de controle", 65))
        layout.addStretch()
        hint = label("A cor escolhida vale para todas as seções e fica salva nesta galeria.", "hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def preferences_page(self, layout):
        layout.setSpacing(10)
        self.library_title = label("Preferências", "title")
        self.library_title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.library_title)
        layout.addWidget(label("Nome da biblioteca", "heading"))
        self.library = Field("Nome da biblioteca", "Minha biblioteca")
        layout.addWidget(self.library)
        line = QHBoxLayout()
        line.addWidget(label("Ordenar por"), 1)
        self.order = Choice("Ordenação", ["Nome", "Data de inclusão", "Duração"])
        line.addWidget(self.order)
        layout.addLayout(line)
        volume = QHBoxLayout()
        volume.addWidget(label("Volume"))
        self.volume = Slider("Volume", 65)
        volume.addWidget(self.volume)
        self.level = label("65%", "hint")
        self.level.setMinimumWidth(48)
        self.volume.valueChanged.connect(lambda n: self.level.setText(f"{n}%"))
        volume.addWidget(self.level)
        layout.addLayout(volume)
        layout.addStretch()
        self.form_notice = Notice()
        layout.addWidget(self.form_notice)
        actions = QHBoxLayout()
        self.reset = Button("Restaurar")
        self.reset.clicked.connect(self.ask_reset)
        actions.addWidget(self.reset)
        actions.addStretch()
        self.apply = Button("Aplicar", primary=True)
        self.apply.clicked.connect(self.apply_form)
        actions.addWidget(self.apply)
        layout.addLayout(actions)

    def apply_form(self):
        if not self.library.text().strip():
            self.form_notice.display("Informe o nome da biblioteca.", error=True)
            self.library.setFocus()
            return
        self.library_title.setText(self.library_title.fontMetrics().elidedText(
            self.library.text().strip(), Qt.TextElideMode.ElideRight, 350))
        self.form_notice.display("Preferências aplicadas nesta demonstração.", timeout=3000)

    def ask_reset(self):
        self.dialog = Confirm(self, "Restaurar preferências?",
                              "O nome, a ordenação e o volume voltarão aos valores iniciais.",
                              "Restaurar")
        self.dialog.accepted.connect(self.reset_form)
        self.dialog.finished.connect(self.dialog.deleteLater)
        self.dialog.open()

    def reset_form(self):
        self.library_title.setText("Preferências")
        self.library.clear()
        self.order.select(0)
        self.volume.setValue(65)
        self.form_notice.display("Preferências restauradas.", timeout=3000)

    def transfer_page(self, layout):
        layout.addWidget(label("Transferência", "title"))
        layout.addWidget(label("Simulação local, sem enviar arquivos.", "hint"))
        layout.addStretch()
        line = QHBoxLayout()
        line.addWidget(label("Maré baixa.flac", "heading"), 1)
        self.percent = label("0%", "hint")
        line.addWidget(self.percent)
        layout.addLayout(line)
        self.progress = Progress("Transferência")
        layout.addWidget(self.progress)
        self.status = Notice()
        layout.addWidget(self.status)
        layout.addStretch()
        buttons = QHBoxLayout()
        self.fail = Button("Simular falha")
        self.fail.setEnabled(False)
        self.fail.clicked.connect(self.fail_transfer)
        buttons.addWidget(self.fail)
        buttons.addStretch()
        self.start = Button("Iniciar", primary=True)
        buttons.addWidget(self.start)
        self.start.clicked.connect(self.start_transfer)
        layout.addLayout(buttons)
        self.transfer_timer = QTimer(self)
        self.transfer_timer.setInterval(60)
        self.transfer_timer.timeout.connect(self.advance)

    def start_transfer(self):
        self.step = -10
        self.status.clear()
        self.progress.update_value()
        self.percent.setText("Preparando…")
        self.start.setEnabled(False)
        self.fail.setEnabled(True)
        self.transfer_timer.start()

    def fail_transfer(self):
        self.finish_transfer("Conexão interrompida. Tente novamente.", error=True)

    def advance(self):
        self.step += 1
        if self.step < 0:
            return
        self.progress.update_value(self.step)
        self.percent.setText(f"{self.step}%")
        if self.step == 100:
            self.finish_transfer("Transferência concluída.")

    def finish_transfer(self, text, error=False):
        self.transfer_timer.stop()
        self.progress.update_value(max(0, self.step))
        self.percent.setText(f"{max(0, self.step)}%")
        self.status.display(text, error=error)
        self.fail.setEnabled(False)
        self.start.setEnabled(True)
        self.start.setText("Tentar novamente" if error else "Repetir")

    def editor(self, layout):
        layout.addWidget(label("Nota.md", "title"))
        self.note = QPlainTextEdit("# Ideias\n\n- Organizar a biblioteca\n- Criar uma playlist")
        layout.addWidget(self.note)
        count = label("", "hint")
        layout.addWidget(count)

        def update():
            count.setText(f"{len(self.note.toPlainText())} caracteres")
        self.note.textChanged.connect(update)
        update()

    def player(self, layout):
        layout.addStretch()
        layout.addWidget(label("Maré baixa", "title"))
        self.wave = Wave()
        layout.addWidget(self.wave)
        controls = QHBoxLayout()
        self.elapsed = label("1:12", "hint")
        controls.addWidget(self.elapsed)
        controls.addStretch()
        self.play = PlayPauseButton()
        self.play.clicked.connect(self.toggle)
        controls.addWidget(self.play)
        controls.addStretch()
        controls.addWidget(label("3:20", "hint"))
        layout.addLayout(controls)
        layout.addStretch()
        self.clock = QTimer(self)
        self.clock.setInterval(100)
        self.clock.timeout.connect(self.tick)

    def toggle(self):
        self.play.set_playing(not self.play.playing)
        if self.play.playing:
            self.clock.start()
        else:
            self.clock.stop()

    def tick(self):
        self.wave.position = (self.wave.position + .0005) % 1
        minutes, seconds = divmod(int(self.wave.position * 200), 60)
        self.elapsed.setText(f"{minutes}:{seconds:02}")
        self.wave.update()


if __name__ == "__main__":
    app = application()
    window = Gallery()
    window.show()
    sys.exit(app.exec())
