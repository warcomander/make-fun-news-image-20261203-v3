#!/usr/bin/env python3
"""Paint the news-image-20261203 v3 front page: 1024x1024, PIL, deterministic.

Reads stories.json beside this file and renders entry.png in the same
directory. No network, no clock, no randomness: two runs are byte-identical.

Layout follows the winning template (all top-10 entries of both editions):
masthead kicker + giant date on a navy band, headline strip, six-number
strip, three hero cards with concrete drawn scenes and WHY IT MATTERS,
ten small cards each with its own drawn scene, a pinned world map,
a two-column ALSO list, and a DATE CHECK footer with the badge legend.

Run:  python3 paint.py
Check: python3 -c "from PIL import Image; im=Image.open('entry.png'); print(im.size, im.mode)"
"""

import hashlib
import json
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 1024

# ---------------------------------------------------------------- palette
NAVY = (15, 38, 68)
NAVY_DK = (10, 28, 50)
GOLD = (217, 164, 65)
PAPER = (247, 243, 234)
CARD = (255, 255, 255)
INK = (26, 26, 26)
MUTED = (90, 90, 88)
RULE = (216, 210, 196)
RED = (163, 29, 29)
RED_BR = (179, 38, 30)
CREAM_LINE = (233, 227, 214)
SKY = (168, 205, 225)
SKY_PALE = (206, 226, 238)
SEA = (178, 208, 224)
LAND = (232, 222, 196)
GREEN = (30, 122, 52)
BLUE = (29, 78, 216)
AMBER = (180, 83, 9)
PURPLE = (109, 40, 217)
ORANGE = (194, 65, 12)

BADGE_FILL = {
    "CONFIRMED": GREEN,
    "OFFICIAL": BLUE,
    "REPORTED": AMBER,
    "TODAY": PURPLE,
    "CLAIM": ORANGE,
}

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
SERIF = os.path.join(FONT_DIR, "DejaVuSerif-Bold.ttf")
SERIF_R = os.path.join(FONT_DIR, "DejaVuSerif.ttf")
SANS = os.path.join(FONT_DIR, "DejaVuSans.ttf")
SANS_B = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")

_cache = {}


