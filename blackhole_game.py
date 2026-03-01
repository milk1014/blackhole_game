import sys
import math
import random
import pygame

# =========================================================
# Config
# =========================================================
BASE_W, BASE_H = 1280, 720
FPS = 60

BOSS_TRIGGER_RADIUS = 100
BOSS_HITS_TO_KILL = 3

BUILDING_UNLOCK_RADIUS = 44

DIFFICULTY = {
    "Easy":   {"spawn_ms": 700, "speed": 2.10, "cap": 14},
    "Normal": {"spawn_ms": 520, "speed": 2.80, "cap": 18},
    "Hard":   {"spawn_ms": 390, "speed": 3.45, "cap": 22},
}

# 성장 느리게
GROWTH_K = 0.0055
HIT_PENALTY = 0.9955

# =========================================================
# Helpers
# =========================================================
def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v

def clamp8(x):
    if x < 0:
        return 0
    if x > 255:
        return 255
    return int(x)

def rgb(r, g, b):
    return (clamp8(r), clamp8(g), clamp8(b))

def rgba(r, g, b, a):
    return (clamp8(r), clamp8(g), clamp8(b), clamp8(a))

def lerp(a, b, t):
    return a + (b - a) * t

def lerp_color(c1, c2, t):
    return rgb(
        lerp(c1[0], c2[0], t),
        lerp(c1[1], c2[1], t),
        lerp(c1[2], c2[2], t),
    )

def dist2(ax, ay, bx, by):
    dx = ax - bx
    dy = ay - by
    return dx * dx + dy * dy

def blit_center(dst, surf, x, y):
    r = surf.get_rect(center=(x, y))
    dst.blit(surf, r)

def draw_rect_alpha(dst, rect, color_rgb, alpha, radius=16):
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    pygame.draw.rect(s, (*color_rgb, clamp8(alpha)), s.get_rect(), border_radius=radius)
    dst.blit(s, rect.topleft)

def draw_circle_alpha(dst, x, y, r, color_rgb, alpha):
    s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    pygame.draw.circle(s, (*color_rgb, clamp8(alpha)), (r + 1, r + 1), r)
    dst.blit(s, (x - r - 1, y - r - 1))

# =========================================================
# UI
# =========================================================
class FancyButton:
    def __init__(self, rect, text, font, base_rgb, accent_rgb, text_rgb=(245, 245, 245)):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.font = font
        self.base = base_rgb
        self.accent = accent_rgb
        self.text_rgb = text_rgb
        self._pressed = False

    def draw(self, dst, mouse_pos, mouse_down):
        hover = self.rect.collidepoint(mouse_pos)

        shadow = self.rect.move(0, 7 if not self._pressed else 3)
        draw_rect_alpha(dst, shadow, (0, 0, 0), 135, radius=18)

        yoff = 0 if not self._pressed else 3
        face = self.rect.move(0, yoff)

        col = self.base if not hover else lerp_color(self.base, self.accent, 0.42)
        pygame.draw.rect(dst, col, face, border_radius=18)
        pygame.draw.rect(dst, rgb(255, 255, 255), face, 2, border_radius=18)

        gloss = pygame.Surface((face.w, face.h), pygame.SRCALPHA)
        pygame.draw.ellipse(gloss, rgba(255, 255, 255, 52 if hover else 40),
                            (-face.w * 0.2, -face.h * 0.78, face.w * 1.4, face.h * 1.4))
        dst.blit(gloss, (face.x, face.y))

        label = self.font.render(self.text, True, self.text_rgb)
        dst.blit(label, label.get_rect(center=face.center))

        if hover and mouse_down:
            self._pressed = True
        if not mouse_down:
            self._pressed = False

    def hit(self, pos):
        return self.rect.collidepoint(pos)

