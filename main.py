#!/usr/bin/env python3
"""Friendly Robot Baking Bread: one 1024x1024 picture, drawn with PIL.

A tiny, earnest kitchen robot, dusted head to toe in flour, proudly hoists
a hilariously lopsided sourdough loaf bigger than itself overhead.  One
clear comic idea, staged big in the middle of a warm, quiet kitchen:
the loaf's heavy side droops, the robot leans back to counterbalance,
one foot lifts, its chef hat squashes sideways, and it beams up at its
masterpiece anyway.

Everything is drawn procedurally at 4x and downscaled, so edges stay
clean.  Deterministic (seeded flour), no network, no external assets.
Writes /output/entry.png when that directory exists, else ./entry.png.
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

SS = 4                      # supersampling factor
W = 1024                    # final picture is W x W
OUT = "/output/entry.png" if os.path.isdir("/output") else "entry.png"

# Warm kitchen palette.  Background stays low-contrast so the robot and
# its loaf own the frame; the only saturated accents are the red mitts
# and shoes, which point the eye at the hands holding the bread up.
CREAM = (252, 240, 216)
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 158)
WOOD = (176, 116, 70)
WOOD_DARK = (140, 86, 48)
WOOD_LIGHT = (205, 146, 94)
TEAL = (43, 138, 140)
TEAL_DARK = (27, 94, 102)
TEAL_LIGHT = (116, 196, 190)
ENAMEL = (250, 246, 235)
ENAMEL_SHADE = (232, 222, 200)
FACE = (24, 52, 64)
RED = (214, 64, 58)
RED_DARK = (168, 42, 42)
PINK = (250, 150, 150)
GOLD = (252, 196, 74)
CRUST_TOP = (238, 170, 84)
CRUST_BOT = (178, 104, 44)
CRUST_LINE = (146, 78, 34)
CRUMB = (252, 232, 190)
FLOUR = (255, 253, 248)
INK = (74, 48, 36)


def s(v):
    """Scale a design coordinate (1024 space) to the supersampled canvas."""
    return v * SS


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def pts(points):
    return [(s(x), s(y)) for x, y in points]


def smooth_closed(points, samples=14):
    """Catmull-Rom spline through points, closed, for blobby shapes."""
    out = []
    n = len(points)
    for i in range(n):
        p0 = points[(i - 1) % n]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def smooth_open(points, samples=16):
    """Catmull-Rom spline through points, open ends duplicated."""
    ext = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(points[-1])
    return out


def thick_line(d, points, width, colour):
    """Polyline with round joints and caps (PIL lines alone are square)."""
    d.line(pts(points), fill=colour, width=int(s(width)), joint="curve")
    r = width / 2
    for x, y in (points[0], points[-1]):
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=colour)


def gradient(size, top, bottom):
    """Vertical two-stop gradient image."""
    w, h = size
    strip = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(h - 1, 1)
        strip.putpixel((0, y), tuple(
            int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return strip.resize((w, h))


def shape_fill(img, polygon, top, bottom, outline=None, outline_w=5):
    """Fill a smooth polygon with a vertical gradient, then outline it."""
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(pts(polygon), fill=255)
    img.paste(gradient(img.size, top, bottom), (0, 0), mask)
    if outline:
        d = ImageDraw.Draw(img)
        ring = polygon + [polygon[0]]
        d.line(pts(ring), fill=outline, width=int(s(outline_w)),
               joint="curve")


def soft_ellipse(img, cx, cy, rx, ry, colour, alpha, blur=18):
    """Blurred translucent ellipse: shadows, glows, flour puffs."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(
        box(cx - rx, cy - ry, cx + rx, cy + ry),
        fill=colour + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(s(blur)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer)
              .convert("RGB"), (0, 0))


def star(d, cx, cy, r, colour=GOLD):
    """Four-point sparkle, the universal sign for 'ta-da!'."""
    points = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.32
        points.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    d.polygon(pts(points), fill=colour)


def heart(d, cx, cy, r, colour):
    points = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        points.append((cx + x * r / 16, cy - y * r / 16))
    d.polygon(pts(points), fill=colour)


