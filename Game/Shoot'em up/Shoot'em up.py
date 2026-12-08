import os
import random
import math
import pygame

# -----------------------------
# Config
# -----------------------------
W, H = 960, 540
FPS = 60
MAX_DT = 1 / 30          # évite les "sauts" si la fenêtre freeze / est déplacée

PLAYER_SPEED = 430
BULLET_SPEED = 760

ENEMY_SPEED_MIN = 120
ENEMY_SPEED_MAX = 260

FIRE_COOLDOWN_BASE = 0.17
SPAWN_BASE = 0.85
SPAWN_MIN = 0.16

PLAYER_LIVES = 3
PLAYER_MAX_LIVES = 5
BOSS_EVERY_KILLS = 30

POWERUP_DROP_CHANCE = 0.20
POWERUP_LIFETIME = 10.0

PU_WEAPON = "WEAPON"   # +1 niveau d'arme (max 5)
PU_SHIELD = "SHIELD"   # bouclier (timer)
PU_LIFE = "LIFE"       # +1 vie (rare)
POWERUP_TYPES = [PU_WEAPON, PU_SHIELD, PU_LIFE]
POWERUP_WEIGHTS = [48, 42, 10]

# Boss bullets
BOSS_BULLET_SPEED = 520
BOSS_SHOOT_BASE = 0.95  # secondes (diminue avec la difficulté)

HIGHSCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

# -----------------------------
# Helpers
# -----------------------------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def make_starfield(n=140):
    return [[random.uniform(0, W), random.uniform(0, H), random.choice([1, 2, 3])] for _ in range(n)]

def angle_to_vec(a_rad):
    return math.cos(a_rad), math.sin(a_rad)

def norm(dx, dy):
    d = math.hypot(dx, dy) or 1.0
    return dx / d, dy / d

def load_highscore():
    try:
        with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0

def save_highscore(value):
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            f.write(str(int(value)))
    except OSError:
        pass

# -----------------------------
# Sprites des vaisseaux
# Dessinés une seule fois au lancement, en sur-échantillonnage x3 puis réduits
# (smoothscale) pour obtenir des contours lissés. Les hitbox ne changent pas.
# -----------------------------
SS = 3  # facteur de sur-échantillonnage

def shade(col, k):
    return tuple(clamp(int(c * k), 0, 255) for c in col)

def mirror(pts, cy):
    return [(x, 2 * cy - y) for x, y in pts]


class Pen:
    """Petit outil de dessin en coordonnées 'logiques' (taille finale du sprite)."""
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.surf = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)

    def _p(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, col, pts, width=0):
        pygame.draw.polygon(self.surf, col, self._p(pts), width * SS)

    def shape(self, fill, edge, pts):
        self.poly(fill, pts)
        self.poly(edge, pts, 1)

    def circle(self, col, c, r, width=0):
        pygame.draw.circle(self.surf, col, (c[0] * SS, c[1] * SS), r * SS, width * SS)

    def ellipse(self, col, rect, width=0):
        pygame.draw.ellipse(self.surf, col, [v * SS for v in rect], width * SS)

    def rect(self, col, rect, width=0, radius=0):
        pygame.draw.rect(self.surf, col, [v * SS for v in rect], width * SS, border_radius=radius * SS)

    def line(self, col, a, b, width=1):
        pygame.draw.line(self.surf, col, (a[0] * SS, a[1] * SS), (b[0] * SS, b[1] * SS), width * SS)

    def done(self):
        return pygame.transform.smoothscale(self.surf, (self.w, self.h))


def silhouette(img, color=(255, 255, 255)):
    """Silhouette unie (pour le flash quand un vaisseau est touché)."""
    return pygame.mask.from_surface(img).to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))


def paint_player(bank):
    """Chasseur du joueur, pointe vers la droite. bank: -1 (descend), 0, 1 (monte)."""
    p = Pen(56, 36)
    cy = 18
    hull, dark, light = (205, 220, 240), (40, 55, 80), (245, 250, 255)
    belly, accent, wing = (150, 170, 200), (70, 130, 220), (95, 115, 160)

    # inclinaison : l'aile côté "virage" se raccourcit (effet de perspective)
    k_top = 1 - 0.32 * bank
    k_bot = 1 + 0.32 * bank * 0.3 if bank > 0 else 1 + 0.32 * bank

    def wing_pts(pts, k):
        return [(x, cy + (y - cy) * k) for x, y in pts]

    top_wing = [(12, 15), (5, 1.5), (15, 1.5), (35, 14)]
    stripe = [(6, 3), (14, 3), (19, 6.5), (9, 6.5)]
    for k, mir in ((k_bot, True), (k_top, False)):
        w_pts = mirror(top_wing, cy) if mir else top_wing
        s_pts = mirror(stripe, cy) if mir else stripe
        p.shape(wing if not mir else shade(wing, 0.8), dark, wing_pts(w_pts, k))
        p.poly(accent, wing_pts(s_pts, k))
        tip = wing_pts([(6, 2.5)] if not mir else [(6, 33.5)], k)[0]
        p.circle((255, 90, 90) if not mir else (90, 255, 140), tip, 1.3)

    body = [(55, 18), (44, 12.5), (24, 10.5), (10, 12.5), (5, 15.5), (5, 20.5),
            (10, 23.5), (24, 25.5), (44, 23.5)]
    p.poly(hull, body)
    p.poly(belly, [(55, 18), (44, 23.5), (24, 25.5), (10, 23.5), (5, 20.5), (5, 18)])
    p.poly(dark, body, 1)
    p.line(light, (22, 12.5), (44, 14), 1)
    p.poly(accent, [(13, 13), (20, 12), (20, 24), (13, 23)])
    # cockpit
    p.ellipse((40, 120, 190), (27, 12, 17, 9))
    p.ellipse((110, 210, 255), (29, 13, 12, 6))
    p.ellipse((235, 250, 255), (33, 13.6, 6, 2.6))
    p.ellipse(dark, (27, 12, 17, 9), 1)
    # canon + tuyère
    p.rect((120, 130, 150), (42, 21, 10, 2.4), radius=1)
    p.rect((80, 85, 100), (1.5, 13.5, 6, 9), radius=1)
    p.rect((30, 30, 40), (1.5, 15, 2.5, 6))
    return p.done()


