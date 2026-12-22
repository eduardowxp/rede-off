"""Painel integrado do Sílica. A rede nunca bloqueia o desenho ou o áudio."""
from collections import OrderedDict

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton,
                               QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from api_client import PirataClient
from silica3.vault import VaultDialog, lock_icon

ROLE = Qt.ItemDataRole.UserRole
STYLE = """
QPushButton {padding:7px 10px; border-radius:10px}
QPushButton:checked {font-weight:600}
QLabel#heading {font-size:20px; font-weight:600}
QListWidget {border:none; outline:none}
"""



def count_text(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


class Replies(QObject):
    ready = Signal(int, object, str)


class Request(QRunnable):
    def __init__(self, replies, token, fetch):
        super().__init__()
        self.replies, self.token, self.fetch = replies, token, fetch

    def run(self):
        try:
            result = self.fetch()
        except (OSError, RuntimeError, ValueError) as exc:
            self.replies.ready.emit(self.token, None, str(exc))
        else:
            self.replies.ready.emit(self.token, result, "")


class Card(QStyledItemDelegate):
    def __init__(self, library):
        super().__init__(library)
        self.library = library

    def paint(self, p, opt, index):
        lib = self.library
        row = lib.rows[index.row()]
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        rect = opt.rect.adjusted(3, 2, -3, -2)
        selected = opt.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_Selected)
        current = row.get("index") == lib.player.index and row["kind"] == "queue"
        p.setPen(Qt.PenStyle.NoPen)
        if current or selected:
            p.setBrush(lib.player.hover_fill)
            p.drawRoundedRect(rect, 12, 12)
        rect.adjust(9, 7, -9, -7)
        side = rect.width() if lib.grid else min(44, rect.height())
        art = rect.toRectF()
        art.setSize(QSize(side, side).toSizeF())
        path = QPainterPath()
        path.addRoundedRect(art, 9, 9)
        p.save()
        p.setClipPath(path)
        pix = lib.image(row.get("cover"))
        if pix and not pix.isNull():
            edge = min(pix.width(), pix.height())
            src = pix.rect().toRectF()
            src.setSize(QSize(edge, edge).toSizeF())
            src.moveCenter(pix.rect().toRectF().center())
            p.drawPixmap(art, pix, src)
        else:
            p.fillRect(art, lib.player.hover_fill)
            p.setPen(lib.player.soft)
            font = p.font()
            font.setPixelSize(side//3)
            p.setFont(font)
            p.drawText(art, Qt.AlignmentFlag.AlignCenter, row["title"][:1].upper())
        p.restore()
        if lib.grid:
            rect.setTop(rect.top()+side+6)
        else:
            rect.setLeft(rect.left()+side+14)
        for line, value in enumerate((row["title"], row["subtitle"])):
            font = p.font()
            font.setPixelSize(13 if line else 15)
            font.setBold(not line)
            p.setFont(font)
            p.setPen(lib.player.soft if line else lib.player.ink)
            text = ("▶  " if current and not line else "") + value
            p.drawText(rect.left(), rect.top()+16+line*19,
                       QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, rect.width()))
        p.restore()


