"""Sequence diagrams for the reports. Requires Pillow."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
FONT_DIRS = ['/usr/share/fonts/truetype/dejavu', 'C:/Windows/Fonts', '/Library/Fonts']

WIDTH, MARGIN, ROW = 1600, 100, 90
INK, LIFELINE, CALL, REPLY = '#1d2d3c', '#8b9bab', '#27445d', '#526b7e'
BOX_FILL, BOX_LINE = '#eaf0f5', '#65798b'


def font(name, size):
    for folder in FONT_DIRS:
        path = Path(folder) / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise FileNotFoundError(f'{name} not found; install DejaVu fonts')


def draw(name, actors, steps):
    gap = (WIDTH - 2 * MARGIN) / (len(actors) - 1)
    xs = [MARGIN + i * gap for i in range(len(actors))]
    height = 130 + len(steps) * ROW

    image = Image.new('RGB', (WIDTH, height), 'white')
    d = ImageDraw.Draw(image)
    text_font, title_font = font('DejaVuSans.ttf', 23), font('DejaVuSans-Bold.ttf', 24)

    for x, actor in zip(xs, actors):
        d.rounded_rectangle((x - 92, 10, x + 92, 62), radius=9, fill=BOX_FILL, outline=BOX_LINE, width=2)
        d.text((x, 36), actor, font=title_font, fill=INK, anchor='mm')
        for y in range(65, height - 15, 16):
            d.line((x, y, x, y + 9), fill=LIFELINE, width=2)

    for k, (i, j, label, is_reply) in enumerate(steps):
        y = 105 + k * ROW
        x1, x2 = xs[i], xs[j]
        left, right = min(x1, x2), max(x1, x2)
        direction = 1 if x2 > x1 else -1
        if is_reply:
            for x in range(int(left), int(right), 18):
                d.line((x, y, min(x + 11, right), y), fill=REPLY, width=3)
        else:
            d.line((x1, y, x2, y), fill=CALL, width=3)
        d.polygon([(x2, y), (x2 - 13 * direction, y - 7), (x2 - 13 * direction, y + 7)], fill=CALL)
        d.text(((x1 + x2) / 2, y - 9), label, font=text_font, fill=INK, anchor='ms',
               stroke_width=2, stroke_fill='white')

    image.save(OUT / f'{name}.png')


SEND, BACK = False, True

draw('sequence-analysis', ['Client', 'gateway', 'signal', 'classifier', 'results'], [
    (0, 1, 'POST /v1/analyses', SEND),
    (1, 2, 'POST /v1/signals', SEND),
    (2, 1, '200: IQ', BACK),
    (1, 3, 'POST /v1/predictions', SEND),
    (3, 1, '200: прогноз', BACK),
    (1, 4, 'POST /v1/results', SEND),
    (4, 1, '201: запис', BACK),
    (1, 0, '201: результат + UUID', BACK),
])

draw('sequence-read', ['Client', 'gateway', 'results', 'SQLite'], [
    (0, 1, 'GET /v1/analyses/{id}', SEND),
    (1, 2, 'GET /v1/results/{id}', SEND),
    (2, 3, 'SELECT за UUID', SEND),
    (3, 2, 'Рядок або відсутність', BACK),
    (2, 1, '200 / 404', BACK),
    (1, 0, '200 / 404', BACK),
])

draw('sequence-failure', ['Client', 'gateway', 'signal', 'classifier'], [
    (0, 1, 'POST /v1/analyses', SEND),
    (1, 2, 'POST /v1/signals', SEND),
    (2, 1, '200: IQ', BACK),
    (1, 3, 'POST /v1/predictions', SEND),
    (3, 1, 'Помилка / тайм-аут', BACK),
    (1, 0, '503 / 504 / 502', BACK),
])