def F(path, size):
    key = (path, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(path, size)
    return _cache[key]


def serif(size):
    return F(SERIF, size)


def serif_r(size):
    return F(SERIF_R, size)


def sans(size):
    return F(SANS, size)


def sans_b(size):
    return F(SANS_B, size)


def text_w(d, text, font):
    return d.textlength(text, font=font)


def wrap(d, text, font, max_w):
    """Greedy word wrap; returns a list of lines that all fit max_w."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_w(d, trial, font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(d, x, y, lines, font, fill, lh):
    for i, line in enumerate(lines):
        d.text((x, y + i * lh), line, font=font, fill=fill)
    return y + len(lines) * lh


def rrect(d, box, radius, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def badge(d, x, y, label, size=9):
    """Status badge (CONFIRMED/OFFICIAL/...). Returns its width."""
    font = sans_b(size)
    tw = text_w(d, label, font)
    w = int(tw) + 10
    h = size + 7
    rrect(d, [x, y, x + w, y + h], radius=2, fill=BADGE_FILL[label])
    d.text((x + 5, y + 3), label, font=font, fill=(255, 255, 255))
    return w


def chip(d, x, y, text, size=9):
    """Red stat chip on a scene, right-aligned to x. Returns its width."""
    font = sans_b(size)
    tw = text_w(d, text, font)
    w = int(tw) + 10
    h = size + 7
    rrect(d, [x - w, y, x, y + h], radius=2, fill=RED_BR)
    d.text((x - w + 5, y + 3), text, font=font, fill=(255, 255, 255))
    return w


def num_badge(d, cx, cy, n, r=13):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED_BR, outline=(255, 255, 255), width=2)
    font = sans_b(r + 1)
    t = str(n)
    tw = text_w(d, t, font)
    d.text((cx - tw / 2, cy - r + 2), t, font=font, fill=(255, 255, 255))


def band(d, x, y, w, h, top, bottom):
    """Cheap vertical gradient: 8 flat bands from top colour to bottom."""
    for i in range(8):
        t0 = i / 8.0
        t1 = (i + 1) / 8.0
        c = tuple(int(top[k] + (bottom[k] - top[k]) * (t0 + t1) / 2) for k in range(3))
        d.rectangle([x, y + int(h * t0), x + w, y + int(h * t1)], fill=c)

# ---------------------------------------------------------------- scenes
# Every scene is drawn from flat vector shapes (no photos, no real faces).
# Each scene function gets the scene box (x, y, w, h) and works in
# percent coordinates through the local helpers px()/py().


class Box:
    def __init__(self, d, x, y, w, h):
        self.d = d
        self.x, self.y, self.w, self.h = x, y, w, h

    def px(self, u):
        return self.x + u * self.w / 100.0

    def py(self, v):
        return self.y + v * self.h / 100.0

    def rect(self, u0, v0, u1, v1, fill):
        self.d.rectangle([self.px(u0), self.py(v0), self.px(u1), self.py(v1)], fill=fill)

    def ell(self, u0, v0, u1, v1, fill, outline=None, width=1):
        self.d.ellipse([self.px(u0), self.py(v0), self.px(u1), self.py(v1)],
                       fill=fill, outline=outline, width=width)

    def poly(self, pts, fill, outline=None):
        self.d.polygon([(self.px(u), self.py(v)) for u, v in pts], fill=fill, outline=outline)

    def line(self, pts, fill, width=2):
        self.d.line([(self.px(u), self.py(v)) for u, v in pts], fill=fill, width=width)


def scene_kyiv_mall(d, x, y, w, h):
    """Shopping mall, smoke plume, fire, red fire truck."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (196, 214, 226), (226, 232, 236))
    # smoke: overlapping grey puffs rising from the roof fire
    b.ell(46, 26, 66, 46, fill=(140, 146, 152))
    b.ell(58, 12, 80, 34, fill=(160, 166, 172))
    b.ell(70, 26, 88, 46, fill=(120, 126, 132))
    b.ell(52, 34, 68, 50, fill=(110, 116, 122))
    # mall block with window grid
    b.rect(6, 46, 94, 88, fill=(238, 236, 230))
    b.rect(6, 46, 94, 52, fill=(52, 88, 128))
    for col in range(8):
        for row in range(2):
            b.rect(10 + col * 10.5, 58 + row * 12, 17 + col * 10.5, 66 + row * 12,
                   fill=(120, 165, 200))
    # flames licking from the roofline: orange outer, yellow core
    b.ell(56, 40, 68, 62, fill=(232, 116, 26))
    b.ell(68, 36, 82, 62, fill=(232, 116, 26))
    b.ell(60, 50, 67, 62, fill=(244, 196, 48))
    b.ell(71, 48, 79, 62, fill=(244, 196, 48))
    # fire truck, bottom left
    b.rect(4, 78, 30, 92, fill=(196, 40, 28))
    b.rect(30, 82, 38, 92, fill=(196, 40, 28))
    b.rect(31, 84, 37, 88, fill=(180, 220, 240))
    b.ell(8, 90, 14, 96, fill=(30, 30, 30))
    b.ell(26, 90, 32, 96, fill=(30, 30, 30))
    b.line([(38, 84), (52, 62)], fill=(220, 220, 220), width=2)


def scene_kim_train(d, x, y, w, h):
    """Green train crossing mountains, North Korean flag on the tail car."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (206, 226, 238), (238, 232, 214))
    b.ell(80, 4, 96, 20, fill=(244, 196, 88))
    b.poly([(0, 88), (18, 34), (34, 88)], fill=(96, 128, 96))
    b.poly([(22, 88), (44, 22), (66, 88)], fill=(72, 104, 78))
    b.poly([(52, 88), (76, 30), (100, 88)], fill=(96, 128, 96))
    b.poly([(38, 30), (44, 22), (50, 30), (46, 36), (40, 36)], fill=(245, 245, 245))
    b.poly([(70, 38), (76, 30), (82, 38), (78, 44), (72, 44)], fill=(245, 245, 245))
    # train body
    b.rect(6, 58, 94, 82, fill=(34, 110, 72))
    b.rect(6, 58, 94, 64, fill=(244, 196, 48))
    for col in range(6):
        b.rect(10 + col * 13.5, 66, 20 + col * 13.5, 76, fill=(190, 224, 238))
    b.ell(12, 82, 20, 90, fill=(30, 30, 30))
    b.ell(44, 82, 52, 90, fill=(30, 30, 30))
    b.ell(76, 82, 84, 90, fill=(30, 30, 30))
    # flag on the rear car
    b.line([(10, 58), (10, 40)], fill=(60, 60, 60), width=2)
    b.poly([(10, 40), (26, 44), (10, 49)], fill=(196, 40, 28))
    b.ell(15, 42, 19, 46, fill=(255, 255, 255))


def scene_heat_chart(d, x, y, w, h):
    """Rising orange bars on dark navy, dashed 2C line, red thermometer."""
    b = Box(d, x, y, w, h)
    b.rect(0, 0, 100, 100, fill=(16, 34, 58))
    bars = [26, 32, 30, 40, 48, 58, 66, 82]
    for i, v in enumerate(bars):
        c = (232, 116, 26) if i < 6 else (214, 48, 28)
        b.rect(6 + i * 9.5, 92 - v, 13 + i * 9.5, 92, fill=c)
    # dashed threshold line
    for i in range(10):
        b.rect(4 + i * 8.6, 30, 9 + i * 8.6, 32, fill=(244, 196, 48))
    # thermometer, right edge: slim white stem, red column, round bulb
    b.rect(89, 16, 94, 76, fill=(240, 240, 240))
    b.rect(90, 38, 93, 76, fill=(214, 48, 28))
    b.ell(85, 70, 98, 88, fill=(214, 48, 28))
    b.ell(85, 70, 98, 88, fill=None, outline=(240, 240, 240), width=2)


def scene_boat(d, x, y, w, h):
    """Migrant boat on a swell, orange life ring."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (168, 205, 225), (120, 175, 205))
    b.rect(0, 62, 100, 100, fill=(46, 110, 158))
    b.line([(0, 70), (20, 66), (40, 70), (60, 66), (80, 70), (100, 66)],
           fill=(220, 235, 242), width=2)
    b.line([(0, 84), (25, 80), (50, 84), (75, 80), (100, 84)],
           fill=(220, 235, 242), width=2)
    # hull + cabin
    b.poly([(14, 62), (86, 62), (76, 78), (24, 78)], fill=(122, 72, 40))
    b.rect(38, 46, 58, 62, fill=(240, 238, 230))
    b.rect(42, 50, 54, 58, fill=(90, 130, 160))
    b.line([(48, 46), (48, 22)], fill=(70, 60, 50), width=2)
    b.poly([(48, 22), (66, 38), (48, 38)], fill=(196, 40, 28))
    # life ring, lower right
    b.ell(72, 76, 92, 96, fill=(232, 116, 26))
    b.ell(78, 82, 86, 90, fill=(46, 110, 158))


def scene_parliament(d, x, y, w, h):
    """Parliament dome + columns, seat-arc diagram on the right."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (206, 226, 238), (238, 234, 220))
    b.rect(0, 84, 100, 100, fill=(126, 160, 96))
    # main block
    b.rect(8, 56, 58, 88, fill=(226, 208, 172))
    b.poly([(8, 56), (33, 38), (58, 56)], fill=(210, 188, 148))
    b.ell(24, 26, 42, 44, fill=(210, 188, 148))
    b.rect(31, 18, 35, 28, fill=(210, 188, 148))
    for col in range(4):
        b.rect(14 + col * 11, 62, 18 + col * 11, 86, fill=(245, 240, 226))
    # seat arc: two rows of dots fanning out (kept inside the scene box)
    for row, (rad, col) in enumerate([(20, (52, 88, 128)), (25, (232, 116, 26))]):
        for k in range(9):
            ang = 200 + k * 20
            cx = 72 + rad * math.cos(math.radians(ang))
            cy = 80 + rad * math.sin(math.radians(ang))
            b.ell(cx - 2.2, cy - 2.2, cx + 2.2, cy + 2.2, fill=col)


def scene_nepal_flood(d, x, y, w, h):
    """Snow mountains above flood water."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (168, 205, 225), (214, 228, 238))
    b.poly([(0, 88), (26, 18), (52, 88)], fill=(96, 116, 140))
    b.poly([(18, 88), (48, 8), (78, 88)], fill=(70, 92, 120))
    b.poly([(58, 88), (84, 26), (100, 88)], fill=(96, 116, 140))
    b.poly([(22, 30), (26, 18), (30, 30), (27, 34), (24, 34)], fill=(245, 245, 245))
    b.poly([(44, 20), (48, 8), (52, 20), (49, 24), (46, 24)], fill=(245, 245, 245))
    b.poly([(80, 38), (84, 26), (88, 38), (85, 42), (82, 42)], fill=(245, 245, 245))
    # flood water
    b.rect(0, 66, 100, 100, fill=(52, 110, 158))
    b.line([(0, 74), (20, 70), (40, 74), (60, 70), (80, 74), (100, 70)],
           fill=(220, 235, 242), width=2)
    b.line([(0, 88), (25, 84), (50, 88), (75, 84), (100, 88)],
           fill=(220, 235, 242), width=2)
    # rooftop poking out of the water
    b.poly([(58, 78), (70, 66), (82, 78)], fill=(150, 60, 40))
    b.rect(62, 78, 78, 86, fill=(226, 208, 172))


def scene_capitol(d, x, y, w, h):
    """US Capitol dome on a green lawn."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (168, 205, 225), (226, 234, 240))
    b.rect(0, 82, 100, 100, fill=(110, 158, 92))
    b.rect(18, 62, 82, 86, fill=(240, 238, 232))
    b.poly([(18, 62), (50, 46), (82, 62)], fill=(226, 220, 204))
    b.ell(36, 22, 64, 52, fill=(240, 238, 232))
    b.rect(48, 12, 52, 24, fill=(240, 238, 232))
    b.ell(47, 8, 53, 14, fill=(180, 170, 150))
    for col in range(5):
        b.rect(24 + col * 10, 66, 28 + col * 10, 84, fill=(250, 248, 242))
    b.rect(46, 70, 54, 86, fill=(90, 90, 90))


def scene_chip(d, x, y, w, h):
    """Green processor chip on dark blue, gold pins."""
    b = Box(d, x, y, w, h)
    b.rect(0, 0, 100, 100, fill=(20, 44, 84))
    b.ell(8, 8, 18, 18, fill=(240, 240, 240))
    b.ell(84, 12, 92, 20, fill=(240, 240, 240))
    cx, cy = 50, 52
    for k in range(6):
        px = 26 + k * 9
        b.rect(px, 20, px + 4, 28, fill=(217, 164, 65))
        b.rect(px, 76, px + 4, 84, fill=(217, 164, 65))
        py = 30 + k * 8.6
        b.rect(18, py, 26, py + 4, fill=(217, 164, 65))
        b.rect(74, py, 82, py + 4, fill=(217, 164, 65))
    b.rect(26, 28, 74, 76, fill=(34, 122, 72))
    b.rect(34, 36, 66, 68, fill=(24, 96, 56))
    b.rect(42, 44, 58, 60, fill=(217, 164, 65))
    b.line([(10, 90), (30, 90), (34, 84)], fill=(120, 160, 200), width=2)
    b.line([(90, 90), (70, 90), (66, 84)], fill=(120, 160, 200), width=2)


def scene_riyadh(d, x, y, w, h):
    """Desert city towers, missile trail arcing down, small burst."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (232, 196, 140), (244, 222, 180))
    b.ell(82, 6, 96, 20, fill=(244, 196, 88))
    b.rect(0, 82, 100, 100, fill=(214, 178, 120))
    for i, (u0, top, u1) in enumerate([(6, 52, 16), (20, 40, 30), (34, 58, 44),
                                       (58, 48, 68), (72, 34, 84), (88, 56, 96)]):
        b.rect(u0, top, u1, 84, fill=(196, 164, 120) if i % 2 else (176, 142, 100))
    # missile trail arc
    b.line([(8, 8), (24, 22), (42, 34), (60, 42), (76, 48)], fill=(255, 255, 255), width=2)
    b.ell(74, 44, 82, 52, fill=(232, 116, 26))
    b.poly([(78, 52), (82, 60), (86, 52)], fill=(244, 196, 48))


def scene_church(d, x, y, w, h):
    """Stone church with dome and cross, olive trees."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (206, 226, 238), (238, 232, 214))
    b.rect(0, 84, 100, 100, fill=(126, 160, 96))
    b.rect(28, 48, 72, 86, fill=(226, 208, 172))
    b.poly([(24, 48), (50, 32), (76, 48)], fill=(180, 96, 70))
    b.ell(40, 18, 60, 40, fill=(180, 96, 70))
    b.line([(50, 8), (50, 20)], fill=(90, 70, 50), width=2)
    b.line([(44, 13), (56, 13)], fill=(90, 70, 50), width=2)
    b.rect(46, 64, 54, 86, fill=(90, 70, 50))
    b.ell(34, 56, 40, 64, fill=(120, 165, 200))
    b.ell(60, 56, 66, 64, fill=(120, 165, 200))
    # olive trees
    b.ell(8, 58, 22, 72, fill=(96, 128, 80))
    b.rect(13, 72, 17, 86, fill=(110, 84, 58))
    b.ell(80, 60, 94, 74, fill=(96, 128, 80))
    b.rect(85, 74, 89, 86, fill=(110, 84, 58))


def scene_clipper(d, x, y, w, h):
    """Spacecraft on a dashed trajectory past Earth, starfield."""
    b = Box(d, x, y, w, h)
    b.rect(0, 0, 100, 100, fill=(8, 16, 34))
    for (u, v, r) in [(8, 14, 1.6), (24, 8, 1.2), (40, 20, 1.6), (58, 10, 1.2),
                      (74, 22, 1.6), (90, 8, 1.2), (16, 34, 1.2), (34, 44, 1.6),
                      (88, 40, 1.2), (64, 60, 1.2), (12, 62, 1.6), (94, 66, 1.2)]:
        b.ell(u - r, v - r, u + r, v + r, fill=(255, 255, 255))
    # Earth, bottom left
    b.ell(4, 58, 44, 98, fill=(52, 110, 180))
    b.poly([(12, 78), (20, 70), (28, 76), (24, 86), (14, 86)], fill=(96, 160, 90))
    b.poly([(28, 88), (36, 82), (40, 90), (32, 94)], fill=(96, 160, 90))
    b.ell(4, 58, 44, 78, fill=None, outline=(180, 210, 235), width=2)
    # dashed trajectory
    for i in range(12):
        t = i / 12.0
        u = 30 + t * 55
        v = 62 - t * 38 + t * t * 14
        b.ell(u - 1.6, v - 1.6, u + 1.6, v + 1.6, fill=(244, 196, 88))
    # spacecraft: gold bus + dish + panels
    b.rect(66, 26, 82, 40, fill=(217, 164, 65))
    b.rect(58, 30, 66, 36, fill=(180, 190, 200))
    b.rect(82, 30, 90, 36, fill=(180, 190, 200))
    b.poly([(70, 26), (78, 14), (84, 26)], fill=(220, 225, 230))
    b.ell(88, 62, 98, 72, fill=(232, 116, 26))


def scene_elnino(d, x, y, w, h):
    """Big orange sun over a warm striped ocean."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (240, 190, 120), (244, 214, 160))
    b.ell(30, 2, 70, 42, fill=(232, 116, 26))
    b.ell(38, 10, 62, 34, fill=(244, 160, 60))
    b.rect(0, 58, 100, 100, fill=(214, 96, 40))
    b.rect(0, 58, 100, 66, fill=(232, 130, 60))
    b.line([(0, 72), (20, 68), (40, 72), (60, 68), (80, 72), (100, 68)],
           fill=(255, 210, 150), width=2)
    b.line([(0, 86), (25, 82), (50, 86), (75, 82), (100, 86)],
           fill=(255, 210, 150), width=2)
    # heat shimmer lines above the water
    for u in (14, 30, 70, 86):
        b.line([(u, 52), (u, 44)], fill=(255, 255, 255), width=2)


def scene_court(d, x, y, w, h):
    """Courthouse pediment + columns, wooden gavel in front."""
    b = Box(d, x, y, w, h)
    band(d, x, y, w, h, (206, 226, 238), (238, 234, 220))
    b.rect(0, 84, 100, 100, fill=(126, 160, 96))
    b.rect(16, 56, 84, 88, fill=(226, 208, 172))
    b.poly([(12, 56), (50, 36), (88, 56)], fill=(210, 188, 148))
    b.ell(46, 42, 54, 50, fill=(180, 170, 150))
    for col in range(4):
        b.rect(22 + col * 14, 62, 27 + col * 14, 86, fill=(245, 240, 226))
    # gavel, bottom right
    b.rect(64, 74, 92, 84, fill=(122, 72, 40))
    b.line([(70, 84), (58, 96)], fill=(122, 72, 40), width=4)
    b.rect(56, 94, 76, 98, fill=(90, 60, 36))


SCENES = {
    "kyiv_mall": scene_kyiv_mall,
    "kim_train": scene_kim_train,
    "heat_chart": scene_heat_chart,
    "boat": scene_boat,
    "parliament": scene_parliament,
    "nepal_flood": scene_nepal_flood,
    "capitol": scene_capitol,
    "chip": scene_chip,
    "riyadh": scene_riyadh,
    "church": scene_church,
    "clipper": scene_clipper,
    "elnino": scene_elnino,
    "court": scene_court,
}

# ---------------------------------------------------------------- cards

def draw_why(d, x, y, max_w, text):
    """'WHY IT MATTERS: <text>' wrapped over at most 2 lines. Returns lines."""
    label = "WHY IT MATTERS: "
    lf = sans_b(10)
    tf = sans(10)
    lw = text_w(d, label, lf)
    words = text.split()
    lines, cur = [], ""
    first = True
    for word in words:
        trial = word if not cur else cur + " " + word
        avail = max_w - (lw if first else 0)
        if text_w(d, trial, tf) <= avail:
            cur = trial
        else:
            lines.append(cur)
            cur = word
            first = False
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        raise SystemExit("WHY IT MATTERS overflows 2 lines: %r" % text)
    d.text((x, y), label, font=lf, fill=RED)
    for i, line in enumerate(lines):
        lx = x + (lw if i == 0 else 0)
        d.text((lx, y + i * 13), line, font=tf, fill=INK)
    return len(lines)


def hero_card(d, s, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=CARD)
    SCENES[s["scene"]](d, x, y, w, 98)
    num_badge(d, x + 17, y + 17, s["n"], r=13)
    chip(d, x + w - 6, y + 6, s["chip"], size=9)
    tx = x + 8
    tw = w - 16
    d.text((tx, y + 104), s["kicker"], font=sans_b(10), fill=RED)
    lines = wrap(d, s["headline"], serif(19), tw)
    if len(lines) > 2:
        raise SystemExit("hero headline overflows 2 lines: %r" % s["headline"])
    draw_wrapped(d, tx, y + 117, lines, serif(19), INK, 22)
    lines = wrap(d, s["body"], sans(11), tw)
    if len(lines) > 3:
        raise SystemExit("hero body overflows 3 lines: %r" % s["body"])
    draw_wrapped(d, tx, y + 165, lines, sans(11), INK, 14)
    if "why" in s:
        draw_why(d, tx, y + 209, tw, s["why"])
    src = s["source"]
    d.text((tx, y + h - 15), src, font=sans(9), fill=MUTED)
    bw = int(text_w(d, s["badge"], sans_b(9))) + 10
    badge(d, x + w - 8 - bw, y + h - 19, s["badge"], size=9)
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)


