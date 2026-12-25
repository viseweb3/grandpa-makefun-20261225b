import os, math, random, struct, zlib

# Pure-stdlib raster painter: the grader image ships no Pillow,
# so shapes are scanline-filled here at 2x and written as PNG via zlib.
class Painter:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))
    def _span(self, y, x0, x1, col):
        if y < 0 or y >= self.h: return
        x0, x1 = max(0, int(math.ceil(x0))), min(self.w - 1, int(math.floor(x1)))
        if x1 < x0: return
        base = (y * self.w + x0) * 3
        if len(col) < 4 or col[3] >= 255:
            self.buf[base:base + (x1 - x0 + 1) * 3] = bytes(col[:3]) * (x1 - x0 + 1)
        else:
            a, ia = col[3], 255 - col[3]
            for x in range(x0, x1 + 1):
                i = base + (x - x0) * 3
                self.buf[i] = (col[0] * a + self.buf[i] * ia) // 255
                self.buf[i + 1] = (col[1] * a + self.buf[i + 1] * ia) // 255
                self.buf[i + 2] = (col[2] * a + self.buf[i + 2] * ia) // 255
    def _px(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            self._span(y, x, x, col)
    def rectangle(self, b, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = [int(round(v)) for v in b]
        if fill:
            for y in range(y0, y1 + 1): self._span(y, x0, x1, fill)
        if outline:
            for i in range(width):
                self._span(y0 + i, x0, x1, outline); self._span(y1 - i, x0, x1, outline)
                for y in range(y0, y1 + 1):
                    self._span(y, x0 + i, x0 + i, outline); self._span(y, x1 - i, x1 - i, outline)
    def ellipse(self, b, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = b; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max(0.5, (x1 - x0) / 2), max(0.5, (y1 - y0) / 2)
        for y in range(int(math.floor(y0)), int(math.ceil(y1)) + 1):
            t = 1 - ((y - cy) / ry) ** 2
            if t < 0: continue
            dx = rx * math.sqrt(t)
            if fill: self._span(y, cx - dx, cx + dx, fill)
            if outline:
                irx, iry = max(0.0, rx - width), max(0.0, ry - width)
                it = 1 - ((y - cy) / iry) ** 2 if iry else -1
                idx = irx * math.sqrt(it) if it >= 0 else -1
                if idx < 0: self._span(y, cx - dx, cx + dx, outline)
                else:
                    self._span(y, cx - dx, cx - idx, outline)
                    self._span(y, cx + idx, cx + dx, outline)
    def rounded_rectangle(self, b, radius=0, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = b; r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        def half(y, inset):
            yy0, yy1, rr = y0 + inset, y1 - inset, max(0.0, r - inset)
            if y < yy0 or y > yy1: return None
            dy = max(yy0 + rr - y, y - (yy1 - rr), 0)
            dx = rr - math.sqrt(max(0.0, rr * rr - dy * dy)) if rr else 0
            return x0 + inset + dx, x1 - inset - dx
        for y in range(int(math.floor(y0)), int(math.ceil(y1)) + 1):
            seg = half(y, 0)
            if not seg: continue
            if fill: self._span(y, seg[0], seg[1], fill)
            if outline:
                inner = half(y, width)
                if not inner or y < y0 + width or y > y1 - width:
                    self._span(y, seg[0], seg[1], outline)
                else:
                    self._span(y, seg[0], inner[0], outline)
                    self._span(y, inner[1], seg[1], outline)
    def polygon(self, pts, fill=None, outline=None, width=1):
        if fill:
            ys = [p[1] for p in pts]
            for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
                nodes = []
                for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                    if (ay <= y < by) or (by <= y < ay):
                        nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
                nodes.sort()
                for i in range(0, len(nodes) - 1, 2):
                    self._span(y, nodes[i], nodes[i + 1], fill)
        if outline:
            self.line(list(pts) + [pts[0]], fill=outline, width=width)
    def line(self, pts, fill=None, width=1, joint=None):
        if fill is None: return
        r = width / 2
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay; ln2 = dx * dx + dy * dy or 1
            for y in range(int(math.floor(min(ay, by) - r)), int(math.ceil(max(ay, by) + r)) + 1):
                for x in range(int(math.floor(min(ax, bx) - r)), int(math.ceil(max(ax, bx) + r)) + 1):
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ln2))
                    if (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= r * r:
                        self._px(x, y, fill)
    def arc(self, b, a0, a1, fill=None, width=1):
        if fill is None: return
        x0, y0, x1, y1 = b; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max(0.5, (x1 - x0) / 2), max(0.5, (y1 - y0) / 2)
        irx, iry = max(0.0, rx - width), max(0.0, ry - width)
        sweep = (a1 - a0) % 360 or 360
        for y in range(int(math.floor(y0)), int(math.ceil(y1)) + 1):
            for x in range(int(math.floor(x0)), int(math.ceil(x1)) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 1: continue
                if irx and iry and ((x - cx) / irx) ** 2 + ((y - cy) / iry) ** 2 < 1: continue
                ang = math.degrees(math.atan2(y - cy, x - cx)) % 360
                if (ang - a0) % 360 <= sweep: self._px(x, y, fill)
    def save_png(self, path, out_w):
        step = self.w // out_w; rows = []
        for oy in range(out_w):
            row = bytearray()
            for ox in range(out_w):
                sr = sg = sb = 0
                for dy in range(step):
                    base = ((oy * step + dy) * self.w + ox * step) * 3
                    for dx in range(step):
                        i = base + dx * 3
                        sr += self.buf[i]; sg += self.buf[i + 1]; sb += self.buf[i + 2]
                n = step * step; row += bytes((sr // n, sg // n, sb // n))
            rows.append(b"\x00" + bytes(row))
        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", out_w, out_w, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b"")
        with open(path, "wb") as fh: fh.write(png)

S = 2
W = 1024 * S
img = Painter(W, W, (250, 236, 214))
d = img
random.seed(11)

def sc(v): return v * S
def box(x0, y0, x1, y1): return [sc(x0), sc(y0), sc(x1), sc(y1)]
def ell(x0, y0, x1, y1, **k): d.ellipse(box(x0, y0, x1, y1), **k)
def rrect(x0, y0, x1, y1, r, **k): d.rounded_rectangle(box(x0, y0, x1, y1), radius=sc(r), **k)
def poly(pts, **k): d.polygon([(sc(x), sc(y)) for x, y in pts], **k)
def line(pts, fill, w=6): d.line([(sc(x), sc(y)) for x, y in pts], fill=fill, width=sc(w), joint="curve")
def arc(x0, y0, x1, y1, a0, a1, fill, w=6): d.arc(box(x0, y0, x1, y1), a0, a1, fill=fill, width=sc(w))

INK = (70, 46, 36); SKIN = (243, 192, 150)
# room
d.rectangle(box(0, 0, 1024, 760), fill=(250, 236, 214))
d.rectangle(box(0, 760, 1024, 1024), fill=(200, 150, 100))
for y in range(800, 1024, 52): line([(0, y), (1024, y)], (176, 124, 78), 4)
ell(70, 830, 954, 1015, fill=(150, 90, 130), outline=(116, 64, 102), width=sc(6))
ell(140, 865, 884, 990, outline=(240, 200, 170), width=sc(5))
# bunting across the top
cols = [(232, 92, 92), (250, 190, 80), (96, 178, 150), (100, 150, 225), (190, 120, 205)]
for row, (y0, sag) in enumerate([(28, 95), (92, 80)]):
    pts = [(x, y0 + sag * math.sin(math.pi * x / 1024)) for x in range(0, 1025, 32)]
    line(pts, INK, 4)
    for i, x in enumerate(range(45, 1000, 86)):
        y = y0 + sag * math.sin(math.pi * x / 1024)
        poly([(x, y), (x + 52, y + 6), (x + 26, y + 62)], fill=cols[(i + row) % 5], outline=INK, width=sc(3))
# balloons corners
def balloon(cx, cy, r, col):
    line([(cx, cy + r), (cx - 14, cy + r + 90), (cx + 10, cy + r + 170)], INK, 3)
    ell(cx - r * 0.78, cy - r, cx + r * 0.78, cy + r, fill=col, outline=INK, width=sc(4))
    ell(cx - r * 0.45, cy - r * 0.62, cx - r * 0.12, cy - r * 0.25, fill=(255, 255, 255, 170))
    poly([(cx - 9, cy + r), (cx + 9, cy + r), (cx, cy + r + 16)], fill=col, outline=INK, width=sc(3))
balloon(92, 300, 78, (232, 92, 92)); balloon(185, 245, 62, (250, 190, 80))
balloon(932, 300, 78, (100, 150, 225)); balloon(840, 240, 62, (96, 178, 150))

# ---- family frozen mid-shout behind (left + right) ----
def person(cx, base, shirt, hair, hat_col, mouth_open=True, skin=SKIN, hair_style="cap"):
    # body
    poly([(cx - 72, base), (cx - 55, base - 165), (cx + 55, base - 165), (cx + 72, base)], fill=shirt, outline=INK, width=sc(6))
    if mouth_open:
        # arms thrown up in surprise (outer pair only, kept clear of neighbours)
        sgn = -1 if cx < 512 else 1
        line([(cx + sgn * 48, base - 140), (cx + sgn * 118, base - 235)], skin, 26)
        ell(cx + sgn * 118 - 22, base - 262, cx + sgn * 118 + 22, base - 218, fill=skin, outline=INK, width=sc(4))
        line([(cx - sgn * 48, base - 140), (cx - sgn * 82, base - 60)], skin, 26)
    # head
    ell(cx - 56, base - 285, cx + 56, base - 165, fill=skin, outline=INK, width=sc(6))
    if hair_style == "bun":
        ell(cx - 58, base - 292, cx + 58, base - 225, fill=hair)
        ell(cx - 24, base - 322, cx + 24, base - 278, fill=hair, outline=INK, width=sc(4))
    elif hair_style == "long":
        poly([(cx - 60, base - 280), (cx + 60, base - 280), (cx + 66, base - 150), (cx - 66, base - 150)], fill=hair)
        ell(cx - 50, base - 282, cx + 50, base - 172, fill=skin)
    else:
        arc(cx - 56, base - 292, cx + 56, base - 205, 180, 360, hair, 30)
    # party hat
    poly([(cx - 34, base - 272), (cx + 34, base - 272), (cx + 6, base - 372)], fill=hat_col, outline=INK, width=sc(4))
    line([(cx - 20, base - 308), (cx + 24, base - 300)], (255, 255, 255), 8)
    ell(cx - 6, base - 392, cx + 20, base - 366, fill=(255, 255, 255), outline=INK, width=sc(3))
    # wide eyes + open shouting mouth (or finger-to-lips shush)
    for ex in (cx - 26, cx + 26):
        ell(ex - 13, base - 240, ex + 13, base - 208, fill=(255, 255, 255), outline=INK, width=sc(3))
        ell(ex - 5, base - 232, ex + 5, base - 218, fill=INK)
    arc(cx - 42, base - 262, cx - 12, base - 238, 200, 330, INK, 5)
    arc(cx + 12, base - 262, cx + 42, base - 238, 210, 340, INK, 5)
    if mouth_open:
        ell(cx - 20, base - 202, cx + 20, base - 162, fill=(140, 52, 52), outline=INK, width=sc(4))
        ell(cx - 12, base - 180, cx + 12, base - 164, fill=(232, 120, 130))
    else:
        arc(cx - 16, base - 196, cx + 16, base - 172, 20, 160, INK, 5)
        line([(cx + 30, base - 130), (cx + 4, base - 196)], skin, 20)  # shushing finger
        ell(cx - 8, base - 212, cx + 14, base - 188, fill=skin, outline=INK, width=sc(3))

person(178, 760, (232, 120, 90), (70, 44, 30), (250, 190, 80), True, hair_style="bun")
person(846, 760, (96, 168, 150), (40, 32, 28), (232, 92, 92), True, hair_style="cap")
person(300, 800, (120, 150, 225), (96, 58, 34), (190, 120, 205), False, hair_style="long")
person(724, 800, (250, 190, 80), (52, 38, 30), (96, 178, 150), False, hair_style="cap")

# ---- grandpa asleep in armchair, centre ----
CHAIR = (150, 84, 96); CHAIR_D = (118, 62, 76)
rrect(368, 430, 656, 830, 60, fill=CHAIR, outline=INK, width=sc(8))
rrect(398, 462, 626, 680, 44, fill=CHAIR_D, outline=INK, width=sc(5))
rrect(338, 640, 438, 880, 42, fill=CHAIR, outline=INK, width=sc(8))
rrect(586, 640, 686, 880, 42, fill=CHAIR, outline=INK, width=sc(8))
rrect(420, 760, 604, 880, 30, fill=CHAIR_D, outline=INK, width=sc(6))
# legs stretched out, slippers
line([(478, 830), (452, 945)], (96, 110, 140), 52)
line([(548, 830), (578, 945)], (96, 110, 140), 52)
ell(398, 932, 500, 978, fill=(232, 150, 90), outline=INK, width=sc(5))
ell(528, 932, 630, 978, fill=(232, 150, 90), outline=INK, width=sc(5))
# belly + cardigan, hands folded
ell(408, 585, 616, 845, fill=(110, 150, 110), outline=INK, width=sc(7))
ell(452, 640, 572, 830, fill=(250, 240, 220))
for yy in (680, 730, 780): ell(503, yy, 521, yy + 18, fill=INK)
line([(430, 650), (470, 790)], (110, 150, 110), 44)
line([(594, 650), (554, 790)], (110, 150, 110), 44)
ell(468, 775, 556, 828, fill=SKIN, outline=INK, width=sc(5))  # folded hands
line([(512, 782), (512, 820)], INK, 4)
# head tilted, bald with side hair, white moustache, glasses askew
ell(428, 400, 596, 600, fill=SKIN, outline=INK, width=sc(7))
ell(408, 470, 462, 560, fill=(245, 245, 245), outline=INK, width=sc(4))
ell(562, 470, 616, 560, fill=(245, 245, 245), outline=INK, width=sc(4))
ell(420, 500, 458, 552, fill=SKIN, outline=INK, width=sc(4))  # ear
# party hat slipped sideways on his head
poly([(540, 425), (612, 462), (640, 352)], fill=(232, 92, 92), outline=INK, width=sc(4))
ell(628, 328, 656, 356, fill=(255, 255, 255), outline=INK, width=sc(3))
# closed happy eyes, raised brows
arc(452, 478, 498, 512, 15, 165, INK, 7)
arc(526, 478, 572, 512, 15, 165, INK, 7)
arc(450, 448, 500, 482, 200, 330, (200, 200, 200), 9)
arc(524, 448, 574, 482, 210, 340, (200, 200, 200), 9)
# glasses sliding down
ell(444, 468, 506, 530, outline=(90, 90, 90), width=sc(5))
ell(518, 468, 580, 530, outline=(90, 90, 90), width=sc(5))
line([(506, 490), (518, 490)], (90, 90, 90), 5)
# nose + moustache + open snoring mouth
ell(494, 505, 532, 548, fill=(238, 176, 132), outline=INK, width=sc(4))
ell(448, 540, 512, 582, fill=(248, 248, 248), outline=INK, width=sc(4))
ell(512, 540, 576, 582, fill=(248, 248, 248), outline=INK, width=sc(4))
ell(488, 578, 536, 622, fill=(140, 52, 52), outline=INK, width=sc(4))
ell(498, 602, 526, 620, fill=(232, 120, 130))
ell(438, 530, 482, 558, fill=(244, 160, 130, 150))
ell(542, 530, 586, 558, fill=(244, 160, 130, 150))
# snore bubbles drifting up (wordless)
for cx, cy, r in [(648, 520, 16), (690, 448, 24), (748, 360, 34), (820, 258, 44)]:
    ell(cx - r, cy - r, cx + r, cy + r, fill=(205, 224, 248, 200), outline=(120, 150, 205), width=sc(4))
    ell(cx - r * 0.45, cy - r * 0.55, cx - r * 0.05, cy - r * 0.15, fill=(255, 255, 255, 220))

# ---- birthday cake on table front-left, candles lit ----
rrect(88, 905, 330, 940, 10, fill=(120, 82, 54), outline=INK, width=sc(5))
line([(130, 940), (118, 1010)], (120, 82, 54), 16); line([(288, 940), (300, 1010)], (120, 82, 54), 16)
ell(105, 878, 313, 922, fill=(255, 255, 255), outline=INK, width=sc(4))
rrect(128, 800, 290, 892, 14, fill=(250, 205, 220), outline=INK, width=sc(5))
rrect(128, 800, 290, 838, 14, fill=(255, 244, 248))
for x in range(140, 285, 24):
    ell(x, 828, x + 18, 858, fill=(255, 244, 248))
for i, x in enumerate(range(152, 285, 32)):
    rrect(x, 742, x + 13, 802, 5, fill=cols[i % 5], outline=INK, width=sc(3))
    ell(x - 4, 712, x + 17, 746, fill=(252, 190, 70), outline=(220, 140, 40), width=sc(3))
    ell(x + 2, 722, x + 11, 740, fill=(255, 240, 180))
# gift boxes front-right
rrect(712, 880, 852, 1000, 10, fill=(100, 150, 225), outline=INK, width=sc(6))
line([(782, 880), (782, 1000)], (250, 190, 80), 18); line([(712, 935), (852, 935)], (250, 190, 80), 14)
ell(742, 838, 790, 884, outline=(250, 190, 80), width=sc(10)); ell(774, 838, 822, 884, outline=(250, 190, 80), width=sc(10))
rrect(842, 922, 950, 1012, 10, fill=(232, 92, 92), outline=INK, width=sc(6))
line([(896, 922), (896, 1012)], (255, 255, 255), 14)
# confetti rain
for _ in range(90):
    x, y = random.uniform(20, 1004), random.uniform(150, 980)
    c = cols[random.randrange(5)]; a = random.uniform(0, math.tau); ln = random.uniform(9, 18)
    line([(x, y), (x + math.cos(a) * ln, y + math.sin(a) * ln)], c, 6)

out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(out, exist_ok=True)
img.save_png(os.path.join(out, "entry.png"), 1024)
print("wrote entry.png")
