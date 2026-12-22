"""Destaque da página inicial. Nenhum vídeo é iniciado sem ação do usuário."""
from PySide6.QtCore import QVariantAnimation, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QProgressBar, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)
from silica3.glass import cover_tints, gradient


def highlights(data):
    """Ordena pelo histórico do servidor e evita repetir vídeos na raiz."""
    result = []
    seen = set()
    banners = {c["id"]: c["banner_url"] for c in data.get("categories", [])
               if c.get("banner_url")}
    for kind, items in (("resume", data.get("continue_items", [])),
                        ("folder", data.get("categories", [])),
                        ("video", data.get("videos", []))):
        for item in items:
            if kind != "folder":
                if item["id"] in seen:
                    continue
                seen.add(item["id"])
                if item.get("category_id") in banners:
                    item = dict(item, banner_url=banners[item["category_id"]])
            result.append((kind, item))
            if len(result) == 8:
                return result
    return result


def landscape(p, rect, hue=0):
    """Fundo vetorial do Tubee para quando não há arte disponível."""
    p.save()
    p.translate(rect.topLeft())
    p.scale(rect.width()/1000, rect.height()/300)
    shades = [
        ("#244660", "#a77567", "#ffce91", "#426078", "#253e56", "#172b40"),
        ("#233c52", "#6f9995", "#f5dfb6", "#406b72", "#234552", "#162d3b"),
        ("#343455", "#b2848a", "#ffccad", "#635574", "#3c3b5c", "#252940"),
    ]
    sky, dusk, sun, *layers = shades[hue % len(shades)]
    p.fillRect(QRectF(0, 0, 1000, 300), gradient(QLinearGradient(500, 0, 500, 270), sky, dusk))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(sun))
    p.save()
    p.translate(764, 121)
    p.scale(1000/rect.width(), 300/rect.height())
    radius = min(rect.width()*.065, rect.height()*.23)
    p.drawEllipse(QPointF(), radius, radius)
    p.restore()
    for color, coords in zip(layers, [
        [(0,180),(410,156),(475,164),(576,94),(614,113),(650,90),(756,170),(856,126),(908,137),(1000,60)],
        [(0,204),(430,111),(516,167),(573,153),(689,208),(805,159),(845,163),(941,114),(1000,133)],
        [(0,254),(438,172),(539,216),(575,211),(692,255),(847,203),(915,199),(1000,152)],
    ]):
        path = QPainterPath(QPointF(0,300))
        for x, y in coords:
            path.lineTo(x,y)
        path.lineTo(1000,300)
        p.fillPath(path, QColor(color))
    p.restore()