def small_card(d, s, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=CARD)
    SCENES[s["scene"]](d, x, y, w, 62)
    num_badge(d, x + 12, y + 12, s["n"], r=10)
    chip(d, x + w - 4, y + 4, s["chip"], size=8)
    tx = x + 8
    tw = w - 16
    d.text((tx, y + 67), s["kicker"], font=sans_b(8), fill=RED)
    lines = wrap(d, s["headline"], serif(12), tw)
    if len(lines) > 2:
        raise SystemExit("small headline overflows 2 lines: %r" % s["headline"])
    draw_wrapped(d, tx, y + 78, lines, serif(12), INK, 15)
    lines = wrap(d, s["body"], sans(10), tw)
    if len(lines) > 2:
        raise SystemExit("small body overflows 2 lines: %r" % s["body"])
    draw_wrapped(d, tx, y + 111, lines, sans(10), INK, 12)
    d.text((tx, y + h - 14), s["source"], font=sans(8), fill=MUTED)
    bw = int(text_w(d, s["badge"], sans_b(8))) + 10
    badge(d, x + w - 6 - bw, y + h - 18, s["badge"], size=8)
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)


# ---------------------------------------------------------------- map

CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73), (-65, 60),
     (-55, 52), (-60, 45), (-75, 35), (-80, 25), (-90, 20), (-97, 16),
     (-105, 20), (-115, 28), (-125, 40), (-125, 50), (-150, 60), (-165, 60)],
    # Greenland
    [(-55, 60), (-45, 60), (-30, 68), (-25, 76), (-55, 76), (-60, 70)],
    # South America
    [(-80, 10), (-75, 5), (-60, 0), (-50, -5), (-35, -8), (-40, -20),
     (-50, -30), (-58, -38), (-65, -45), (-70, -52), (-73, -40), (-75, -20),
     (-80, -5)],
    # Europe
    [(-10, 36), (-5, 44), (0, 46), (5, 53), (8, 57), (18, 56), (21, 60),
     (25, 65), (30, 70), (40, 68), (45, 60), (40, 50), (30, 45), (23, 40),
     (20, 38), (12, 42), (3, 43), (-2, 37), (-9, 38)],
    # Africa
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (32, 31), (35, 28),
     (40, 15), (48, 11), (51, 10), (45, 0), (40, -10), (35, -20), (30, -30),
     (20, -35), (15, -28), (12, -18), (9, -2), (9, 4), (-8, 5), (-13, 9)],
    # Asia
    [(40, 68), (55, 72), (70, 72), (90, 75), (110, 76), (130, 72), (160, 70),
     (178, 66), (170, 60), (160, 55), (145, 45), (140, 40), (130, 35),
     (122, 30), (115, 22), (108, 10), (105, 2), (100, 8), (95, 15), (90, 22),
     (85, 20), (80, 10), (77, 8), (72, 20), (66, 25), (60, 25), (55, 27),
     (50, 30), (48, 30), (44, 29), (40, 36), (38, 40), (40, 45), (40, 55)],
    # Australia
    [(113, -22), (114, -30), (115, -35), (120, -34), (130, -32), (137, -35),
     (140, -38), (145, -38), (150, -37), (153, -27), (150, -22), (146, -19),
     (142, -11), (136, -12), (132, -12), (126, -14), (122, -17), (118, -20)],
    # UK
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (1, 51)],
    # Japan
    [(130, 31), (133, 34), (137, 35), (140, 38), (141, 41), (142, 44),
     (140, 42), (138, 38), (135, 34), (132, 33)],
]