def paint_enemy(kind):
    """Vaisseaux ennemis, tous orientés vers la gauche."""
    if kind == "small":                       # petit chasseur en flèche
        p = Pen(36, 26); cy = 13
        col, dark = (225, 75, 95), (80, 20, 35)
        wing = [(15, 9), (27, 1), (31, 2), (27, 10)]
        p.shape(shade(col, 0.75), dark, wing)
        p.shape(shade(col, 0.75), dark, mirror(wing, cy))
        body = [(1, 13), (13, 8), (29, 7), (34, 10), (34, 16), (29, 19), (13, 18)]
        p.shape(col, dark, body)
        p.poly(shade(col, 0.8), [(1, 13), (13, 18), (29, 19), (34, 16), (34, 13)])
        p.ellipse((255, 225, 110), (8, 10.5, 8, 5))
        p.ellipse((255, 255, 220), (9.5, 11.2, 3, 1.8))
        return p.done()

    if kind == "zigzag":                      # chevron agile
        p = Pen(36, 26); cy = 13
        col, dark = (255, 155, 60), (100, 50, 10)
        outer = [(1, 13), (31, 1), (35, 3), (24, 13), (35, 23), (31, 25)]
        p.shape(col, dark, outer)
        p.poly(shade(col, 0.75), [(1, 13), (24, 13), (35, 23), (31, 25)])
        p.poly((255, 230, 140), [(7, 13), (27, 5), (21, 13), (27, 21)])
        p.circle((255, 70, 50), (13, 13), 2.6)
        p.circle((255, 220, 200), (12.4, 12.4), 0.9)
        return p.done()

    if kind == "sine":                        # soucoupe
        p = Pen(36, 26); cy = 13
        col, dark = (60, 200, 185), (15, 70, 70)
        p.ellipse(shade(col, 0.7), (1, 11, 34, 11))
        p.ellipse(col, (1, 9.5, 34, 10))
        p.ellipse(dark, (1, 9.5, 34, 12.5), 1)
        p.ellipse((170, 240, 255), (10, 3, 16, 12))
        p.ellipse((230, 255, 255), (13, 4.5, 6, 4))
        p.ellipse(dark, (10, 3, 16, 12), 1)
        p.rect(col, (8, 11, 20, 3))
        for i, x in enumerate((5, 11, 18, 25, 31)):
            p.circle((255, 240, 120) if i % 2 == 0 else (255, 120, 200), (x, 16), 1.4)
        return p.done()

    if kind == "mid":                         # chasseur lourd à ailes inversées
        p = Pen(44, 32); cy = 16
        col, dark = (200, 55, 75), (80, 15, 30)
        wing = [(16, 11), (27, 1), (35, 2), (33, 12)]
        p.shape(shade(col, 0.7), dark, wing)
        p.shape(shade(col, 0.7), dark, mirror(wing, cy))
        p.poly((255, 200, 90), [(26, 2.5), (33, 3), (32, 6), (24, 5.5)])
        p.poly((255, 200, 90), mirror([(26, 2.5), (33, 3), (32, 6), (24, 5.5)], cy))
        body = [(1, 16), (12, 10), (36, 10), (42, 13), (42, 19), (36, 22), (12, 22)]
        p.shape(col, dark, body)
        p.poly(shade(col, 0.8), [(1, 16), (12, 22), (36, 22), (42, 19), (42, 16)])
        p.rect((70, 70, 85), (36, 10.5, 6, 4), radius=1)
        p.rect((70, 70, 85), (36, 17.5, 6, 4), radius=1)
        p.ellipse((255, 225, 110), (8, 13, 11, 6))
        p.ellipse((255, 255, 220), (10, 14, 4, 2))
        p.line(dark, (22, 11), (22, 21), 1)
        return p.done()

    if kind == "shooter":                     # tourelle volante avec canon
        p = Pen(44, 32); cy = 16
        col, dark = (175, 80, 235), (50, 20, 75)
        pod = [(18, 3), (34, 2), (40, 6), (34, 10), (20, 10)]
        p.shape(shade(col, 0.7), dark, pod)
        p.shape(shade(col, 0.7), dark, mirror(pod, cy))
        p.rect((90, 85, 105), (0.5, 14, 14, 4), radius=1)       # canon
        p.rect((50, 45, 60), (0.5, 13, 3, 6), radius=1)
        body = [(8, 16), (16, 8), (36, 8), (42, 12), (42, 20), (36, 24), (16, 24)]
        p.shape(col, dark, body)
        p.poly(shade(col, 0.8), [(8, 16), (16, 24), (36, 24), (42, 20), (42, 16)])
        p.circle((255, 120, 240), (22, 16), 5)
        p.circle((255, 220, 255), (21, 15), 2)
        p.circle(dark, (22, 16), 5, 1)
        return p.done()

    # big : cuirassé blindé
    p = Pen(54, 40); cy = 20
    col, dark = (150, 70, 80), (55, 20, 30)
    plate = (110, 115, 130)
    body = [(2, 20), (11, 7), (40, 4), (51, 10), (52, 30), (40, 36), (11, 33)]
    p.shape(col, dark, body)
    p.poly(shade(col, 0.78), [(2, 20), (11, 33), (40, 36), (52, 30), (52, 20)])
    p.shape(plate, dark, [(14, 8), (38, 6), (38, 14), (16, 15)])
    p.shape(shade(plate, 0.8), dark, [(14, 32), (38, 34), (38, 26), (16, 25)])
    for x in (20, 26, 32):
        p.circle(dark, (x, 10), 0.9)
        p.circle(dark, (x, 30), 0.9)
    p.rect((80, 80, 95), (0, 9, 10, 3), radius=1)               # canons
    p.rect((80, 80, 95), (0, 28, 10, 3), radius=1)
    p.rect((30, 10, 15), (6, 17, 16, 6), radius=2)               # visière
    p.rect((255, 60, 60), (8, 18.5, 12, 3), radius=1)
    p.rect((90, 90, 105), (48, 13, 6, 5), radius=1)              # réacteurs
    p.rect((90, 90, 105), (48, 22, 6, 5), radius=1)
    return p.done()