def speckle(d, rng, cx, cy, rx, ry, count, r_max=5, colour=FLOUR):
    """Seeded flour dust inside an ellipse."""
    for _ in range(count):
        ang = rng.uniform(0, 2 * math.pi)
        dist = math.sqrt(rng.uniform(0, 1))
        x, y = cx + rx * dist * math.cos(ang), cy + ry * dist * math.sin(ang)
        r = rng.uniform(1.2, r_max)
        d.ellipse(box(x - r, y - r * 0.7, x + r, y + r * 0.7), fill=colour)


# ---------------------------------------------------------------- scene

def draw_kitchen(img, d):
    """Quiet warm backdrop: arched window, shelf of jars, wooden counter."""
    img.paste(gradient(img.size, WALL_TOP, WALL_BOT), (0, 0))
    d = ImageDraw.Draw(img)

    # Faint wall tiles, just enough to say "kitchen".
    for x in range(0, W + 1, 128):
        d.line(pts([(x, 0), (x, 800)]), fill=(240, 214, 176),
               width=int(s(3)))
    for y in range(0, 801, 128):
        d.line(pts([(0, y), (W, y)]), fill=(240, 214, 176),
               width=int(s(3)))

    # Morning spotlight behind the hero, so the silhouette pops.
    soft_ellipse(img, 512, 430, 400, 400, (255, 248, 220), 150, blur=60)
    d = ImageDraw.Draw(img)

    # Arched window, top left, with a low sun and two birds.
    d.rounded_rectangle(box(66, 84, 292, 448), radius=s(110),
                        fill=(255, 244, 205), outline=WOOD, width=int(s(12)))
    d.ellipse(box(112, 150, 208, 246), fill=GOLD)
    d.ellipse(box(126, 164, 194, 232), fill=(255, 216, 110))
    for bx, by, bs in ((222, 168, 15), (252, 205, 11)):
        thick_line(d, smooth_open([(bx - bs, by), (bx - bs * 0.3, by - bs * 0.55),
                                   (bx, by), (bx + bs * 0.3, by - bs * 0.55),
                                   (bx + bs, by)]), 4, WOOD_DARK)
    d.line(pts([(179, 92), (179, 448)]), fill=WOOD, width=int(s(9)))
    d.line(pts([(72, 292), (286, 292)]), fill=WOOD, width=int(s(9)))
    # Little plant on the sill.
    d.polygon(pts([(128, 448), (196, 448), (186, 492), (138, 492)]),
              fill=RED)
    for ang in (-0.9, -0.45, 0, 0.45, 0.9):
        tip = (162 + 44 * math.sin(ang), 448 - 52 * math.cos(ang))
        thick_line(d, [(162, 448), tip], 7, (92, 158, 92))
        d.ellipse(box(tip[0] - 13, tip[1] - 13, tip[0] + 13, tip[1] + 13),
                  fill=(116, 184, 110))

    # Shelf, top right: three jars and a hanging whisk, kept muted.
    d.rounded_rectangle(box(706, 252, 972, 276), radius=s(10), fill=WOOD)
    d.polygon(pts([(736, 276), (762, 276), (736, 312)]), fill=WOOD_DARK)
    d.polygon(pts([(916, 276), (942, 276), (942, 312)]), fill=WOOD_DARK)
    for jx, jw, jh, fill in ((726, 62, 96, (246, 226, 190)),
                             (806, 54, 76, (238, 196, 150)),
                             (878, 66, 108, (250, 238, 214))):
        d.rounded_rectangle(box(jx, 252 - jh, jx + jw, 252), radius=s(14),
                            fill=fill, outline=WOOD_DARK, width=int(s(4)))
        d.rounded_rectangle(box(jx - 4, 252 - jh - 16, jx + jw + 4,
                                252 - jh + 4), radius=s(8), fill=TEAL)
    thick_line(d, [(838, 312), (838, 352)], 8, WOOD_DARK)
    for spread in (-26, -13, 0, 13, 26):
        thick_line(d, smooth_open([(838, 352), (838 + spread, 396),
                                   (838, 438)]), 4, (150, 150, 155))

    # Counter the robot stands on: top surface, then planked front.
    d.rectangle(box(0, 806, W, 846), fill=WOOD_LIGHT)
    d.rectangle(box(0, 846, W, W), fill=WOOD)
    d.line(pts([(0, 806), (W, 806)]), fill=WOOD_DARK, width=int(s(6)))
    for x in range(64, W, 170):
        d.line(pts([(x, 852), (x, W)]), fill=WOOD_DARK, width=int(s(4)))
    for gx, gy, gl in ((120, 900, 90), (640, 950, 120), (860, 890, 80),
                       (300, 975, 100)):
        thick_line(d, smooth_open([(gx, gy), (gx + gl / 2, gy + 7),
                                   (gx + gl, gy)]), 4, WOOD_DARK)
    return d


