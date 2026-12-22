"""Rádio Pirata com Sílica. Abra arquivos com Ctrl+O ou arraste-os."""
import locale
from importlib.util import find_spec
import math
import random
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QEvent, QRect, QPoint, QPointF, QRectF, QProcess, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import (QRegion, QColor, QFontMetrics, QKeySequence,
                           QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF, QShortcut)
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QWidget

locale.setlocale(locale.LC_NUMERIC, "C")
if find_spec("silica3") is None:
    sys.path.append(str(Path(__file__).resolve().parents[2] / "desktop"))
from silica3 import ACCENTS, STYLE, LIGHT_STYLE, component_style
from silica3.glass import (Blur, Title, animation, cover_tints, draw_play_pause,
                       draw_skip, glass, gradient, ui_font)
from silica_library import Library
import silica_panel as panel
from audio_engine import MpvAudioEngine

FORMATS = "*.mp3 *.m4a *.flac *.ogg *.opus *.wav *.aac *.wma *.aiff *.webm *.mka"
LEFT = Qt.MouseButton.LeftButton


class SilicaPlayer(QWidget):
    def __init__(self, compact=False, client=None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Rádio Pirata · Sílica")
        self.compact = compact
        self.expanded = False
        self.library_left = False
        self.player_offset = 0
        self.drawer_bounds = None
        self.library = Library(self, client)
        self.play_id = 0
        self.settings = QSettings("Silica", "radio-pirata")
        self.apply_appearance()
        self.album = "Ctrl+O para escolher arquivos"
        self.duration = 0
        self.speed = 1.0
        self.shuffle = False
        self.order = []
        self.repeat = 0
        self.blur = Blur()
        self.marquee = Title(self)
        self.tints = [QColor(0, 0, 0, 0) for _ in range(2)]
        self.tint_motion = animation(self, 720, self.blend_tints)
        self.drawer = animation(self, 290, self.drawer_frame)
        self.drawer.finished.connect(self.finish_drawer)
        self.levels = [0.] * 65
        self.wave_timer = QTimer(self)
        self.wave_timer.timeout.connect(self.sample)
        self.resize_mode()
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setAcceptDrops(True)
        self.queue = []
        self.index = 0
        self.title, self.artist = "Abrir músicas", "Clique na capa ou arraste o áudio"
        self.cover = QPixmap()
        self.progress = 0
        self.ended = True
        self.press = self.hover = None
        self.engine = MpvAudioEngine(self, spectrum=True)
        self.engine.eof_reached.connect(self.finished)
        self.engine.playback_failed.connect(self.failed)
        self.reader = QProcess(self)
        self.reader.finished.connect(self.load_cover)
        self.volume_timer = QTimer(self)
        self.volume_timer.setSingleShot(True)
        self.volume_fade = QVariantAnimation(self)
        self.volume_fade.setDuration(300)
        self.volume_fade.setStartValue(1.0)
        self.volume_fade.setEndValue(0.0)
        self.volume_fade.valueChanged.connect(lambda _: self.update())
        self.volume_timer.timeout.connect(self.volume_fade.start)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.refresh)
        self.clock.start(200)
        for key, callback in (("Ctrl+O", self.choose), ("Space", self.toggle),
                              ("Left", lambda: self.step(-1)), ("Right", lambda: self.step(1)),
                              ("C", self.switch_mode), ("M", self.mute), ("Esc", self.escape),
                              ("Ctrl+L", self.toggle_library), ("Ctrl+F", self.focus_search)):
            QShortcut(QKeySequence(key), self, callback)

    def apply_appearance(self):
        self.light = self.settings.value("appearance/light", False, type=bool)
        self.dense = self.settings.value("appearance/opaque", False, type=bool)
        self.accent = self.settings.value("appearance/accent", "Ardósia")
        if self.accent not in ACCENTS:
            self.accent = "Ardósia"
        self.ink = QColor("#1c3037" if self.light else "#edf1f6")
        self.soft = QColor("#465b63" if self.light else "#b6c2ca")
        self.accent_ink = QColor(ACCENTS[self.accent][0 if self.light else 1])
        self.hover_fill = QColor(self.ink)
        self.hover_fill.setAlpha(28)
        self.icons = panel.icons(self.ink)
        self.setStyleSheet((LIGHT_STYLE if self.light else STYLE) +
                           component_style(self.light, self.accent))
        self.library.apply_appearance()
        self.update()

    def preference(self, key, value):
        self.settings.setValue("appearance/" + key, value)
        self.settings.sync()
        self.apply_appearance()

    def appearance_menu(self, menu):
        options = menu.addMenu("Aparência")
        for text, key, checked in (("Tema claro", "light", self.light),
                                   ("Fundo opaco", "opaque", self.dense)):
            action = options.addAction(text)
            action.setCheckable(True)
            action.setChecked(checked)
            action.triggered.connect(lambda enabled, k=key: self.preference(k, enabled))
        accents = options.addMenu("Cor de destaque")
        for name in ACCENTS:
            action = accents.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == self.accent)
            action.triggered.connect(lambda _, n=name: self.preference("accent", n))

    def escape(self):
        if self.library.search.hasFocus():
            self.library.search.clearFocus()
        elif self.expanded and not self.compact:
            self.toggle_library()
        else:
            self.close()

    def focus_search(self):
        if self.compact:
            self.switch_mode()
        if not self.expanded:
            self.toggle_library()
        self.library.search.setFocus()
        self.library.search.selectAll()

    def toggle_library(self):
        if self.compact:
            self.switch_mode()
            if self.expanded:
                return
        if self.drawer.state() == QVariantAnimation.State.Running:
            self.finish_drawer()
        area = self.screen().availableGeometry()
        start = self.visible_geometry()
        if not self.expanded:
            self.library_left = start.center().x() > area.center().x()
            self._before_expand = start.topLeft()
        self.expanded = not self.expanded
        self.press = self.hover = None
        end = self.mode_rect(area, self.expanded)
        end.moveTop(start.top())
        if self.library_left:
            end.moveRight(start.right())
        else:
            end.moveLeft(start.left())
        if not self.expanded and start.topLeft() == self._expanded_pos:
            end.moveTopLeft(self._before_expand)
        end.moveLeft(max(area.left(), min(end.left(), area.right()+1-end.width())))
        end.moveTop(max(area.top(), min(end.top(), area.bottom()+1-end.height())))
        # Uma única janela para toda a animação. No X11, mover e redimensionar
        # a cada quadro pode deslocar o player em relação à borda direita.
        canvas = self.geometry() if self.reserved else start.united(end)
        if self.reserved and self.expanded:
            # O gerenciador de janelas também pode ter movido o player.
            canvas.moveTopLeft(end.topLeft())
        self.drawer_start = start.translated(-canvas.topLeft())
        self.drawer_end = end.translated(-canvas.topLeft())
        self.drawer_target = end
        if self.expanded:
            self._expanded_pos = end.topLeft()
            self.place_library(end.height()/panel.HEIGHT)
        else:
            self.library.search.clearFocus()
        # Prepare o deslocamento e o recorte antes de o X11 mover a janela.
        # À direita, a nova origem fica uma biblioteca inteira à esquerda.
        self.drawer_frame(0.)
        if self.reserved:
            if canvas.topLeft() != self.pos():
                self.move(canvas.topLeft())
        else:
            self.set_canvas(canvas)
        if self.expanded:
            self.library.show()
            self.library.reload()
        self.drawer.start()

    @staticmethod
    def mode_rect(area, expanded):
        width = panel.WIDTH + (620 if expanded else 0)
        scale = min(1., area.height()/panel.HEIGHT, area.width()/width)
        return QRect(0, 0, round(width*scale), round(panel.HEIGHT*scale))

    def place_library(self, scale):
        self.library.collapse.setText("›" if self.library_left else "‹")
        x = 56 if self.library_left else 466
        self.library.setGeometry(*(round(v*scale) for v in (x, 36, 560, 694)))

    def set_canvas(self, rect):
        if rect != self.geometry():
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            self.setGeometry(rect)
            self.setFixedSize(rect.size())

    def drawer_frame(self, progress):
        first, last = self.drawer_start, self.drawer_end
        rect = QRect(*(round(a+(b-a)*progress) for a, b in zip(first.getRect(), last.getRect())))
        self.drawer_bounds = rect
        if self.reserved:
            self.setMask(QRegion(rect))
        self.scale = rect.height()/panel.HEIGHT
        width = round(panel.WIDTH*self.scale)
        self.player_offset = rect.right()+1-width if self.library_left else rect.left()
        # Recorte em coordenadas do painel, sempre a partir do lado do player.
        inset = round(38*self.scale)
        if self.library_left:
            visible = QRect(rect.left()+inset, rect.top(),
                            max(0, self.player_offset-rect.left()-inset), rect.height())
        else:
            visible = QRect(self.player_offset+width, rect.top(),
                            max(0, rect.width()-width-inset), rect.height())
        mask = visible.intersected(self.library.geometry()).translated(-self.library.pos())
        # Uma máscara vazia em Qt remove todo o recorte.
        self.library.setMask(QRegion(mask if not mask.isEmpty() else QRect(-2, -2, 1, 1)))
        self.update()

    def finish_drawer(self):
        self.drawer.stop()
        if self.reserved:
            self.drawer_frame(1.)
            self.library.setVisible(self.expanded)
            self.library.clearMask()
            return
        self.drawer_bounds = None
        self.set_canvas(self.drawer_target)
        self.scale = self.height()/panel.HEIGHT
        self.player_offset = (self.width()-round(panel.WIDTH*self.scale)
                              if self.expanded and self.library_left else 0)
        self.library.setVisible(self.expanded)
        self.library.clearMask()
        self.update()

    def visible_geometry(self):
        if self.drawer_bounds is not None:
            return self.drawer_bounds.translated(self.pos())
        return self.geometry()

    def move_visible(self, pos):
        if self.reserved and not self.expanded:
            # Distribua a margem transparente durante o arraste, antes de abrir.
            rect = QRect(self.drawer_bounds)
            rect.moveTopLeft(pos)
            screen = QApplication.screenAt(rect.center()) or self.screen()
            area = screen.availableGeometry()
            left = rect.center().x() > area.center().x()
            x = rect.right()+1-self.width() if left else rect.left()
            x = max(area.left(), min(x, area.right()+1-self.width()))
            self.player_offset = rect.x()-x
            self.drawer_bounds.moveLeft(self.player_offset)
            self.setMask(QRegion(self.drawer_bounds))
            self.move(x, pos.y())
            self.update()
        else:
            self.move(pos)

    def resize_mode(self):
        area = self.screen().availableGeometry()
        full = self.mode_rect(area, True)
        small = self.mode_rect(area, False)
        self.reserved = (not self.compact and QApplication.platformName() == "xcb"
                         and full.height() == small.height())
        self.drawer_bounds = None
        self.clearMask()
        if self.compact:
            self.setFixedSize(548, 154)
        elif self.reserved:
            self.setFixedSize(full.size())
            self.drawer_bounds = full if self.expanded else small
            self.setMask(QRegion(self.drawer_bounds))
        else:
            self.setFixedSize(self.mode_rect(area, self.expanded).size())
        self.scale = self.height()/panel.HEIGHT
        self.player_offset = 0
        self.library.setVisible(self.expanded and not self.compact)
        if self.expanded and not self.compact:
            if self.library_left:
                self.player_offset = self.width() - round(panel.WIDTH*self.scale)
            self.place_library(self.scale)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.compact)

    def switch_mode(self):
        if self.drawer.state() == QVariantAnimation.State.Running:
            self.finish_drawer()
        self.compact = not self.compact
        self.apply_mode()

    def apply_mode(self):
        area = self.screen().availableGeometry()
        center = self.visible_geometry().center()
        self.press = self.hover = None
        self.setToolTip("")
        self.resize_mode()
        width = self.visible_geometry().width()
        x = max(area.left(), min(center.x()-width//2, area.right()+1-width))
        y = max(area.top(), min(center.y()-self.height()//2, area.bottom()+1-self.height()))
        self.move_visible(QPoint(x, y))
        self.show()
        self.update()

    def sample(self):
        if self.compact or self.ended or self.engine.mpv.pause:
            self.wave_timer.stop()
            self.levels = [0.] * 65
            self.update()
            return
        # Interpole as bandas no espaço, sem deslocar o histórico no tempo.
        bands = self.engine.spectrum_levels()
        for i, old in enumerate(self.levels):
            x = i * (len(bands)-1) / (len(self.levels)-1)
            lo, hi = int(x), math.ceil(x)
            value = bands[lo] + (x-lo)*(bands[hi]-bands[lo])
            target = min(1., 1.15 * value ** .75)
            self.levels[i] = old + (target-old) * (.94 if target > old else .38)
        # Inclua as pontas arredondadas e o antialiasing na região redesenhada.
        area = panel.WAVE.adjusted(-3, -3, 3, 3)
        self.update(QRectF(area.topLeft() * self.scale + QPointF(self.player_offset, 0),
                           area.size() * self.scale).toAlignedRect())

    def mute(self):
        self.engine.toggle_mute()
        self.show_volume()

    def reorder(self):
        self.order = list(range(len(self.queue)))
        if self.shuffle and self.order:
            self.order.remove(self.index)
            random.shuffle(self.order)
            self.order.insert(0, self.index)

    def choose(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Abrir músicas", "", f"Áudio ({FORMATS})")
        if files:
            self.open_files(files)

    def open_files(self, files):
        paths = [Path(f).resolve() for f in files if Path(f).is_file()]
        if paths:
            self.set_queue([dict(path=f, title=f.stem, artist=f.parent.name) for f in paths], 0)

    def set_queue(self, tracks, index):
        if not tracks:
            return
        self.queue = list(tracks)
        self.index = index
        self.reorder()
        self.play(index)

    def enqueue(self, track):
        if not self.queue:
            self.set_queue([track], 0)
        else:
            self.order.append(len(self.queue))
            self.queue.append(track)
        self.library.message.setText("Faixa adicionada à fila.")
        self.library.message.show()

    def clear_server_queue(self):
        if not any("id" in track for track in self.queue):
            return
        self.play_id += 1
        self.ended = True
        self.reader.kill()
        self.engine.stop()
        self.queue.clear()
        self.order.clear()
        self.index = 0
        self.title, self.artist, self.album = "Abrir músicas", "Clique na capa ou arraste o áudio", "Ctrl+O para escolher arquivos"
        self.cover = QPixmap()
        self.progress = self.duration = 0
        self.fade_tints([QColor(0, 0, 0, 0)] * 2)
        self.update()

    def refresh_queue(self):
        if self.library.page[0] == "queue":
            self.library.reload()

    def play(self, index):
        self.index = index
        self.play_id += 1
        track = self.queue[index]
        self.title = track["title"]
        self.artist = track.get("artist") or "Artista desconhecido"
        self.album = track.get("album") or ""
        self.refresh_queue()
        self.duration = 0
        self.levels = [0.] * 65
        self.ended = False
        self.progress = 0
        if self.reader.state() != QProcess.ProcessState.NotRunning:
            self.reader.kill()
            self.reader.waitForFinished()
        self.cover = QPixmap()
        self.fade_tints([QColor(0, 0, 0, 0)] * 2)
        if isinstance(track.get("path"), Path):
            path = str(track["path"])
            self.engine.play_url(path)
            self.reader.start(sys.executable, [str(Path(__file__).with_name("local_cover.py")), path])
        else:
            client = self.library.client
            self.engine.play_url(client.stream_url(track["id"]), client.cookie_header())
            if track.get("cov") and track.get("album_id"):
                cover = client.cover_path("album", track["album_id"])
                token = self.play_id
                self.library.request(lambda: client.get_bytes(cover),
                                     lambda data, error: self.set_cover(data) if token == self.play_id else None, 2)
        self.update()

    def load_cover(self):
        data = self.reader.readAllStandardOutput()
        if self.queue and not self.ended:
            self.set_cover(data)

    def set_cover(self, data):
        if data and self.cover.loadFromData(data):
            self.fade_tints(cover_tints(self.cover.toImage()))
        self.update()

    def fade_tints(self, colors):
        self.tint_motion.stop()
        self.tint_from, self.tint_to = self.tints, colors
        self.tint_motion.start()

    def blend_tints(self, fraction):
        self.tints = [QColor(*(round(a+(b-a)*fraction) for a, b in zip(old.getRgb(), new.getRgb())))
                      for old, new in zip(self.tint_from, self.tint_to)]
        self.update()

    def refresh(self):
        if self.ended:
            return
        mpv = self.engine.mpv
        meta = {k.lower(): v for k, v in (mpv.metadata or {}).items()}
        self.title = meta.get("title") or self.title
        self.artist = meta.get("artist") or self.artist
        self.album = meta.get("album") or self.album
        self.duration = mpv.duration or 0
        if not self.compact and not mpv.pause and not self.wave_timer.isActive():
            self.wave_timer.start(32)
        if self.press != "seek" and self.duration:
            self.progress = min(1, max(0, (mpv.time_pos or 0) / self.duration))
        self.update()

    def finished(self):
        if not self.queue:
            return
        if self.repeat == 2:
            self.play(self.index)
        elif self.repeat == 1 or self.order.index(self.index) + 1 < len(self.queue):
            self.step(1)
        else:
            self.ended = True
            self.progress = 1
            self.update()

    def failed(self):
        self.artist = "Falha ao abrir o áudio"
        self.ended = True
        self.update()

    def toggle(self):
        if not self.queue:
            self.choose()
        elif self.ended:
            self.play(self.index)
        else:
            self.engine.toggle_pause()
        self.update()

    def step(self, delta):
        if self.queue:
            self.play(self.order[(self.order.index(self.index) + delta) % len(self.order)])
        else:
            self.choose()

    def show_volume(self):
        self.volume_fade.stop()
        self.volume_timer.start(1800)
        self.update()

    def draw_volume(self, p):
        volume = round(self.engine.mpv.volume)
        muted = self.engine.mpv.mute
        p.save()
        p.translate(144, 88)
        p.setPen(QPen(self.ink, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in
                                 [(1, -3), (5, -3), (10, -7), (10, 7), (5, 3), (1, 3)]]))
        if muted or not volume:
            p.drawLine(14, -3, 20, 3)
            p.drawLine(14, 3, 20, -3)
        else:
            p.drawArc(QRectF(5, -6, 12, 12), -40*16, 80*16)
            if volume >= 50:
                p.drawArc(QRectF(1, -10, 20, 20), -40*16, 80*16)
        p.drawText(QRectF(29, -14, 158, 29), Qt.AlignmentFlag.AlignVCenter,
                   "Mudo" if muted else f"{volume}%")
        p.restore()

    def draw_cover(self, p, face, circular):
        p.save()
        clip = QPainterPath()
        if circular:
            clip.addEllipse(face)
        else:
            clip.addRoundedRect(face, 16, 16)
        p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        if self.cover.isNull():
            p.translate(face.topLeft())
            p.scale(face.width()/88, face.height()/88)
            p.translate(-30, -29)
            p.fillRect(QRectF(30, 29, 88, 88), gradient(QLinearGradient(30, 29, 118, 117), "#284d69", "#101b32"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ed623c"))
            p.drawEllipse(QPointF(74, 64), 27, 27)
            for y in range(76, 121, 5):
                wave = QPainterPath(QPointF(24, y))
                wave.cubicTo(58, y-22, 83, y+17, 125, y-5)
                wave.lineTo(125, 125)
                wave.lineTo(24, 125)
                p.setBrush(QColor("#14344e"))
                p.setPen(QPen(QColor("#b5c7cd"), .9))
                p.drawPath(wave)
        else:
            source = QRectF(self.cover.rect())
            if circular:
                side = min(source.width(), source.height())
                crop = QRectF(0, 0, side, side)
                crop.moveCenter(source.center())
                source = crop
            else:
                # Preserve a arte inteira, inclusive encartes retangulares.
                size = source.size().scaled(face.size(), Qt.AspectRatioMode.KeepAspectRatio)
                target = QRectF(face.topLeft(), size)
                target.moveCenter(face.center())
                p.fillRect(face, self.hover_fill)
                face = target
            p.drawPixmap(face, self.cover, source)
        p.restore()

    def event(self, event):
        if event.type() == QEvent.Type.HoverMove:
            # HoverMove também chega quando o cursor passa por um filho da biblioteca.
            self.update()
        return super().event(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.blur.last = None
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        scale = 1. if self.compact else self.scale
        bounds = self.drawer_bounds if self.drawer_bounds is not None else self.rect()
        p.translate(0, bounds.y())
        p.scale(scale, scale)
        radius = 58 if self.compact else 32
        rect = QRectF(16+bounds.x()/scale, 15, bounds.width()/scale-32, 116 if self.compact else 748)
        self.blur.apply(self, p.worldTransform().mapRect(rect), radius*scale, self.dense)
        center = QPointF(74, 73) if self.compact else panel.ART.center() + QPointF(self.player_offset/scale, 0)
        glass(p, rect, radius, blurred=bool(self.blur.atom),
              light=self.light, dense=self.blur.mode == "solid", tints=self.tints, cover_center=center, halo_radius=255 if self.compact else 365)
        if not self.compact:
            p.setClipRect(rect)
            p.translate(self.player_offset/self.scale, 0)
            panel.draw(self, p)
            p.end()
            return
        face = QRectF(30, 29, 88, 88)
        self.draw_cover(p, face, circular=True)
        ring = face.adjusted(-6, -6, 6, 6)
        p.setPen(QPen(self.hover_fill, 2))
        p.drawEllipse(ring)
        p.setPen(QPen(self.ink, 2.3))
        p.drawArc(ring, 90*16, -round(5760*self.progress))
        angle = self.progress * math.tau
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.ink)
        p.drawEllipse(QPointF(74+50*math.sin(angle), 73-50*math.cos(angle)), 3.3, 3.3)
        level = 1.0 if self.volume_timer.isActive() else self.volume_fade.currentValue()
        if self.volume_fade.state() != QVariantAnimation.State.Running and not self.volume_timer.isActive():
            level = 0.0
        self.marquee.draw(p, self.title, QRectF(144, 44, 190, 29), 22, False, color=self.ink)
        font = ui_font(16)
        p.setFont(font)
        p.setPen(self.soft)
        if level:
            p.setOpacity(max(0, 2*level - 1))
            self.draw_volume(p)
            p.setOpacity(max(0, 1 - 2*level))
        p.drawText(QRectF(144, 74, 190, 29), Qt.AlignmentFlag.AlignVCenter,
                   QFontMetrics(font).elidedText(self.artist, Qt.TextElideMode.ElideRight, 190))
        p.setOpacity(1)
        for x, sign, action in ((360, -1, "prev"), (490, 1, "next")):
            p.setPen(Qt.PenStyle.NoPen)
            if self.hover == action:
                p.setBrush(self.hover_fill)
                p.drawEllipse(QPointF(x, 73), 20, 20)
            draw_skip(p, x, 73, sign, ink=self.ink)
        self.draw_play_pause(p, 425, 73)
        p.end()

    def draw_play_pause(self, p, x, y):
        draw_play_pause(p, QPointF(x, y), not self.ended and not self.engine.mpv.pause,
                        hovered=self.hover == "play", pressed=self.press == "play", ink=self.ink)

    def hit(self, point):
        if not self.compact:
            return panel.hit((point - QPointF(self.player_offset, 0)) / self.scale)
        distance = math.hypot(point.x()-74, point.y()-73)
        if distance < 58:
            return "seek" if distance >= 40 and self.queue and not self.ended else "open"
        for x, action, radius in ((360, "prev", 24), (425, "play", 36), (490, "next", 24)):
            if math.hypot(point.x()-x, point.y()-73) <= radius:
                return action
        return "move" if self.queue else "open"

    def scrub(self, point):
        if self.press == "volume":
            value = round(100*((point.x()-self.player_offset)/self.scale-101)/244)
            self.engine.set_volume(value)
            self.engine.mpv.mute = False
        elif not self.compact:
            self.progress = min(1, max(0, ((point.x()-self.player_offset)/self.scale-98)/266))
        else:
            self.progress = (math.atan2(point.x()-74, 73-point.y()) / math.tau) % 1
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.mute()
            return
        if event.button() != LEFT:
            return
        if self.drawer.state() == QVariantAnimation.State.Running:
            self.finish_drawer()
        self.press = self.hit(event.position())
        if self.press == "seek" and self.ended:
            self.press = None
            return
        self.anchor = event.globalPosition().toPoint() - self.visible_geometry().topLeft()
        if self.press in ("seek", "volume"):
            self.scrub(event.position())
        elif self.press == "move" and QApplication.platformName().startswith("wayland"):
            self.windowHandle().startSystemMove()
            self.press = None
        self.update()

    def mouseMoveEvent(self, event):
        if self.press == "move":
            self.move_visible(event.globalPosition().toPoint() - self.anchor)
        elif self.press in ("seek", "volume"):
            self.scrub(event.position())
        else:
            self.hover = self.hit(event.position())
            if not self.compact:
                self.setToolTip(panel.BUTTONS[self.hover][3] if self.hover in panel.BUTTONS else "")
            self.setCursor(Qt.CursorShape.OpenHandCursor if self.hover == "move" else Qt.CursorShape.PointingHandCursor)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != LEFT:
            return
        action = self.press
        if action in ("seek", "volume"):
            self.scrub(event.position())
        self.press = None
        if action == "seek":
            if not self.ended and self.duration:
                try:
                    self.engine.mpv.seek(self.progress * self.duration, "absolute", "exact")
                except (RuntimeError, SystemError):
                    self.refresh()
        elif action == self.hit(event.position()):
            if action == "compact":
                self.switch_mode()
            elif action == "min":
                self.showMinimized()
            elif action == "close":
                self.close()
                return
            elif action == "queue":
                self.toggle_library()
            elif action == "shuffle":
                self.shuffle = not self.shuffle
                self.reorder()
                self.refresh_queue()
            elif action == "repeat":
                self.repeat = (self.repeat + 1) % 3
                self.setToolTip(("Sem repetição", "Repetir fila", "Repetir faixa")[self.repeat])
            elif action == "mute":
                self.mute()
            elif action == "speed":
                rates = (1., 1.25, 1.5, 2., .5, .75)
                self.speed = rates[(rates.index(self.speed)+1) % len(rates)]
                self.engine.set_speed(self.speed)
            elif action in ("back", "forward") and not self.ended:
                self.engine.seek(10 if action == "forward" else -10)
            elif action == "play":
                self.toggle()
            elif action == "open":
                self.choose()
            elif action in ("next", "prev"):
                self.step(1 if action == "next" else -1)
        self.update()

    def leaveEvent(self, event):
        self.hover = None
        self.update()

    def dragEnterEvent(self, event):
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.open_files([url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()])
        event.acceptProposedAction()

    def wheelEvent(self, event):
        if event.angleDelta().y():
            self.engine.set_volume(self.engine.mpv.volume + (5 if event.angleDelta().y() > 0 else -5))
            self.engine.mpv.mute = False
            self.show_volume()
            event.accept()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("Player principal   C" if self.compact else "Cápsula   C", self.switch_mode)
        if not self.compact:
            menu.addAction("Recolher painel" if self.expanded else "Biblioteca   Ctrl+L", self.toggle_library)
        menu.addAction("Abrir músicas…   Ctrl+O", self.choose)
        self.appearance_menu(menu)
        menu.addAction("Reexaminar acervo", self.library.rescan)
        menu.addAction("Fechar   Esc", self.close)
        menu.exec(event.globalPos())
        menu.deleteLater()

    def closeEvent(self, event):
        self.drawer.stop()
        self.tint_motion.stop()
        self.marquee.motion.stop()
        self.library.delay.stop()
        self.library.pool.clear()
        self.clock.stop()
        self.wave_timer.stop()
        self.reader.kill()
        self.reader.waitForFinished()
        self.engine.shutdown()
        super().closeEvent(event)