def paint_boss(enraged):
    """Vaisseau-mère du boss, orienté vers la gauche (le noyau est animé à part)."""
    p = Pen(190, 120); cy = 60
    if enraged:
        hull, plate, dark = (200, 75, 60), (140, 50, 45), (60, 15, 15)
    else:
        hull, plate, dark = (215, 135, 70), (160, 95, 50), (70, 35, 20)
    metal = (95, 95, 110)

    fin = [(98, 26), (124, 1), (160, 3), (152, 28)]
    p.shape(plate, dark, fin)
    p.shape(shade(plate, 0.8), dark, mirror(fin, cy))
    p.poly((255, 210, 120), [(126, 4), (156, 5), (154, 10), (122, 9)])
    p.poly((255, 210, 120), mirror([(126, 4), (156, 5), (154, 10), (122, 9)], cy))

    for y in (36, 70):                                            # réacteurs
        p.shape(metal, dark, [(170, y), (189, y + 2), (189, y + 12), (170, y + 14)])

    body = [(10, 60), (30, 34), (72, 20), (150, 18), (178, 32), (186, 60),
            (178, 88), (150, 102), (72, 100), (30, 86)]
    p.poly(hull, body)
    p.poly(shade(hull, 0.78), [(10, 60), (30, 86), (72, 100), (150, 102), (178, 88), (186, 60)])
    p.poly(dark, body, 1)
    # proue blindée
    p.shape(plate, dark, [(10, 60), (30, 34), (50, 38), (38, 60), (50, 82), (30, 86)])
    # panneaux
    for x in (64, 132):
        p.line(dark, (x, 24), (x, 96), 1)
    p.line(dark, (64, 36), (132, 36), 1)
    p.line(dark, (64, 84), (132, 84), 1)
    for x in range(70, 130, 10):                                  # hublots
        p.circle((255, 235, 160), (x, 29), 1.6)
        p.circle((255, 235, 160), (x, 91), 1.6)
    for x, y in ((140, 30), (140, 90), (160, 40), (160, 80), (56, 48), (56, 72)):
        p.circle(dark, (x, y), 1.4)
    # logement du noyau
    p.ellipse((25, 20, 30), (70, 38, 50, 44))
    p.ellipse(dark, (70, 38, 50, 44), 2)
    # canons (alignés sur les points de tir)
    for oy in (-30, 0, 30):
        p.rect(metal, (2, cy + oy - 5, 30, 10), radius=2)
        p.rect(shade(metal, 0.6), (0, cy + oy - 6.5, 7, 13), radius=2)
        p.line((160, 160, 175), (8, cy + oy - 3), (30, cy + oy - 3), 1)
    return p.done()


SPRITES = {}

def build_sprites():
    """À appeler après pygame.init()."""
    for bank in (-1, 0, 1):
        SPRITES[("player", bank)] = paint_player(bank)
    SPRITES["life"] = pygame.transform.smoothscale(SPRITES[("player", 0)], (30, 19))
    for kind in ("small", "mid", "big", "zigzag", "sine", "shooter"):
        img = paint_enemy(kind)
        SPRITES[("enemy", kind)] = img
        SPRITES[("enemy_flash", kind)] = silhouette(img)
    for enraged in (False, True):
        img = paint_boss(enraged)
        SPRITES[("boss", enraged)] = img
        SPRITES[("boss_flash", enraged)] = silhouette(img, (255, 240, 220))


def blit_center(surf, img, x, y):
    surf.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2)))


def draw_flame(surf, x, y, length, thickness, t, direction=-1):
    """Flamme de réacteur animée. direction=-1 : la flamme part vers la gauche."""
    flick = 0.75 + 0.25 * math.sin(t * 47) * math.sin(t * 31)
    L = length * flick
    for k, col in ((1.0, (255, 110, 40)), (0.68, (255, 190, 80)), (0.36, (255, 250, 220))):
        th = thickness * k
        pygame.draw.polygon(surf, col, [(x, y - th), (x + direction * L * k, y), (x, y + th)])

# -----------------------------
# Effets
# -----------------------------
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size")

    def __init__(self, x, y, color, speed=220, life=0.6, size=3):
        a = random.uniform(0, math.tau)
        s = random.uniform(0.3, 1.0) * speed
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * s, math.sin(a) * s
        self.life = self.max_life = random.uniform(0.5, 1.0) * life
        self.color = color
        self.size = size

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.96
        self.vy *= 0.96
        self.life -= dt

    def draw(self, surf):
        k = max(0.0, self.life / self.max_life)
        r = max(1, int(self.size * k + 0.5))
        c = tuple(int(ch * (0.4 + 0.6 * k)) for ch in self.color)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), r)


def explode(particles, x, y, color, n=18, speed=240, life=0.6, size=3):
    for _ in range(n):
        particles.append(Particle(x, y, color, speed, life, size))