def draw_props(img, d, rng):
    """Counter props at the edges: tipped bowl, flour sack, rolling pin."""
    # Tipped mixing bowl, left, with a flour spill escaping.
    soft_ellipse(img, 190, 822, 130, 20, (120, 70, 40), 90, blur=10)
    d = ImageDraw.Draw(img)
    bowl = smooth_closed([(92, 742), (150, 714), (244, 720), (282, 756),
                          (252, 806), (150, 820), (104, 790)])
    shape_fill(img, bowl, TEAL_LIGHT, TEAL, TEAL_DARK, 5)
    d = ImageDraw.Draw(img)
    d.ellipse(box(112, 712, 268, 752), fill=TEAL_DARK)
    d.ellipse(box(126, 718, 254, 746), fill=FLOUR)
    speckle(d, rng, 300, 812, 90, 14, 26, 6)
    thick_line(d, [(238, 726), (306, 664)], 13, WOOD)          # spoon
    d.ellipse(box(292, 636, 332, 678), fill=WOOD_LIGHT,
               outline=WOOD_DARK, width=int(s(4)))

    # Open flour sack, right, wheat sprig on the front.
    soft_ellipse(img, 848, 824, 105, 18, (120, 70, 40), 90, blur=10)
    d = ImageDraw.Draw(img)
    sack = smooth_closed([(772, 676), (830, 656), (908, 664), (934, 716),
                          (926, 806), (790, 812), (762, 740)])
    shape_fill(img, sack, (250, 238, 214), (226, 200, 160), WOOD_DARK, 5)
    d = ImageDraw.Draw(img)
    d.ellipse(box(786, 648, 918, 692), fill=FLOUR, outline=WOOD_DARK,
              width=int(s(4)))
    d.ellipse(box(812, 636, 884, 676), fill=FLOUR)             # flour mound
    thick_line(d, [(850, 800), (850, 716)], 6, (196, 146, 62))
    for i in range(4):
        wy = 724 + i * 18
        for side in (-1, 1):
            grain = smooth_closed([(850, wy), (850 + side * 26, wy - 8),
                                   (850 + side * 30, wy + 12), (850, wy + 16)])
            d.polygon(pts(grain), fill=GOLD, outline=CRUST_LINE)
    speckle(d, rng, 848, 818, 110, 12, 22, 6)

    # Rolling pin resting on the counter at the far left, flour-dusted.
    thick_line(d, [(66, 796), (250, 782)], 26, WOOD_LIGHT)
    thick_line(d, [(30, 800), (72, 796)], 13, WOOD_DARK)
    thick_line(d, [(244, 783), (288, 779)], 13, WOOD_DARK)
    speckle(d, rng, 158, 788, 85, 11, 24, 5)
    return d


