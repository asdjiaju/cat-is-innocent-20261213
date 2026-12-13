#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A prim orange cat sits squeezed inside the goldfish bowl, paws draped
neatly over the rim, huge innocent eyes looking anywhere but at the
goldfish — which is sitting in a teacup beside the puddle, glaring.

Pure-stdlib flat-shape renderer: shapes are rasterised at 2x into an
RGB framebuffer, box-downsampled to 1024x1024, and written as a PNG
with zlib. No randomness, so every run is byte-identical.
"""

import math
import os
import struct
import zlib

SS = 2            # supersampling factor
SIZE = 1024       # output is SIZE x SIZE
W = SIZE * SS     # framebuffer width/height

# palette (r, g, b)
WALL = (143, 193, 181)       # soft teal
WALL_DARK = (122, 171, 159)
FLOOR = (227, 183, 120)      # warm tan
FLOOR_DARK = (205, 160, 98)
RUG = (217, 142, 142)        # dusty rose
RUG_IN = (228, 164, 164)
GLASS = (191, 227, 242)      # bowl glass
GLASS_DEEP = (150, 200, 226)
RIM = (110, 168, 192)
WATER = (168, 216, 234)
CAT = (245, 154, 60)         # orange tabby
CAT_DARK = (217, 122, 38)
CAT_DEEP = (184, 96, 28)
CREAM = (255, 243, 224)
PINK = (242, 139, 168)
INK = (43, 36, 32)
WHITE = (255, 255, 255)
CUP = (228, 87, 46)          # coral red
CUP_DARK = (196, 66, 32)
FISH = (255, 201, 60)        # goldfish gold
FISH_DARK = (240, 160, 40)
SHADOW = (90, 70, 60)

fb = bytearray(W * W * 3)


def _span(y, x0, x1, color, alpha=255):
    """Fill one horizontal run in framebuffer pixels."""
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        fb[base:base + n * 3] = bytes(color) * n
    else:
        r, g, b = color
        ia = 255 - alpha
        for i in range(base, base + n * 3, 3):
            fb[i] = (r * alpha + fb[i] * ia) // 255
            fb[i + 1] = (g * alpha + fb[i + 1] * ia) // 255
            fb[i + 2] = (b * alpha + fb[i + 2] * ia) // 255


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, int(x0 * SS), int(x1 * SS), color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, clip=None):
    """Filled ellipse; clip is an optional (ccx, ccy, cr) circle."""
    y_lo = int((cy - ry) * SS)
    y_hi = int((cy + ry) * SS)
    for y in range(y_lo, y_hi + 1):
        fy = (y + 0.5) / SS
        t = (fy - cy) / ry
        if t <= -1.0 or t >= 1.0:
            continue
        hw = rx * math.sqrt(1.0 - t * t)
        x0 = int((cx - hw) * SS)
        x1 = int((cx + hw) * SS)
        if clip is not None:
            ccx, ccy, cr = clip
            dt = (fy - ccy) / cr
            if dt <= -1.0 or dt >= 1.0:
                continue
            chw = cr * math.sqrt(1.0 - dt * dt)
            x0 = max(x0, int((ccx - chw) * SS))
            x1 = min(x1, int((ccx + chw) * SS))
        _span(y, x0, x1, color, alpha)


def circle(cx, cy, r, color, alpha=255, clip=None):
    ellipse(cx, cy, r, r, color, alpha, clip)


def polygon(points, color, alpha=255):
    """Scanline polygon fill. Points are (x, y) in output space."""
    ys = [p[1] for p in points]
    y_lo = int(min(ys) * SS)
    y_hi = int(max(ys) * SS)
    n = len(points)
    for y in range(y_lo, y_hi + 1):
        fy = (y + 0.5) / SS
        xs = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                xs.append(x_a + (fy - y_a) * (x_b - x_a) / (y_b - y_a))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i] * SS), int(xs[i + 1] * SS), color, alpha)


def thick_line(x0, y0, x1, y1, width, color, alpha=255):
    """A line with round caps: offset quad plus end circles."""
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
    polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
    circle(x0, y0, width / 2.0, color, alpha)
    circle(x1, y1, width / 2.0, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255, steps=48):
    """Elliptical arc stroke, angles in degrees (0 = +x, clockwise)."""
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def draw_scene():
    # ---- room -------------------------------------------------------
    rect(0, 0, SIZE, 722, WALL)
    rect(0, 722, SIZE, SIZE, FLOOR)
    rect(0, 700, SIZE, 722, WALL_DARK)          # baseboard
    for i in range(5):                          # floor boards
        y = 762 + i * 56
        rect(0, y, SIZE, y + 5, FLOOR_DARK)
    # a simple framed picture on the wall, hanging crooked
    polygon([(80, 116), (248, 92), (266, 244), (98, 268)], (120, 84, 52))
    polygon([(98, 134), (234, 114), (248, 230), (112, 250)], (246, 231, 206))
    circle(172, 162, 25, (244, 197, 66))        # little sun in the picture
    polygon([(112, 250), (248, 230), (242, 194), (174, 216), (118, 198)],
            (127, 176, 105))

    # ---- rug, puddle, shadows --------------------------------------
    ellipse(500, 892, 452, 100, RUG)
    ellipse(500, 892, 392, 78, RUG_IN)
    ellipse(430, 908, 292, 38, SHADOW, alpha=55)
    ellipse(852, 908, 128, 26, SHADOW, alpha=55)
    ellipse(430, 930, 338, 42, WATER)           # the displaced water
    ellipse(430, 924, 298, 32, (190, 228, 244))
    for (x, y, r) in [(118, 952, 13), (178, 972, 9), (706, 962, 11),
                      (762, 940, 8), (96, 902, 8)]:
        ellipse(x, y, r, r * 0.45, WATER)       # stray droplets

    bowl = (430, 630, 285)                      # cx, cy, r
    inner = (430, 630, 270)                     # clip for the cat's body

    # ---- tail, curling out over the right side ----------------------
    tail = [(668, 742), (770, 726), (838, 660), (852, 566), (830, 498)]
    polyline(tail, 54, CAT)
    polyline([(846, 548), (830, 498)], 54, CREAM)   # pale tail tip
    for (x, y) in [(792, 700), (848, 616)]:
        thick_line(x - 24, y - 16, x + 24, y + 16, 16, CAT_DARK)

    # ---- bowl glass and the cat squeezed inside ---------------------
    circle(bowl[0], bowl[1], bowl[2], GLASS)
    ellipse(430, 800, 262, 118, GLASS_DEEP, alpha=110, clip=inner)
    ellipse(430, 662, 228, 248, CAT, clip=inner)          # body
    ellipse(430, 726, 112, 152, CREAM, clip=inner)        # belly
    for (x, y) in [(268, 600), (252, 680), (592, 600), (608, 680)]:
        thick_line(x, y - 34, x + (26 if x < 430 else -26), y + 34,
                   20, CAT_DARK)                          # flank stripes
    ellipse(430, 905, 190, 26, GLASS_DEEP, alpha=90, clip=inner)

    # the rim matches the bowl opening: back arc, then front arc over
    # the body, both before the head so the chin rests in front of it
    arc(430, 440, 212, 46, 180, 360, 14, RIM)
    arc(430, 440, 212, 46, 0, 180, 14, RIM)

    # ---- ears --------------------------------------------------------
    polygon([(292, 196), (316, 44), (414, 128)], CAT)     # left ear
    polygon([(568, 196), (544, 44), (446, 128)], CAT)     # right ear
    polygon([(316, 168), (330, 84), (386, 130)], PINK)
    polygon([(544, 168), (530, 84), (474, 130)], PINK)

    # ---- head --------------------------------------------------------
    circle(430, 268, 158, CAT)
    for dx in (-52, 0, 52):                               # forehead stripes
        thick_line(430 + dx, 128, 430 + dx, 176, 17, CAT_DARK)
    ellipse(430, 356, 98, 66, CREAM)                      # muzzle
    ellipse(306, 348, 40, 24, PINK, alpha=110)            # blush
    ellipse(554, 348, 40, 24, PINK, alpha=110)

    # huge innocent eyes, pupils slid up and away from the teacup
    for ex in (362, 498):
        ellipse(ex, 272, 54, 64, WHITE)
        ellipse(ex - 16, 254, 27, 40, INK)
        circle(ex - 26, 236, 12, WHITE)
        circle(ex - 6, 268, 5, WHITE)
    # raised brows: who, me?
    arc(362, 196, 52, 30, 195, 330, 11, CAT_DEEP)
    arc(498, 196, 52, 30, 210, 345, 11, CAT_DEEP)

    # nose and tiny blameless mouth
    polygon([(408, 330), (452, 330), (430, 356)], PINK)
    arc(414, 356, 17, 13, 15, 165, 7, INK)
    arc(446, 356, 17, 13, 15, 165, 7, INK)

    # whiskers
    for (x0, y0, x1, y1) in [(338, 344, 238, 326), (336, 364, 240, 366),
                             (340, 384, 252, 404), (522, 344, 622, 326),
                             (524, 364, 620, 366), (520, 384, 608, 404)]:
        thick_line(x0, y0, x1, y1, 5, (120, 96, 80))

    # ---- paws draped primly over the rim, outlined so they read
    # against the body, cream tips resting on the glass --------------
    for px in (340, 520):
        rect(px - 38, 458, px + 38, 566, CAT_DEEP)
        ellipse(px, 566, 38, 34, CAT_DEEP)
        rect(px - 32, 452, px + 32, 562, CAT)
        ellipse(px, 562, 32, 30, CAT)
        ellipse(px, 578, 32, 21, CREAM)
        thick_line(px - 12, 568, px - 12, 592, 6, CAT_DEEP)
        thick_line(px + 12, 568, px + 12, 592, 6, CAT_DEEP)

    # glass highlight and a couple of escaped bubbles
    arc(430, 630, 252, 252, 128, 196, 26, WHITE, alpha=95)
    circle(238, 452, 13, WHITE, alpha=120)
    circle(196, 512, 8, WHITE, alpha=120)
    circle(672, 420, 10, WHITE, alpha=110)

    # ---- the goldfish, evicted to a teacup --------------------------
    ellipse(852, 900, 118, 24, (238, 238, 238))           # saucer
    ellipse(852, 894, 118, 22, (214, 214, 214))
    polygon([(774, 758), (930, 758), (906, 884), (798, 884)], CUP)
    arc(946, 822, 36, 46, -78, 78, 17, CUP)               # handle
    rect(786, 812, 918, 834, CUP_DARK)                    # cup stripe
    ellipse(852, 758, 80, 19, CUP_DARK)
    ellipse(852, 756, 72, 15, WATER)                      # cup water

    polygon([(888, 706), (952, 642), (946, 700)], FISH_DARK)   # forked tail
    polygon([(888, 718), (950, 742), (942, 688)], FISH_DARK)
    ellipse(846, 714, 58, 47, FISH)                       # fish body
    arc(862, 714, 34, 38, 110, 250, 6, FISH_DARK)         # gill curve
    ellipse(820, 744, 28, 18, FISH_DARK)                  # side fin
    circle(824, 698, 13, WHITE)                           # eye, glaring left
    circle(819, 698, 7, INK)
    thick_line(802, 674, 840, 686, 8, INK)                # annoyed brow
    arc(808, 734, 13, 9, 200, 330, 6, INK)                # flat little mouth
    circle(792, 640, 9, WHITE, alpha=140)                 # bubbles
    circle(822, 606, 6, WHITE, alpha=140)


def downsample():
    """Box-downsample the 2x framebuffer to SIZE x SIZE RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (fb[i] + fb[i + 3] + fb[j] + fb[j + 3]) // 4
            row[o + 1] = (fb[i + 1] + fb[i + 4] + fb[j + 1] + fb[j + 4]) // 4
            row[o + 2] = (fb[i + 2] + fb[i + 5] + fb[j + 2] + fb[j + 5]) // 4
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw_scene()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
