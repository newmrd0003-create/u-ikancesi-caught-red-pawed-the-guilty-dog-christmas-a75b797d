#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty dog in the wreckage of Christmas.

Pure-stdlib procedural illustration. Renders a 1024x1024 PNG to
/output/entry.png (override with ENTRY_OUTPUT). No third-party deps:
shapes are rasterised by hand at 2x and box-downscaled for smooth edges,
then encoded as PNG with zlib/struct.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def put(x, y, col):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = col


def blend(x, y, col, a):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i] = int(buf[i] * (1 - a) + col[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + col[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + col[2] * a)


def rect(x0, y0, x1, y1, col, a=1.0):
    x0, y0, x1, y1 = int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS)
    for y in range(max(0, y0), min(CH, y1)):
        base = y * CW * 3
        if a >= 1.0:
            row = bytes(col) * (min(CW, x1) - max(0, x0))
            s = base + max(0, x0) * 3
            buf[s:s + len(row)] = row
        else:
            for x in range(max(0, x0), min(CW, x1)):
                blend(x, y, col, a)


def ellipse(cx, cy, rx, ry, col, rot=0.0, a=1.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    r = max(rx, ry) + 2
    cs, sn = math.cos(rot), math.sin(rot)
    for y in range(int(cy - r), int(cy + r) + 1):
        if y < 0 or y >= CH:
            continue
        dy = y - cy
        for x in range(int(cx - r), int(cx + r) + 1):
            if x < 0 or x >= CW:
                continue
            dx = x - cx
            u = (dx * cs + dy * sn) / rx
            v = (-dx * sn + dy * cs) / ry
            if u * u + v * v <= 1.0:
                if a >= 1.0:
                    put(x, y, col)
                else:
                    blend(x, y, col, a)


def poly(points, col, a=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(CH, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(CW, int(nodes[i + 1]) + 1)):
                if a >= 1.0:
                    put(x, y, col)
                else:
                    blend(x, y, col, a)


def line(x1, y1, x2, y2, width, col, a=1.0):
    x1, y1, x2, y2, w = x1 * SS, y1 * SS, x2 * SS, y2 * SS, width * SS / 2
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1
    for y in range(int(min(y1, y2) - w - 1), int(max(y1, y2) + w) + 2):
        if y < 0 or y >= CH:
            continue
        for x in range(int(min(x1, x2) - w - 1), int(max(x1, x2) + w) + 2):
            if x < 0 or x >= CW:
                continue
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
            px, py = x1 + t * dx, y1 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= w * w:
                if a >= 1.0:
                    put(x, y, col)
                else:
                    blend(x, y, col, a)


def curve(points, width, col, a=1.0):
    """Smooth polyline through points (Catmull-Rom-ish sampling)."""
    pts = points
    for i in range(len(pts) - 1):
        p0 = pts[max(0, i - 1)]; p1 = pts[i]; p2 = pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        prev = None
        for s in range(21):
            t = s / 20
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            if prev:
                line(prev[0], prev[1], x, y, width, col, a)
            prev = (x, y)


def star(cx, cy, r_out, r_in, col, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, col)


def paw(cx, cy, s, col, rot=0.0, a=0.55):
    cs, sn = math.cos(rot), math.sin(rot)

    def tr(dx, dy):
        return cx + dx * cs - dy * sn, cy + dx * sn + dy * cs
    x, y = tr(0, 6 * s)
    ellipse(x, y, 13 * s, 10 * s, col, rot, a)
    for dx, dy in [(-15, -6), (-5, -12), (5, -12), (15, -6)]:
        x, y = tr(dx * s, dy * s)
        ellipse(x, y, 5.5 * s, 7 * s, col, rot, a)


# ---------------- palette ----------------
WALL_TOP, WALL_BOT = C("#7a2e35"), C("#5d2129")
FLOOR, FLOOR_D = C("#8a5a33"), C("#6f4525")
RUG, RUG_IN = C("#a32733"), C("#c13a44")
GREEN, GREEN_D, GREEN_L = C("#1f6b3a"), C("#14512a"), C("#2e8b4c")
GOLD, RED, CREAM = C("#f2b63c"), C("#d62f3b"), C("#fdf3df")
DOG, DOG_D, DOG_L = C("#d99a55"), C("#a96a32"), C("#f4cf9a")
DARK = C("#2b1a12")


def scene():
    # wall gradient
    for y in range(700 * SS):
        t = y / (700 * SS)
        col = tuple(int(WALL_TOP[i] * (1 - t) + WALL_BOT[i] * t) for i in range(3))
        s = y * CW * 3
        buf[s:s + CW * 3] = bytes(col) * CW
    # subtle wallpaper dots
    for gy in range(40, 680, 64):
        for gx in range(32 + (gy // 64 % 2) * 32, 1024, 64):
            ellipse(gx, gy, 3, 3, C("#8c3d45"), a=0.6)
    # floor
    rect(0, 700, 1024, 1024, FLOOR)
    for i, y in enumerate(range(724, 1024, 44)):
        rect(0, y, 1024, y + 4, FLOOR_D)
    for x in range(-200, 1200, 170):
        line(x, 700, x - 90, 1024, 4, FLOOR_D, a=0.7)
    rect(0, 688, 1024, 704, C("#4a1a20"))  # skirting
    # rug
    ellipse(540, 905, 430, 118, RUG)
    ellipse(540, 905, 385, 96, RUG_IN)
    ellipse(540, 905, 330, 74, RUG)

    # window (right) with night snow
    rect(782, 92, 972, 392, C("#3d2a1c"))
    rect(796, 106, 958, 378, C("#16283f"))
    ellipse(905, 168, 30, 30, C("#f6e7bd"))
    ellipse(893, 160, 26, 26, C("#16283f"))
    import random
    rng = random.Random(7)
    for _ in range(70):
        ellipse(rng.uniform(800, 955), rng.uniform(110, 375),
                rng.uniform(1.5, 3.5), rng.uniform(1.5, 3.5), C("#ffffff"), a=0.9)
    poly([(796, 378), (850, 320), (905, 356), (958, 316), (958, 378)], C("#dfeaf2"))
    rect(870, 106, 884, 378, C("#3d2a1c"))
    rect(796, 232, 958, 246, C("#3d2a1c"))
    # garland over window
    curve([(770, 84), (830, 122), (880, 96), (930, 122), (984, 84)], 13, GREEN_D)
    for gx, gy in [(800, 104), (855, 108), (905, 104), (955, 104)]:
        ellipse(gx, gy, 7, 7, RED)

    # stockings (left wall) — one fallen
    line(70, 150, 330, 150, 6, GOLD)
    for sx, col in [(105, RED), (185, GREEN), (265, C("#2c5f9e"))]:
        poly([(sx, 152), (sx + 44, 152), (sx + 44, 232), (sx + 66, 252),
              (sx + 60, 282), (sx + 22, 282), (sx, 258)], col)
        rect(sx - 3, 146, sx + 47, 172, CREAM)
    ellipse(360, 742, 52, 16, RED, rot=0.25)       # fallen stocking
    ellipse(322, 730, 18, 13, CREAM, rot=0.25)

    # ---- fallen Christmas tree (diagonal, tip at lower-left) ----
    # shadow
    ellipse(330, 838, 330, 52, C("#000000"), a=0.22)
    # trunk
    line(540, 575, 712, 700, 36, C("#5a3a20"))
    # tree stand tipped over
    poly([(690, 668), (782, 736), (750, 776), (664, 714)], C("#7a2430"))
    line(712, 700, 756, 760, 16, C("#5d1a24"))
    # layered foliage along the diagonal axis (from base 585,585 to tip 120,800)
    layers = [(540, 600, 200), (455, 645, 182), (378, 685, 158),
              (308, 720, 130), (242, 752, 102), (186, 778, 74), (140, 798, 46)]
    for i, (cx, cy, r) in enumerate(layers):
        ellipse(cx, cy, r, r * 0.62, GREEN_D if i % 2 else GREEN, rot=0.42)
    for i, (cx, cy, r) in enumerate(layers):
        ellipse(cx - r * 0.18, cy - r * 0.22, r * 0.62, r * 0.36,
                GREEN_L if i % 2 else GREEN, rot=0.42, a=0.85)
    # needle strokes
    rng = random.Random(11)
    for cx, cy, r in layers:
        for _ in range(26):
            a = rng.uniform(0, 6.28); d = rng.uniform(0.3, 0.95)
            x = cx + math.cos(a) * r * d; y = cy + math.sin(a) * r * 0.6 * d
            line(x, y, x + rng.uniform(-16, 16), y + rng.uniform(6, 18), 3,
                 GREEN_L if rng.random() < 0.5 else GREEN_D, a=0.8)
    # tinsel + lights still on the tree
    curve([(560, 500), (470, 600), (400, 580), (320, 680), (250, 680), (180, 770)],
          7, GOLD, a=0.95)
    curve([(620, 600), (520, 680), (430, 660), (350, 750), (270, 760)],
          7, C("#e8e8f0"), a=0.9)
    light_cols = [RED, GOLD, C("#3fa7e0"), C("#ff7ab0"), C("#7be07b")]
    rng = random.Random(23)
    for cx, cy, r in layers:
        for _ in range(7):
            a = rng.uniform(0, 6.28); d = rng.uniform(0.25, 0.9)
            x = cx + math.cos(a) * r * d; y = cy + math.sin(a) * r * 0.6 * d
            col = light_cols[rng.randrange(len(light_cols))]
            ellipse(x, y, 11, 11, col, a=0.35)
            ellipse(x, y, 6, 6, col)
            ellipse(x - 2, y - 2, 2, 2, C("#ffffff"))
    # ornaments still hanging on
    for x, y, col in [(520, 560, RED), (440, 640, GOLD), (360, 650, C("#3fa7e0")),
                      (300, 730, RED), (470, 720, C("#ff7ab0")), (215, 760, GOLD)]:
        ellipse(x, y, 17, 17, col)
        ellipse(x - 6, y - 6, 5, 5, C("#ffffff"), a=0.85)
        rect(x - 5, y - 22, x + 5, y - 14, GOLD)
    # star, knocked to the floor at the tip
    star(105, 838, 44, 19, GOLD, rot=0.5)
    star(105, 838, 30, 13, C("#ffd873"), rot=0.5)

    # scattered / broken ornaments + gift wreckage
    for x, y, col in [(700, 872, C("#3fa7e0")), (180, 918, RED), (905, 820, GOLD),
                      (640, 940, C("#ff7ab0")), (430, 930, C("#7be07b"))]:
        ellipse(x, y + 14, 20, 6, C("#000000"), a=0.2)
        ellipse(x, y, 18, 18, col)
        ellipse(x - 6, y - 6, 5, 5, C("#ffffff"), a=0.85)
    # crushed gift boxes
    poly([(812, 760), (896, 742), (904, 806), (820, 826)], C("#2c5f9e"))
    poly([(812, 760), (896, 742), (900, 766), (816, 784)], C("#3d78bd"))
    line(858, 750, 864, 818, 10, GOLD)
    poly([(76, 700), (144, 688), (150, 744), (82, 756)], C("#7a3a8c"))
    line(112, 692, 116, 750, 8, C("#ff7ab0"))
    curve([(820, 830), (880, 862), (940, 838), (975, 880)], 6, GOLD)  # loose ribbon
    curve([(150, 700), (210, 730), (260, 712)], 6, RED)

    # paw-print trail of evidence across the floor
    for x, y, s, r in [(905, 940, 1.15, -0.5), (838, 905, 1.15, -0.35),
                       (778, 945, 1.15, -0.55), (712, 910, 1.1, -0.4)]:
        paw(x, y, s, C("#4a2c14"), rot=r, a=0.5)

    # ================= THE GUILTY DOG =================
    ellipse(600, 892, 185, 40, C("#000000"), a=0.25)          # shadow
    # tail, tucked low and thumping guiltily
    curve([(715, 845), (795, 868), (838, 850)], 32, DOG_D)
    ellipse(840, 848, 22, 16, DOG_L, rot=-0.4)
    # haunches + body (sitting, hunched)
    ellipse(492, 812, 88, 96, DOG, rot=0.25)
    ellipse(706, 812, 88, 96, DOG, rot=-0.25)
    ellipse(600, 740, 150, 168, DOG)
    ellipse(600, 776, 96, 118, DOG_L)                          # belly
    # hind paws splayed
    ellipse(452, 892, 56, 26, DOG_L, rot=0.15)
    ellipse(748, 892, 56, 26, DOG_L, rot=-0.15)
    for tx in (428, 452, 476):
        line(tx, 876, tx, 896, 4, DOG_D)
    for tx in (724, 748, 772):
        line(tx, 876, tx, 896, 4, DOG_D)
    # front legs: left planted, right paw raised mid-"wasn't me"
    line(528, 770, 516, 884, 46, DOG)
    ellipse(514, 892, 36, 22, DOG_L)
    for tx in (496, 514, 532):
        line(tx, 880, tx, 898, 4, DOG_D)
    line(668, 730, 742, 676, 56, DOG_D)                        # raised leg outline
    line(668, 730, 742, 676, 44, DOG)                          # raised leg
    ellipse(756, 660, 40, 34, DOG_L, rot=-0.5)                 # raised paw
    for dx, dy in [(-22, -18), (-6, -26), (12, -24), (26, -12)]:
        ellipse(756 + dx, 660 + dy, 10, 13, DOG_L, rot=dx / 40)
        ellipse(756 + dx, 652 + dy, 5, 7, C("#e8a0a8"), rot=dx / 40)  # toe beans
    ellipse(756, 668, 15, 11, C("#e8a0a8"))                    # main pad
    # broken red ornament right under the planted paw
    for pts in [[(452, 916), (492, 902), (486, 928)],
                [(492, 902), (528, 914), (500, 932)],
                [(466, 932), (500, 932), (484, 946)],
                [(528, 914), (552, 930), (516, 938)]]:
        poly(pts, RED)
        poly([(pts[0][0] + 6, pts[0][1] + 4), (pts[1][0] - 8, pts[1][1] + 6),
              (pts[2][0], pts[2][1] - 4)], C("#ff6b74"))
    ellipse(500, 916, 7, 5, C("#ffffff"), a=0.8)

    # collar + bell
    curve([(505, 612), (600, 652), (695, 612)], 30, RED)
    ellipse(600, 652, 21, 21, GOLD)
    ellipse(593, 645, 6, 6, C("#ffffff"), a=0.8)
    line(586, 660, 614, 660, 4, C("#b57f1e"))

    # ears: long, droopy, flat against the head (maximum guilt)
    ellipse(466, 470, 52, 128, DOG_D, rot=0.22)
    ellipse(734, 470, 52, 128, DOG_D, rot=-0.22)
    ellipse(476, 486, 30, 96, C("#8a5226"), rot=0.22)
    ellipse(724, 486, 30, 96, C("#8a5226"), rot=-0.22)
    # head, slightly bowed
    ellipse(600, 470, 152, 140, DOG)
    ellipse(600, 408, 118, 74, DOG)                            # forehead dome
    # forehead worry wrinkles
    curve([(545, 392), (600, 380), (655, 392)], 5, DOG_D, a=0.75)
    curve([(560, 414), (600, 405), (640, 414)], 5, DOG_D, a=0.6)
    # muzzle
    ellipse(600, 548, 86, 62, DOG_L)
    ellipse(600, 516, 34, 24, DARK)                            # nose
    ellipse(588, 507, 10, 6, C("#ffffff"), a=0.75)
    line(600, 538, 600, 562, 5, DOG_D)
    curve([(600, 562), (572, 578), (548, 570)], 5, DOG_D)      # wobbly guilty mouth
    curve([(600, 562), (628, 578), (652, 570)], 5, DOG_D)
    # one tiny tooth of innocence
    poly([(584, 570), (598, 572), (591, 588)], C("#ffffff"))
    # cheek blush of shame
    ellipse(486, 540, 26, 15, C("#e88a6a"), a=0.55)
    ellipse(714, 540, 26, 15, C("#e88a6a"), a=0.55)

    # THE EYES: huge, watery, side-eyeing the wreckage (to his left)
    for ex in (528, 672):
        ellipse(ex, 462, 40, 44, C("#ffffff"))
        ellipse(ex - 17, 470, 19, 22, C("#4a2c14"))           # iris shoved sideways
        ellipse(ex - 17, 470, 10, 12, DARK)
        ellipse(ex - 24, 460, 6, 6, C("#ffffff"))
        ellipse(ex - 11, 479, 3.5, 3.5, C("#ffffff"), a=0.9)
        # heavy guilty eyelid drooping from above
        poly([(ex - 42, 448), (ex + 42, 438), (ex + 40, 420), (ex - 40, 424)], DOG)
        curve([(ex - 42, 448), (ex, 438), (ex + 42, 440)], 6, DOG_D)
    # raised, slanted worry brows
    curve([(486, 414), (528, 396), (568, 386)], 11, DOG_D)
    curve([(632, 386), (672, 396), (714, 414)], 11, DOG_D)
    # sweat drop of panic
    poly([(742, 398), (724, 438), (760, 438)], C("#7fc4e8"))
    ellipse(742, 438, 18, 15, C("#7fc4e8"))
    ellipse(735, 432, 5, 7, C("#ffffff"), a=0.85)

    # Santa hat, knocked sideways by the crime
    poly([(520, 372), (640, 300), (742, 348), (700, 398), (560, 410)], RED)
    curve([(640, 300), (740, 300), (786, 356)], 44, RED)
    ellipse(792, 366, 30, 30, CREAM)                           # pom-pom
    ellipse(560, 392, 102, 28, CREAM, rot=0.10)                # brim
    for hx in range(478, 650, 34):
        ellipse(hx, 392 + int((hx - 560) * 0.10), 19, 16, C("#ffffff"), a=0.7)

    # a strand of tinsel draped over one ear — further evidence
    curve([(452, 380), (430, 470), (458, 560), (440, 630)], 7, GOLD)
    ellipse(440, 638, 10, 10, RED)
    ellipse(437, 635, 3, 3, C("#ffffff"))

    # vignette
    for y in range(CH):
        for x in (0, CW - 1):
            pass
    cx, cy, maxd = CW / 2, CH / 2, math.hypot(CW / 2, CH / 2)
    for y in range(0, CH, 2):
        for x in range(0, CW, 2):
            d = math.hypot(x - cx, y - cy) / maxd
            if d > 0.72:
                a = (d - 0.72) * 0.55
                blend(x, y, (0, 0, 0), a)
                blend(x + 1, y, (0, 0, 0), a)
                blend(x, y + 1, (0, 0, 0), a)
                blend(x + 1, y + 1, (0, 0, 0), a)


def write_png(path):
    # box downscale SSxSS -> 1024x1024
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    scene()
    out = os.environ.get("ENTRY_OUTPUT")
    if not out:
        out = "/output/entry.png" if os.path.isdir("/output") else "output/entry.png"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    size = write_png(out)
    print(f"wrote {out} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