def draw_robot(img, d, rng):
    """The tiny baker, leaning back under its loaf, one foot lifting."""
    # Ground shadow and flour footprints trailing in from the left.
    soft_ellipse(img, 520, 830, 215, 30, (110, 62, 34), 120, blur=14)
    d = ImageDraw.Draw(img)
    for fx, fy, flip in ((330, 826, 1), (386, 838, -1)):
        d.ellipse(box(fx - 20, fy - 10, fx + 20, fy + 10), fill=(255, 250, 238))
        for toe in range(3):
            tx = fx + flip * (14 + toe * 2)
            ty = fy - 14 + toe * 12
            d.ellipse(box(tx - 6, ty - 6, tx + 6, ty + 6),
                      fill=(255, 250, 238))

    # Legs: left planted, right kicked up by the effort of the lift.
    thick_line(d, [(462, 742), (452, 800)], 34, TEAL_DARK)
    thick_line(d, smooth_open([(578, 742), (626, 776), (664, 758)]), 34,
               TEAL_DARK)
    # Planted shoe and lifted shoe (sole showing, toes wiggling).
    d.ellipse(box(398, 788, 512, 838), fill=RED, outline=RED_DARK,
              width=int(s(5)))
    d.ellipse(box(414, 796, 478, 818), fill=(238, 110, 100))
    lifted = smooth_closed([(646, 724), (712, 706), (742, 736), (716, 776),
                            (656, 778), (636, 752)])
    d.polygon(pts(lifted), fill=RED, outline=RED_DARK)
    d.ellipse(box(664, 722, 716, 760), fill=(250, 214, 196))
    for tx, ty in ((676, 716), (696, 712), (714, 718)):
        d.ellipse(box(tx - 9, ty - 9, tx + 9, ty + 9), fill=(250, 214, 196),
                  outline=RED_DARK, width=int(s(3)))

    # Body: round enamel belly, tipped a few degrees against the load.
    body = smooth_closed([(512, 520), (622, 548), (652, 648), (612, 756),
                          (512, 782), (408, 756), (368, 648), (400, 548)])
    shape_fill(img, body, ENAMEL, ENAMEL_SHADE, TEAL_DARK, 6)
    d = ImageDraw.Draw(img)

    # Apron with red trim, a pocket, and one proud flour handprint.
    apron = smooth_closed([(436, 596), (590, 596), (612, 700), (566, 766),
                           (456, 766), (412, 700)])
    d.polygon(pts(apron), fill=FLOUR, outline=(214, 196, 170))
    thick_line(d, smooth_open([(436, 596), (512, 618), (590, 596)]), 9, RED)
    d.rounded_rectangle(box(478, 692, 548, 748), radius=s(12),
                        outline=RED, width=int(s(5)))
    heart(d, 513, 714, 15, RED)
    d.ellipse(box(446, 636, 486, 676), fill=(238, 226, 204))   # handprint
    for fx, fy in ((446, 626), (460, 618), (474, 620), (486, 630)):
        d.ellipse(box(fx - 7, fy - 11, fx + 7, fy + 11),
                  fill=(238, 226, 204))

    # Chest light: a little heart that glows when the bread is good.
    soft_ellipse(img, 512, 574, 40, 30, (255, 170, 150), 120, blur=14)
    d = ImageDraw.Draw(img)
    heart(d, 512, 574, 20, RED)
    d.ellipse(box(499, 560, 511, 570), fill=(255, 190, 180))

    # Arms reaching up and out to the loaf, elbows bent with strain.
    thick_line(d, smooth_open([(404, 586), (316, 506), (296, 424)]), 40, TEAL)
    thick_line(d, smooth_open([(620, 586), (712, 540), (726, 486)]), 40, TEAL)
    for jx, jy in ((316, 506), (712, 540)):                    # elbow joints
        d.ellipse(box(jx - 27, jy - 27, jx + 27, jy + 27), fill=TEAL_DARK)
        d.ellipse(box(jx - 11, jy - 11, jx + 11, jy + 11), fill=TEAL_LIGHT)

    # Head: big, round, flour-dusted, ears like oven dials.
    for ex in (356, 668):
        d.ellipse(box(ex - 34, 420, ex + 34, 488), fill=TEAL,
                  outline=TEAL_DARK, width=int(s(5)))
        d.ellipse(box(ex - 15, 439, ex + 15, 469), fill=GOLD)
        thick_line(d, [(ex, 454), (ex + 10, 442)], 6, TEAL_DARK)
    head = smooth_closed([(512, 330), (626, 360), (652, 452), (600, 540),
                          (512, 560), (424, 540), (372, 452), (398, 360)])
    shape_fill(img, head, ENAMEL, ENAMEL_SHADE, TEAL_DARK, 6)
    d = ImageDraw.Draw(img)

    # Face screen with huge eyes gazing up at the loaf in adoration.
    face = smooth_closed([(512, 368), (604, 392), (618, 458), (576, 522),
                          (512, 534), (448, 522), (406, 458), (420, 392)])
    d.polygon(pts(face), fill=FACE)
    for ex in (466, 558):
        d.ellipse(box(ex - 34, 404, ex + 34, 478), fill=FLOUR)
        d.ellipse(box(ex - 19, 398, ex + 19, 440), fill=(20, 30, 40))
        d.ellipse(box(ex - 13, 402, ex + 3, 420), fill=FLOUR)
        d.ellipse(box(ex + 6, 424, ex + 15, 434), fill=FLOUR)
        # Raised, earnest brows.
        thick_line(d, smooth_open([(ex - 30, 396), (ex, 384),
                                   (ex + 30, 396)]), 8, TEAL_LIGHT)
    # Open, delighted smile with a tiny tongue.
    d.pieslice(box(478, 462, 546, 528), start=15, end=165, fill=(120, 44, 44))
    d.pieslice(box(494, 486, 530, 524), start=20, end=160, fill=PINK)
    thick_line(d, smooth_open([(478, 486), (512, 502), (546, 486)]), 7,
               FLOUR)
    for cx in (430, 594):                                      # rosy cheeks
        soft_ellipse(img, cx, 486, 30, 18, PINK, 170, blur=8)
    d = ImageDraw.Draw(img)

    # Flour everywhere: a white swoop of "hair", a blob on one cheek,
    # dust across the shoulders.  This robot has been baking all morning.
    hair = smooth_closed([(414, 372), (470, 332), (548, 336), (606, 374),
                          (560, 386), (512, 366), (462, 388), (428, 392)])
    d.polygon(pts(hair), fill=FLOUR)
    d.ellipse(box(580, 470, 622, 506), fill=FLOUR)
    speckle(d, rng, 512, 380, 120, 42, 46, 6)
    speckle(d, rng, 512, 610, 130, 90, 40, 5)
    speckle(d, rng, 330, 470, 34, 80, 20, 5)
    speckle(d, rng, 704, 500, 34, 70, 20, 5)

    # One flying sweat drop: this lift is taking everything it has.
    drop = smooth_closed([(330, 392), (352, 428), (344, 458), (316, 458),
                          (308, 428)])
    d.polygon(pts(drop), fill=(140, 205, 235), outline=TEAL_DARK)
    d.ellipse(box(322, 430, 334, 448), fill=(220, 245, 255))
    return d