class FloatingText:
    def __init__(self, x, y, text, color, font):
        self.x, self.y = x, y
        self.img = font.render(text, True, color)
        self.life = 0.8

    def update(self, dt):
        self.y -= 40 * dt
        self.life -= dt

    def draw(self, surf):
        img = self.img.copy()
        img.set_alpha(int(255 * clamp(self.life / 0.8, 0, 1)))
        surf.blit(img, (self.x - img.get_width() // 2, self.y - img.get_height() // 2))

# -----------------------------
# Entities
# -----------------------------
class Player:
    def __init__(self):
        self.w, self.h = 46, 30
        self.x = 90
        self.y = H // 2
        self.lives = PLAYER_LIVES
        self.invuln = 0.0
        self.weapon_level = 1  # 1..5
        self.shield_time = 0.0
        self.t = 0.0
        self.move_x = self.move_y = 0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w // 2), int(self.y - self.h // 2), self.w, self.h)

    @property
    def hitbox(self):
        # hitbox plus petite que le sprite : plus juste pour esquiver les tirs
        return self.rect.inflate(-18, -14)

    def has_shield(self):
        return self.shield_time > 0

    def fire_cooldown(self):
        return max(0.07, FIRE_COOLDOWN_BASE - (self.weapon_level - 1) * 0.02)

    def update(self, dt, keys):
        self.t += dt
        # WASD + ZQSD + flèches (AZERTY friendly)
        vx = vy = 0
        left = keys[pygame.K_LEFT] or keys[pygame.K_a] or keys[pygame.K_q]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        up = keys[pygame.K_UP] or keys[pygame.K_w] or keys[pygame.K_z]
        down = keys[pygame.K_DOWN] or keys[pygame.K_s]

        if left:  vx -= 1
        if right: vx += 1
        if up:    vy -= 1
        if down:  vy += 1

        self.move_x, self.move_y = vx, vy   # pour l'inclinaison et la flamme

        if vx and vy:
            vx *= 0.7071
            vy *= 0.7071

        self.x += vx * PLAYER_SPEED * dt
        self.y += vy * PLAYER_SPEED * dt

        self.x = clamp(self.x, self.w // 2, W - self.w // 2)
        self.y = clamp(self.y, self.h // 2 + 4, H - self.h // 2 - 4)

        self.invuln = max(0.0, self.invuln - dt)
        self.shield_time = max(0.0, self.shield_time - dt)

    def draw(self, surf):
        r = self.rect
        visible = not (self.invuln > 0 and int(self.invuln * 22) % 2 == 0)

        if visible:
            # flamme : plus longue quand on accélère, plus courte quand on freine
            boost = {1: 1.6, 0: 1.0, -1: 0.55}[getattr(self, "move_x", 0)]
            draw_flame(surf, self.x - 27, self.y, 14 * boost, 4.5, self.t)
            bank = -getattr(self, "move_y", 0)   # monte -> 1, descend -> -1
            blit_center(surf, SPRITES[("player", bank)], self.x, self.y)

        if self.has_shield():
            # bulle translucide, clignote pendant les 2 dernières secondes
            if self.shield_time > 2.0 or int(self.shield_time * 8) % 2 == 0:
                pulse = 36 + int(math.sin(self.t * 6) * 2)
                bubble = pygame.Surface((pulse * 2 + 4, pulse * 2 + 4), pygame.SRCALPHA)
                c = (pulse + 2, pulse + 2)
                pygame.draw.circle(bubble, (140, 240, 190, 40), c, pulse)
                pygame.draw.circle(bubble, (140, 240, 190, 200), c, pulse, 2)
                pygame.draw.arc(bubble, (230, 255, 240, 220),
                                (c[0] - pulse + 6, c[1] - pulse + 6, pulse * 2 - 12, pulse * 2 - 12),
                                1.9, 2.9, 2)
                blit_center(surf, bubble, self.x, self.y)


class Bullet:
    def __init__(self, x, y, vx=1.0, vy=0.0, damage=1):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.damage = damage
        self.w, self.h = 12, 4

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y - self.h // 2), self.w, self.h)

    def update(self, dt):
        self.x += self.vx * BULLET_SPEED * dt
        self.y += self.vy * BULLET_SPEED * dt

    def draw(self, surf):
        col = (255, 240, 120) if self.damage == 1 else (255, 200, 90)
        pygame.draw.rect(surf, col, self.rect, border_radius=2)


class RoundBullet:
    """Projectile ennemi rond (ennemis tireurs et boss)."""
    def __init__(self, x, y, vx, vy, r, speed, color, edge=None):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.r = r
        self.speed = speed
        self.color = color
        self.edge = edge

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.r), int(self.y - self.r), self.r * 2, self.r * 2)

    def update(self, dt):
        self.x += self.vx * self.speed * dt
        self.y += self.vy * self.speed * dt

    def offscreen(self, margin=100):
        return self.x < -margin or self.x > W + margin or self.y < -margin or self.y > H + margin

    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), self.r)
        if self.edge:
            pygame.draw.circle(surf, self.edge, (int(self.x), int(self.y)), self.r, 2)


def EnemyBullet(x, y, vx, vy):
    return RoundBullet(x, y, vx, vy, r=5, speed=420, color=(255, 160, 240))


def BossBullet(x, y, vx, vy, r=7, speed=BOSS_BULLET_SPEED):
    return RoundBullet(x, y, vx, vy, r=r, speed=speed, color=(255, 210, 120), edge=(60, 40, 20))


class Enemy:
    def __init__(self, level_factor=0.0):
        self.kind = random.choices(
            ["small", "mid", "big", "zigzag", "sine", "shooter"],
            weights=[22, 30, 18, 12, 12, 6 + int(level_factor * 6)],
            k=1
        )[0]

        if self.kind in ("small", "zigzag", "sine"):
            self.w, self.h = 30, 20
            self.hp = 1
        elif self.kind in ("mid", "shooter"):
            self.w, self.h = 38, 26
            self.hp = 2
        else:
            self.w, self.h = 46, 32
            self.hp = 3
        self.hp_max = self.hp

        self.x = W + self.w + random.randrange(0, 90)
        self.y = random.randrange(50, H - 50)

        base = random.uniform(ENEMY_SPEED_MIN, ENEMY_SPEED_MAX)
        self.vx = -(base + level_factor * 90.0)

        self.flash = 0.0
        self.t = 0.0

        # amplitude bornée pour que la trajectoire reste dans l'écran
        self.amp = random.uniform(40, 120)
        self.base_y = clamp(self.y, 35 + self.amp * 0.6, H - 35 - self.amp * 0.6) \
            if self.kind == "sine" else clamp(self.y, 35 + self.amp, H - 35 - self.amp)
        self.freq = random.uniform(1.4, 3.2)

        self.shoot_cd = max(0.8, random.uniform(1.0, 1.8) - level_factor * 0.2)
        self.shoot_timer = random.uniform(0.4, 1.2)

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w // 2), int(self.y - self.h // 2), self.w, self.h)

    @property
    def score_value(self):
        return {"small": 10, "zigzag": 14, "sine": 12, "mid": 15, "shooter": 22, "big": 25}[self.kind]

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.flash = max(0.0, self.flash - dt)

        if self.kind == "zigzag":
            # vrai zigzag (onde triangulaire) au lieu d'une sinusoïde
            p = (self.t * self.freq * 0.35) % 1.0
            tri = 4 * abs(p - 0.5) - 1
            self.y = self.base_y + tri * self.amp
        elif self.kind == "sine":
            self.y = self.base_y + math.sin(self.t * self.freq) * (self.amp * 0.6)

        self.y = clamp(self.y, 35, H - 35)

    def update_shoot(self, dt):
        # ne tire que s'il est visible à l'écran et devant le joueur
        if self.kind != "shooter" or self.x > W - 10 or self.x < 120:
            return False
        self.shoot_timer -= dt
        if self.shoot_timer <= 0:
            self.shoot_timer = self.shoot_cd
            return True
        return False

    def hit(self, dmg):
        self.hp -= dmg
        self.flash = 0.06
        return self.hp <= 0

    COLORS = {
        "small": (225, 75, 95), "zigzag": (255, 155, 60), "sine": (60, 200, 185),
        "mid": (200, 55, 75), "shooter": (175, 80, 235), "big": (150, 70, 80),
    }

    @property
    def color(self):
        return self.COLORS[self.kind]

    def draw(self, surf):
        r = self.rect
        img = SPRITES[("enemy", self.kind)]
        # réacteur(s) à l'arrière (côté droit)
        rear = self.x + img.get_width() / 2 - 2
        if self.kind == "sine":
            pass  # soucoupe : pas de réacteur
        elif self.kind in ("mid", "big"):
            dy = 6 if self.kind == "mid" else 4.5
            for s in (-1, 1):
                draw_flame(surf, rear, self.y + s * dy, 8, 2.5, self.t + s, direction=1)
        else:
            draw_flame(surf, rear - 2, self.y, 8, 3, self.t, direction=1)

        blit_center(surf, img, self.x, self.y)
        if self.flash > 0:
            blit_center(surf, SPRITES[("enemy_flash", self.kind)], self.x, self.y)
        # le tireur charge son tir (orbe qui grossit)
        if self.kind == "shooter" and self.x < W - 10 and self.shoot_timer < 0.35:
            k = 1 - self.shoot_timer / 0.35
            pygame.draw.circle(surf, (255, 160, 240), (int(self.x - 22), int(self.y)), int(2 + 4 * k))

        if self.hp_max > 1 and self.hp < self.hp_max:
            fill = int(r.width * self.hp / self.hp_max)
            pygame.draw.rect(surf, (40, 40, 50), (r.left, r.top - 6, r.width, 3))
            pygame.draw.rect(surf, (120, 240, 140), (r.left, r.top - 6, fill, 3))


