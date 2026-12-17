"""Gerador de mapa celeste (PNG) para a Etapa F2 — A Constelação.

Gera a imagem em memória (BytesIO) usando apenas a biblioteca padrão do Python
(`zlib`, `struct`, `math`), sem depender de Pillow ou serviços externos.
"""
from __future__ import annotations

import io
import math
import struct
import zlib

WIDTH = 720
HEIGHT = 420

# Posições intencionalmente não ordenadas por intensidade, para que a posição
# no desenho não entregue a ordem de leitura (B=5, D=4, A=3, E=2, C=1).
STARS = (
    {"label": "A", "intensity": 3, "x": 140, "y": 145},
    {"label": "B", "intensity": 5, "x": 540, "y": 115},
    {"label": "C", "intensity": 1, "x": 365, "y": 310},
    {"label": "D", "intensity": 4, "x": 265, "y": 245},
    {"label": "E", "intensity": 2, "x": 585, "y": 275},
)

CONSTELLATION_EDGES = (
    (0, 3),  # A - D
    (3, 2),  # D - C
    (3, 1),  # D - B
    (1, 4),  # B - E
    (2, 4),  # C - E
)

# Fonte bitmap 5x7 para os rótulos A-E (1 = pixel aceso).
_FONT_5X7 = {
    "A": (
        "01110",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ),
    "B": (
        "11110",
        "10001",
        "10001",
        "11110",
        "10001",
        "10001",
        "11110",
    ),
    "C": (
        "01110",
        "10001",
        "10000",
        "10000",
        "10000",
        "10001",
        "01110",
    ),
    "D": (
        "11110",
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "11110",
    ),
    "E": (
        "11111",
        "10000",
        "10000",
        "11110",
        "10000",
        "10000",
        "11111",
    ),
}


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)


def _blend(buf: bytearray, x: int, y: int, r: int, g: int, b: int, alpha: float) -> None:
    if x < 0 or x >= WIDTH or y < 0 or y >= HEIGHT or alpha <= 0.0:
        return
    if alpha > 1.0:
        alpha = 1.0
    idx = (y * WIDTH + x) * 3
    inv = 1.0 - alpha
    buf[idx] = min(255, int(buf[idx] * inv + r * alpha))
    buf[idx + 1] = min(255, int(buf[idx + 1] * inv + g * alpha))
    buf[idx + 2] = min(255, int(buf[idx + 2] * inv + b * alpha))


def _draw_line(buf: bytearray, x0: int, y0: int, x1: int, y1: int) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for step in range(steps + 1):
        t = step / steps
        x = int(round(x0 + (x1 - x0) * t))
        y = int(round(y0 + (y1 - y0) * t))
        _blend(buf, x, y, 128, 114, 214, 0.38)
        _blend(buf, x, y + 1, 128, 114, 214, 0.16)


def _draw_star(buf: bytearray, cx: int, cy: int, intensity: int) -> None:
    glow_radius = 12 + intensity * 7
    core_radius = 2.5 + intensity * 1.15
    ray_length = 8 + intensity * 5

    x_min = max(0, cx - glow_radius)
    x_max = min(WIDTH - 1, cx + glow_radius)
    y_min = max(0, cy - glow_radius)
    y_max = min(HEIGHT - 1, cy + glow_radius)

    for y in range(y_min, y_max + 1):
        dy = y - cy
        for x in range(x_min, x_max + 1):
            dx = x - cx
            dist = math.hypot(dx, dy)
            if dist <= core_radius:
                _blend(buf, x, y, 255, 250, 235, 1.0)
            elif dist <= glow_radius:
                falloff = (1.0 - dist / glow_radius) ** 2.1
                _blend(buf, x, y, 180, 165, 255, falloff * (0.45 + 0.08 * intensity))

    for offset in range(-ray_length, ray_length + 1):
        alpha = max(0.0, 1.0 - abs(offset) / ray_length) * (0.35 + 0.1 * intensity)
        _blend(buf, cx + offset, cy, 240, 232, 255, alpha)
        _blend(buf, cx, cy + offset, 240, 232, 255, alpha)


def _draw_label(buf: bytearray, label: str, x: int, y: int, scale: int = 3) -> None:
    glyph = _FONT_5X7.get(label)
    if not glyph:
        return
    for row_idx, row in enumerate(glyph):
        for col_idx, bit in enumerate(row):
            if bit != "1":
                continue
            for sy in range(scale):
                for sx in range(scale):
                    px = x + col_idx * scale + sx
                    py = y + row_idx * scale + sy
                    _blend(buf, px, py, 236, 228, 255, 0.95)


def render_constellation_png() -> bytes:
    """Renderiza o mapa celeste da etapa F2 como bytes PNG."""
    buf = bytearray(WIDTH * HEIGHT * 3)

    # Gradiente noturno frio (roxo escuro para azul abissal).
    for y in range(HEIGHT):
        t = y / max(1, HEIGHT - 1)
        r = int(11 + 12 * (1.0 - t))
        g = int(10 + 10 * t)
        b = int(28 + 20 * (1.0 - abs(t - 0.5)))
        row_start = y * WIDTH * 3
        for x in range(WIDTH):
            idx = row_start + x * 3
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b

    # Poeira estelar determinística ao fundo.
    for i in range(95):
        sx = (i * 197 + 43) % WIDTH
        sy = (i * 113 + 29) % HEIGHT
        alpha = 0.20 + (i % 4) * 0.10
        _blend(buf, sx, sy, 210, 205, 245, alpha)

    for a_idx, b_idx in CONSTELLATION_EDGES:
        a = STARS[a_idx]
        b = STARS[b_idx]
        _draw_line(buf, a["x"], a["y"], b["x"], b["y"])

    for star in STARS:
        _draw_star(buf, star["x"], star["y"], star["intensity"])
        _draw_label(buf, star["label"], star["x"] + 16, star["y"] - 22)

    raw_rows = bytearray()
    stride = WIDTH * 3
    for y in range(HEIGHT):
        raw_rows.append(0)  # filter type 0
        start = y * stride
        raw_rows.extend(buf[start : start + stride])

    ihdr = struct.pack("!IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw_rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )


def constellation_buffer() -> io.BytesIO:
    """Devolve um BytesIO pronto para anexar em `discord.File`."""
    return io.BytesIO(render_constellation_png())