def draw_mitt(d, cx, cy, flip):
    """Red gingham oven mitt gripping the loaf from underneath."""
    mitt = smooth_closed([(cx - 52, cy + 34), (cx - 58, cy - 26),
                          (cx - 18, cy - 56), (cx + 34, cy - 48),
                          (cx + 56, cy + 2), (cx + 38, cy + 44),
                          (cx - 8, cy + 54)])
    d.polygon(pts(mitt), fill=RED, outline=RED_DARK)
    # Gingham checks, clipped by redrawing the outline on top.
    for off in range(-48, 56, 24):
        thick_line(d, [(cx + off, cy - 50), (cx + off, cy + 50)], 7,
                   (238, 120, 112))
        thick_line(d, [(cx - 54, cy + off), (cx + 54, cy + off)], 7,
                   (238, 120, 112))
    d.line(pts(mitt + [mitt[0]]), fill=RED_DARK, width=int(s(6)),
           joint="curve")
    # Thumb blob on the inner side, and a cream cuff.
    tx = cx + flip * 52
    d.ellipse(box(tx - 24, cy - 34, tx + 24, cy + 22), fill=RED,
               outline=RED_DARK, width=int(s(5)))
    d.rounded_rectangle(box(cx - 44, cy + 34, cx + 44, cy + 66), radius=s(12),
                        fill=CREAM, outline=RED_DARK, width=int(s(5)))


def draw_loaf(img, d, rng):
    """The masterpiece: huge, golden, and hilariously lopsided.

    The left dome balloons up proudly while the right side droops down
    like it is melting with embarrassment.  That single silhouette is
    the joke, so it is drawn bigger than the robot holding it.
    """
    loaf = smooth_closed([
        (286, 330), (240, 244), (268, 150), (356, 82), (478, 62),
        (592, 84), (688, 138), (766, 224), (806, 322), (772, 414),
        (684, 448), (584, 404), (478, 388), (382, 366), (314, 362),
    ])
    shape_fill(img, loaf, CRUST_TOP, CRUST_BOT, CRUST_LINE, 7)
    d = ImageDraw.Draw(img)

    # A runaway bubble bump on the droopy side.
    d.ellipse(box(688, 122, 758, 192), fill=CRUST_TOP, outline=CRUST_LINE,
              width=int(s(6)))
    d.ellipse(box(706, 138, 738, 168), fill=(246, 196, 116))

    # Pale scoring slashes opening across the proud dome.
    for sx, sy, sl in ((356, 196, 120), (410, 146, 132), (486, 118, 118)):
        slash = smooth_closed([(sx, sy), (sx + sl * 0.5, sy - 26),
                               (sx + sl, sy - 6), (sx + sl * 0.5, sy + 16)])
        d.polygon(pts(slash), fill=CRUMB, outline=CRUST_LINE)
        thick_line(d, smooth_open([(sx + 14, sy - 2),
                                   (sx + sl * 0.5, sy - 12),
                                   (sx + sl - 14, sy - 4)]), 5, CRUST_LINE)

    # A crack and a sheepish drip on the drooping side.
    thick_line(d, smooth_open([(740, 292), (764, 334), (748, 374)]), 6,
               CRUST_LINE)
    drip = smooth_closed([(748, 410), (774, 408), (770, 462), (756, 482),
                          (742, 456)])
    d.polygon(pts(drip), fill=CRUST_TOP, outline=CRUST_LINE)

    # Flour dusting settled on top, heavier where the robot patted it.
    speckle(d, rng, 470, 130, 190, 52, 70, 7)
    speckle(d, rng, 660, 190, 110, 60, 36, 6)
    soft_ellipse(img, 430, 128, 120, 34, FLOUR, 110, blur=16)
    d = ImageDraw.Draw(img)

    # Warm sheen along the dome so the crust reads baked, not flat.
    thick_line(d, smooth_open([(316, 210), (392, 128), (512, 102)]), 16,
               (250, 206, 130))
    return d