class Boss:
    def __init__(self, level_factor=0.0, boss_number=1):
        self.w, self.h = 150, 90
        self.x = W + 220
        self.y = H // 2
        self.vx = -(90 + level_factor * 20.0)
        self.target_x = W - 210

        self.hover_t = 0.0            # démarre à 0 à l'arrivée (évite la téléportation verticale)
        self.arrived = False
        self.hp_max = int(110 + level_factor * 80 + (boss_number - 1) * 60)
        self.hp = self.hp_max
        self.flash = 0.0
        self.number = boss_number

        self.shoot_timer = 1.2
        self.pattern = 0
        self.spiral_angle = 0.0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w // 2), int(self.y - self.h // 2), self.w, self.h)

    @property
    def enraged(self):
        return self.hp <= self.hp_max * 0.5

    def update(self, dt):
        self.flash = max(0.0, self.flash - dt)

        if not self.arrived:
            self.x += self.vx * dt
            if self.x <= self.target_x:
                self.x = self.target_x
                self.arrived = True
        else:
            self.hover_t += dt
            speed = 2.2 if self.enraged else 1.6
            self.y = H // 2 + math.sin(self.hover_t * speed) * 140

    def ready_to_shoot(self, dt, level_factor):
        if not self.arrived:
            return False
        cd = max(0.35, BOSS_SHOOT_BASE - level_factor * 0.25)
        if self.enraged:
            cd *= 0.7
        self.shoot_timer -= dt
        if self.shoot_timer <= 0:
            self.shoot_timer = cd
            return True
        return False

    def emit_bullets(self, target_x, target_y):
        """Retourne une liste de projectiles selon un pattern."""
        bullets = []
        sx = self.x - 92          # bout des canons du sprite
        sy = self.y
        n_patterns = 4 if self.enraged else 3

        if self.pattern == 0:          # éventail
            spread = (-32, -16, 0, 16, 32) if self.enraged else (-24, -12, 0, 12, 24)
            for deg in spread:
                vx, vy = angle_to_vec(math.radians(180 + deg))
                bullets.append(BossBullet(sx, sy, vx, vy, r=7))

        elif self.pattern == 1:        # tir visé (3 balles)
            vx, vy = norm(target_x - sx, target_y - sy)
            ang = math.atan2(vy, vx)
            for da in (-0.18, 0.0, 0.18):
                vvx, vvy = angle_to_vec(ang + da)
                bullets.append(BossBullet(sx, sy, vvx, vvy, r=6))

        elif self.pattern == 2:        # "mur" vertical convergeant
            for off in (-60, -20, 20, 60):
                vx, vy = norm(target_x - sx, target_y - (sy + off))
                bullets.append(BossBullet(sx, sy + off, vx, vy, r=6))

        else:                          # spirale (phase enragée uniquement)
            for i in range(10):
                a = self.spiral_angle + i * (math.tau / 10)
                vx, vy = angle_to_vec(a)
                bullets.append(BossBullet(self.x, self.y, vx, vy, r=5, speed=BOSS_BULLET_SPEED * 0.6))
            self.spiral_angle += 0.35

        self.pattern = (self.pattern + 1) % n_patterns
        return bullets

    def hit(self, dmg):
        self.hp -= dmg
        self.flash = 0.08
        return self.hp <= 0

    def draw(self, surf):
        t = self.hover_t + self.x * 0.01
        enr = self.enraged
        img = SPRITES[("boss", enr)]
        # réacteurs arrière
        for dy in (-17, 17):
            draw_flame(surf, self.x + 94, self.y + dy, 22, 5.5, t + dy, direction=1)

        blit_center(surf, img, self.x, self.y)

        # noyau animé (pulse plus vite en phase enragée)
        pulse = math.sin(t * (9 if enr else 4)) * 0.5 + 0.5
        cx, cy = int(self.x), int(self.y)
        outer, inner = ((255, 60, 50), (255, 200, 170)) if enr else ((60, 170, 255), (210, 245, 255))
        pygame.draw.ellipse(surf, shade(outer, 0.45 + 0.25 * pulse), (cx - 22, cy - 19, 44, 38))
        rr = 11 + 4 * pulse
        pygame.draw.circle(surf, outer, (cx, cy), int(rr))
        pygame.draw.circle(surf, inner, (cx, cy), int(rr * 0.5))

        # canons : lueur de charge juste avant un tir
        if self.arrived and self.shoot_timer < 0.3:
            k = 1 - self.shoot_timer / 0.3
            for oy in (-30, 0, 30):
                pygame.draw.circle(surf, (255, 220, 140), (int(self.x - 95), int(self.y + oy)), int(2 + 5 * k))

        if self.flash > 0:
            fl = SPRITES[("boss_flash", enr)].copy()
            fl.set_alpha(150)
            blit_center(surf, fl, self.x, self.y)

    def draw_hp_bar(self, surf, font):
        bar_w, bar_h = 340, 14
        bx = W // 2 - bar_w // 2
        by = H - 30
        pygame.draw.rect(surf, (40, 40, 50), (bx, by, bar_w, bar_h), border_radius=8)
        fill = int(bar_w * clamp(self.hp / max(1, self.hp_max), 0, 1))
        if fill > 0:
            pygame.draw.rect(surf, (255, 90, 70) if self.enraged else (255, 170, 90),
                             (bx, by, fill, bar_h), border_radius=8)
        pygame.draw.rect(surf, (220, 220, 240), (bx, by, bar_w, bar_h), 2, border_radius=8)
        label = font.render(f"BOSS {self.number}", True, (255, 220, 200))
        surf.blit(label, (bx - label.get_width() - 10, by - 3))


