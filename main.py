#!/usr/bin/env python3
"""He's Doing the Dishes (Turkey Leg in the Apron Pocket).

A big dog stands on a step-stool at a foamy sink, wearing an apron and
washing a plate with a stiff, innocent side-eye -- while the ruined
Christmas dinner sits behind him and a huge turkey drumstick sticks out
of his apron pocket.  Pure standard library: own rasterizer (2x
supersampled scanline shapes) and own PNG encoder (zlib + struct).
Writes entry.png (1024x1024) into MAKEFUN_OUTPUT_DIR or the cwd.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024           # output size
SW = W * SS            # working size

# palette ---------------------------------------------------------------
INK    = (58, 36, 28)      # warm dark outline
WALL_T = (250, 232, 199)
WALL_B = (243, 205, 155)
FLOOR  = (146, 90, 58)
FLOOR_D = (122, 72, 44)
RED    = (190, 44, 44)
RED_D  = (150, 30, 34)
GREEN  = (38, 110, 66)
GREEN_D = (26, 82, 50)
CREAM  = (255, 246, 226)
GOLD   = (240, 178, 62)
DOG    = (214, 148, 82)    # golden-brown coat
DOG_L  = (240, 196, 132)
DOG_D  = (150, 94, 48)     # ears / patches
MUZZLE = (252, 231, 196)
APRON  = (252, 248, 238)
WOOD   = (128, 78, 46)
WOOD_D = (102, 60, 34)
STEEL  = (176, 190, 198)
STEEL_D = (128, 144, 154)
FOAM   = (255, 255, 255)
FOAM_S = (205, 230, 240)
MEAT   = (176, 96, 40)     # roasted drumstick
MEAT_L = (216, 140, 66)
BONE   = (255, 250, 236)
GRAVY  = (122, 66, 28)
PINK   = (238, 150, 140)


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SW * 3)

    def _span(self, y, x0, x1, c):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        row = (y * SW + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(c) * n

    def rect(self, x, y, w, h, c):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._span(yy, x0, x1, c)

    def rrect(self, x, y, w, h, r, c):
        """Rounded rectangle via per-row span with corner inset."""
        y0, y1 = int(y * SS), int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            fy = yy / SS
            dy = 0.0
            if fy < y + r:
                dy = (y + r) - fy
            elif fy > y + h - r:
                dy = fy - (y + h - r)
            inset = 0.0
            if dy > 0:
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self._span(yy, int((x + inset) * SS), int((x + w - inset) * SS) - 1, c)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        """Filled ellipse, optionally rotated (radians)."""
        reach = math.hypot(rx, ry)
        y0 = max(0, int((cy - reach) * SS))
        y1 = min(SW - 1, int((cy + reach) * SS))
        ca, sa = math.cos(rot), math.sin(rot)
        for yy in range(y0, y1 + 1):
            dy = yy / SS - cy
            # solve ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1 for dx
            a = (ca / rx) ** 2 + (sa / ry) ** 2
            b = 2.0 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
            cc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
            disc = b * b - 4 * a * cc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            dx0 = (-b - root) / (2 * a)
            dx1 = (-b + root) / (2 * a)
            self._span(yy, int((cx + dx0) * SS), int((cx + dx1) * SS), c)

    def poly(self, pts, c):
        """Filled polygon, scanline even-odd."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys) * SS))
        y1 = min(SW - 1, int(max(ys) * SS))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            fy = yy / SS + 0.25 / SS
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= fy < y2p) or (y2p <= fy < y1p):
                    xs.append(x1 + (fy - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), c)

    def line(self, p1, p2, width, c):
        """Thick segment: quad plus round caps."""
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], c)
        self.ellipse(p1[0], p1[1], width / 2, width / 2, c)
        self.ellipse(p2[0], p2[1], width / 2, width / 2, c)

    def path(self, pts, width, c):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, c)

    def arc(self, cx, cy, rx, ry, a0, a1, width, c, rot=0.0):
        steps = max(8, int(abs(a1 - a0) * 28))
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.path(pts, width, c)

    def blob(self, cx, cy, rx, ry, c, outline=INK, ow=7, rot=0.0):
        if outline:
            self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, outline, rot)
        self.ellipse(cx, cy, rx, ry, c, rot)

    def opoly(self, pts, c, outline=INK, ow=7):
        """Polygon with outline drawn as a thick closed path underneath."""
        if outline:
            self.path(pts + [pts[0]], ow, outline)
        self.poly(pts, c)

    def downsample(self):
        out = bytearray(W * H * 3)
        src = self.px
        stride = SW * 3
        for y in range(H):
            r0 = (2 * y) * stride
            r1 = r0 + stride
            o = y * W * 3
            for x in range(W):
                i = x * 6
                j = o + x * 3
                out[j] = (src[r0 + i] + src[r0 + i + 3] +
                          src[r1 + i] + src[r1 + i + 3]) >> 2
                out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                              src[r1 + i + 1] + src[r1 + i + 4]) >> 2
                out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                              src[r1 + i + 2] + src[r1 + i + 5]) >> 2
        return bytes(out)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(cv):
    # ---- room ---------------------------------------------------------
    for y in range(0, 850, 4):
        cv.rect(0, y, W, 4, lerp(WALL_T, WALL_B, y / 850))
    cv.rect(0, 850, W, H - 850, FLOOR)
    for x in range(-200, 1200, 170):            # floor boards
        cv.line((x, 850), (x - 90, 1024), 5, FLOOR_D)
    cv.rect(0, 842, W, 10, WOOD_D)              # skirting

    # garland swag + baubles across the top
    for swag in range(3):
        x0 = swag * 350 - 30
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + t * 380, 26 + math.sin(t * math.pi) * 74))
        cv.path(pts, 30, GREEN_D)
        cv.path([(p[0], p[1] - 6) for p in pts], 16, GREEN)
    for i, (bx, by, bc) in enumerate([
            (90, 92, RED), (210, 112, GOLD), (330, 88, RED), (455, 108, GOLD),
            (575, 90, RED), (700, 112, GOLD), (820, 88, RED), (945, 106, GOLD)]):
        cv.blob(bx, by, 17, 17, bc, ow=5)
        cv.ellipse(bx - 5, by - 6, 5, 5, CREAM)

    # wreath on the wall, right
    cv.blob(905, 245, 78, 78, GREEN_D, ow=6)
    cv.blob(905, 245, 76, 76, GREEN, outline=None)
    cv.blob(905, 245, 42, 42, lerp(WALL_T, WALL_B, 0.28), outline=None)
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        cv.ellipse(905 + 60 * math.cos(a), 245 + 60 * math.sin(a), 10, 10,
                   RED if ang % 90 == 0 else GOLD)
    cv.poly([(905, 322), (862, 366), (888, 372), (905, 344),
             (922, 372), (948, 366)], RED)      # bow tails
    cv.blob(905, 322, 16, 13, RED_D, ow=4)

    # ---- ruined Christmas dinner table (right) ------------------------
    # tablecloth + table
    cv.opoly([(600, 600), (1002, 600), (978, 712), (624, 712)], CREAM, ow=7)
    cv.poly([(600, 600), (1002, 600), (998, 636), (604, 636)], RED)
    cv.rect(648, 712, 26, 150, WOOD_D)
    cv.rect(922, 712, 26, 150, WOOD_D)
    # gravy spill running off the cloth
    cv.blob(688, 612, 58, 15, GRAVY, outline=None)
    cv.path([(664, 618), (660, 672), (666, 706)], 15, GRAVY)
    cv.blob(668, 714, 15, 11, GRAVY, outline=None)
    # turkey carcass on a platter: ribcage arcs + picked-clean bones
    cv.blob(812, 592, 142, 32, STEEL, ow=7)
    cv.blob(812, 586, 116, 22, STEEL_D, outline=None)
    cv.blob(812, 540, 98, 54, MEAT_L, ow=7)               # picked body
    cv.blob(812, 550, 76, 40, BONE, outline=None)         # bare ribcage
    for i in range(5):                                    # ribs
        rx = 762 + i * 25
        cv.arc(rx, 548, 15, 36, math.pi * 1.05, math.pi * 1.95, 9, BONE)
        cv.arc(rx, 548, 15, 36, math.pi * 1.05, math.pi * 1.95, 4, GRAVY)
    cv.path([(730, 532), (682, 486)], 20, INK)            # wing bone up
    cv.path([(730, 532), (682, 486)], 13, BONE)
    cv.blob(678, 482, 17, 17, BONE, ow=5)
    cv.path([(894, 534), (938, 500)], 20, INK)            # other bone
    cv.path([(894, 534), (938, 500)], 13, BONE)
    cv.blob(942, 496, 17, 17, BONE, ow=5)
    cv.blob(812, 498, 34, 19, MEAT, ow=5)                 # last scrap of meat
    # tilted / fallen plates
    cv.blob(652, 578, 46, 15, CREAM, ow=6, rot=-0.35)
    cv.blob(652, 576, 30, 9, FOAM_S, outline=None, rot=-0.35)
    cv.blob(958, 586, 42, 14, CREAM, ow=6, rot=0.42)
    cv.blob(958, 584, 27, 8, GRAVY, outline=None, rot=0.42)
    # knocked-over gravy boat + puddle
    cv.blob(716, 584, 34, 19, STEEL, ow=6, rot=0.5)
    cv.blob(736, 600, 44, 11, GRAVY, outline=None)
    # leaning candle, flame still lit
    cv.line((950, 596), (918, 492), 17, RED)
    cv.path([(950, 596), (918, 492)], 21, INK)
    cv.path([(950, 596), (918, 492)], 14, RED)
    cv.blob(952, 600, 30, 10, GOLD, ow=5)
    cv.blob(914, 478, 10, 17, GOLD, ow=4, rot=0.3)
    cv.ellipse(915, 482, 4, 8, (255, 236, 160))
    # scattered peas / cranberries + a fallen cracker on the floor
    for px, py, pc in [(640, 640, GREEN), (700, 656, RED), (905, 648, GREEN),
                       (860, 668, RED), (760, 650, GREEN), (980, 640, RED),
                       (660, 880, GREEN), (740, 905, RED), (900, 888, GREEN),
                       (820, 930, RED), (620, 925, RED)]:
        cv.ellipse(px, py, 9, 9, pc)
    cv.line((700, 958), (800, 932), 26, RED)              # burst cracker
    cv.path([(700, 958), (800, 932)], 30, INK)
    cv.path([(700, 958), (800, 932)], 22, RED)
    cv.path([(742, 949), (758, 945)], 24, GOLD)

    # ---- sink counter (left foreground) -------------------------------
    cv.opoly([(28, 668), (408, 668), (408, 700), (28, 700)], STEEL_D, ow=7)
    cv.rrect(52, 700, 332, 190, 10, GREEN_D)              # cabinet
    cv.path([(52, 700), (384, 700), (384, 890), (52, 890), (52, 700)], 7, INK)
    cv.rrect(84, 728, 118, 132, 8, GREEN)
    cv.rrect(232, 728, 118, 132, 8, GREEN)
    cv.ellipse(190, 794, 8, 8, GOLD)
    cv.ellipse(244, 794, 8, 8, GOLD)
    # basin + faucet
    cv.opoly([(44, 632), (372, 632), (348, 692), (68, 692)], STEEL, ow=7)
    cv.path([(104, 636), (104, 540), (138, 506), (196, 506), (218, 536)],
            21, INK)
    cv.path([(104, 636), (104, 540), (138, 506), (196, 506), (218, 536)],
            14, STEEL)
    cv.line((218, 536), (218, 566), 18, STEEL_D)
    cv.line((72, 552), (136, 552), 13, RED)               # tap handle
    cv.blob(104, 552, 14, 14, RED_D, ow=4)
    # foam mountain in the basin, piled high on the visible left side
    for fx, fy, fr in [(84, 624, 46), (148, 600, 60), (222, 596, 62),
                       (292, 612, 52), (346, 634, 36), (180, 634, 50),
                       (258, 638, 46), (112, 648, 38)]:
        cv.blob(fx, fy, fr, fr * 0.74, FOAM, ow=5)
    for fx, fy, fr in [(148, 586, 15), (222, 580, 17), (292, 598, 12),
                       (92, 610, 10), (258, 624, 11)]:
        cv.ellipse(fx, fy, fr, fr * 0.7, FOAM_S)
    # floating bubbles
    for bx, by, br in [(96, 486, 17), (150, 442, 12), (330, 500, 14),
                       (382, 452, 10), (66, 552, 11), (420, 540, 12)]:
        cv.blob(bx, by, br, br, FOAM_S, ow=4)
        cv.ellipse(bx - br * 0.35, by - br * 0.35, br * 0.3, br * 0.3, FOAM)

    # ---- the dog ------------------------------------------------------
    # (no visible tail: every placement read as a spare arm at 300px)
    # legs + feet on the step-stool
    cv.path([(300, 800), (292, 892)], 62, INK)
    cv.path([(300, 800), (292, 892)], 50, DOG)
    cv.path([(452, 800), (462, 892)], 62, INK)
    cv.path([(452, 800), (462, 892)], 50, DOG)
    cv.blob(282, 902, 52, 24, DOG_L, ow=7)
    cv.blob(472, 902, 52, 24, DOG_L, ow=7)
    for tx in (252, 282, 312, 442, 472, 502):             # toes
        cv.line((tx, 888), (tx, 906), 5, DOG_D)
    # step-stool
    cv.opoly([(196, 922), (560, 922), (540, 962), (216, 962)], WOOD, ow=7)
    cv.rect(232, 962, 30, 46, WOOD_D)
    cv.rect(494, 962, 30, 46, WOOD_D)
    cv.path([(232, 962), (262, 962), (262, 1008), (232, 1008), (232, 962)], 6, INK)
    cv.path([(494, 962), (524, 962), (524, 1008), (494, 1008), (494, 962)], 6, INK)
    # body
    cv.blob(378, 640, 168, 218, DOG, ow=8)
    cv.blob(378, 692, 118, 158, DOG_L, outline=None)      # belly
    # apron: bib + skirt + straps
    cv.opoly([(306, 452), (452, 452), (486, 640), (500, 842),
              (258, 842), (272, 640)], APRON, ow=8)
    cv.path([(306, 452), (452, 452)], 14, RED)            # bib trim
    cv.path([(272, 640), (486, 640)], 10, RED)            # waist tie
    cv.poly([(258, 842), (500, 842), (496, 806), (262, 806)], RED)
    cv.path([(318, 452), (300, 396)], 20, INK)            # neck straps
    cv.path([(318, 452), (300, 396)], 13, RED)
    cv.path([(440, 452), (458, 396)], 20, INK)
    cv.path([(440, 452), (458, 396)], 13, RED)
    # apron pocket (red, big) -- drumstick drawn last, on top of the arms
    cv.rrect(322, 676, 184, 130, 16, RED)
    cv.path([(322, 692), (322, 790), (340, 806), (488, 806), (506, 790),
             (506, 692)], 7, INK)

    # left arm reaching into the foam, holding a plate
    cv.path([(268, 520), (188, 592), (188, 638)], 58, INK)
    cv.path([(268, 520), (188, 592), (188, 638)], 46, DOG)
    cv.blob(188, 646, 34, 30, DOG_L, ow=7)
    # right arm low at his side, sponge in paw, clear of the pocket
    cv.path([(494, 516), (574, 618), (566, 716)], 58, INK)
    cv.path([(494, 516), (574, 618), (566, 716)], 46, DOG)
    cv.blob(564, 724, 34, 30, DOG_L, ow=7)
    cv.opoly([(522, 700), (600, 688), (608, 734), (530, 746)],
             (84, 178, 162), ow=6)                          # teal sponge
    for sx, sy in [(548, 712), (576, 706), (560, 728), (590, 720)]:
        cv.ellipse(sx, sy, 6, 5, (52, 128, 114))
    for fx, fy, fr in [(532, 688, 19), (578, 678, 22), (606, 698, 16)]:
        cv.blob(fx, fy, fr, fr * 0.75, FOAM, ow=5)        # suds on sponge paw
    # plate in left paw, half out of the foam
    cv.blob(188, 606, 82, 33, CREAM, ow=7, rot=-0.18)
    cv.blob(188, 602, 56, 21, FOAM_S, outline=None, rot=-0.18)
    cv.blob(156, 588, 28, 19, FOAM, ow=5)
    cv.blob(224, 584, 24, 16, FOAM, ow=5)

    # THE DRUMSTICK, huge and unobstructed: elongated meat bulb rising
    # out of the pocket, long white bone with a fat knuckle on top.
    cv.path([(448, 664), (556, 508)], 40, INK)            # bone shaft
    cv.path([(448, 664), (556, 508)], 29, BONE)
    cv.blob(570, 492, 31, 31, BONE, ow=7)                 # knuckle
    cv.blob(538, 472, 26, 26, BONE, ow=7)
    cv.blob(436, 664, 70, 98, MEAT, ow=8, rot=0.58)       # meat bulb
    cv.blob(410, 624, 38, 60, MEAT_L, outline=None, rot=0.58)
    cv.ellipse(392, 596, 14, 26, (238, 184, 110), rot=0.58)  # glaze shine
    # pocket front redrawn over the meat's bottom: the leg is IN the pocket
    cv.rrect(322, 690, 184, 116, 14, RED)
    cv.path([(322, 700), (322, 790), (340, 806), (488, 806), (506, 790),
             (506, 700)], 7, INK)
    cv.path([(322, 692), (506, 692)], 16, RED_D)          # pocket lip
    cv.path([(322, 684), (506, 684)], 6, INK)
    for sx in range(344, 492, 24):                        # pocket stitching
        cv.line((sx, 716), (sx + 12, 716), 5, CREAM)
        cv.line((sx, 782), (sx + 12, 782), 5, CREAM)

    # ears (droopy, guilty)
    cv.blob(232, 318, 56, 128, DOG_D, ow=8, rot=0.22)
    cv.blob(526, 318, 56, 128, DOG_D, ow=8, rot=-0.22)
    cv.blob(240, 340, 30, 88, (122, 74, 38), outline=None, rot=0.22)
    cv.blob(518, 340, 30, 88, (122, 74, 38), outline=None, rot=-0.22)
    # head
    cv.blob(379, 322, 156, 142, DOG, ow=8)
    cv.blob(379, 238, 96, 58, DOG_L, outline=None)        # forehead light
    # muzzle
    cv.blob(379, 404, 92, 64, MUZZLE, ow=7)
    cv.blob(379, 368, 34, 24, INK, outline=None)          # nose
    cv.ellipse(366, 360, 11, 7, (120, 96, 88))
    cv.path([(379, 390), (379, 414)], 6, INK)
    # stiff innocent grin with teeth
    cv.rrect(316, 414, 126, 34, 15, FOAM)
    cv.path([(316, 431), (316, 448), (442, 448), (442, 431)], 6, INK)
    cv.arc(379, 414, 63, 17, 0, math.pi, 6, INK)
    for tx in (348, 379, 410):
        cv.line((tx, 418), (tx, 444), 5, STEEL_D)
    # gravy smear on chin -- evidence!
    cv.blob(428, 462, 20, 13, GRAVY, outline=None, rot=0.4)
    cv.path([(436, 468), (438, 492)], 11, GRAVY)
    cv.blob(438, 496, 8, 10, GRAVY, outline=None)
    # cheeks
    cv.ellipse(282, 398, 26, 16, PINK)
    cv.ellipse(476, 398, 26, 16, PINK)
    # big side-eye eyes, pupils slid hard toward the ruined table
    for ex in (318, 440):
        cv.blob(ex, 300, 40, 48, FOAM, ow=7)
        cv.ellipse(ex + 19, 306, 17, 21, INK)             # pupil, far right
        cv.ellipse(ex + 25, 298, 6, 7, FOAM)              # glint
    # raised guilty brows: high, thin, inner ends lifted (worried, not angry)
    cv.arc(318, 258, 44, 24, math.pi * 1.08, math.pi * 1.86, 10, INK, rot=-0.16)
    cv.arc(440, 258, 44, 24, math.pi * 1.14, math.pi * 1.92, 10, INK, rot=0.16)
    # Santa hat, askew
    cv.opoly([(292, 196), (348, 88), (452, 76), (478, 184), (400, 156),
              (330, 170)], RED, ow=8)
    cv.path([(292, 196), (348, 88), (452, 76)], 8, RED_D)
    cv.blob(462, 84, 34, 34, FOAM, ow=7)                  # pom-pom
    cv.opoly([(272, 184), (486, 170), (492, 218), (278, 232)], FOAM, ow=7)

    # a few suds on the apron + floor puddle
    cv.blob(300, 560, 20, 15, FOAM, ow=4)
    cv.blob(478, 560, 16, 12, FOAM, ow=4)
    cv.blob(300, 986, 120, 20, FOAM_S, outline=None)
    cv.blob(210, 978, 34, 13, FOAM, outline=None)
    cv.blob(396, 980, 28, 11, FOAM, outline=None)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw(cv)
    data = png_bytes(cv.downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.getcwd()
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