def draw_finish(img, d, rng):
    """Steam hearts, sparkles, flour puffs: the presentation moment."""
    # Steam curls rising off the loaf, one of them a heart.
    for sx, phase in ((392, 0), (548, 2), (688, 4)):
        curl = [(sx + 26 * math.sin(phase + t * 2.4), 84 - t * 62)
                for t in (i / 12 for i in range(13))]
        thick_line(d, smooth_open(curl), 11, (255, 252, 244))
    heart(d, 548, 30, 20, (255, 252, 244))

    # Ta-da sparkles around the loaf, none over the robot's face.
    for sx, sy, sr in ((196, 150, 30), (852, 132, 34), (884, 300, 24),
                       (150, 330, 22), (790, 470, 20), (232, 486, 18)):
        star(d, sx, sy, sr)

    # Flour puffs bursting from under the loaf where the mitts grip.
    for px, py in ((252, 404), (782, 500)):
        for ox, oy, pr in ((-26, 4, 19), (0, -9, 25), (27, 6, 18),
                           (-6, 16, 16)):
            d.ellipse(box(px + ox - pr, py + oy - pr * 0.75,
                          px + ox + pr, py + oy + pr * 0.75), fill=FLOUR)
    speckle(d, rng, 512, 420, 330, 60, 44, 5)

    # Gentle vignette to close the frame like a storybook plate.
    vignette = Image.new("L", img.size, 0)
    ImageDraw.Draw(vignette).ellipse(
        box(-180, -180, W + 180, W + 180), fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(s(90)))
    dark = Image.new("RGB", img.size, (122, 74, 44))
    img.paste(Image.composite(img, dark, vignette), (0, 0))
    return ImageDraw.Draw(img)


def main():
    rng = random.Random(20261217)
    img = Image.new("RGB", (s(W), s(W)), CREAM)
    d = draw_kitchen(img, None)
    d = draw_props(img, d, rng)
    d = draw_robot(img, d, rng)
    # Mitts first, then the loaf settles into them, thumbs re-gripping
    # over the crust so the hold reads clearly.
    draw_mitt(d, 296, 398, flip=1)
    draw_mitt(d, 726, 472, flip=-1)
    d = draw_loaf(img, d, rng)
    for tx, ty in ((352, 384), (668, 458)):
        d.ellipse(box(tx - 26, ty - 30, tx + 26, ty + 26), fill=RED,
                  outline=RED_DARK, width=int(s(5)))
        speckle(d, rng, tx, ty, 20, 20, 8, 4)
    # A tiny triumph flag planted in the proud dome, because of course.
    thick_line(d, [(404, 96), (392, 34)], 7, WOOD_DARK)
    flag = smooth_closed([(392, 34), (452, 44), (430, 62), (454, 78),
                          (394, 76)])
    d.polygon(pts(flag), fill=RED, outline=RED_DARK)
    heart(d, 416, 56, 11, FLOUR)
    d = draw_finish(img, d, rng)

    img = img.resize((W, W), Image.LANCZOS)
    parent = os.path.dirname(os.path.abspath(OUT))
    os.makedirs(parent, exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    print(f"wrote {OUT}: {img.size[0]}x{img.size[1]}, "
          f"{os.path.getsize(OUT)} bytes")


if __name__ == "__main__":
    main()