class PowerUp:
    STYLE = {
        PU_WEAPON: ((170, 200, 255), "W"),
        PU_SHIELD: ((140, 240, 190), "S"),
        PU_LIFE:   ((255, 130, 160), "+"),
    }

    def __init__(self, x, y, kind):
        self.x, self.y = x, y
        self.base_y = y
        self.kind = kind
        self.t = POWERUP_LIFETIME
        self.age = 0.0
        self.r = 14
        self.vx = -160

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.r), int(self.y - self.r), self.r * 2, self.r * 2)

    def update(self, dt):
        self.age += dt
        self.x += self.vx * dt
        self.y = clamp(self.base_y + math.sin(self.age * 4) * 6, 20, H - 20)
        self.t -= dt

    def draw(self, surf, font):
        # clignote juste avant de disparaître
        if self.t < 2.0 and int(self.t * 10) % 2 == 0:
            return
        col, label = self.STYLE[self.kind]
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), self.r)
        pygame.draw.circle(surf, (30, 30, 40), (int(self.x), int(self.y)), self.r, 2)
        txt = font.render(label, True, (20, 20, 30))
        surf.blit(txt, (self.x - txt.get_width() // 2, self.y - txt.get_height() // 2))


# -----------------------------
# Weapon patterns (levels 1..5)
# -----------------------------
WEAPON_SPREADS = {
    1: (0,),
    2: (-6, 6),
    3: (-10, 0, 10),
    4: (-12, -4, 4, 12),
    5: (-16, -8, 0, 8, 16),
}

def spawn_weapon_bullets(player, bullets):
    px = player.rect.right + 4
    py = player.y
    lvl = clamp(player.weapon_level, 1, 5)
    dmg = 2 if lvl >= 4 else 1
    for deg in WEAPON_SPREADS[lvl]:
        vx, vy = angle_to_vec(math.radians(deg))
        bullets.append(Bullet(px, py, vx, vy, dmg))


# -----------------------------
# Game
# -----------------------------
def main():
    pygame.init()
    pygame.display.set_caption("Shoot'em up - Boss Fight Enabled")
    screen = pygame.display.set_mode((W, H))
    world = pygame.Surface((W, H))          # rendu du jeu (pour le tremblement d'écran)
    clock = pygame.time.Clock()

    font = pygame.font.SysFont(None, 28)
    small = pygame.font.SysFont(None, 20)   # créée une seule fois (avant: à chaque frame par power-up)
    big = pygame.font.SysFont(None, 64)

    build_sprites()
    stars = make_starfield()
    highscore = load_highscore()

    # état
    state = "title"   # title | play | pause | gameover
    player = Player()
    bullets, enemy_bullets, boss_bullets = [], [], []
    enemies, powerups, particles, texts = [], [], [], []
    boss = None
    boss_count = 0
    next_boss_kills = BOSS_EVERY_KILLS
    score = kills = 0
    t = 0.0
    fire_timer = spawn_timer = 0.0
    shake = 0.0
    banner = ("", 0.0)
    new_record = False

    def reset():
        nonlocal player, bullets, enemy_bullets, boss_bullets, enemies, powerups, particles, texts
        nonlocal boss, boss_count, next_boss_kills, score, kills, t, fire_timer, spawn_timer
        nonlocal shake, banner, new_record, state
        player = Player()
        bullets, enemy_bullets, boss_bullets = [], [], []
        enemies, powerups, particles, texts = [], [], [], []
        boss = None
        boss_count = 0
        next_boss_kills = BOSS_EVERY_KILLS
        score = kills = 0
        t = 0.0
        fire_timer = spawn_timer = 0.0
        shake = 0.0
        banner = ("", 0.0)
        new_record = False
        state = "play"

    def add_shake(amount):
        nonlocal shake
        shake = max(shake, amount)

    def maybe_drop_powerup(x, y):
        if random.random() < POWERUP_DROP_CHANCE:
            kind = random.choices(POWERUP_TYPES, weights=POWERUP_WEIGHTS, k=1)[0]
            powerups.append(PowerUp(x, y, kind))

    def player_take_hit():
        nonlocal state, highscore, new_record
        if player.has_shield():
            player.shield_time = 0.0
            player.invuln = 0.6
            explode(particles, player.x, player.y, (140, 240, 190), n=16, speed=200)
            add_shake(4)
        else:
            player.lives -= 1
            player.invuln = 1.6
            player.weapon_level = max(1, player.weapon_level - 1)
            explode(particles, player.x, player.y, (190, 220, 255), n=26, speed=260)
            add_shake(10)
            # on efface les tirs proches pour éviter les morts en chaîne injustes
            for lst in (enemy_bullets, boss_bullets):
                lst[:] = [b for b in lst if math.hypot(b.x - player.x, b.y - player.y) > 140]
            if player.lives <= 0:
                state = "gameover"
                explode(particles, player.x, player.y, (255, 200, 120), n=60, speed=340, life=1.0, size=4)
                if score > highscore:
                    highscore = score
                    new_record = True
                    save_highscore(highscore)

    def kill_enemy(en):
        nonlocal kills, score
        enemies.remove(en)
        kills += 1
        score += en.score_value
        explode(particles, en.x, en.y, en.color, n=14)
        texts.append(FloatingText(en.x, en.y - 10, f"+{en.score_value}", (255, 240, 180), small))
        maybe_drop_powerup(en.x, en.y)

    def kill_boss():
        nonlocal boss, score, kills, next_boss_kills
        score += 350 + 100 * (boss.number - 1)
        kills += 10
        explode(particles, boss.x, boss.y, (255, 180, 90), n=90, speed=420, life=1.2, size=5)
        add_shake(18)
        # les tirs du boss disparaissent, convertis en points
        for bb in boss_bullets:
            explode(particles, bb.x, bb.y, (255, 210, 120), n=3, speed=80)
        score += len(boss_bullets) * 2
        boss_bullets.clear()
        powerups.append(PowerUp(boss.x, boss.y, PU_WEAPON))
        if random.random() < 0.6:
            powerups.append(PowerUp(boss.x, boss.y + 34, PU_SHIELD))
        if random.random() < 0.3:
            powerups.append(PowerUp(boss.x, boss.y - 34, PU_LIFE))
        boss = None
        next_boss_kills = kills + BOSS_EVERY_KILLS

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, MAX_DT)

        # -------------------------
        # Events
        # -------------------------
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    if state == "pause":
                        state = "play"
                    else:
                        running = False
                elif state == "title" and e.key in (pygame.K_SPACE, pygame.K_RETURN):
                    reset()
                elif state == "gameover" and e.key == pygame.K_r:
                    reset()
                elif e.key == pygame.K_p and state in ("play", "pause"):
                    state = "pause" if state == "play" else "play"
            elif e.type == pygame.WINDOWFOCUSLOST and state == "play":
                state = "pause"

        keys = pygame.key.get_pressed()
        playing = state == "play"

        # starfield (fige en pause)
        if state != "pause":
            for s in stars:
                s[0] -= (90 + s[2] * 40) * dt
                if s[0] < 0:
                    s[0] = W + random.randrange(0, 60)
                    s[1] = random.randrange(0, H)
                    s[2] = random.choice([1, 2, 3])

        if playing:
            t += dt
            player.update(dt, keys)

            # tir
            fire_timer = max(0.0, fire_timer - dt)
            if (keys[pygame.K_SPACE] or keys[pygame.K_RETURN]) and fire_timer <= 0.0:
                spawn_weapon_bullets(player, bullets)
                fire_timer = player.fire_cooldown()

            # difficulté
            level_factor = min(2.0, t / 55.0)
            spawn_interval = max(SPAWN_MIN, SPAWN_BASE - level_factor * 0.62)

            # apparition du boss : seuil (avant: kills % 30 == 0, sautait le boss
            # si on passait de 29 à 31 kills dans la même frame)
            if boss is None and kills >= next_boss_kills:
                boss_count += 1
                boss = Boss(level_factor=level_factor, boss_number=boss_count)
                banner = (f"BOSS {boss_count} EN APPROCHE !", 2.5)

            # ennemis uniquement sans boss
            if boss is None:
                spawn_timer += dt
                if spawn_timer >= spawn_interval:
                    spawn_timer -= spawn_interval
                    enemies.append(Enemy(level_factor=level_factor))

            # tirs joueur
            for b in bullets:
                b.update(dt)
            bullets = [b for b in bullets if -60 < b.x < W + 60 and -60 < b.y < H + 60]

            # ennemis
            for en in enemies:
                en.update(dt)
            enemies = [en for en in enemies if en.x > -120]

            # tirs ennemis
            for en in enemies:
                if en.update_shoot(dt):
                    vx, vy = norm(player.x - en.x, player.y - en.y)
                    enemy_bullets.append(EnemyBullet(en.x - en.w // 2, en.y, vx, vy))

            for eb in enemy_bullets:
                eb.update(dt)
            enemy_bullets = [eb for eb in enemy_bullets if not eb.offscreen(80)]

            # boss
            if boss is not None:
                boss.update(dt)
                # boss endommagé : étincelles et fumée
                if boss.enraged and random.random() < dt * 14:
                    sx = boss.x + random.uniform(-60, 60)
                    sy = boss.y + random.uniform(-35, 35)
                    col = random.choice([(255, 200, 90), (255, 120, 60), (90, 90, 100)])
                    particles.append(Particle(sx, sy, col, speed=90, life=0.5, size=3))
                if boss.ready_to_shoot(dt, level_factor):
                    boss_bullets.extend(boss.emit_bullets(player.x, player.y))

            for bb in boss_bullets:
                bb.update(dt)
            boss_bullets = [bb for bb in boss_bullets if not bb.offscreen(120)]

            # power-ups
            for pu in powerups:
                pu.update(dt)
            powerups = [pu for pu in powerups if pu.t > 0 and pu.x > -60]

            # -------------------------
            # Collisions : tirs joueur -> ennemis / boss
            # -------------------------
            remaining = []
            for b in bullets:
                br = b.rect
                consumed = False

                if boss is not None and br.colliderect(boss.rect):
                    consumed = True
                    score += 2
                    explode(particles, br.right, br.centery, (255, 220, 150), n=3, speed=120, life=0.25, size=2)
                    if boss.hit(b.damage):
                        kill_boss()
                else:
                    for en in enemies:
                        if br.colliderect(en.rect):
                            consumed = True
                            if en.hit(b.damage):
                                kill_enemy(en)
                            else:
                                score += 4
                                explode(particles, br.right, br.centery, (255, 220, 150), n=3, speed=120, life=0.25, size=2)
                            break

                if not consumed:
                    remaining.append(b)
            bullets = remaining

            # -------------------------
            # Ramassage des power-ups (sprite entier = plus généreux)
            # -------------------------
            pr = player.rect
            for pu in powerups[:]:
                if pr.colliderect(pu.rect):
                    if pu.kind == PU_WEAPON:
                        if player.weapon_level < 5:
                            player.weapon_level += 1
                            msg = f"ARME L{player.weapon_level}"
                        else:
                            msg = "ARME MAX +50"
                            score += 25
                        score += 25
                    elif pu.kind == PU_SHIELD:
                        player.shield_time = max(player.shield_time, 10.0)
                        score += 15
                        msg = "BOUCLIER"
                    else:
                        if player.lives < PLAYER_MAX_LIVES:
                            player.lives += 1
                            msg = "+1 VIE"
                        else:
                            score += 100
                            msg = "+100"
                    col, _ = PowerUp.STYLE[pu.kind]
                    texts.append(FloatingText(pu.x, pu.y - 16, msg, col, small))
                    explode(particles, pu.x, pu.y, col, n=10, speed=150, life=0.4)
                    powerups.remove(pu)

            # -------------------------
            # Collisions : projectiles ennemis / boss -> joueur
            # -------------------------
            if player.invuln <= 0 and state == "play":
                hb = player.hitbox
                for lst in (enemy_bullets, boss_bullets):
                    hit = next((b for b in lst if hb.colliderect(b.rect)), None)
                    if hit is not None:
                        lst.remove(hit)
                        player_take_hit()
                        break

            # -------------------------
            # Collisions : corps ennemi / boss -> joueur
            # -------------------------
            if player.invuln <= 0 and state == "play":
                hb = player.hitbox
                hit_en = next((en for en in enemies if hb.colliderect(en.rect)), None)
                if hit_en is not None:
                    enemies.remove(hit_en)
                    explode(particles, hit_en.x, hit_en.y, hit_en.color, n=14)
                    player_take_hit()
                elif boss is not None and hb.colliderect(boss.rect):
                    player_take_hit()
                    player.x = max(player.w // 2, player.x - 60)   # repousse le joueur

        # effets (continuent en game over, figés en pause)
        if state != "pause":
            for p in particles:
                p.update(dt)
            particles = [p for p in particles if p.life > 0]
            for ft in texts:
                ft.update(dt)
            texts = [ft for ft in texts if ft.life > 0]
            shake = max(0.0, shake - 30 * dt)
            banner = (banner[0], max(0.0, banner[1] - dt))

        # -----------------------------
        # Draw
        # -----------------------------
        world.fill((10, 12, 18))
        for x, y, s in stars:
            c = 90 + s * 40
            pygame.draw.circle(world, (c, c + 10, min(255, c + 30)), (int(x), int(y)), s)

        if state != "title":
            for pu in powerups:
                pu.draw(world, small)
            for en in enemies:
                en.draw(world)
            if boss is not None:
                boss.draw(world)
            for b in bullets:
                b.draw(world)
            for eb in enemy_bullets:
                eb.draw(world)
            for bb in boss_bullets:
                bb.draw(world)
            if state != "gameover":
                player.draw(world)
            for p in particles:
                p.draw(world)
            for ft in texts:
                ft.draw(world)

        ox = oy = 0
        if shake > 0:
            ox = int(random.uniform(-shake, shake))
            oy = int(random.uniform(-shake, shake))
        screen.fill((0, 0, 0))
        screen.blit(world, (ox, oy))

        # HUD (non affecté par le tremblement)
        if state == "title":
            title = big.render("SHOOT'EM UP", True, (190, 220, 255))
            screen.blit(title, (W // 2 - title.get_width() // 2, H // 2 - 120))
            lines = [
                "Déplacement : flèches / WASD / ZQSD",
                "Tir : ESPACE ou ENTRÉE (maintenir)",
                "Pause : P    Quitter : ÉCHAP",
                "",
                f"Record : {highscore}",
                "",
                "Appuie sur ESPACE pour commencer",
            ]
            for i, line in enumerate(lines):
                img = font.render(line, True, (230, 230, 240))
                screen.blit(img, (W // 2 - img.get_width() // 2, H // 2 - 40 + i * 28))
        else:
            hud = font.render(
                f"Score: {score}   Record: {max(score, highscore)}   Kills: {kills}   Arme: L{player.weapon_level}",
                True, (230, 230, 240)
            )
            screen.blit(hud, (14, 12))

            # vies sous forme d'icônes
            for i in range(player.lives):
                screen.blit(SPRITES["life"], (W - 44 - i * 34, 12))

            if player.shield_time > 0:
                txt = font.render(f"Bouclier: {player.shield_time:0.1f}s", True, (140, 240, 190))
                screen.blit(txt, (14, 40))

            if boss is not None:
                boss.draw_hp_bar(screen, font)
            elif state == "play":
                remaining_kills = max(0, next_boss_kills - kills)
                txt = small.render(f"Boss dans {remaining_kills} kills", True, (170, 170, 190))
                screen.blit(txt, (14, H - 24))

            if banner[1] > 0 and int(banner[1] * 4) % 2 == 0:
                img = big.render(banner[0], True, (255, 150, 120))
                screen.blit(img, (W // 2 - img.get_width() // 2, H // 2 - 140))

            if state == "pause":
                overlay = pygame.Surface((W, H), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 140))
                screen.blit(overlay, (0, 0))
                txt = big.render("PAUSE", True, (230, 230, 240))
                sub = font.render("P pour reprendre", True, (230, 230, 240))
                screen.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 50))
                screen.blit(sub, (W // 2 - sub.get_width() // 2, H // 2 + 10))

            if state == "gameover":
                txt = big.render("GAME OVER", True, (255, 180, 180))
                sc = font.render(f"Score : {score}", True, (230, 230, 240))
                rec = font.render("NOUVEAU RECORD !" if new_record else f"Record : {highscore}",
                                  True, (255, 220, 120) if new_record else (230, 230, 240))
                sub = font.render("Appuie sur R pour recommencer", True, (230, 230, 240))
                screen.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 80))
                screen.blit(sc, (W // 2 - sc.get_width() // 2, H // 2 - 10))
                screen.blit(rec, (W // 2 - rec.get_width() // 2, H // 2 + 20))
                screen.blit(sub, (W // 2 - sub.get_width() // 2, H // 2 + 60))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