# =========================================================
# Background (NO rectangles / NO BLEND_RGB_ADD)
#   - gradient + nebula circles + galaxy ellipses + stars
# =========================================================
def make_space_background(w, h, seed):
    rng = random.Random(seed)

    bg = pygame.Surface((w, h)).convert()

    # 1) deep gradient
    top = rgb(2, 3, 12)
    mid = rgb(10, 10, 30)
    bot = rgb(2, 2, 10)
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.62:
            c = lerp_color(top, mid, t / 0.62)
        else:
            c = lerp_color(mid, bot, (t - 0.62) / 0.38)
        pygame.draw.line(bg, c, (0, y), (w, y))

    # 2) nebula (soft circles, normal blit only)
    neb = pygame.Surface((w, h), pygame.SRCALPHA)
    neb.fill((0, 0, 0, 0))
    neb_cols = [rgb(70, 120, 255), rgb(170, 80, 255), rgb(255, 90, 170), rgb(70, 220, 200)]
    for _ in range(52):
        cx = rng.randrange(0, w)
        cy = rng.randrange(0, h)
        r = rng.randrange(int(min(w, h) * 0.07), int(min(w, h) * 0.22))
        col = rng.choice(neb_cols)
        a0 = rng.randrange(18, 60)

        blob = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        blob.fill((0, 0, 0, 0))
        for k in range(24, 0, -1):
            tt = k / 24.0
            aa = int(a0 * (1 - tt))
            rr = int(r * (1.0 + (1 - tt) * 0.45))
            pygame.draw.circle(blob, (*col, aa), (r, r), rr)
        neb.blit(blob, (cx - r, cy - r))
    bg.blit(neb, (0, 0))

    # 3) galaxies (ellipses, normal blit)
    gal = pygame.Surface((w, h), pygame.SRCALPHA)
    gal.fill((0, 0, 0, 0))
    for _ in range(6):
        gx = rng.randrange(int(w * 0.1), int(w * 0.9))
        gy = rng.randrange(int(h * 0.1), int(h * 0.9))
        rw = rng.randrange(int(min(w, h) * 0.12), int(min(w, h) * 0.22))
        rh = int(rw * rng.uniform(0.35, 0.60))
        col = rng.choice([rgb(170, 200, 255), rgb(255, 200, 230), rgb(200, 255, 245)])
        a0 = rng.randrange(18, 38)

        halo = pygame.Surface((rw * 2, rh * 2), pygame.SRCALPHA)
        halo.fill((0, 0, 0, 0))
        for k in range(18, 0, -1):
            tt = k / 18.0
            aa = int(a0 * (1 - tt))
            rrw = int(rw * (1.0 + (1 - tt) * 0.50))
            rrh = int(rh * (1.0 + (1 - tt) * 0.50))
            pygame.draw.ellipse(halo, (*col, aa), (rw - rrw, rh - rrh, rrw * 2, rrh * 2))
        gal.blit(halo, (gx - rw, gy - rh))
    bg.blit(gal, (0, 0))

    # 4) starfield (circles + halo)
    stars = pygame.Surface((w, h), pygame.SRCALPHA)
    stars.fill((0, 0, 0, 0))
    for _ in range(1900):
        x = rng.randrange(0, w)
        y = rng.randrange(0, h)
        depth = rng.random()
        size = 1 if depth < 0.70 else 2 if depth < 0.92 else 3
        a = 55 if size == 1 else 105 if size == 2 else 160
        tw = rng.randrange(-35, 36)
        rr = clamp8(220 + tw)
        gg = clamp8(230 + tw)
        bb = clamp8(255 + rng.randrange(-18, 19))
        pygame.draw.circle(stars, (rr, gg, bb, a), (x, y), size)
        if size >= 2 and rng.random() < 0.25:
            pygame.draw.circle(stars, rgba(255, 255, 255, 38), (x, y), size + 2, 1)
    bg.blit(stars, (0, 0))

    # 5) subtle dust streaks (RGBA_ADD only)
    dust = pygame.Surface((w, h), pygame.SRCALPHA)
    dust.fill((0, 0, 0, 0))
    for _ in range(220):
        x1 = rng.randrange(-w // 4, w + w // 4)
        y1 = rng.randrange(0, h)
        x2 = x1 + rng.randrange(90, 310)
        y2 = y1 + rng.randrange(-30, 31)
        a = rng.randrange(6, 18)
        pygame.draw.aaline(dust, rgba(120, 160, 255, a), (x1, y1), (x2, y2))
    bg.blit(dust, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # 6) radial vignette via circles (no rectangles)
    vig = pygame.Surface((w, h), pygame.SRCALPHA)
    vig.fill((0, 0, 0, 0))
    cx, cy = w // 2, h // 2
    maxr = int(math.hypot(cx, cy))
    for i in range(0, 120):
        t = i / 120.0
        r = int(maxr * (1.0 - t))
        a = int(150 * (t ** 1.7))
        pygame.draw.circle(vig, rgba(0, 0, 0, a), (cx, cy), r, width=8)
    bg.blit(vig, (0, 0))

    return bg

# =========================================================
# Blackhole sprite (premium)
# =========================================================
def make_blackhole_sprite(display_radius, tick):
    size = int(display_radius * 3.8)
    size = max(260, min(1500, size))

    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))

    cx = size // 2
    cy = size // 2

    core_r = size * 0.18
    photon_r = size * 0.30
    disk_r = size * 0.43

    ang = (tick * 0.0017) % (math.tau)

    # lens glow
    lens = pygame.Surface((size, size), pygame.SRCALPHA)
    lens.fill((0, 0, 0, 0))
    for i in range(100, 0, -1):
        tt = i / 100.0
        a = int(95 * (1 - tt))
        rr = int(disk_r * (1.10 + (1 - tt) * 1.35))
        pygame.draw.circle(lens, rgba(70, 120, 255, a), (cx, cy), rr, 2)
    surf.blit(lens, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # photon ring
    pr = pygame.Surface((size, size), pygame.SRCALPHA)
    pr.fill((0, 0, 0, 0))
    pygame.draw.circle(pr, rgba(255, 255, 255, 30), (cx, cy), int(photon_r * 1.02), 4)
    pygame.draw.circle(pr, rgba(140, 190, 255, 22), (cx, cy), int(photon_r * 1.12), 3)
    pygame.draw.circle(pr, rgba(255, 210, 170, 18), (cx, cy), int(photon_r * 0.94), 2)
    surf.blit(pr, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # accretion disk
    disk = pygame.Surface((size, size), pygame.SRCALPHA)
    disk.fill((0, 0, 0, 0))
    for layer in range(4):
        thickness = 0.50 + layer * 0.055
        alpha_base = 78 - layer * 14
        rot_mul = 1.0 + layer * 0.10
        for a_deg in range(0, 360, 2):
            th = math.radians(a_deg) + ang * rot_mul
            wob = 1.0 + 0.12 * math.sin(th * 3.2)
            rr = disk_r * wob

            ex = math.cos(th) * rr
            ey = math.sin(th) * rr * thickness
            x = cx + ex
            y = cy + ey

            beam = 0.60 + 0.55 * max(0.0, (cy - y) / (size * 0.5))
            beam = clamp(beam, 0.60, 1.18)

            phase = a_deg / 360.0
            if phase < 0.56:
                base = lerp_color(rgb(80, 140, 255), rgb(240, 240, 255), phase / 0.56)
            else:
                base = lerp_color(rgb(240, 240, 255), rgb(255, 140, 70), (phase - 0.56) / 0.44)

            col = rgb(base[0] * beam, base[1] * beam, base[2] * beam)
            pygame.draw.circle(disk, (*col, alpha_base), (int(x), int(y)), 3)

    hot_th = ang * 2.25
    hx = cx + math.cos(hot_th) * disk_r * 1.06
    hy = cy + math.sin(hot_th) * disk_r * 0.52
    for k in range(18, 0, -1):
        aa = int(60 * (k / 18.0))
        pygame.draw.circle(disk, rgba(255, 235, 205, aa), (int(hx), int(hy)), 14 + k)

    surf.blit(disk, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # event horizon
    pygame.draw.circle(surf, rgba(0, 0, 0, 255), (cx, cy), int(core_r * 1.50))

    # inner rim
    rim = pygame.Surface((size, size), pygame.SRCALPHA)
    rim.fill((0, 0, 0, 0))
    pygame.draw.circle(rim, rgba(255, 255, 255, 44), (cx, cy), int(core_r * 1.52), 3)
    pygame.draw.circle(rim, rgba(140, 190, 255, 30), (cx, cy), int(core_r * 1.70), 2)
    surf.blit(rim, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # inward swirl particles
    swirl = pygame.Surface((size, size), pygame.SRCALPHA)
    swirl.fill((0, 0, 0, 0))
    for i in range(0, 260, 3):
        th = ang + i * 0.038
        rr = disk_r * (0.90 - i / 360.0)
        x = cx + math.cos(th) * rr
        y = cy + math.sin(th) * rr * 0.56
        aa = int(45 * (1 - i / 260.0))
        pygame.draw.circle(swirl, rgba(90, 150, 255, aa), (int(x), int(y)), 2)
    surf.blit(swirl, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    return surf

# =========================================================
# World objects (sprites)
# =========================================================
def make_building_sprite(w, h, palette):
    body, shadow, win_on, win_off, roof = palette
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    pygame.draw.rect(surf, (*body, 255), (0, 8, w, h - 8), border_radius=10)
    pygame.draw.rect(surf, (*shadow, 255), (int(w * 0.72), 8, int(w * 0.28), h - 8), border_radius=10)
    pygame.draw.rect(surf, (*roof, 255), (0, 0, w, 18), border_radius=10)
    pygame.draw.rect(surf, rgba(255, 255, 255, 38), (0, 0, w, 18), 1, border_radius=10)

    pad_x = int(w * 0.10)
    pad_y = 28
    cols = max(3, w // 22)
    rows = max(6, (h - pad_y) // 24)
    gap_x = max(4, int((w - 2 * pad_x) / cols * 0.18))
    gap_y = 6
    win_w = max(8, int((w - 2 * pad_x - (cols - 1) * gap_x) / cols))
    win_h = 14

    rng = random.Random(w * 10007 + h * 97)
    for r in range(rows):
        for c in range(cols):
            x = pad_x + c * (win_w + gap_x)
            y = pad_y + r * (win_h + gap_y)
            if y + win_h > h - 10:
                continue
            col = win_on if rng.random() < 0.55 else win_off
            pygame.draw.rect(surf, (*col, 240), (x, y, win_w, win_h), border_radius=3)
            pygame.draw.rect(surf, rgba(0, 0, 0, 30), (x, y, win_w, win_h), 1, border_radius=3)

    for i in range(1, 5):
        yy = int(22 + i * (h - 30) / 5)
        pygame.draw.line(surf, rgba(255, 255, 255, 22), (6, yy), (w - 6, yy), 2)

    return surf

def make_apartment_sprite():
    return make_building_sprite(
        84, 170,
        palette=((210, 210, 220), (175, 175, 190), (255, 230, 140), (110, 110, 130), (190, 190, 205)),
    )

def make_red_building_sprite():
    return make_building_sprite(
        96, 200,
        palette=((220, 70, 70), (170, 40, 40), (255, 230, 170), (90, 60, 60), (200, 60, 60)),
    )

def make_car_sprite():
    scale = 1.15
    color = rgb(90, 160, 250)
    w = int(92 * scale)
    h = int(46 * scale)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    body = pygame.Rect(6, int(h * 0.42), w - 12, int(h * 0.38))
    pygame.draw.rect(surf, (*color, 255), body, border_radius=int(10 * scale))

    cabin = pygame.Rect(int(w * 0.22), int(h * 0.18), int(w * 0.52), int(h * 0.34))
    cabin_col = lerp_color(color, rgb(240, 240, 255), 0.35)
    pygame.draw.rect(surf, (*cabin_col, 255), cabin, border_radius=int(10 * scale))
    pygame.draw.line(surf, rgba(255, 255, 255, 80),
                     (cabin.x + cabin.w // 2, cabin.y + 4),
                     (cabin.x + cabin.w // 2, cabin.y + cabin.h - 4), 2)

    pygame.draw.circle(surf, rgba(255, 240, 180, 190), (w - 10, body.y + body.h // 2), int(4 * scale))
    pygame.draw.circle(surf, rgba(255, 70, 70, 190), (10, body.y + body.h // 2), int(4 * scale))

    for x in (int(w * 0.24), int(w * 0.76)):
        pygame.draw.circle(surf, rgba(25, 25, 25, 255), (x, int(h * 0.82)), int(10 * scale))
        pygame.draw.circle(surf, rgba(120, 120, 120, 255), (x, int(h * 0.82)), int(5 * scale))

    pygame.draw.rect(surf, rgba(255, 255, 255, 35), body, 2, border_radius=int(10 * scale))
    pygame.draw.rect(surf, rgba(255, 255, 255, 35), cabin, 2, border_radius=int(10 * scale))
    return surf

def make_signal_sprite():
    scale = 1.25
    w = int(34 * scale)
    h = int(90 * scale)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    pygame.draw.rect(surf, rgba(60, 60, 70, 255), (int(w * 0.44), int(h * 0.35), int(w * 0.12), int(h * 0.60)), border_radius=4)
    head = pygame.Rect(int(w * 0.18), 0, int(w * 0.64), int(h * 0.44))
    pygame.draw.rect(surf, rgba(40, 40, 50, 255), head, border_radius=10)

    cy = int(h * 0.10)
    r = int(7 * scale)
    cols = [(220, 60, 60), (240, 200, 70), (60, 220, 120)]
    for i, c in enumerate(cols):
        y = cy + i * int(18 * scale)
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*c, 70), (w // 2, y), r * 2)
        surf.blit(glow, (0, 0))
        pygame.draw.circle(surf, (*c, 230), (w // 2, y), r)
        pygame.draw.circle(surf, rgba(255, 255, 255, 70), (w // 2, y), r, 2)

    return surf

# =========================================================
# Boss (procedural cosmic "asteroid core" + glow)
#   - 3 hits to die (eaten 3 times)
# =========================================================
def make_boss_sprite(radius):
    size = int(radius * 3.2)
    size = max(220, min(900, size))
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    cx, cy = size // 2, size // 2

    # outer glow
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    glow.fill((0, 0, 0, 0))
    for i in range(70, 0, -1):
        t = i / 70.0
        a = int(110 * (1 - t))
        rr = int(radius * (1.35 + (1 - t) * 1.35))
        pygame.draw.circle(glow, rgba(255, 120, 80, a), (cx, cy), rr, 3)
    surf.blit(glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # jagged asteroid body
    pts = []
    for k in range(28):
        th = (k / 28.0) * math.tau
        wob = 1.0 + 0.22 * math.sin(th * 3.0) + 0.12 * math.sin(th * 7.0)
        rr = radius * 1.05 * wob
        x = cx + math.cos(th) * rr
        y = cy + math.sin(th) * rr
        pts.append((x, y))

    pygame.draw.polygon(surf, rgba(30, 30, 40, 255), pts)
    pygame.draw.polygon(surf, rgba(255, 255, 255, 40), pts, 2)

    # inner core
    pygame.draw.circle(surf, rgba(10, 10, 14, 255), (cx, cy), int(radius * 0.62))

    # glowing cracks
    crack = pygame.Surface((size, size), pygame.SRCALPHA)
    crack.fill((0, 0, 0, 0))
    rng = random.Random(size * 1337)
    for _ in range(9):
        th = rng.random() * math.tau
        steps = rng.randint(5, 8)
        x, y = cx, cy
        for i in range(steps):
            th += rng.uniform(-0.35, 0.35)
            d = rng.uniform(radius * 0.12, radius * 0.22)
            nx = x + math.cos(th) * d
            ny = y + math.sin(th) * d
            pygame.draw.line(crack, rgba(255, 140, 90, 120), (x, y), (nx, ny), 3)
            pygame.draw.line(crack, rgba(255, 220, 190, 55), (x, y), (nx, ny), 1)
            x, y = nx, ny
    surf.blit(crack, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # hazard eyes
    eye_y = cy - int(radius * 0.12)
    for sx in (-1, 1):
        ex = cx + sx * int(radius * 0.28)
        pygame.draw.circle(surf, rgba(255, 80, 80, 220), (ex, eye_y), int(radius * 0.11))
        pygame.draw.circle(surf, rgba(255, 255, 255, 140), (ex - 3, eye_y - 3), int(radius * 0.04))

    return surf

class Boss:
    def __init__(self, x, y, radius, speed):
        self.x, self.y = x, y
        self.radius = radius
        self.speed = speed
        self.hits_left = BOSS_HITS_TO_KILL
        self.sprite = make_boss_sprite(radius)
        self.vx, self.vy = 0.0, 0.0
        self.invuln_ms = 0  # hit 후 잠깐 무적(연타 방지)

    def update(self, px, py, dt):
        if self.invuln_ms > 0:
            self.invuln_ms = max(0, self.invuln_ms - dt)

        dx = px - self.x
        dy = py - self.y
        d = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / d, dy / d

        # 살짝 흔들리는 추적
        self.vx = ux * self.speed
        self.vy = uy * self.speed
        self.x += self.vx
        self.y += self.vy

    def draw(self, dst):
        blit_center(dst, self.sprite, int(self.x), int(self.y))

    def knockback(self, px, py):
        dx = self.x - px
        dy = self.y - py
        d = max(1.0, math.hypot(dx, dy))
        self.x += (dx / d) * 120
        self.y += (dy / d) * 120

# =========================================================
# Entities
# =========================================================
class Food:
    def __init__(self, kind, sprite, radius, x, y, vx, vy):
        self.kind = kind
        self.sprite = sprite
        self.radius = radius
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy

    def update(self):
        self.x += self.vx
        self.y += self.vy

    def draw(self, dst):
        blit_center(dst, self.sprite, int(self.x), int(self.y))

    def offscreen(self, w, h, margin=260):
        return self.x < -margin or self.x > w + margin or self.y < -margin or self.y > h + margin

class Particle:
    def __init__(self, x, y, vx, vy, life, color_rgb):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
        self.color = color_rgb

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def draw(self, dst):
        t = self.life / self.max_life
        a = int(220 * t)
        draw_circle_alpha(dst, int(self.x), int(self.y), max(1, int(3 * t)), self.color, a)

# =========================================================
# Game
# =========================================================
class Game:
    def __init__(self):
        pygame.init()
        pygame.mixer.init()

        self.windowed_size = (BASE_W, BASE_H)
        self.fullscreen = False
        self.screen = pygame.display.set_mode(self.windowed_size)
        pygame.display.set_caption("Blackhole - Boss Hunt")

        self.clock = pygame.time.Clock()

        self.font_big = pygame.font.SysFont("arial", 60, bold=True)
        self.font_mid = pygame.font.SysFont("arial", 34, bold=True)
        self.font_small = pygame.font.SysFont("arial", 20)

        self.state = "menu"  # menu / play / end
        self.diff_name = "Normal"

        self.music_on = False
        self._load_music()

        self.bg_cache = None
        self.bg_key = None

        self.sprite_cache = {}
        self.reset_run()

    def _load_music(self):
        try:
            pygame.mixer.music.load("bgm.mp3")
        except Exception:
            pass

    def toggle_music(self):
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.pause()
            self.music_on = False
        else:
            try:
                pygame.mixer.music.play(-1)
                self.music_on = True
            except Exception:
                self.music_on = False

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(self.windowed_size)
        self.bg_cache = None
        self.bg_key = None
        pygame.display.flip()

    def get_bg(self):
        w, h = self.screen.get_size()
        key = (w, h)
        if self.bg_cache is None or self.bg_key != key:
            seed = (w * 73856093) ^ (h * 19349663)
            self.bg_cache = make_space_background(w, h, seed & 0xFFFFFFFF)
            self.bg_key = key
        return self.bg_cache

    def get_sprite(self, kind):
        if kind in self.sprite_cache:
            return self.sprite_cache[kind]

        if kind == "signal":
            sp = make_signal_sprite()
        elif kind == "car":
            sp = make_car_sprite()
        elif kind == "apartment":
            sp = make_apartment_sprite()
        else:
            sp = make_red_building_sprite()

        self.sprite_cache[kind] = sp
        return sp

    def reset_run(self):
        w, h = self.screen.get_size()
        self.player_x, self.player_y = w // 2, h // 2
        self.player_radius = 18.0
        self.score = 0

        self.foods = []
        self.particles = []
        self.spawn_timer = 0

        cfg = DIFFICULTY[self.diff_name]
        self.spawn_ms = cfg["spawn_ms"]
        self.food_speed = cfg["speed"]
        self.food_cap = cfg["cap"]

        self._bh_bucket = -999
        self.blackhole_sprite = make_blackhole_sprite(self.player_radius, pygame.time.get_ticks())

        # boss
        self.boss = None
        self.boss_defeated = False

    def spawn_food(self):
        w, h = self.screen.get_size()

        if self.player_radius >= BUILDING_UNLOCK_RADIUS:
            candidates = ["signal", "car", "apartment", "red_building", "red_building"]
        else:
            candidates = ["signal", "car", "apartment"]
        kind = random.choice(candidates)

        side = random.choice(["L", "R", "T", "B"])
        margin = 150
        if side == "L":
            x, y = -margin, random.uniform(0, h)
        elif side == "R":
            x, y = w + margin, random.uniform(0, h)
        elif side == "T":
            x, y = random.uniform(0, w), -margin
        else:
            x, y = random.uniform(0, w), h + margin

        dx = self.player_x - x
        dy = self.player_y - y
        d = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / d, dy / d

        speed = self.food_speed * random.uniform(0.85, 1.25)
        vx, vy = ux * speed, uy * speed

        sprite = self.get_sprite(kind)
        r = max(10, int(min(sprite.get_width(), sprite.get_height()) * 0.28))
        self.foods.append(Food(kind, sprite, r, x, y, vx, vy))

    def spawn_boss(self):
        w, h = self.screen.get_size()
        side = random.choice(["L", "R", "T", "B"])
        margin = 220
        if side == "L":
            x, y = -margin, random.uniform(0, h)
        elif side == "R":
            x, y = w + margin, random.uniform(0, h)
        elif side == "T":
            x, y = random.uniform(0, w), -margin
        else:
            x, y = random.uniform(0, w), h + margin

        # 플레이어 100 도달 시 먹을 수 있게 boss radius는 약간 작게
        br = 86
        bs = self.food_speed * 1.15
        self.boss = Boss(x, y, br, bs)

    def can_eat(self, r_food):
        return self.player_radius >= r_food

    def absorb_food(self, food):
        gained = (food.radius * food.radius) * GROWTH_K
        self.player_radius += gained
        self.score += 1

        for _ in range(14):
            ang = random.random() * math.tau
            rr = random.uniform(food.radius * 0.3, food.radius * 0.95)
            px = food.x + math.cos(ang) * rr
            py = food.y + math.sin(ang) * rr

            dx = self.player_x - px
            dy = self.player_y - py
            d = max(1.0, math.hypot(dx, dy))
            vx = (dx / d) * random.uniform(2.2, 5.2)
            vy = (dy / d) * random.uniform(2.2, 5.2)

            col = random.choice([rgb(120, 170, 255), rgb(255, 210, 140), rgb(170, 120, 255)])
            self.particles.append(Particle(px, py, vx, vy, random.randint(20, 34), col))

    def bite_boss(self):
        # boss 1회 먹기(3회면 사망)
        self.boss.hits_left -= 1
        self.boss.invuln_ms = 500
        self.boss.knockback(self.player_x, self.player_y)

        # 보스 먹을 때 성장 소량
        self.player_radius += 5.0

        # 이펙트
        for _ in range(30):
            ang = random.random() * math.tau
            rr = random.uniform(self.boss.radius * 0.2, self.boss.radius * 0.9)
            px = self.boss.x + math.cos(ang) * rr
            py = self.boss.y + math.sin(ang) * rr
            dx = self.player_x - px
            dy = self.player_y - py
            d = max(1.0, math.hypot(dx, dy))
            vx = (dx / d) * random.uniform(3.0, 6.0)
            vy = (dy / d) * random.uniform(3.0, 6.0)
            self.particles.append(Particle(px, py, vx, vy, random.randint(22, 40), rgb(255, 170, 120)))

        if self.boss.hits_left <= 0:
            self.boss_defeated = True
            self.state = "end"

    def update_blackhole_sprite(self):
        bucket = int(self.player_radius // 5)
        now = pygame.time.get_ticks()
        if bucket != self._bh_bucket or (now % 140 < 16):
            self.blackhole_sprite = make_blackhole_sprite(self.player_radius, now)
            self._bh_bucket = bucket

    def update_play(self, dt):
        w, h = self.screen.get_size()

        mx, my = pygame.mouse.get_pos()
        self.player_x = clamp(mx, 0, w)
        self.player_y = clamp(my, 0, h)

        # boss trigger
        if (self.boss is None) and (self.player_radius >= BOSS_TRIGGER_RADIUS) and (not self.boss_defeated):
            self.spawn_boss()

        # spawn foods (boss 등장 후에도 계속 나오게 유지)
        self.spawn_timer += dt
        if self.spawn_timer >= self.spawn_ms:
            self.spawn_timer = 0
            if len(self.foods) < self.food_cap:
                self.spawn_food()

        # foods update + collision
        alive = []
        for f in self.foods:
            f.update()
            rr = self.player_radius + f.radius
            if dist2(self.player_x, self.player_y, f.x, f.y) <= rr * rr:
                if self.can_eat(f.radius):
                    self.absorb_food(f)
                else:
                    self.player_radius = max(10.0, self.player_radius * HIT_PENALTY)
                    dx = f.x - self.player_x
                    dy = f.y - self.player_y
                    d = max(1.0, math.hypot(dx, dy))
                    f.vx = (dx / d) * self.food_speed * 1.45
                    f.vy = (dy / d) * self.food_speed * 1.45
                    alive.append(f)
                continue
            if not f.offscreen(w, h):
                alive.append(f)
        self.foods = alive

        # boss update + collision
        if self.boss is not None:
            self.boss.update(self.player_x, self.player_y, dt)

            rr = self.player_radius + self.boss.radius
            if dist2(self.player_x, self.player_y, self.boss.x, self.boss.y) <= rr * rr:
                if self.can_eat(self.boss.radius) and self.boss.invuln_ms == 0:
                    self.bite_boss()
                else:
                    # boss bump penalty
                    self.player_radius = max(10.0, self.player_radius * 0.993)
                    self.boss.knockback(self.player_x, self.player_y)

        # particles
        newp = []
        for p in self.particles:
            dx = self.player_x - p.x
            dy = self.player_y - p.y
            d = max(1.0, math.hypot(dx, dy))
            p.vx += (dx / d) * 0.16
            p.vy += (dy / d) * 0.16
            p.update()
            if p.life > 0:
                newp.append(p)
        self.particles = newp

        self.update_blackhole_sprite()

    def draw_hud(self):
        txt = f"Radius: {int(self.player_radius)}  |  Boss: {'-' if self.boss is None else self.boss.hits_left}  |  Score: {self.score}  |  Diff: {self.diff_name}"
        self.screen.blit(self.font_small.render(txt, True, rgb(245, 245, 245)), (18, 14))
        self.screen.blit(self.font_small.render("F11 Fullscreen | M Music | ESC Exit", True, rgb(210, 210, 210)), (18, 38))

        if self.boss is not None:
            # boss hp bar
            w, _ = self.screen.get_size()
            bar_w, bar_h = 320, 10
            x = w - bar_w - 18
            y = 44
            t = self.boss.hits_left / BOSS_HITS_TO_KILL
            draw_rect_alpha(self.screen, pygame.Rect(x, y, bar_w, bar_h), (255, 255, 255), 35, radius=6)
            draw_rect_alpha(self.screen, pygame.Rect(x, y, int(bar_w * t), bar_h), (255, 130, 90), 170, radius=6)

    def draw_blackhole(self):
        wob = math.sin(pygame.time.get_ticks() * 0.004) * 1.6
        blit_center(self.screen, self.blackhole_sprite, int(self.player_x), int(self.player_y + wob))

    def draw_menu(self):
        w, h = self.screen.get_size()
        self.screen.blit(self.get_bg(), (0, 0))

        title = self.font_big.render("BLACKHOLE", True, rgb(245, 245, 245))
        self.screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 190)))

        sub = self.font_small.render("Reach radius 100 -> Boss appears. Eat boss 3 times to win.", True, rgb(220, 220, 220))
        self.screen.blit(sub, sub.get_rect(center=(w // 2, h // 2 - 145)))

        btn_w, btn_h = 320, 70
        y0 = h // 2 - 80
        gap = 18
        mouse = pygame.mouse.get_pos()
        mouse_down = pygame.mouse.get_pressed()[0]

        self.btn_easy = FancyButton((w // 2 - btn_w // 2, y0 + (btn_h + gap) * 0, btn_w, btn_h),
                                    "Easy", self.font_mid, base_rgb=rgb(40, 40, 58), accent_rgb=rgb(120, 170, 255))
        self.btn_normal = FancyButton((w // 2 - btn_w // 2, y0 + (btn_h + gap) * 1, btn_w, btn_h),
                                      "Normal", self.font_mid, base_rgb=rgb(40, 40, 58), accent_rgb=rgb(120, 170, 255))
        self.btn_hard = FancyButton((w // 2 - btn_w // 2, y0 + (btn_h + gap) * 2, btn_w, btn_h),
                                    "Hard", self.font_mid, base_rgb=rgb(40, 40, 58), accent_rgb=rgb(120, 170, 255))

        self.btn_easy.draw(self.screen, mouse, mouse_down)
        self.btn_normal.draw(self.screen, mouse, mouse_down)
        self.btn_hard.draw(self.screen, mouse, mouse_down)

    def draw_end(self):
        w, h = self.screen.get_size()
        bg = self.get_bg().copy()

        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill(rgba(0, 0, 0, 175))
        bg.blit(overlay, (0, 0))
        self.screen.blit(bg, (0, 0))

        if self.boss_defeated:
            t1 = self.font_big.render("BOSS DEFEATED", True, rgb(245, 245, 245))
        else:
            t1 = self.font_big.render("THE END", True, rgb(245, 245, 245))

        t2 = self.font_big.render("MADE BY ONYU", True, rgb(245, 245, 245))
        info = self.font_small.render(f"Final Radius: {int(self.player_radius)}   Score: {self.score}", True, rgb(210, 210, 210))

        self.screen.blit(t1, t1.get_rect(center=(w // 2, h // 2 - 165)))
        self.screen.blit(t2, t2.get_rect(center=(w // 2, h // 2 - 105)))
        self.screen.blit(info, info.get_rect(center=(w // 2, h // 2 - 55)))

        btn_w, btn_h = 320, 70
        mouse = pygame.mouse.get_pos()
        mouse_down = pygame.mouse.get_pressed()[0]

        self.btn_restart = FancyButton((w // 2 - btn_w - 20, h // 2 + 20, btn_w, btn_h),
                                       "RESTART", self.font_mid, base_rgb=rgb(40, 40, 58), accent_rgb=rgb(120, 170, 255))
        self.btn_exit = FancyButton((w // 2 + 20, h // 2 + 20, btn_w, btn_h),
                                    "EXIT", self.font_mid, base_rgb=rgb(70, 30, 30), accent_rgb=rgb(220, 90, 90))

        self.btn_restart.draw(self.screen, mouse, mouse_down)
        self.btn_exit.draw(self.screen, mouse, mouse_down)

    def run(self):
        while True:
            dt = self.clock.tick(FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    if event.key == pygame.K_F11:
                        self.toggle_fullscreen()
                    if event.key == pygame.K_m:
                        self.toggle_music()

                if self.state == "menu":
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if self.btn_easy.hit(event.pos):
                            self.diff_name = "Easy"
                            self.reset_run()
                            self.state = "play"
                        elif self.btn_normal.hit(event.pos):
                            self.diff_name = "Normal"
                            self.reset_run()
                            self.state = "play"
                        elif self.btn_hard.hit(event.pos):
                            self.diff_name = "Hard"
                            self.reset_run()
                            self.state = "play"

                elif self.state == "end":
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if self.btn_restart.hit(event.pos):
                            self.reset_run()
                            self.state = "menu"
                        elif self.btn_exit.hit(event.pos):
                            pygame.quit()
                            sys.exit()

            if self.state == "menu":
                self.draw_menu()

            elif self.state == "play":
                self.screen.blit(self.get_bg(), (0, 0))
                self.update_play(dt)

                for f in self.foods:
                    f.draw(self.screen)
                if self.boss is not None:
                    self.boss.draw(self.screen)

                for p in self.particles:
                    p.draw(self.screen)

                self.draw_blackhole()
                self.draw_hud()

            else:
                self.draw_end()

            pygame.display.flip()

if __name__ == "__main__":
    Game().run()