class Library(QWidget):
    def apply_appearance(self):
        base = "#f3f7f7" if self.player.light else "#202426"
        self.setStyleSheet(STYLE + f"""
            QInputDialog,QMessageBox {{background:{base}}}
            QPushButton:checked {{color:{self.player.accent_ink.name()}}}
        """)
        self.vault.setIcon(lock_icon(self.vault_open, self.player.light))
        self.list.viewport().update()

    def __init__(self, player, client=None):
        super().__init__(player)
        self.player = player
        self.client = client or PirataClient()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(5)
        self.replies = Replies(self)
        self.replies.ready.connect(self.receive)
        self.pending = {}
        self.token = self.generation = 0
        self.cache = OrderedDict()
        self.loading = set()
        self.rows, self.history, self.tracks = [], [], []
        self.page = ("artists", None)
        self.grid = self.prefer_grid = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        def button(line, text, fn):
            b = QPushButton(text)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(fn)
            line.addWidget(b)
            return b

        top = QHBoxLayout()
        self.tabs = {}
        for key, title in (("queue", "Fila"), ("artists", "Biblioteca"), ("playlists", "Playlists")):
            b = button(top, title, lambda checked=False, k=key: self.root(k))
            b.setCheckable(True)
            self.tabs[key] = b
        top.addStretch()
        self.vault_open = False
        self.vault = button(top, "Cofre", self.toggle_vault)
        self.vault.setToolTip("Abrir cofre")
        button(top, "↻", self.reload).setToolTip("Atualizar a página")
        self.collapse = button(top, "‹", player.toggle_library)
        self.collapse.setToolTip("Recolher painel")
        layout.addLayout(top)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar músicas, álbuns e artistas")
        self.search.setClearButtonEnabled(True)
        self.search.returnPressed.connect(self.find)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.find)
        self.search.textChanged.connect(lambda: self.delay.start(350))
        layout.addWidget(self.search)
        nav = QHBoxLayout()
        self.back = button(nav, "←", self.previous)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setObjectName("heading")
        self.heading.setMinimumWidth(0)
        nav.addWidget(self.heading, 1)
        self.view = button(nav, "Lista", self.toggle_grid)
        self.create = button(nav, "+ Playlist", self.create_playlist)
        self.play_all = button(nav, "▶  Tocar tudo", lambda: self.player.set_queue(self.tracks, 0))
        layout.addLayout(nav)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        self.list = QListWidget()
        self.list.setMouseTracking(True)
        self.list.setItemDelegate(Card(self))
        self.list.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(self.activate)
        self.list.setCursor(Qt.CursorShape.PointingHandCursor)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.options)
        layout.addWidget(self.list, 1)
        self.hide()

    def request(self, fetch, done, priority=1):
        self.token += 1
        self.pending[self.token] = done
        self.pool.start(Request(self.replies, self.token, fetch), priority)

    def receive(self, token, data, error):
        callback = self.pending.pop(token, None)
        if callback:
            callback(data, error)

    def rescan(self):
        def done(data, error):
            if error:
                QMessageBox.warning(self, "Reexaminar acervo", error)
            else:
                self.root("artists")
        self.request(self.client.rescan, done)

    def toggle_vault(self):
        if self.vault_open:
            self.vault.setEnabled(False)
            self.request(self.client.lock, self.vault_changed, 2)
            return

        dialog = VaultDialog(self.player, "Cofre da Rádio Pirata",
                             light=self.player.light, accent=self.player.accent)

        def finished(data, error):
            dialog.complete(error)
            if not error:
                self.vault_changed(data, error)

        def submit(pin):
            self.request(lambda: self.client.unlock(pin), finished, 2)

        dialog.submitted.connect(submit)
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def vault_changed(self, data, error):
        self.vault.setEnabled(True)
        if error:
            QMessageBox.warning(self, "Cofre", error)
            return
        self.vault_open = not self.vault_open
        self.vault.setIcon(lock_icon(self.vault_open, self.player.light))
        self.vault.setText("Trancar" if self.vault_open else "Cofre")
        self.vault.setToolTip("Trancar cofre" if self.vault_open else "Abrir cofre")
        # Descarte inclusive respostas e capas iniciadas na sessão anterior.
        self.pending.clear()
        self.loading.clear()
        self.cache.clear()
        if not self.vault_open:
            self.player.clear_server_queue()
        self.root("artists")

    def image(self, path):
        if not path:
            return None
        if path in self.cache:
            self.cache.move_to_end(path)
            return self.cache[path]
        if path not in self.loading:
            self.loading.add(path)

            def loaded(data, error):
                self.loading.discard(path)
                pix = QPixmap()
                if data and pix.loadFromData(data):
                    pix = pix.scaled(340, 340, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
                self.cache[path] = pix
                if len(self.cache) > 100:
                    self.cache.popitem(last=False)
                self.list.viewport().update()

            self.request(lambda: self.client.get_bytes(path), loaded, 0)
        return None

    def root(self, name):
        self.history.clear()
        self.search.clear()
        self.delay.stop()
        self.page = (name, None)
        self.reload()

    def find(self):
        self.delay.stop()
        query = self.search.text().strip()
        if not query:
            self.root("artists")
            return
        self.history = [("artists", None)]
        self.page = ("search", query)
        self.reload()

    def previous(self):
        if self.history:
            self.page = self.history.pop()
            if self.page[0] in ("artists", "playlists"):
                self.search.clear()
                self.delay.stop()
            self.reload()

    def reload(self):
        self.generation += 1
        generation = self.generation
        kind, value = self.page
        tab = "playlists" if kind == "playlist" else kind if kind in self.tabs else "artists"
        for key, b in self.tabs.items():
            b.setChecked(key == tab)
        self.back.setVisible(bool(self.history))
        self.create.setVisible(kind == "playlists")
        self.view.hide()
        self.play_all.hide()
        self.list.clear()
        self.rows, self.tracks = [], []
        self.heading.setText("")
        self.message.setToolTip("")
        self.message.setText("Carregando…")
        self.message.show()
        if kind == "queue":
            self.render("Fila", [self.track_row(self.player.queue[i], i, "queue") for i in self.player.order])
            return
        method = getattr(self.client, kind)

        def loaded(data, error):
            if generation != self.generation:
                return
            if error:
                self.heading.setText("Biblioteca indisponível")
                self.message.setText("Ligue o servidor e use ↻ para tentar novamente. "
                                     "Você ainda pode abrir músicas locais com Ctrl+O e acessar a Fila.")
                self.message.setToolTip(error)
                return
            self.populate(kind, data)

        self.request(lambda: method() if value is None else method(value), loaded)

    def track_row(self, track, index, kind="track"):
        path = self.client.cover_path("album", track["album_id"]) if track.get("cov") and track.get("album_id") else None
        return dict(kind=kind, title=track["title"], subtitle=track.get("artist") or "",
                    index=index, cover=path, track=track)

    def populate(self, kind, data):
        rows = []
        title = {"artists": "Artistas", "playlists": "Playlists", "search": "Resultados"}.get(kind)
        if kind == "playlists":
            for item in data:
                rows.append(dict(kind="playlist", title=item["name"], id=item["id"],
                                 subtitle=count_text(item["n"], "faixa", "faixas")))
        else:
            if kind == "artists":
                data = {"artists": data}
            title = title or data["name"]
            for group, category in (("artists", "artist"), ("albums", "album")):
                for item in data.get(group, []):
                    cover = self.client.cover_path(category, item["id"]) if item.get("cov") else None
                    subtitle = "Artista" if category == "artist" else "Álbum"
                    if kind == "artists":
                        subtitle = count_text(item["albums"], "álbum", "álbuns")
                    elif kind == "artist":
                        subtitle = count_text(item["tracks"], "faixa", "faixas")
                    rows.append(dict(kind=category, title=item["name"], subtitle=subtitle,
                                     id=item["id"], cover=cover))
            self.tracks = data.get("tracks", [])
            rows.extend(self.track_row(track, i) for i, track in enumerate(self.tracks))
        self.render(title, rows)

    def render(self, title, rows):
        self.rows = rows
        self.heading.setText(self.heading.fontMetrics().elidedText(
            title, Qt.TextElideMode.ElideRight, max(100, self.width()-210)))
        self.heading.setToolTip(title)
        self.message.setText("Nenhum item aqui.")
        self.message.setVisible(not rows)
        self.play_all.setVisible(bool(self.tracks))
        self.grid = self.prefer_grid and self.page[0] in ("artists", "artist")
        self.view.setVisible(self.page[0] in ("artists", "artist"))
        self.view.setText("Lista" if self.grid else "Grade")
        self.list.setViewMode(QListView.ViewMode.IconMode if self.grid else QListView.ViewMode.ListMode)
        self.list.setMovement(QListView.Movement.Static)
        self.list.setWrapping(self.grid)
        self.list.setSpacing(0)
        width = self.width()-12
        if self.grid:
            width //= 3 if width >= 450 else 2
        size = QSize(width, width+28 if self.grid else 62)
        self.list.setGridSize(size if self.grid else QSize())
        for i, row in enumerate(rows):
            item = QListWidgetItem()
            item.setSizeHint(size)
            item.setData(ROLE, i)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, row["title"])
            item.setToolTip(row["title"])
            self.list.addItem(item)

    def toggle_grid(self):
        self.prefer_grid = not self.prefer_grid
        self.list.clear()
        self.render(self.heading.toolTip(), self.rows)

    def activate(self, item):
        row = self.rows[item.data(ROLE)]
        kind = row["kind"]
        if kind == "queue":
            self.player.play(row["index"])
        elif kind == "track":
            self.player.set_queue(self.tracks, row["index"])
        else:
            self.history.append(self.page)
            self.page = (kind, row["id"])
            self.reload()

    def create_playlist(self):
        name, ok = QInputDialog.getText(self, "Playlist", "Nome da playlist")
        if ok and name.strip():
            client = self.client
            self.request(lambda: client.create_playlist(name.strip()), self.saved)

    def saved(self, data, error):
        if error:
            self.message.setText(error)
            self.message.show()
        elif self.page[0] in ("playlists", "playlist"):
            self.reload()
        else:
            self.message.setText("Playlist atualizada.")
            self.message.show()

    def options(self, point):
        item = self.list.itemAt(point)
        if not item:
            return
        row = self.rows[item.data(ROLE)]
        track = row.get("track")
        if not track:
            return
        menu = QMenu(self)
        if row["kind"] == "track":
            menu.addAction("Adicionar à fila", lambda: self.player.enqueue(track))
        if "id" in track:
            menu.addAction("Adicionar à playlist…", lambda: self.add_to_playlist(track["id"]))
        if self.page[0] == "playlist":
            pid = self.page[1]
            menu.addAction("Remover da playlist", lambda: self.remove_track(pid, track["id"]))
        if menu.actions():
            menu.exec(self.list.viewport().mapToGlobal(point))
        menu.deleteLater()

    def remove_track(self, pid, tid):
        client = self.client
        self.request(lambda: client.remove_track(pid, tid), self.saved)

    def add_to_playlist(self, tid):
        client = self.client

        def choose(data, error):
            if error:
                self.saved(None, error)
                return
            labels = [f'{i+1}. {pl["name"]}' for i, pl in enumerate(data)]
            if not labels:
                self.message.setText("Crie uma playlist na aba Playlists.")
                self.message.show()
                return
            name, ok = QInputDialog.getItem(self, "Adicionar à playlist", "Playlist", labels, 0, False)
            if ok:
                pid = data[labels.index(name)]["id"]
                self.request(lambda: client.add_track(pid, tid), self.saved)

        self.request(client.playlists, choose)