class Feature(QWidget):
    activated = Signal(str, str)
    watched = Signal(str, bool)
    tint = Signal(object)
    selected = Signal(str)

    def __init__(self, items, request, *, offline=False):
        super().__init__()
        self.items = items or [("offline" if offline else "empty", {})]
        self.request = request
        self.art = QPixmap()
        self.fade = QVariantAnimation(self)
        self.fade.setDuration(260)
        self.fade.setStartValue(0.)
        self.fade.setEndValue(1.)
        self.fade.valueChanged.connect(lambda _: self.update())
        self.full_title = self.info = ""
        self.index = 0
        self.revision = 0
        self.setFixedHeight(292)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        box = QVBoxLayout(self)
        box.setContentsMargins(32, 25, 32, 25)
        box.setSpacing(9)
        box.addStretch()
        self.kicker = self.line(box, 13, "#c9dbe6", 600)
        self.title = self.line(box, 32, "#ffffff", 600)
        self.subtitle = self.line(box, 15, "#d3dce5", 400)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setAccessibleName("Progresso do vídeo")
        self.progress.setStyleSheet("QProgressBar{border:none;background:#52606a;border-radius:2px} QProgressBar::chunk{background:#ecf3f9;border-radius:2px}")
        box.addWidget(self.progress)
        box.addSpacing(9)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.action = QPushButton()
        self.action.setObjectName("btnGold")
        self.action.clicked.connect(self.activate)
        buttons.addWidget(self.action)
        buttons.addStretch()
        self.previous = self.arrow(buttons, "‹", "Destaque anterior", -1)
        self.counter = QLabel()
        self.counter.setStyleSheet("color:white; font-size:13px")
        buttons.addWidget(self.counter)
        self.next = self.arrow(buttons, "›", "Próximo destaque", 1)
        box.addLayout(buttons)
        for widget in (self.previous, self.counter, self.next):
            widget.setVisible(len(self.items) > 1)

    def line(self, layout, size, color, weight):
        line = QLabel()
        line.setTextFormat(Qt.TextFormat.PlainText)
        line.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{weight}")
        line.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(line)
        return line

    def arrow(self, layout, symbol, name, step):
        button = QPushButton(symbol)
        button.setFixedSize(36, 36)
        button.setToolTip(name)
        button.setAccessibleName(name)
        button.setStyleSheet("QPushButton{background:rgba(10,17,24,156);color:white;padding:0;font-size:24px;border-radius:18px} QPushButton:hover{background:#364a5c}")
        button.clicked.connect(lambda: self.select(self.index + step))
        layout.addWidget(button)
        return button

    def activate(self):
        kind, item = self.items[self.index]
        self.activated.emit(kind, item.get("id", ""))

    def contextMenuEvent(self, event):
        kind, item = self.items[self.index]
        if kind in ("resume", "video"):
            menu = QMenu(self)
            watched = bool(item.get("watched"))
            action = menu.addAction("Desmarcar como assistido" if watched else "Marcar como assistido")
            if menu.exec(event.globalPos()) == action:
                self.watched.emit(item["id"], not watched)
            menu.deleteLater()

    def select(self, index):
        self.index = index % len(self.items)
        self.revision += 1
        revision = self.revision
        kind, item = self.items[self.index]
        self.fade.stop()
        self.art = QPixmap()
        self.tint.emit(None)
        self.selected.emit(item["id"] if kind == "resume" else "")
        title = item.get("display_name") or item.get("name") or item.get("title")
        info = item.get("label", "")
        if kind == "resume":
            section, action = "CONTINUAR ASSISTINDO", "▶   Retomar"
            info = "   ·   ".join(x for x in (info, item.get("left")) if x)
        elif kind == "folder":
            section, action = "NA SUA BIBLIOTECA", "Abrir coleção"
            total = item.get("total", 0)
            info = "1 vídeo" if total == 1 else f"{total} vídeos"
        elif kind == "video":
            section, action = "EM DESTAQUE", "▶   Assistir"
            info = info or item.get("resolution_tag") or "Vídeo local"
        elif kind == "offline":
            section, action = "SERVIÇO OFFLINE", "Abrir arquivos"
            title, info = "Vídeos locais", "Abra um vídeo mesmo sem o servidor."
        else:
            section, action = "SUA BIBLIOTECA", "Abrir arquivos"
            title, info = "Seu primeiro vídeo", "Adicione vídeos à pasta do Tubee."
        self.kicker.setText(section)
        self.full_title = title
        self.info = info
        self.title.setToolTip(title)
        self.subtitle.setToolTip(info)
        self.fit_text()
        self.action.setText(action)
        self.counter.setText(f"{self.index+1} / {len(self.items)}")
        self.progress.setVisible(kind == "resume")
        self.progress.setValue(round(100 * float(item.get("fraction") or item.get("progress") or 0)))
        self.update()

        paths = [item.get("banner_url"),
                 f"/thumb/{item['thumb_id']}" if item.get("thumb_id") else None,
                 item.get("grid_url")]
        paths = iter(path for path in paths if path)

        def fetch():
            path = next(paths, None)
            if path:
                self.request(path, loaded)

        def loaded(data):
            if self.revision != revision:
                return
            if data and self.art.loadFromData(data):
                self.tint.emit(cover_tints(self.art.toImage()))
                self.fade.start()
                self.update()

            else:
                fetch()

        fetch()

    def fit_text(self):
        width = max(160, int(self.width() * .62) - 32)
        for line, text in ((self.title, self.full_title), (self.subtitle, self.info)):
            line.setText(line.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width))
        self.progress.setFixedWidth(min(width, 306))

    def resizeEvent(self, event):
        self.fit_text()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            area = QRectF(self.rect())
            clip = QPainterPath()
            clip.addRoundedRect(area, 20, 20)
            p.setClipPath(clip)
            if self.art.isNull():
                landscape(p, area, self.index)
            else:
                p.fillRect(area, QColor("#121c27"))
                p.setOpacity(self.fade.currentValue())
                width = max(area.width()*.66, area.height()*1.55)
                target = QRectF(area.width()-width, 0, width, area.height())
                source = QRectF(self.art.rect())
                if source.width() < source.height():
                    size = source.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
                    target = QRectF(QPointF(), size)
                    target.moveCenter(QPointF(area.width()*.76, area.height()/2))
                else:
                    size = target.size().scaled(source.size(), Qt.AspectRatioMode.KeepAspectRatio)
                    source.setSize(size)
                    source.moveCenter(QRectF(self.art.rect()).center())
                p.drawPixmap(target, self.art, source)
                p.setOpacity(1.)
            shade = QLinearGradient(0, 0, area.width(), 0)
            for pos, alpha in ((0,247), (.35,245), (.58,180), (.80,16), (1,0)):
                shade.setColorAt(pos, QColor(14,22,32,alpha))
            p.fillRect(area, shade)
            p.fillRect(area, gradient(QLinearGradient(0,area.height()*.65,0,area.height()), "#00101820", "#89101820"))
