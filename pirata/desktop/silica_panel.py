"""Desenho e áreas interativas do player principal em coordenadas lógicas."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPen
from PySide6.QtSvg import QSvgRenderer
from silica3.glass import draw_skip, slider, ui_font

WIDTH, HEIGHT = 462, 780
ART = QRectF(70, 84, 322, 322)
WAVE = QRectF(87, 421, 288, 24)
# Centro, raio de interação e descrição acessível pelo mouse.
BUTTONS = {
    "min": (327, 49, 17, "Minimizar"),
    "compact": (365, 49, 17, "Cápsula (C)"),
    "close": (403, 49, 17, "Fechar (Esc)"),
    "queue": (239, 49, 18, "Biblioteca, fila e playlists (Ctrl+L)"),
    "open": (279, 49, 18, "Abrir músicas (Ctrl+O)"),
    "shuffle": (73, 612, 21, "Reprodução aleatória"),
    "prev": (148, 612, 24, "Anterior (←)"),
    "play": (231, 612, 37, "Reproduzir ou pausar (Espaço)"),
    "next": (314, 612, 24, "Próxima (→)"),
    "repeat": (389, 612, 21, "Repetição"),
    "back": (157, 662, 23, "Voltar 10 segundos"),
    "speed": (231, 662, 26, "Velocidade"),
    "forward": (305, 662, 23, "Avançar 10 segundos"),
    "mute": (68, 720, 20, "Silenciar ou restaurar (M)"),
}
PATHS = {
    "radio": "M5 4Q-2 12 5 20 M9 8Q5 12 9 16 M19 4Q26 12 19 20 M15 8Q19 12 15 16 M12 11v2",
    "compact": "M6 7h12a5 5 0 0 1 0 10H6a5 5 0 0 1 0-10Z M7 11v2",
    "close": "M5 5l14 14 M19 5L5 19",
    "min": "M4 12h16",
    "queue": "M3 5h1 M8 5h13 M3 12h1 M8 12h13 M3 19h1 M8 19h13",
    "open": "M2 7Q2 5 4 5H9L12 8H20Q22 8 22 10V18Q22 20 20 20H4Q2 20 2 18Z",
    "shuffle": "M3 6h2c6 0 8 12 14 12h2m-3-3 3 3-3 3 M3 18h2q3 0 5-4 M14 9q2-3 5-3h2m-3-3 3 3-3 3",
    "repeat": "M4 11V9q0-3 3-3h13l-3-3m3 3-3 3 M20 13v2q0 3-3 3H4l3 3m-3-3 3-3",
    "back": "M5 8a9 9 0 1 1-1 7M5 3v5h5",
    "forward": "M19 8a9 9 0 1 0 1 7M19 3v5h-5",
    "mute": "M3 9h4l5-4v14l-5-4H3Z M16 9q3 3 0 6 M19 6q6 6 0 12",
    "silent": "M3 9h4l5-4v14l-5-4H3Z M16 9l6 6 M22 9l-6 6",
}


def icons(ink):
    return {name: QSvgRenderer((
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{path}" fill="none" stroke="{ink.name()}" stroke-width="1.65" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>').encode())
        for name, path in PATHS.items()}


def hit(point):
    x, y = point.x(), point.y()
    for key, (cx, cy, r, _) in BUTTONS.items():
        if (x-cx)**2 + (y-cy)**2 <= r*r:
            return key
    if 89 <= x <= 373 and abs(y-556) < 17:
        return "seek"
    if 94 <= x <= 352 and abs(y-720) < 17:
        return "volume"
    return "open" if ART.contains(point) else "move"


def label(player, p, value, x, y, width, size, bold=False, color=None):
    font = ui_font(size, QFont.Weight.Bold if bold else QFont.Weight.Normal)
    p.setFont(font)
    p.setPen(color if color is not None else player.ink)
    value = QFontMetrics(font).elidedText(value, Qt.TextElideMode.ElideRight, width)
    p.drawText(QRectF(x-width/2, y-18, width, 36), Qt.AlignmentFlag.AlignCenter, value)


def timestamp(seconds):
    minutes, sec = divmod(max(0, int(seconds)), 60)
    return f"{minutes}:{sec:02}"


def draw(player, p):
    player.icons["radio"].render(p, QRectF(45, 38, 22, 22))
    label(player, p, "Rádio Pirata", 142, 49, 140, 17, True)
    for i in range(12, 0, -1):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 4 if player.light else 8))
        p.drawRoundedRect(ART.adjusted(-i, 6-i, i, 6+i), 16+i, 16+i)
    player.draw_cover(p, ART, circular=False)
    p.setPen(QPen(player.soft, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    y = WAVE.center().y()
    for i, level in enumerate(player.levels):
        h = 1 + level * (WAVE.height()/2 - 1)
        x = WAVE.left() + i * WAVE.width() / (len(player.levels)-1)
        p.drawLine(QPointF(x, y-h), QPointF(x, y+h))
    player.marquee.draw(p, player.title, QRectF(41, 445, 380, 36), 24, True, color=player.ink)
    label(player, p, player.artist, 231, 497, 374, 18)
    label(player, p, player.album, 231, 521, 370, 14, color=player.soft)
    label(player, p, timestamp(player.progress*player.duration), 65, 556, 59, 14)
    label(player, p, timestamp(player.duration), 397, 556, 59, 14)
    slider(p, 98, 364, 556, player.progress, ink=player.ink)
    for key, (x, y, radius, _) in BUTTONS.items():
        if key == "play":
            continue
        if player.hover == key:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(player.hover_fill)
            p.drawEllipse(QPointF(x, y), radius, radius)
        if key in ("prev", "next"):
            draw_skip(p, x, y, -1 if key == "prev" else 1, ink=player.ink)
        elif key == "speed":
            label(player, p, f"{player.speed:g}×", x, y, 53, 16)
        else:
            size = 30 if key in ("back", "forward") else 22
            icon = "silent" if key == "mute" and player.engine.mpv.mute else key
            player.icons[icon].render(p, QRectF(x-size/2, y-size/2, size, size))
            if key in ("back", "forward"):
                label(player, p, "10", x, y+2, 20, 10, True)
        if (key == "shuffle" and player.shuffle) or (key == "repeat" and player.repeat):
            label(player, p, "1" if key == "repeat" and player.repeat == 2 else "•", x, y+20, 20, 12, color=player.accent_ink)
    player.draw_play_pause(p, 231, 612)
    volume = round(player.engine.mpv.volume)
    slider(p, 101, 345, 720, volume/100, ink=player.ink)
    label(player, p, "Mudo" if player.engine.mpv.mute else f"{volume}%", 389, 720, 58, 15)
