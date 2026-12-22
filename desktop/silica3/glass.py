"""Sílica 3.0 · superfícies e controles independentes para PySide6."""
import ctypes as c
import math

from PySide6.QtCore import QPointF, QRectF, QEasingCurve, Qt, QVariantAnimation
from PySide6.QtGui import QBrush, QPainter, QPainterPath, QPolygonF, QColor, QFont, QFontMetricsF, QLinearGradient, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QPushButton, QWidget


def cover_tints(image):
    """Extrai um halo local e uma luz ambiente discreta, sem alterar a arte."""
    sample = image.scaled(32, 32, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    # Agrupe matizes próximos. Vermelhos nos dois lados de 0° pertencem à mesma cor.
    weights = [0.] * 24
    for y in range(sample.height()):
        for x in range(sample.width()):
            color = sample.pixelColor(x, y)
            hue, saturation, value, alpha = color.getHsvF()
            if saturation < .14 or value < .12 or alpha < .1:
                continue
            pos = hue * len(weights)
            bucket = int(pos)
            weight = alpha * saturation * value
            weights[bucket % 24] += weight * (1 - (pos - bucket))
            weights[(bucket + 1) % 24] += weight * (pos - bucket)

    def score(i):
        return weights[i] + .65 * (weights[i-1] + weights[(i+1) % 24])

    peak = max(range(24), key=score)
    strength = min(1., score(peak) / 95)
    if not strength:
        return [QColor(0, 0, 0, 0)] * 2
    left, right = weights[peak-1], weights[(peak+1) % 24]
    hue = ((peak + (right-left)/(left+weights[peak]+right)) % 24) / 24
    # Limite de luminância para manter a leitura da prata sobre capas claras.
    tone = QColor.fromHsvF(hue, .71, .78)
    luminance = .213*tone.redF() + .715*tone.greenF() + .072*tone.blueF()
    value = .78 * min(1., .44/luminance)
    return [QColor.fromHsvF(hue, .71, value, .48*strength),
            QColor.fromHsvF(hue, .55, value, .085*strength)]


def album_light(p, rect, center, radius, tints):
    """Desenha dentro do recorte do vidro, antes das bordas e dos controles."""
    halo, wash = tints
    if wash.alpha():
        p.fillRect(rect, wash)
    if halo.alpha():
        glow = QRadialGradient(center, radius)
        glow.setColorAt(0, halo)
        glow.setColorAt(1, Qt.GlobalColor.transparent)
        p.fillRect(rect, glow)


def blur_rectangles(rect, radius, ratio):
    """Descrições X11 em pixels físicos, sem a margem transparente da janela."""
    x, y, width, height = (round(v*ratio) for v in rect.getRect())
    r = min(round(radius*ratio), width//2, height//2)
    if width <= 0 or height <= 0:
        return []
    rows = []
    if height > 2*r:
        rows.extend((x, y+r, width, height-2*r))
    for i in range(r):
        dx = round(r - math.sqrt(r*r - (r-i-.5)**2))
        for top in (y+i, y+height-1-i):
            rows.extend((x+dx, top, width-2*dx, 1))
    return rows


class Blur:
    """Usa a conexão do próprio Qt para manter a ordem de criação e atualização."""
    def __init__(self):
        self.last = None
        self.atom = 0
        if QApplication.platformName() != "xcb":
            return
        try:
            self.display = QApplication.instance().nativeInterface().display()
            if not self.display:
                return
            lib = c.CDLL("libX11.so.6")
            lib.XInternAtom.argtypes = [c.c_void_p, c.c_char_p, c.c_int]
            lib.XInternAtom.restype = c.c_ulong
            lib.XChangeProperty.argtypes = [c.c_void_p, c.c_ulong, c.c_ulong, c.c_ulong,
                                            c.c_int, c.c_int, c.POINTER(c.c_ulong), c.c_int]
            self.change = lib.XChangeProperty
            self.atom = lib.XInternAtom(self.display, b"_KDE_NET_WM_BLUR_BEHIND_REGION", 1)
        except (AttributeError, OSError, TypeError):
            self.atom = 0

    def apply(self, widget, rect, radius):
        if not self.atom or not widget.isVisible():
            return
        wid = int(widget.windowHandle().winId())
        ratio = widget.devicePixelRatioF()
        key = (wid, rect.getRect(), radius, ratio)
        if key == self.last:
            return
        values = blur_rectangles(rect, radius, ratio)
        if values:
            # XA_CARDINAL (6), formato 32 e PropModeReplace (0).
            data = (c.c_ulong * len(values))(*values)
            self.change(self.display, wid, self.atom, 6, 32, 0, data, len(values))
            self.last = key


def animation(owner, duration, callback):
    anim = QVariantAnimation(owner)
    anim.setDuration(duration)
    anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
    anim.setStartValue(0.)
    anim.setEndValue(1.)
    anim.valueChanged.connect(callback)
    return anim


class Title:
    """Desloca só os títulos que ultrapassam o espaço reservado."""
    def __init__(self, owner):
        self.key = None
        self.offset = 0.
        self.motion = QVariantAnimation(owner)
        self.motion.setLoopCount(-1)
        self.motion.valueChanged.connect(self.advance)
        self.owner = owner

    def advance(self, value):
        self.offset = value
        self.owner.update(self.dirty)

    def draw(self, p, text, box, size, centered, *, color=None):
        font = ui_font(size, QFont.Weight.Medium)
        p.setFont(font)
        color = QColor(color if color is not None else SILVER)
        p.setPen(color)
        width = QFontMetricsF(font).horizontalAdvance(text)
        overflow = width - box.width()
        self.dirty = p.worldTransform().mapRect(box).toAlignedRect().adjusted(-1, -1, 1, 1)
        key = (text, size, box.width())
        if self.key != key:
            self.key = key
            self.motion.stop()
            self.offset = 0.
            if overflow > 0:
                travel = max(900, round(1000*overflow/36))
                duration = 2*travel + 3000
                self.motion.setDuration(duration)
                self.motion.setKeyValues([(0., 0.), (1600/duration, 0.),
                                          ((1600+travel)/duration, overflow),
                                          ((3000+travel)/duration, overflow), (1., 0.)])
                self.motion.start()
        p.save()
        p.setClipRect(box, Qt.ClipOperation.IntersectClip)
        if overflow > 0:
            ink = QLinearGradient(box.topLeft(), box.topRight())
            edge = QColor(color)
            edge.setAlphaF(max(0., 1-self.offset/14))
            ink.setColorAt(0, edge)
            ink.setColorAt(.06, color)
            ink.setColorAt(.94, color)
            edge.setAlphaF(max(0., 1-(overflow-self.offset)/14))
            ink.setColorAt(1, edge)
            p.setPen(QPen(ink, 1))
            box = box.adjusted(-self.offset, 0, overflow-self.offset+3, 0)
        align = Qt.AlignmentFlag.AlignVCenter
        if centered and overflow <= 0:
            align |= Qt.AlignmentFlag.AlignHCenter
        p.drawText(box, align, text)
        p.restore()


def polish(p, rect, radius, cursor, lens):
    """Faixas internas claras e escuras simulam a curvatura do vidro."""
    p.setBrush(Qt.BrushStyle.NoBrush)
    for inset, width, color in ((2, 2.5, "#35232426"), (4, 2, "#23eef0f2"), (7, 4, "#1009090a")):
        p.setPen(QPen(QColor(color), width))
        p.drawRoundedRect(rect.adjusted(inset, inset, -inset, -inset), radius-inset, radius-inset)
    if cursor is None:
        return
    if lens:
        delta = cursor - rect.center()
        distance = math.hypot(delta.x(), delta.y())
        if distance > 155:
            return
        cursor = rect.center() + delta * ((radius-2)/max(1, distance))
    light = QRadialGradient(cursor, 21 if lens else 165)
    light.setColorAt(0, QColor(250, 251, 252, 210 if lens else 145))
    light.setColorAt(1, Qt.GlobalColor.transparent)
    p.setPen(QPen(light, 3 if lens else 4))
    p.drawRoundedRect(rect.adjusted(2, 2, -2, -2), radius-2, radius-2)
    if not lens:
        light.setColorAt(0, QColor(244, 245, 246, 16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(light)
        p.drawRoundedRect(rect, radius, radius)


__version__ = "2.0"
SILVER = QColor("#edf1f6")
SOFT = QColor("#cbd3db")
GRAPHITE = QColor("#101113")


def ui_font(size, weight=QFont.Weight.Normal):
    font = QFont("Inter")
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


def gradient(g, *colors):
    for i, color in enumerate(colors):
        g.setColorAt(i / (len(colors) - 1), QColor(color))
    return g


def glass(p, rect, radius, lens=False, cursor=None, blurred=False, tints=None, cover_center=None, halo_radius=365, *, dense=False, light=False):
    """Vidro grafite. O modo denso bloqueia o fundo."""
    p.save()
    try:
        if dense and not light:
            base = QColor(GRAPHITE)
            base.setAlpha(255)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(base)
            p.drawRoundedRect(rect, radius, radius)
        _surface(p, rect, radius, lens, cursor, blurred, tints, cover_center, halo_radius, light, dense)
    finally:
        p.restore()


def _surface(p, rect, radius, lens, cursor, blurred, tints, cover_center, halo_radius, light, dense):
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(1, 13):
        p.setPen(QPen(QColor(0, 4, 12, 19 - i), 1.6))
        p.drawRoundedRect(rect.adjusted(-i, -i + 5, i, i + 5), radius+i, radius+i)
    # A lente é opcional para projetos antigos.
    # Sem desfoque, limite ainda mais a contribuição do texto da janela atrás.
    alpha = 255 if dense else (242 if blurred else 250)
    if light:
        rim = gradient(QLinearGradient(rect.topLeft(), rect.bottomRight()),
                       "#ffffffff", "#80ffffff", "#5390a1a9")
        colors = tuple(QColor(r, g, b, alpha) for r, g, b in
                       [(253,253,250), (241,246,246), (232,240,242)])
    elif lens:
        rim = gradient(QLinearGradient(rect.topLeft(), rect.bottomRight()),
                       "#fafafa", "#ced1d4", "#898b8f", "#afb1b4", "#d9d9d8", "#fafafa")
        colors = ("#ed303032", "#e11e1e20", "#eb202022", "#e92e2e30")
    else:
        rim = gradient(QLinearGradient(rect.topLeft(), rect.bottomRight()),
                       "#75eeeee7", "#19ffffff", "#0effffff", "#40cad3d1")
        colors = tuple(QColor(r, g, b, alpha) for r, g, b in
                       [(28,30,30), (14,16,17), (20,21,23), (25,27,28)])
    p.setPen(QPen(QBrush(rim), 1.3 if lens else 1))
    p.setBrush(gradient(QLinearGradient(rect.topLeft(), rect.bottomRight()), *colors))
    p.drawRoundedRect(rect, radius, radius)
    p.save()
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    p.setClipPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    if tints:
        album_light(p, rect, cover_center if cover_center is not None else rect.center(), halo_radius, tints)
    if lens:
        p.setBrush(gradient(QRadialGradient(rect.center(), radius),
                            "#101c1c1e", "#20272829", "#406e7073", "#a0e2e3e5"))
        p.drawRect(rect.adjusted(-1, -1, 1, 1))
    if not lens:
        glow = QRadialGradient(rect.topLeft(), min(rect.width(), rect.height()) * .68)
        glow.setColorAt(0, QColor("#21ede9d4"))
        glow.setColorAt(.5, QColor("#0ca6c6c1"))
        glow.setColorAt(1, Qt.GlobalColor.transparent)
        p.fillRect(rect, glow)
        p.restore()
        return
    for a in (-133, 40):
        angle = math.radians(a)
        cx = rect.left()+radius if a < 0 else rect.right()-radius
        cy = rect.top()+radius if a < 0 else rect.bottom()-radius
        point = QPointF(cx + math.cos(angle)*radius, cy + math.sin(angle)*radius)
        light = QRadialGradient(point, radius * .85)
        light.setColorAt(0, QColor("white"))
        light.setColorAt(.13, QColor("#dfe1e3"))
        light.setColorAt(.48, QColor(235, 236, 237, 30))
        light.setColorAt(1, Qt.GlobalColor.transparent)
        p.setBrush(light)
        p.drawRect(rect.adjusted(-1, -1, 1, 1))
    polish(p, rect, radius, cursor, lens)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(244, 245, 246, 48), 1))
    p.drawRoundedRect(rect.adjusted(3, 3, -3, -3), radius-3, radius-3)



class GlassPanel(QWidget):
    """Superfície para receber um layout Qt. Use dense=True em painéis de leitura."""
    def __init__(self, parent=None, *, dense=False, radius=32):
        super().__init__(parent)
        self.light = False
        self.dense = dense
        self.radius = radius
        self.blur = Blur()
        if parent is None:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setContentsMargins(30, 30, 30, 32)

    def paintEvent(self, event):
        rect = QRectF(self.rect())
        radius = self.radius
        if self.isMaximized() or self.isFullScreen():
            radius = 0
        else:
            rect = rect.adjusted(13, 13, -13, -18)
        if rect.isEmpty():
            return
        if self.isWindow():
            self.blur.apply(self, rect, radius)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            glass(p, rect, radius, blurred=self.isWindow() and bool(self.blur.atom), dense=self.dense, light=self.light)


def slider(p, start, end, y, fraction, *, ink=SILVER):
    """Trilha de posição ou volume, em uma fração de 0 a 1."""
    p.save()
    x = start + (end - start)*max(0, min(1, fraction))
    track = QColor(ink)
    track.setAlpha(74)
    for stop, color in ((end, track), (x, ink)):
        p.setPen(QPen(color, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(start, y), QPointF(stop, y))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ink)
    p.drawEllipse(QPointF(x, y), 5, 5)
    p.restore()


def draw_skip(p, x, y, sign, *, ink=SILVER):
    """Faixa anterior (-1) ou seguinte (+1)."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ink)
    p.drawPolygon(QPolygonF([QPointF(x-8*sign, y-8), QPointF(x+5*sign, y), QPointF(x-8*sign, y+8)]))
    p.drawRoundedRect(QRectF(x+8*sign-1, y-8, 2.5, 16), 1, 1)
    p.restore()


def draw_play_pause(p, center, playing, *, hovered=False, pressed=False, focused=False, ink=SILVER):
    """Ícone de 22 px. A área de interação pertence ao controle que o contém."""
    p.save()
    p.translate(center)
    p.setPen(Qt.PenStyle.NoPen)
    if hovered:
        hover = QColor(ink)
        hover.setAlpha(24)
        p.setBrush(hover)
        p.drawEllipse(QPointF(), 23, 23)
    p.setBrush(ink)
    if focused:
        p.drawRoundedRect(QRectF(-10, 24, 20, 2), 1, 1)
    if pressed:
        p.scale(.9, .9)
    if playing:
        for left in (-8, 3):
            p.drawRoundedRect(QRectF(left, -11, 5, 22), 1.5, 1.5)
    else:
        p.drawPolygon(QPolygonF([QPointF(-7, -11), QPointF(12, 0), QPointF(-7, 11)]))
    p.restore()


class PlayPauseButton(QPushButton):
    """O aplicativo confirma o estado de reprodução com set_playing."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(58, 58)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_playing(False)

    def set_playing(self, playing, label=None):
        self.playing = bool(playing)
        label = label or ("Pausar" if playing else "Reproduzir")
        self.setAccessibleName(label)
        self.setToolTip(label)
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(.52)
            draw_play_pause(p, QRectF(self.rect()).center(), self.playing,
                            hovered=self.isEnabled() and self.underMouse(),
                            pressed=self.isDown(), focused=self.hasFocus(),
                            ink=self.palette().buttonText().color())


# Compatibilidade com aplicativos que importavam o nome antigo.
CrystalButton = PlayPauseButton