def draw_map(d, x, y, w, h, pins):
    d.rectangle([x, y, x + w, y + h], fill=(203, 224, 234))
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)

    def px(lon):
        return x + (lon + 175.0) / 360.0 * w

    def py(lat):
        return y + (78.0 - lat) / 136.0 * h

    for poly in CONTINENTS:
        d.polygon([(px(lon), py(lat)) for lon, lat in poly], fill=LAND)
    for p in pins:
        cx, cy = px(p["lon"]), py(p["lat"])
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=RED_BR,
                  outline=(255, 255, 255), width=1)
        t = str(p["n"])
        f = sans_b(8)
        tw = text_w(d, t, f)
        d.text((cx - tw / 2, cy - 5), t, font=f, fill=(255, 255, 255))


# ---------------------------------------------------------------- page

def build(data):
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)

    # --- masthead: navy band, kicker + meta, giant serif date, headline strip
    d.rectangle([0, 0, W, 118], fill=NAVY)
    d.text((8, 9), data["kicker"], font=sans_b(13), fill=GOLD)
    meta = data["masthead_meta"]
    d.text((W - 8 - text_w(d, meta, sans(11)), 10), meta, font=sans(11),
           fill=(255, 255, 255))
    d.text((8, 26), data["date"], font=serif(54), fill=(255, 255, 255))
    d.text((8, 97), data["headline_strip"], font=sans(13), fill=(207, 224, 240))

    # --- numbers strip
    d.rectangle([8, 120, W - 8, 122], fill=RED)
    d.text((8, 127), "THURSDAY", font=sans_b(12), fill=NAVY)
    d.text((8, 142), "IN NUMBERS", font=sans_b(12), fill=NAVY)
    for i, st in enumerate(data["numbers"]):
        sx = 124 + i * 149
        size = 26
        while size > 20 and text_w(d, st["value"], sans_b(size)) + 10 > 142:
            size -= 2
        d.text((sx, 124), st["value"], font=sans_b(size), fill=RED)
        pw = text_w(d, st["value"], sans_b(size))
        d.text((sx + pw + 2, 124), st["pin"], font=sans_b(10), fill=RED_BR)
        for j, line in enumerate(st["caption"].split("\n")):
            d.text((sx, 154 + j * 12), line, font=sans(10), fill=INK)

    # --- heroes
    heroes = data["featured"][:3]
    for i, s in enumerate(heroes):
        hero_card(d, s, 8 + i * 339, 176, 330, 256)

    # --- small cards, two rows of five
    small = data["featured"][3:]
    for row in range(2):
        for col in range(5):
            s = small[row * 5 + col]
            small_card(d, s, 8 + col * 203, 436 + row * 176, 195, 172)

    # --- bottom band: map + ALSO
    d.rectangle([8, 788, 330, 952], outline=RULE, width=1)
    d.text((14, 792), "THE DAY ON THE MAP", font=sans_b(10), fill=NAVY)
    d.text((330 - 8 - text_w(d, "PINS 1–13", sans_b(9)), 793), "PINS 1–13",
           font=sans_b(9), fill=MUTED)
    draw_map(d, 14, 810, 310, 100, data["pins"])
    cap = wrap(d, data["map_caption"], sans(8), 306)
    draw_wrapped(d, 14, 916, cap, sans(8), MUTED, 11)

    d.rectangle([338, 788, 1016, 952], outline=RULE, width=1)
    d.text((346, 792), data["also_title"], font=sans_b(11), fill=NAVY)
    d.text((1016 - 8 - text_w(d, data["also_meta"], sans(9)), 793),
           data["also_meta"], font=sans(9), fill=MUTED)
    d.rectangle([346, 808, 1008, 809], fill=RULE)
    brief = data["brief"]
    for row in range(8):
        ry = 814 + row * 17
        for col, bx in enumerate((346, 685)):
            item = brief[row + col * 8]
            cat = item["cat"]
            d.text((bx, ry), cat, font=sans_b(9), fill=RED)
            cx = bx + text_w(d, cat, sans_b(9)) + 6
            src = item["source"]
            sw = text_w(d, src, sans(8))
            sx = bx + 331 - sw
            d.text((sx, ry + 1), src, font=sans(8), fill=MUTED)
            avail = sx - 6 - cx
            if text_w(d, item["text"], sans(9)) > avail:
                raise SystemExit("ALSO item overflows: %r" % item["text"])
            d.text((cx, ry), item["text"], font=sans(9), fill=INK)

    # --- DATE CHECK strip
    d.rectangle([8, 956, 1016, 990], outline=RED_BR, width=2)
    label = "EXCLUDED · NOT 3 DEC"
    lf = sans_b(10)
    lw = text_w(d, label, lf)
    d.text((16, 962), label, font=lf, fill=RED_BR)
    excl = data["excluded"]
    if excl.startswith("NOT 3 DECEMBER, LEFT OUT: "):
        excl = excl[len("NOT 3 DECEMBER, LEFT OUT: "):]
    words = excl.split()
    lines, cur = [], ""
    first = True
    for word in words:
        trial = word if not cur else cur + " " + word
        avail = (1016 - 16) - (lw + 8 if first else 0)
        if text_w(d, trial, sans(10)) <= avail:
            cur = trial
        else:
            lines.append(cur)
            cur = word
            first = False
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        raise SystemExit("DATE CHECK overflows 2 lines")
    for i, line in enumerate(lines):
        lx = 16 + (lw + 8 if i == 0 else 0)
        d.text((lx, 962 + i * 12), line, font=sans(10), fill=INK)

    # --- footer
    d.text((8, 995), data["footer"], font=sans(9), fill=MUTED)
    leg = data["legend"]
    d.text((W - 8 - text_w(d, leg, sans(9)), 1008), leg, font=sans(9), fill=MUTED)
    return im


def main():
    with open(os.path.join(HERE, "stories.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    im = build(data)
    out = os.path.join(HERE, "entry.png")
    im.save(out, format="PNG")
    raw = open(out, "rb").read()
    print("entry.png %d bytes sha256 %s" % (len(raw), hashlib.sha256(raw).hexdigest()))
    print("size %s mode %s" % (im.size, im.mode))


if __name__ == "__main__":
    main()
