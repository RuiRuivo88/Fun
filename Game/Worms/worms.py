import math
import random
import pygame

# ============================================================
# Configuration
# ============================================================
WORLD_W, WORLD_H = 1700, 950
WIN_W, WIN_H = 1200, 700
FPS = 60
WATER_Y = WORLD_H - 40          # niveau de l'eau (on s'y noie)

FONT_NAMES = "dejavusans,segoeui,arial,helvetica"

DARK = (25, 25, 25)
WHITE = (245, 245, 245)
YELLOW = (250, 220, 70)
ORANGE = (245, 150, 60)
GRAY = (150, 150, 150)
SKIN = (250, 178, 165)
SKIN_DARK = (110, 55, 55)

TEAMS = [("ROUGE", (225, 65, 65)), ("BLEU", (65, 115, 240))]

GRAVITY = 520.0
MOVE_SPEED = 110.0
JUMP_V = 270.0
JUMP_VX = 120.0
MAX_STEP_UP = 7
FALL_SAFE_V = 430.0             # vitesse de chute sans dégâts
FALL_DMG_PER_V = 0.06

WORM_R = 12
PROJ_R = 4
MINE_R = 5

TURN_TIME_LIMIT = 20.0
RETREAT_TIME = 3.0              # temps pour se mettre à l'abri après un tir
SETTLE_TIMEOUT = 10.0
CAM_DAMAGE_HOLD = 2.5           # secondes pendant lesquelles la caméra reste sur un ver blessé
WIND_MAX = 120.0

# Puissance (charge)
POWER_MIN = 180.0
POWER_MAX = 900.0
CHARGE_RATE = 520.0
CHARGE_START = 260.0

# Caisses
CRATE_SIZE = 22
CRATE_MAX = 3
CRATE_CHANCE = 0.55             # chance qu'une caisse tombe au début d'un tour
CRATE_PICKUP_R = 18
HEALTH_CRATE_HP = 25

# Mines
MINE_TRIGGER_R = 42
MINE_ARM_TIME = 0.7
MINE_FUSE = 0.8
MAP_MINES = 3                   # mines neutres placées au début

# Avion (napalm + frappe aérienne)
PLANE_SPEED = 520.0
BOMB_INHERIT = 0.08             # part de la vitesse de l'avion transmise aux bombes
BOMB_DROP_VY = 160.0            # vitesse verticale initiale des bombes larguées

# Napalm : un avion largue des bombes incendiaires sur la cible cliquée
NAPALM_COUNT = 7
NAPALM_SPREAD_X = 70            # demi-largeur de la zone visée
FLAMES_PER_BOMB = 3
FLAME_LIFE = (3.5, 5.0)
FLAME_DMG = 3                   # dégâts par « tic » de brûlure
FLAME_TICK = 0.45
MAX_FLAMES = 45

# Frappe aérienne
AIRSTRIKE_COUNT = 5
AIRSTRIKE_SPREAD = 80

# Missile guidé
HOMING_DELAY = 0.45             # vol libre avant de se verrouiller sur la cible
HOMING_SPEED = 430.0
HOMING_TURN = 5.0
HOMING_FUSE = 6.0

# Mitraillette
UZI_SHOTS = 12
UZI_INTERVAL = 0.08
UZI_RANGE = 380
UZI_SPREAD = 4.0
UZI_DAMAGE = 4
UZI_KNOCK = 45.0
UZI_CRATER = 5

# Uppercut
UPPERCUT_REACH = 34
UPPERCUT_DMG = 25
UPPERCUT_VX = 200.0
UPPERCUT_VY = 430.0

# Fusil (hitscan)
SHOTGUN_PELLETS = 3
SHOTGUN_RANGE = 420
SHOTGUN_SPREAD_DEG = 6.0
SHOTGUN_DAMAGE = 14
SHOTGUN_KNOCK = 170.0
SHOTGUN_CRATER = 10
SHOTGUN_SPLASH_R = 28
SHOTGUN_SPLASH_DMG = 8

# Explosion standard
CRATER_R = 32
DAMAGE_R = 110
MAX_DMG = 42

# Armes spéciales
HOLY_CRATER = 42
HOLY_RADIUS = 140
HOLY_MAX_DMG = 70
HOLY_FUSE = 3.2
HOLY_PER_TEAM = 1          # sainte grenade : stock partagé par équipe pour toute la partie
HOLY_UNLOCK_TURN = 7       # utilisable à partir de ce tour (= après 3 tours par équipe)

DYNAMITE_FUSE = 3.0
DYNAMITE_CRATER = 38
DYNAMITE_RADIUS = 125
DYNAMITE_MAX_DMG = 55

CLUSTER_FUSE = 1.8
CLUSTER_CHILDREN = 6
CLUSTER_CHILD_FUSE = 1.4
CLUSTER_CHILD_CRATER = 18
CLUSTER_CHILD_RADIUS = 80
CLUSTER_CHILD_MAX_DMG = 22

# IA
AI_THINK_TIME = 0.6

MAX_PARTICLES = 900
MINIMAP_RECT = (WIN_W - 202, WIN_H - 118, 190, 106)

# ============================================================
# Armes
# ============================================================
WEAPONS = [
    "bazooka",
    "grenade",
    "holy_grenade",
    "cluster_bomb",
    "dynamite",
    "shotgun",
    "mine",
    "napalm",
    "airstrike",
    "homing",
    "uzi",
    "uppercut",
    "teleport",
]

CHARGE_WEAPONS = {"bazooka", "grenade", "holy_grenade", "cluster_bomb", "homing"}  # maintenir / relâcher ESPACE
INSTANT_USE_WEAPONS = {"shotgun", "mine", "dynamite", "napalm", "airstrike", "uzi", "uppercut", "teleport"}
AIMED_WEAPONS = CHARGE_WEAPONS | {"shotgun", "uzi"}
TARGET_WEAPONS = {"napalm", "airstrike", "homing", "teleport"}   # cible choisie au clic

# nom court, nom long, description, couleur d'icône
WEAPON_INFO = {
    "bazooka":      ("Bazooka", "Bazooka", "Explose à l'impact, dévié par le vent", (115, 145, 65)),
    "grenade":      ("Grenade", "Grenade", "Rebondit, explose après 2,8 s", (60, 125, 60)),
    "holy_grenade": ("Sainte gr.", "Sainte grenade", "Rebondit peu, énorme explosion", (235, 200, 60)),
    "cluster_bomb": ("Fragment.", "Bombe à fragmentation", "Se divise en 6 fragments", (190, 60, 60)),
    "dynamite":     ("Dynamite", "Dynamite", "Posée au sol, explose après 3 s", (220, 45, 45)),
    "shotgun":      ("Fusil", "Fusil", "3 plombs instantanés", (130, 95, 60)),
    "mine":         ("Mine", "Mine", "Explose à l'approche d'un ennemi", (75, 75, 80)),
    "napalm":       ("Napalm", "Napalm", "Avion : pluie de feu sur la cible", (250, 130, 30)),
    "airstrike":    ("Frappe aér.", "Frappe aérienne", "Avion : 5 missiles sur la cible", (110, 120, 140)),
    "homing":       ("Missile g.", "Missile guidé", "Clic = cible, puis charge : il la suit", (150, 90, 200)),
    "uzi":          ("Mitraill.", "Mitraillette", "Rafale de 12 balles", (90, 90, 100)),
    "uppercut":     ("Uppercut", "Uppercut", "Projette l'ennemi au contact", (235, 165, 140)),
    "teleport":     ("Téléport.", "Téléporteur", "Clic = destination (termine le tour)", (160, 90, 230)),
}

START_AMMO = {
    "bazooka": -1,          # -1 = infini (évite les parties bloquées)
    "grenade": 6,
    "holy_grenade": 0,      # géré par le stock d'équipe (HOLY_PER_TEAM)
    "cluster_bomb": 3,
    "dynamite": 2,
    "shotgun": 4,
    "mine": 3,
    "napalm": 2,
    "airstrike": 1,
    "homing": 2,
    "uzi": 3,
    "uppercut": 3,
    "teleport": 2,
}

# type -> (cratère, rayon de dégâts, dégâts max)
EXPLOSIONS = {
    "bazooka": (CRATER_R, DAMAGE_R, MAX_DMG),
    "grenade": (CRATER_R, DAMAGE_R, MAX_DMG),
    "holy_grenade": (HOLY_CRATER, HOLY_RADIUS, HOLY_MAX_DMG),
    "cluster_bomb": (22, 90, 18),
    "cluster_child": (CLUSTER_CHILD_CRATER, CLUSTER_CHILD_RADIUS, CLUSTER_CHILD_MAX_DMG),
    "napalm": (10, 50, 12),         # + flammes au sol
    "air_missile": (26, 85, 30),
    "homing": (CRATER_R, DAMAGE_R, 40),
    "mine": (28, 105, 38),
    "dynamite": (DYNAMITE_CRATER, DYNAMITE_RADIUS, DYNAMITE_MAX_DMG),
    "death": (16, 55, 12),
}
FUSES = {"grenade": 2.8, "holy_grenade": HOLY_FUSE, "cluster_bomb": CLUSTER_FUSE, "cluster_child": CLUSTER_CHILD_FUSE,
         "homing": HOMING_FUSE}
BOUNCY = {"grenade": 0.55, "holy_grenade": 0.35}      # coefficient de rebond

# ============================================================
# Helpers
# ============================================================
def clamp(v, a, b):
    return max(a, min(b, v))

def lerp_col(c1, c2, t):
    t = clamp(t, 0.0, 1.0)
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))

def is_solid(terrain, x, y):
    x = int(x)
    y = int(y)
    if x < 0 or x >= WORLD_W or y < 0 or y >= WORLD_H:
        return False
    return terrain.get_at((x, y))[3] > 0

def settle_on_ground(terrain, x, y, r=WORM_R):
    """Remonte si enfoncé, puis descend jusqu'au sol. Renvoie > WORLD_H s'il n'y a pas de sol."""
    y = int(y)
    n = 0
    while n < 400 and is_solid(terrain, x, y + r - 1):
        y -= 1
        n += 1
    while y < WORLD_H + 60 and not is_solid(terrain, x, y + r):
        y += 1
    return y

def body_blocked(terrain, x, y, r=WORM_R):
    return is_solid(terrain, x, y + r - 1) or is_solid(terrain, x, y) or is_solid(terrain, x, y - r + 3)

def try_move_with_step(terrain, x, y, dx, r=WORM_R):
    nx = x + dx
    if nx < r or nx > WORLD_W - r:
        return x, y
    if not body_blocked(terrain, nx, y, r):
        return nx, y
    for step in range(1, MAX_STEP_UP + 1):
        if not body_blocked(terrain, nx, y - step, r):
            return nx, y - step
    return x, y

def surface_normal(terrain, x, y):
    nx = ny = 0.0
    for dx in range(-4, 5, 2):
        for dy in range(-4, 5, 2):
            if is_solid(terrain, x + dx, y + dy):
                nx -= dx
                ny -= dy
    length = math.hypot(nx, ny)
    if length < 1e-6:
        return 0.0, -1.0
    return nx / length, ny / length

def world_angle(w):
    """Angle absolu (degrés) à partir de l'élévation et de l'orientation."""
    return w.aim if w.facing > 0 else 180.0 - w.aim

def aim_vector(w):
    a = math.radians(world_angle(w))
    return math.cos(a), -math.sin(a)

def angle_to_facing(ang):
    """Angle absolu -> (orientation, élévation)."""
    ang = (ang + 180) % 360 - 180
    if -90 <= ang <= 90:
        return 1, clamp(ang, -85, 90)
    elev = 180 - ang if ang > 0 else -180 - ang
    return -1, clamp(elev, -85, 90)

# ============================================================
# Graphismes : caches
# ============================================================
_cache = {}

def alpha_circle(r, color, a):
    r = max(1, int(r))
    a = int(clamp(a, 0, 255)) // 8 * 8
    key = ("c", r, color, a)
    s = _cache.get(key)
    if s is None:
        if len(_cache) > 4000:
            _cache.clear()
        s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*color, a), (r + 1, r + 1), r)
        _cache[key] = s
    return s

def add_glow(r, color, level):
    """Halo à mélanger en mode additif (BLEND_RGB_ADD). level: 1..8"""
    r = max(2, int(r))
    level = int(clamp(level, 1, 8))
    key = ("g", r, color, level)
    s = _cache.get(key)
    if s is None:
        if len(_cache) > 4000:
            _cache.clear()
        s = pygame.Surface((r * 2, r * 2))
        s.fill((0, 0, 0))
        steps = 10
        for i in range(steps):
            f = (i + 1) / steps
            rr = max(1, int(r * (1 - i / steps)))
            k = (f ** 2) * level / 8
            pygame.draw.circle(s, tuple(int(c * k) for c in color), (r, r), rr)
        _cache[key] = s
    return s

def blit_glow(surf, x, y, r, color, level):
    g = add_glow(r, color, level)
    surf.blit(g, (int(x) - g.get_width() // 2, int(y) - g.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)

def panel(surf, rect, alpha=165):
    x, y, w, h = rect
    key = ("p", w, h, alpha)
    p = _cache.get(key)
    if p is None:
        p = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(p, (15, 20, 32, alpha), (0, 0, w, h), border_radius=10)
        pygame.draw.rect(p, (255, 255, 255, 45), (0, 0, w, h), 1, border_radius=10)
        _cache[key] = p
    surf.blit(p, (x, y))

def blit_text(surf, font, text, pos, color=WHITE, anchor="topleft", shadow=True, alpha=255):
    img = font.render(text, True, color)
    r = img.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        sh.set_alpha(int(alpha * 0.6))
        surf.blit(sh, r.move(2, 2))
    if alpha < 255:
        img.set_alpha(int(alpha))
    surf.blit(img, r)
    return r

def draw_weapon_icon(s, kind, x, y):
    col = WEAPON_INFO[kind][3]
    x, y = int(x), int(y)
    if kind == "bazooka":
        pygame.draw.line(s, DARK, (x - 12, y + 5), (x + 12, y - 5), 9)
        pygame.draw.line(s, col, (x - 11, y + 4), (x + 11, y - 4), 5)
        pygame.draw.circle(s, (210, 60, 50), (x + 12, y - 5), 3)
    elif kind == "grenade":
        pygame.draw.circle(s, DARK, (x, y + 1), 9)
        pygame.draw.circle(s, col, (x, y + 1), 7)
        pygame.draw.line(s, (200, 200, 200), (x + 2, y - 7), (x + 7, y - 11), 2)
        pygame.draw.circle(s, (150, 210, 140), (x - 3, y - 2), 2)
    elif kind == "holy_grenade":
        pygame.draw.circle(s, DARK, (x, y + 1), 10)
        pygame.draw.circle(s, col, (x, y + 1), 8)
        pygame.draw.line(s, WHITE, (x, y - 4), (x, y + 6), 2)
        pygame.draw.line(s, WHITE, (x - 4, y - 1), (x + 4, y - 1), 2)
    elif kind == "cluster_bomb":
        pygame.draw.circle(s, DARK, (x, y), 9)
        pygame.draw.circle(s, col, (x, y), 7)
        for a in (0, 2.1, 4.2):
            pygame.draw.circle(s, DARK, (int(x + math.cos(a) * 3.5), int(y + math.sin(a) * 3.5)), 2)
    elif kind == "dynamite":
        pygame.draw.rect(s, DARK, (x - 5, y - 9, 10, 18), border_radius=2)
        pygame.draw.rect(s, col, (x - 4, y - 8, 8, 16), border_radius=2)
        pygame.draw.line(s, DARK, (x - 4, y - 2), (x + 3, y - 2), 1)
        pygame.draw.line(s, (90, 70, 50), (x, y - 9), (x + 4, y - 13), 2)
        pygame.draw.circle(s, YELLOW, (x + 4, y - 13), 2)
    elif kind == "shotgun":
        pygame.draw.line(s, DARK, (x - 13, y + 4), (x + 13, y - 3), 7)
        pygame.draw.line(s, (160, 160, 170), (x - 2, y + 1), (x + 12, y - 3), 3)
        pygame.draw.line(s, col, (x - 12, y + 4), (x - 2, y + 2), 5)
    elif kind == "mine":
        pygame.draw.ellipse(s, DARK, (x - 11, y - 5, 22, 13))
        pygame.draw.ellipse(s, col, (x - 9, y - 3, 18, 9))
        pygame.draw.circle(s, (230, 50, 50), (x, y - 3), 2)
    elif kind == "napalm":
        pygame.draw.circle(s, (230, 90, 20), (x, y + 2), 9)
        pygame.draw.circle(s, (255, 190, 60), (x, y), 6)
        pygame.draw.circle(s, (255, 250, 200), (x, y - 1), 2)
    elif kind == "airstrike":
        pygame.draw.polygon(s, DARK, [(x - 12, y - 1), (x - 15, y - 9), (x - 9, y - 3)])
        pygame.draw.ellipse(s, DARK, (x - 13, y - 5, 26, 9))
        pygame.draw.ellipse(s, (185, 190, 200), (x - 12, y - 4, 24, 7))
        pygame.draw.polygon(s, DARK, [(x - 3, y), (x + 4, y), (x - 1, y + 7), (x - 7, y + 7)])
        pygame.draw.circle(s, DARK, (x + 2, y + 11), 2)
        pygame.draw.circle(s, DARK, (x - 6, y + 13), 2)
    elif kind == "homing":
        pygame.draw.circle(s, (230, 70, 60), (x + 7, y - 7), 6, 2)
        pygame.draw.line(s, DARK, (x - 11, y + 7), (x + 4, y - 2), 8)
        pygame.draw.line(s, col, (x - 10, y + 6), (x + 3, y - 1), 5)
        pygame.draw.circle(s, (230, 70, 60), (x + 4, y - 2), 2)
    elif kind == "uzi":
        pygame.draw.rect(s, DARK, (x - 10, y - 6, 20, 9), border_radius=2)
        pygame.draw.rect(s, col, (x - 9, y - 5, 18, 7), border_radius=2)
        pygame.draw.rect(s, DARK, (x - 5, y + 2, 6, 9))
        pygame.draw.rect(s, DARK, (x + 2, y + 2, 4, 7))
        pygame.draw.line(s, DARK, (x + 9, y - 2), (x + 14, y - 2), 3)
    elif kind == "uppercut":
        pygame.draw.rect(s, DARK, (x - 11, y - 1, 9, 9), border_radius=2)
        pygame.draw.rect(s, (200, 60, 60), (x - 10, y, 7, 7), border_radius=2)
        pygame.draw.circle(s, DARK, (x + 2, y), 9)
        pygame.draw.circle(s, col, (x + 2, y), 7)
        for i in range(3):
            pygame.draw.line(s, SKIN_DARK, (x + 3 + i * 2 - 2, y - 5), (x + 3 + i * 2 - 2, y - 1), 1)
    elif kind == "teleport":
        for r, c in ((10, DARK), (9, col), (6, (215, 180, 255)), (3, WHITE)):
            pygame.draw.circle(s, c, (x, y), r)
        for a in (0.4, 2.5, 4.6):
            pygame.draw.line(s, (240, 220, 255), (x + math.cos(a) * 11, y + math.sin(a) * 11),
                             (x + math.cos(a) * 15, y + math.sin(a) * 15), 2)
    elif kind == "health":
        pygame.draw.rect(s, WHITE, (x - 8, y - 8, 16, 16), border_radius=3)
        pygame.draw.rect(s, (60, 180, 80), (x - 2, y - 6, 4, 12))
        pygame.draw.rect(s, (60, 180, 80), (x - 6, y - 2, 12, 4))

# ============================================================
# Terrain
# ============================================================
def generate_heights():
    ph = [random.uniform(0, 2 * math.pi) for _ in range(5)]
    freqs = [1.1, 2.3, 4.7, 9.5, 23.0]
    amps = [95, 60, 28, 12, 4]
    base = WORLD_H * 0.60
    valley = random.random() < 0.6
    vx = random.uniform(0.42, 0.58) * WORLD_W
    heights = []
    for x in range(WORLD_W):
        t = x / WORLD_W
        h = base + sum(a * math.sin(2 * math.pi * f * t + p) for a, f, p in zip(amps, freqs, ph))
        if valley:
            h += 260 * math.exp(-((x - vx) / 85.0) ** 2)
        heights.append(int(clamp(h, WORLD_H * 0.28, WATER_Y + 60)))
    return heights

def make_terrain(heights):
    W, H = WORLD_W, WORLD_H
    mask = pygame.Surface((W, H), pygame.SRCALPHA)
    mask.fill((255, 255, 255, 0))
    pts = [(0, H)] + [(x, heights[x]) for x in range(W)] + [(W - 1, H)]
    pygame.draw.polygon(mask, (255, 255, 255, 255), pts)

    # dessus de surface où dessiner l'herbe
    edges = [(x, heights[x]) for x in range(W)]

    # grottes
    caves = []
    for _ in range(random.randint(2, 4)):
        cx = random.randint(150, W - 150)
        rx = random.randint(50, 110)
        ry = random.randint(22, 40)
        cy = heights[cx] + random.randint(ry + 45, ry + 150)
        if cy + ry < WATER_Y - 10:
            pygame.draw.ellipse(mask, (255, 255, 255, 0), (cx - rx, cy - ry, rx * 2, ry * 2))
            caves.append((cx - rx, cy - ry, rx * 2, ry * 2))

    # îles flottantes
    for _ in range(random.randint(1, 2)):
        iw = random.randint(100, 170)
        ix = random.randint(250, W - 250)
        iy = min(heights[ix - iw // 2: ix + iw // 2]) - random.randint(120, 180)
        if iy > 90:
            ih = 36
            pygame.draw.ellipse(mask, (255, 255, 255, 255), (ix - iw // 2, iy, iw, ih))
            for x in range(ix - iw // 2, ix + iw // 2):
                u = (x - ix) / (iw / 2)
                if abs(u) < 1:
                    edges.append((x, int(iy + ih / 2 - (ih / 2) * math.sqrt(1 - u * u))))

    tex = pygame.Surface((W, H), pygame.SRCALPHA)
    top_c, bot_c = (150, 105, 65), (70, 48, 36)

    def base_col(y):
        return lerp_col(top_c, bot_c, (y - 250) / (H - 250))

    for y in range(H):
        pygame.draw.line(tex, base_col(y), (0, y), (W, y))
    for _ in range(7000):
        x = random.randrange(W)
        y = random.randrange(200, H)
        f = random.uniform(0.75, 1.2)
        c = tuple(int(clamp(v * f, 0, 255)) for v in base_col(y))
        pygame.draw.circle(tex, c, (x, y), random.randint(1, 4))
    for _ in range(220):
        x = random.randrange(W)
        y = random.randrange(300, H)
        r = random.randint(3, 8)
        g = random.randint(95, 140)
        pygame.draw.ellipse(tex, (g, g - 6, g - 14), (x - r, y - r // 2, r * 2, int(r * 1.3)))
        pygame.draw.ellipse(tex, (g + 30, g + 25, g + 15), (x - r // 2, y - r // 2, r, max(2, r // 2)))

    for x, top in edges:
        depth = random.randint(7, 11)
        pygame.draw.line(tex, (45, 95, 40), (x, top + depth), (x, top + depth + 3))
        pygame.draw.line(tex, (65, 145, 55), (x, top), (x, top + depth))
        pygame.draw.line(tex, (110, 195, 80), (x, top), (x, top + depth // 3))

    tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return tex, caves

def make_backdrop(caves):
    """Fond sombre visible à l'intérieur des grottes."""
    back = pygame.Surface((WORLD_W, WORLD_H)).convert()
    back.fill((255, 0, 255))
    back.set_colorkey((255, 0, 255), pygame.RLEACCEL)
    for x, y, w, h in caves:
        pygame.draw.ellipse(back, (52, 36, 30), (x - 2, y - 2, w + 4, h + 4))
        pygame.draw.ellipse(back, (40, 28, 24), (x + w * 0.15, y + h * 0.3, w * 0.7, h * 0.6))
    return back

def carve(terrain, x, y, r):
    """Creuse un cratère avec un bord brûlé."""
    if r <= 0:
        return
    burn = int(r + 6)
    tmp = pygame.Surface((burn * 2, burn * 2), pygame.SRCALPHA)
    tmp.fill((255, 255, 255, 255))
    pygame.draw.circle(tmp, (195, 180, 165, 255), (burn, burn), burn)
    pygame.draw.circle(tmp, (120, 100, 90, 255), (burn, burn), int(r + 3))
    terrain.blit(tmp, (int(x) - burn, int(y) - burn), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.circle(terrain, (0, 0, 0, 0), (int(x), int(y)), int(r))

# ============================================================
# Entités
# ============================================================
class Worm:
    def __init__(self, x, team, name, is_bot=False):
        self.x = float(x)
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.team = team
        self.name = name
        self.is_bot = is_bot
        self.hp = 100
        self.disp_hp = 100.0
        self.facing = 1 if team == 0 else -1
        self.aim = 35.0                      # élévation (-85..90)
        self.on_ground = False
        self.dead = False
        self.drowned = False
        self.ammo = dict(START_AMMO)
        self.weapon = "bazooka"
        self.walking = False
        self.walk_anim = 0.0
        self.blink_offset = random.uniform(0, 4)
        self.burn_cd = 0.0                          # délai entre deux brûlures
        self.team_stock = {"holy": HOLY_PER_TEAM}   # remplacé par le stock partagé de l'équipe
        self.locks = {}                             # arme -> raison du blocage

    @property
    def alive(self):
        return self.hp > 0

    def block_reason(self, k):
        """None si l'arme est utilisable, sinon un message."""
        if k in self.locks:
            return self.locks[k]
        if k == "holy_grenade":
            return None if self.team_stock["holy"] > 0 else "Sainte grenade déjà utilisée par l'équipe"
        return None if self.ammo.get(k, 0) != 0 else "Pas de munitions"

    def can_use(self, k):
        return self.block_reason(k) is None

    def use_ammo(self, k):
        if k == "holy_grenade":
            self.team_stock["holy"] -= 1
        elif self.ammo.get(k, 0) > 0:
            self.ammo[k] -= 1

    def ammo_str(self, k):
        if k == "holy_grenade":
            return str(self.team_stock["holy"])
        a = self.ammo.get(k, 0)
        return "∞" if a < 0 else str(a)

    def place(self, terrain):
        self.y = float(settle_on_ground(terrain, self.x, 0, WORM_R))
        self.on_ground = True


class Projectile:
    def __init__(self, x, y, vx, vy, kind, fuse=0.0, owner=None):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.kind = kind
        self.fuse = float(fuse)
        self.owner = owner
        self.age = 0.0
        self.target = None      # missile guidé


class Prop:
    r = 6

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.vy = 0.0
        self.grounded = False
        self.alive = True


class Mine(Prop):
    r = MINE_R

    def __init__(self, x, y, owner):
        super().__init__(x, y)
        self.owner = owner                  # équipe propriétaire, None = neutre
        self.arm = MINE_ARM_TIME
        self.armed = False
        self.triggered = False
        self.timer = 0.0


class Dynamite(Prop):
    r = 8

    def __init__(self, x, y, fuse=DYNAMITE_FUSE):
        super().__init__(x, y)
        self.fuse = float(fuse)


class Crate(Prop):
    r = CRATE_SIZE // 2

    def __init__(self, x, y, kind, amount):
        super().__init__(x, y)
        self.kind = kind
        self.amount = amount


class Grave(Prop):
    r = 12

    def __init__(self, x, y, team):
        super().__init__(x, y)
        self.team = team


class Flame(Prop):
    """Flamme de napalm : brûle au sol et blesse les vers qui la touchent."""
    r = 3

    def __init__(self, x, y):
        super().__init__(x, y)
        self.life = random.uniform(*FLAME_LIFE)
        self.carve_t = random.uniform(0.3, 0.9)
        self.seed = random.uniform(0, 10)


class Plane:
    """Avion de soutien : traverse le ciel et largue ses bombes aux abscisses prévues."""
    def __init__(self, x, y, direction, drops, bomb, team, focus):
        self.x = float(x)
        self.y = float(y)
        self.dir = direction
        self.drops = drops          # abscisses de largage, dans l'ordre de passage
        self.bomb = bomb
        self.team = team
        self.focus = focus          # point que la caméra regarde pendant l'approche
        self.alive = True


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "grav", "drag", "kind", "grow")

    def __init__(self, x, y, vx, vy, life, color, size, grav=0.0, drag=0.0, kind="dot", grow=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.size = color, size
        self.grav, self.drag, self.kind, self.grow = grav, drag, kind, grow


class FloatText:
    def __init__(self, x, y, text, color, owner=None, amount=0, life=1.6):
        self.x, self.y = x, y
        self.text, self.color = text, color
        self.owner, self.amount = owner, amount
        self.life = life
        self.age = 0.0

# ============================================================
# Physique des projectiles (partagée jeu / IA)
# ============================================================
def step_projectile(p, terrain, worms, wind, dt, substeps=2):
    """Renvoie None, 'explode', 'water' ou 'out'."""
    h = dt / substeps
    for _ in range(substeps):
        px, py = p.x, p.y
        if p.kind == "homing" and p.target is not None and p.age > HOMING_DELAY:
            # guidage : on tourne progressivement vers la cible, sans gravité ni vent
            sp = math.hypot(p.vx, p.vy) or 1.0
            dx, dy = p.target[0] - p.x, p.target[1] - p.y
            d = math.hypot(dx, dy) or 1.0
            nx = p.vx / sp + dx / d * HOMING_TURN * h
            ny = p.vy / sp + dy / d * HOMING_TURN * h
            n = math.hypot(nx, ny) or 1.0
            p.vx, p.vy = nx / n * HOMING_SPEED, ny / n * HOMING_SPEED
        else:
            p.vx += wind * h
            p.vy += GRAVITY * h
        p.x += p.vx * h
        p.y += p.vy * h
        if p.y >= WATER_Y:
            return "water"
        if p.x < -200 or p.x > WORLD_W + 200:
            return "out"
        if is_solid(terrain, p.x, p.y):
            e = BOUNCY.get(p.kind)
            if e is None:
                return "explode"
            nx, ny = surface_normal(terrain, p.x, p.y)
            p.x, p.y = px, py
            vn = p.vx * nx + p.vy * ny
            if vn < 0:
                p.vx -= (1 + e) * vn * nx
                p.vy -= (1 + e) * vn * ny
                p.vx *= 0.82
                p.vy *= 0.82
            n = 0
            while n < 12 and is_solid(terrain, p.x, p.y):
                p.x += nx
                p.y += ny
                n += 1
        elif p.kind not in BOUNCY:
            for w in worms:
                if w.alive and (w is not p.owner or p.age > 0.3):
                    if abs(w.x - p.x) <= WORM_R + PROJ_R and math.hypot(w.x - p.x, w.y - p.y) <= WORM_R + PROJ_R:
                        return "explode"
    p.age += dt
    if p.kind in FUSES:
        p.fuse -= dt
        if p.fuse <= 0:
            return "explode"
    return None

def spawn_projectile(worm, kind, power):
    dx, dy = aim_vector(worm)
    sx = worm.x + dx * (WORM_R + 6)
    sy = worm.y + dy * (WORM_R + 6)
    return Projectile(sx, sy, dx * power, dy * power, kind, FUSES.get(kind, 0.0), owner=worm)

def spawn_cluster_children(p):
    kids = []
    for _ in range(CLUSTER_CHILDREN):
        ang = random.uniform(math.pi * 1.1, math.pi * 1.9)     # vers le haut
        spd = random.uniform(150, 280)
        vx = math.cos(ang) * spd + p.vx * 0.15
        vy = math.sin(ang) * spd
        kids.append(Projectile(p.x, p.y - 4, vx, vy, "cluster_child",
                               CLUSTER_CHILD_FUSE + random.uniform(0, 0.4)))
    return kids

def wheel_pick_index(center, mouse_pos, n):
    dx = mouse_pos[0] - center[0]
    dy = mouse_pos[1] - center[1]
    if n <= 1:
        return 0
    ang = math.atan2(dy, dx) + math.pi / 2
    if ang < 0:
        ang += 2 * math.pi
    return int(clamp(int((ang / (2 * math.pi)) * n), 0, n - 1))

# ============================================================
# Décor (ciel, collines en parallaxe, nuages)
# ============================================================
class Background:
    def __init__(self):
        self.sky = pygame.Surface((WIN_W, WIN_H)).convert()
        top, bot = (70, 135, 210), (205, 230, 245)
        for y in range(WIN_H):
            pygame.draw.line(self.sky, lerp_col(top, bot, y / WIN_H), (0, y), (WIN_W, y))
        sun = (int(WIN_W * 0.80), 95)
        self.sky.blit(add_glow(150, (255, 230, 170), 5), (sun[0] - 150, sun[1] - 150), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(self.sky, (255, 250, 225), sun, 34)

        self.far = self.make_hills((160, 185, 215), WORLD_H * 0.44, 95)
        self.near = self.make_hills((115, 155, 170), WORLD_H * 0.56, 70)
        self.span = WIN_W + 300 + (WORLD_W - WIN_W) * 0.15
        self.clouds = []
        for _ in range(9):
            self.clouds.append([random.uniform(-300, self.span), random.uniform(10, 240),
                                random.uniform(0.6, 1.4), self.make_cloud()])

    @staticmethod
    def make_hills(color, base, amp):
        surf = pygame.Surface((WORLD_W, WORLD_H)).convert()
        surf.fill((255, 0, 255))
        surf.set_colorkey((255, 0, 255), pygame.RLEACCEL)
        ph = [random.uniform(0, 2 * math.pi) for _ in range(3)]
        pts = [(0, WORLD_H)]
        for x in range(0, WORLD_W + 10, 10):
            t = x / WORLD_W
            y = (base + amp * math.sin(t * 2 * math.pi * 1.5 + ph[0])
                 + amp * 0.5 * math.sin(t * 2 * math.pi * 4 + ph[1])
                 + amp * 0.2 * math.sin(t * 2 * math.pi * 11 + ph[2]))
            pts.append((x, y))
        pts.append((WORLD_W, WORLD_H))
        pygame.draw.polygon(surf, color, pts)
        return surf

    @staticmethod
    def make_cloud():
        w = random.randint(120, 230)
        h = int(w * 0.45)
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        blobs = []
        for _ in range(7):
            r = random.randint(h // 4, h // 2)
            blobs.append((random.randint(r, w - r), random.randint(h // 2 - h // 8, h - r), r))
        for x, y, r in blobs:
            pygame.draw.circle(s, (225, 232, 245, 170), (x, y + 3), r)
        for x, y, r in blobs:
            pygame.draw.circle(s, (255, 255, 255, 185), (x, y), r - 2)
        return s

    def update(self, dt, wind):
        for c in self.clouds:
            c[0] += (10 + wind * 0.15) * c[2] * dt
            if c[0] > self.span:
                c[0] = -300
            elif c[0] < -300:
                c[0] = self.span

    def draw(self, s, camx, camy):
        s.blit(self.sky, (0, 0))
        for c in self.clouds:
            s.blit(c[3], (c[0] - camx * 0.15, c[1] - camy * 0.15))
        s.blit(self.far, (-camx * 0.25, -camy * 0.25))
        s.blit(self.near, (-camx * 0.5, -camy * 0.5))

# ============================================================
# Jeu
# ============================================================
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.SysFont(FONT_NAMES, 16)
        self.font_b = pygame.font.SysFont(FONT_NAMES, 14, bold=True)
        self.small = pygame.font.SysFont(FONT_NAMES, 13)
        self.big = pygame.font.SysFont(FONT_NAMES, 26, bold=True)
        self.huge = pygame.font.SysFont(FONT_NAMES, 50, bold=True)
        self.water_surf = pygame.Surface((WIN_W, 90), pygame.SRCALPHA)
        self.running = True
        self.show_help = False
        self.reset()

    # ---------------------------------------------------- partie
    def reset(self):
        terrain, caves = make_terrain(generate_heights())
        self.terrain = terrain.convert_alpha()
        self.backdrop = make_backdrop(caves)
        self.bg = Background()

        self.worms = []
        layout = [(0.10, 0, "R1"), (0.26, 0, "R2"), (0.74, 1, "B1"), (0.90, 1, "B2")]
        for frac, team, name in layout:
            x = int(WORLD_W * frac + random.uniform(-40, 40))
            w = Worm(x, team, name, is_bot=(team == 1))
            w.place(self.terrain)
            self.worms.append(w)

        self.projectiles, self.mines, self.dynamites, self.crates, self.graves = [], [], [], [], []
        self.particles, self.texts, self.tracers, self.flashes, self.rings = [], [], [], [], []
        self.flames, self.planes = [], []
        self.burst = None            # rafale de mitraillette en cours
        self.target = None           # cible choisie à la souris

        for _ in range(MAP_MINES):
            for _try in range(30):
                x = random.randint(80, WORLD_W - 80)
                if all(abs(x - w.x) > 140 for w in self.worms):
                    m = Mine(x, settle_on_ground(self.terrain, x, 0, MINE_R), None)
                    m.armed = True
                    if m.y < WATER_Y - 10:
                        self.mines.append(m)
                    break

        self.turn_team = 0
        self.turn_count = 0
        stocks = [{"holy": HOLY_PER_TEAM} for _ in TEAMS]
        for w in self.worms:
            w.team_stock = stocks[w.team]
        self.team_next = [0, 0]
        self.current = None
        self.wind = 0.0
        self.phase = "play"
        self.turn_time = TURN_TIME_LIMIT
        self.retreat_t = 0.0
        self.settle_t = 0.0
        self.charging = False
        self.charge_power = CHARGE_START
        self.wheel_open = False
        self.wheel_sel = 0
        self.bot = {}
        self.shake = 0.0
        self.cam_free = False
        self.cam_focus = None        # {'worm', 't', 'amount'} : ver blessé à cadrer
        self.game_over = False
        self.winner = None
        self.paused = False
        self.time = 0.0
        self.banner = ("", 0.0, WHITE)
        self.minimap = None
        self.minimap_dirty = True
        self.minimap_t = -1.0
        self.start_turn()
        cw = self.current
        self.camx = clamp(cw.x - WIN_W / 2, 0, WORLD_W - WIN_W)
        self.camy = clamp(cw.y - WIN_H / 2, 0, WORLD_H - WIN_H)

    def pick_next_worm(self):
        """Alterne les équipes ; chaque équipe fait tourner ses vers."""
        for _ in range(2):
            team = self.turn_team
            self.turn_team = 1 - self.turn_team
            members = [w for w in self.worms if w.team == team]
            for i in range(len(members)):
                idx = (self.team_next[team] + i) % len(members)
                if members[idx].alive:
                    self.team_next[team] = idx + 1
                    return members[idx]
        return None

    def start_turn(self):
        w = self.pick_next_worm()
        self.current = w
        if w is None:
            self.check_game_over()
            return
        self.phase = "play"
        self.turn_time = TURN_TIME_LIMIT
        self.retreat_t = 0.0
        self.settle_t = 0.0
        self.wind = random.uniform(-WIND_MAX, WIND_MAX)
        self.charging = False
        self.charge_power = CHARGE_START
        self.wheel_open = False
        self.cam_free = False
        self.bot = {"stage": "think", "t": 0.0, "plan": None}
        self.cam_focus = None
        self.target = None
        self.turn_count += 1
        for worm in self.worms:
            if self.turn_count < HOLY_UNLOCK_TURN:
                worm.locks["holy_grenade"] = f"Sainte grenade : dispo au tour {HOLY_UNLOCK_TURN}"
            else:
                worm.locks.pop("holy_grenade", None)
        if self.turn_count == HOLY_UNLOCK_TURN:
            self.texts.append(FloatText(w.x, w.y - 80, "Sainte grenade disponible !", YELLOW, life=2.5))
        if not w.can_use(w.weapon):
            w.weapon = "bazooka"
        self.banner = (f"Au tour de {w.name}" + (" (bot)" if w.is_bot else ""), 2.0, TEAMS[w.team][1])
        if len([c for c in self.crates if c.alive]) < CRATE_MAX and random.random() < CRATE_CHANCE:
            self.spawn_crate()

    def spawn_crate(self):
        x = random.randint(60, WORLD_W - 60)
        if random.random() < 0.3:
            kind, amount = "health", HEALTH_CRATE_HP
        else:
            kind = random.choice([k for k in WEAPONS[1:] if k != "holy_grenade"])   # jamais dans les caisses
            amount = 1 if kind in ("napalm", "dynamite", "airstrike", "homing", "teleport") else random.choice([1, 2])
        self.crates.append(Crate(x, -30, kind, amount))

    def check_game_over(self):
        teams = {w.team for w in self.worms if w.alive}
        if len(teams) <= 1:
            self.game_over = True
            self.winner = teams.pop() if teams else None
            self.phase = "over"
            self.charging = False
            self.wheel_open = False
            return True
        return False

    # ---------------------------------------------------- entrées
    def handle_events(self):
        cw = self.current
        human = (cw is not None and cw.alive and not cw.is_bot and not self.game_over and not self.paused)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_ESCAPE:
                    if self.wheel_open:
                        self.wheel_open = False
                    elif self.show_help:
                        self.show_help = False
                    else:
                        self.running = False
                elif k == pygame.K_p and not self.game_over:
                    self.paused = not self.paused
                elif k == pygame.K_h:
                    self.show_help = not self.show_help
                elif k == pygame.K_F5 or (k == pygame.K_r and self.game_over):
                    self.reset()
                    return
                elif not human:
                    continue
                elif k == pygame.K_TAB and self.phase == "play" and not self.charging:
                    self.wheel_open = True
                elif k == pygame.K_SPACE and self.phase == "play" and not self.wheel_open:
                    if cw.can_use(cw.weapon) and self.target_problem(cw.weapon):
                        self.texts.append(FloatText(cw.x, cw.y - 60, self.target_problem(cw.weapon), WHITE))
                    elif cw.can_use(cw.weapon):
                        if cw.weapon in CHARGE_WEAPONS:
                            self.charging = True
                            self.charge_power = CHARGE_START
                        else:
                            self.fire()
                    else:
                        self.texts.append(FloatText(cw.x, cw.y - 60, cw.block_reason(cw.weapon), WHITE))
                elif k in (pygame.K_w, pygame.K_RETURN) and self.phase in ("play", "retreat") and not self.charging:
                    self.jump(cw)
                elif pygame.K_0 <= k <= pygame.K_9 and self.phase == "play" and not self.charging:
                    idx = 9 if k == pygame.K_0 else k - pygame.K_1
                    if idx < len(WEAPONS):
                        self.select_weapon(cw, WEAPONS[idx])
            elif ev.type == pygame.KEYUP:
                if ev.key == pygame.K_TAB:
                    self.wheel_open = False
                elif ev.key == pygame.K_SPACE and self.charging and human and self.phase == "play":
                    self.fire(self.charge_power)
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1 and self.wheel_open and human:
                    self.select_weapon(cw, WEAPONS[self.wheel_sel])
                    self.wheel_open = False
                elif ev.button == 1 and human and self.phase == "play" and cw.weapon in TARGET_WEAPONS \
                        and not self.charging:
                    self.target = self.mouse_world(ev.pos)
            elif ev.type == pygame.MOUSEMOTION:
                if ev.buttons[2]:
                    self.camx -= ev.rel[0]
                    self.camy -= ev.rel[1]
                    self.cam_free = True
            elif ev.type == pygame.MOUSEWHEEL and human and self.phase == "play" and not self.charging:
                i = WEAPONS.index(cw.weapon)
                for _ in range(len(WEAPONS)):
                    i = (i - (1 if ev.y > 0 else -1)) % len(WEAPONS)
                    if cw.can_use(WEAPONS[i]):
                        break
                self.select_weapon(cw, WEAPONS[i])

    def select_weapon(self, w, k):
        if w.can_use(k):
            w.weapon = k
        else:
            self.texts.append(FloatText(w.x, w.y - 60, w.block_reason(k), WHITE))

    def jump(self, w):
        if w.on_ground:
            w.vy = -JUMP_V
            w.vx = w.facing * JUMP_VX
            w.on_ground = False

    def walk(self, w, direction, dt):
        w.facing = direction
        if not w.on_ground:
            return
        nx, ny = try_move_with_step(self.terrain, w.x, w.y, direction * MOVE_SPEED * dt)
        if (nx, ny) == (w.x, w.y):
            return
        for _ in range(MAX_STEP_UP + 1):            # suivre les pentes descendantes
            if is_solid(self.terrain, nx, ny + WORM_R):
                break
            ny += 1
        else:
            w.on_ground = False
        w.x, w.y = nx, ny
        w.walking = True
        w.walk_anim += dt

    def human_control(self, cw, keys, dt, allow_aim=True):
        if self.wheel_open:
            return
        if not self.charging:
            move = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
            if move:
                self.walk(cw, move, dt)
        if allow_aim:
            speed = 25 if (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) else 70
            if keys[pygame.K_UP]:
                cw.aim = min(90.0, cw.aim + speed * dt)
            if keys[pygame.K_DOWN]:
                cw.aim = max(-85.0, cw.aim - speed * dt)

    # ---------------------------------------------------- tir
    def mouse_world(self, pos=None):
        """Position de la souris dans le monde (un clic sur la mini-carte vise loin)."""
        mx, my = pos if pos is not None else pygame.mouse.get_pos()
        x0, y0, mw, mh = MINIMAP_RECT
        if x0 <= mx < x0 + mw and y0 <= my < y0 + mh:
            wx, wy = (mx - x0) * WORLD_W / mw, (my - y0) * WORLD_H / mh
        else:
            wx, wy = mx + self.camx, my + self.camy
        return clamp(wx, 20, WORLD_W - 20), clamp(wy, 0, WORLD_H - 1)

    def teleport_ok(self, x, y):
        return (WORM_R < y < WATER_Y - WORM_R and not body_blocked(self.terrain, x, y)
                and not is_solid(self.terrain, x, y - WORM_R))

    def target_problem(self, k):
        if k not in TARGET_WEAPONS:
            return None
        if self.target is None:
            return "Clique pour choisir la cible"
        if k == "teleport" and not self.teleport_ok(*self.target):
            return "Impossible de se téléporter ici"
        return None

    def ground_top(self, x, y0=0):
        y = int(y0)
        while y < WATER_Y and not is_solid(self.terrain, x, y):
            y += 3
        return min(y, WATER_Y)

    def fire(self, power=None):
        cw = self.current
        k = cw.weapon
        if not cw.can_use(k):
            return
        problem = self.target_problem(k)
        if problem:
            self.charging = False
            self.texts.append(FloatText(cw.x, cw.y - 60, problem, WHITE))
            return
        cw.use_ammo(k)
        self.charging = False
        self.cam_free = False
        dx, dy = aim_vector(cw)
        retreat = RETREAT_TIME
        if k in CHARGE_WEAPONS:
            p = spawn_projectile(cw, k, clamp(power or CHARGE_START, POWER_MIN, POWER_MAX))
            if k == "homing":
                p.target = self.target
            self.projectiles.append(p)
            for _ in range(8):
                a = math.atan2(dy, dx) + random.uniform(-0.5, 0.5)
                sp = random.uniform(60, 180)
                self.particles.append(Particle(p.x, p.y, math.cos(a) * sp, math.sin(a) * sp,
                                               random.uniform(0.4, 0.9), (150, 150, 150),
                                               random.uniform(3, 6), grav=-30, drag=3, kind="smoke", grow=10))
        elif k == "shotgun":
            base = world_angle(cw)
            for _ in range(SHOTGUN_PELLETS):
                self.hitscan(cw, base + random.uniform(-SHOTGUN_SPREAD_DEG, SHOTGUN_SPREAD_DEG), SHOTGUN_RANGE,
                             SHOTGUN_DAMAGE, SHOTGUN_KNOCK, SHOTGUN_CRATER, SHOTGUN_SPLASH_R, SHOTGUN_SPLASH_DMG)
            self.shake = max(self.shake, 3)
        elif k == "uzi":
            self.burst = {"shooter": cw, "left": UZI_SHOTS, "t": 0.0}
        elif k == "mine":
            self.mines.append(Mine(cw.x + cw.facing * 16, cw.y, cw.team))
        elif k == "dynamite":
            self.dynamites.append(Dynamite(cw.x + cw.facing * 12, cw.y))
        elif k in ("napalm", "airstrike"):
            self.planes.append(self.make_plane(cw, k))
        elif k == "uppercut":
            self.uppercut(cw)
        elif k == "teleport":
            self.teleport(cw)
            retreat = 0.6
        self.phase = "retreat"
        self.retreat_t = 0.8 if cw.is_bot else retreat

    def make_plane(self, cw, k):
        tx = clamp(self.target[0], 30, WORLD_W - 30)
        direction = 1 if tx >= cw.x else -1
        ground = self.ground_top(tx)
        highest = min(self.ground_top(x) for x in range(0, WORLD_W, 25))
        py = clamp(ground - 300, 30, max(30, highest - 70))
        if k == "napalm":
            count, spread, bomb = NAPALM_COUNT, NAPALM_SPREAD_X, "napalm"
        else:
            count, spread, bomb = AIRSTRIKE_COUNT, AIRSTRIKE_SPREAD, "air_missile"
        # dérive horizontale d'une bombe pendant sa chute (élan de l'avion + vent)
        vx, vy, x, y = direction * PLANE_SPEED * BOMB_INHERIT, BOMB_DROP_VY, 0.0, py + 12
        h = 1 / 120
        while y < ground and abs(x) < 3000:
            vx += self.wind * h
            vy += GRAVITY * h
            x += vx * h
            y += vy * h
        drops = sorted((tx - spread + 2 * spread * i / (count - 1) - x for i in range(count)),
                       reverse=direction < 0)
        start = drops[0] - direction * 700
        return Plane(start, py, direction, drops, bomb, cw.team, (tx, (py + ground) / 2))

    def hitscan(self, shooter, ang_deg, rng, dmg, knock, crater, splash_r, splash_dmg):
        ang = math.radians(ang_deg)
        dx, dy = math.cos(ang), -math.sin(ang)
        sx, sy = shooter.x, shooter.y
        x, y = sx, sy
        hit = hit_worm = None
        for _ in range(int(rng / 4)):
            x += dx * 4
            y += dy * 4
            if x < 0 or x >= WORLD_W or y < 0 or y >= WORLD_H:
                break
            if is_solid(self.terrain, x, y):
                hit = (x, y)
                break
            for w in self.worms:
                if w.alive and w is not shooter and math.hypot(w.x - x, w.y - y) <= WORM_R:
                    hit_worm = w
                    hit = (x, y)
                    break
            if hit_worm:
                break
        ex, ey = hit if hit else (x, y)
        self.tracers.append([sx + dx * 14, sy + dy * 14, ex, ey, 0.18])
        self.flashes.append([sx + dx * 18, sy + dy * 18, 16, 0.08, 0.08, (255, 220, 140)])
        if not hit:
            return
        carve(self.terrain, ex, ey, crater)
        self.minimap_dirty = True
        if splash_r:
            for w in self.worms:
                if w.alive and w is not shooter:
                    d = math.hypot(w.x - ex, w.y - ey)
                    if d <= splash_r:
                        self.damage(w, int(splash_dmg * (1.0 - d / splash_r)))
        if hit_worm:
            self.damage(hit_worm, dmg)
            hit_worm.vx += dx * knock
            hit_worm.vy -= knock * 0.7
            hit_worm.on_ground = False
        for _ in range(8):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(60, 220)
            self.particles.append(Particle(ex, ey, math.cos(a) * sp, math.sin(a) * sp, 0.3,
                                           (255, 220, 120), 2, grav=300, kind="spark"))

    def uppercut(self, cw):
        f = cw.facing
        hit = False
        for w in self.worms:
            if w.alive and w is not cw:
                if -6 <= (w.x - cw.x) * f <= UPPERCUT_REACH and abs(w.y - cw.y) <= 24:
                    self.damage(w, UPPERCUT_DMG)
                    w.vx = f * UPPERCUT_VX
                    w.vy = -UPPERCUT_VY
                    w.on_ground = False
                    hit = True
        fx, fy = cw.x + f * 18, cw.y - 6
        self.flashes.append([fx, fy, 24, 0.15, 0.15, (255, 230, 170)])
        for _ in range(10):
            a = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
            self.particles.append(Particle(fx, fy, math.cos(a) * 200, math.sin(a) * 200, 0.3,
                                           (255, 240, 180), 2, drag=3, kind="spark"))
        self.texts.append(FloatText(fx, fy - 30, "POW !" if hit else "Raté", YELLOW if hit else WHITE, life=1.0))
        if hit:
            self.shake = max(self.shake, 6)
        cw.vy = -150
        cw.on_ground = False

    def teleport(self, cw):
        tx, ty = self.target
        for x, y in ((cw.x, cw.y), (tx, ty)):
            self.flashes.append([x, y, 40, 0.3, 0.3, (200, 140, 255)])
            for _ in range(18):
                a = random.uniform(0, 2 * math.pi)
                sp = random.uniform(40, 160)
                self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, 0.6,
                                               (215, 170, 255), 2, drag=2, kind="spark"))
        cw.x, cw.y = float(tx), float(ty)
        cw.vx = cw.vy = 0.0
        cw.on_ground = False

    # ---------------------------------------------------- dégâts / explosions
    def damage(self, w, dmg):
        if dmg <= 0 or not w.alive:
            return
        w.hp = max(0, w.hp - dmg)
        # la caméra reste sur le ver le plus touché (pas pendant la visée)
        if self.phase != "play":
            f = self.cam_focus
            if f is not None and f["worm"] is w:
                f["amount"] += dmg
                f["t"] = CAM_DAMAGE_HOLD
            elif f is None or dmg >= f["amount"]:
                self.cam_focus = {"worm": w, "t": CAM_DAMAGE_HOLD, "amount": dmg}
        for t in self.texts:
            if t.owner is w and t.age < 0.5:
                t.amount += dmg
                t.text = f"-{t.amount}"
                return
        self.texts.append(FloatText(w.x, w.y - 50, f"-{dmg}", TEAMS[w.team][1], owner=w, amount=dmg))

    def ground_color(self, x, y, r):
        for yy in (y + r + 3, y, y - r - 3):
            if is_solid(self.terrain, x, yy):
                c = self.terrain.get_at((int(x), int(yy)))
                return (c[0], c[1], c[2])
        return (120, 85, 55)

    def explode(self, x, y, crater, radius, max_dmg):
        col = self.ground_color(x, y, crater)
        if crater > 0:
            carve(self.terrain, x, y, crater)
            self.minimap_dirty = True
        for w in self.worms:
            if not w.alive:
                continue
            d = math.hypot(w.x - x, w.y - y)
            if d > radius:
                continue
            k = 1.0 - d / radius
            dmg = int(max_dmg * k)
            if dmg > 0:
                self.damage(w, dmg)
                dirx = random.choice((-1, 1)) if d < 1 else (w.x - x) / d
                w.vx += dirx * 260 * k
                w.vy -= 60 + 280 * k
                w.on_ground = False
        for m in self.mines:
            if m.alive and not m.triggered and math.hypot(m.x - x, m.y - y) <= radius * 0.7:
                m.armed = m.triggered = True
                m.timer = 0.25
        for dy in self.dynamites:
            if dy.alive and math.hypot(dy.x - x, dy.y - y) <= radius * 0.6:
                dy.fuse = min(dy.fuse, 0.25)
        self.explosion_fx(x, y, radius, col)

    def explosion_fx(self, x, y, radius, debris_col):
        P = self.particles
        self.flashes.append([x, y, radius * 0.85, 0.22, 0.22, (255, 220, 150)])
        self.rings.append([x, y, radius * 0.25, radius * 1.05, 0.35, 0.35])
        for _ in range(int(radius * 0.35)):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(40, radius * 2.4)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.3, 0.7),
                              None, random.uniform(5, 11), grav=-80, drag=3.0, kind="fire"))
        for _ in range(int(radius * 0.15)):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(15, 70)
            g = random.randint(70, 120)
            P.append(Particle(x + random.uniform(-10, 10), y + random.uniform(-10, 10),
                              math.cos(a) * sp, math.sin(a) * sp - 30, random.uniform(1.0, 2.2),
                              (g, g, g), random.uniform(7, 14), grav=-25, drag=1.2, kind="smoke", grow=14))
        for _ in range(int(radius * 0.22)):
            a = random.uniform(math.pi * 1.05, math.pi * 1.95)
            sp = random.uniform(120, 380)
            f = random.uniform(0.7, 1.15)
            c = tuple(int(clamp(v * f, 0, 255)) for v in debris_col)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.8, 1.6),
                              c, random.uniform(2, 4), grav=GRAVITY, kind="debris"))
        for _ in range(12):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(150, 420)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.2, 0.5),
                              (255, 230, 140), 2, grav=300, drag=1.0, kind="spark"))
        self.shake = max(self.shake, radius * 0.11)

    def splash(self, x, y, scale=1.0):
        for _ in range(int(14 * scale)):
            self.particles.append(Particle(x + random.uniform(-6, 6), y, random.uniform(-90, 90),
                                           random.uniform(-260, -90) * scale, random.uniform(0.5, 0.9),
                                           (170, 210, 255), random.uniform(2, 4), grav=GRAVITY, kind="dot"))

    def detonate(self, p):
        c, r, d = EXPLOSIONS[p.kind]
        self.explode(p.x, p.y, c, r, d)
        if p.kind == "holy_grenade":
            self.flashes.append([p.x, p.y, 190, 0.45, 0.45, (255, 240, 170)])
            self.shake = max(self.shake, 22)
            self.texts.append(FloatText(p.x, p.y - 60, "Alléluia !", YELLOW))
        if p.kind == "napalm":
            for _ in range(FLAMES_PER_BOMB):
                if len(self.flames) < MAX_FLAMES:
                    self.flames.append(Flame(p.x + random.uniform(-14, 14), p.y - 6))
        if p.kind == "cluster_bomb":
            return spawn_cluster_children(p)
        return []

    # ---------------------------------------------------- IA
    def line_clear(self, x0, y0, x1, y1):
        d = math.hypot(x1 - x0, y1 - y0)
        n = int(d / 4)
        for i in range(3, max(3, n - 3)):
            t = i / n
            if is_solid(self.terrain, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t):
                return False
        return True

    def eval_shot(self, bot, kind, facing, elev, power):
        a = math.radians(elev if facing > 0 else 180 - elev)
        dx, dy = math.cos(a), -math.sin(a)
        p = Projectile(bot.x + dx * (WORM_R + 6), bot.y + dy * (WORM_R + 6), dx * power, dy * power,
                       kind, FUSES.get(kind, 0.0), owner=bot)
        for _ in range(240):
            res = step_projectile(p, self.terrain, self.worms, self.wind, 1 / 30, substeps=1)
            if res == "explode":
                break
            if res is not None:
                return -200.0
        else:
            return -200.0
        _, radius, dmg = EXPLOSIONS[kind]
        if kind == "cluster_bomb":
            radius, dmg = 110, 45
        score, mind = 0.0, 1e9
        for w in self.worms:
            if not w.alive:
                continue
            d = math.hypot(w.x - p.x, w.y - p.y)
            if w.team != bot.team:
                mind = min(mind, d)
            if d <= radius:
                dm = dmg * (1 - d / radius)
                if w.team != bot.team:
                    score += dm + (35 if dm >= w.hp else 0)
                else:
                    score -= 1.7 * dm + (80 if dm >= w.hp else 0)
        return score - mind * 0.03

    def bot_make_plan(self, bot):
        enemies = [w for w in self.worms if w.alive and w.team != bot.team]
        if not enemies:
            return None
        nearest = min(enemies, key=lambda e: math.hypot(e.x - bot.x, e.y - bot.y))
        toward = 1 if nearest.x > bot.x else -1
        best = [None, -1e9]

        def consider(score, plan):
            if score > best[1]:
                best[0], best[1] = plan, score

        if bot.can_use("shotgun"):
            for e in enemies:
                if math.hypot(e.x - bot.x, e.y - bot.y) < SHOTGUN_RANGE * 0.85 and self.line_clear(bot.x, bot.y, e.x, e.y):
                    facing, elev = angle_to_facing(math.degrees(math.atan2(bot.y - e.y, e.x - bot.x)))
                    consider(SHOTGUN_DAMAGE * 2.2 + (25 if e.hp <= 30 else 0),
                             {"weapon": "shotgun", "facing": facing, "aim": elev, "power": 0})

        penalty = {"bazooka": 0, "grenade": 2, "holy_grenade": 35, "cluster_bomb": 6}
        for kind in ("bazooka", "grenade", "holy_grenade", "cluster_bomb"):
            if not bot.can_use(kind):
                continue
            n = 40 if kind in ("bazooka", "grenade") else 24
            local = [None, -1e9]
            for _ in range(n):
                facing = toward if random.random() < 0.8 else -toward
                elev = random.uniform(-10, 85)
                power = random.uniform(POWER_MIN, POWER_MAX)
                sc = self.eval_shot(bot, kind, facing, elev, power)
                if sc > local[1]:
                    local = [(facing, elev, power), sc]
            if local[0] is None:
                continue
            for _ in range(14):
                f, e, pw = local[0]
                e2 = clamp(e + random.uniform(-4, 4), -85, 90)
                p2 = clamp(pw + random.uniform(-45, 45), POWER_MIN, POWER_MAX)
                sc = self.eval_shot(bot, kind, f, e2, p2)
                if sc > local[1]:
                    local = [(f, e2, p2), sc]
            f, e, pw = local[0]
            consider(local[1] - penalty[kind], {"weapon": kind, "facing": f, "aim": e, "power": pw})

        # avions : on vise l'ennemi qui a le plus d'ennemis (et le moins d'alliés) autour de lui
        for kind, spread, val, pen in (("napalm", NAPALM_SPREAD_X, 22, 4), ("airstrike", AIRSTRIKE_SPREAD, 28, 8)):
            if not bot.can_use(kind):
                continue
            for e in enemies:
                sc = -pen
                for w in self.worms:
                    if w.alive and abs(w.x - e.x) < spread + 25 and abs(w.y - e.y) < 150:
                        sc += val if w.team != bot.team else -1.7 * val
                consider(sc, {"weapon": kind, "facing": bot.facing, "aim": bot.aim, "power": 0,
                              "target": (e.x, e.y)})

        if bot.can_use("uzi"):
            for e in enemies:
                if math.hypot(e.x - bot.x, e.y - bot.y) < UZI_RANGE * 0.85 and self.line_clear(bot.x, bot.y, e.x, e.y):
                    facing, elev = angle_to_facing(math.degrees(math.atan2(bot.y - e.y, e.x - bot.x)))
                    consider(24 + (20 if e.hp <= 25 else 0),
                             {"weapon": "uzi", "facing": facing, "aim": elev, "power": 0})

        if bot.can_use("uppercut"):
            for e in enemies:
                f = 1 if e.x >= bot.x else -1
                if -6 <= (e.x - bot.x) * f <= UPPERCUT_REACH and abs(e.y - bot.y) <= 24:
                    consider(UPPERCUT_DMG + 10 + (35 if e.hp <= UPPERCUT_DMG else 0),
                             {"weapon": "uppercut", "facing": f, "aim": bot.aim, "power": 0})

        plan = best[0]
        if plan is None:
            plan = {"weapon": "bazooka", "facing": toward, "aim": 45.0, "power": 520.0}
        # un peu d'imprécision humaine
        plan["aim"] = clamp(plan["aim"] + random.uniform(-1.5, 1.5), -85, 90)
        if plan["power"]:
            plan["power"] = clamp(plan["power"] * random.uniform(0.97, 1.03), POWER_MIN, POWER_MAX)
        return plan

    def update_bot(self, dt):
        b = self.bot
        cw = self.current
        b["t"] += dt
        if b["stage"] == "think":
            if b["t"] >= AI_THINK_TIME:
                plan = self.bot_make_plan(cw)
                if plan is None:
                    self.phase = "settle"
                    self.settle_t = 0.0
                    return
                b.update(plan=plan, stage="aim", t=0.0)
                cw.weapon = plan["weapon"]
                cw.facing = plan["facing"]
        elif b["stage"] == "aim":
            plan = b["plan"]
            diff = plan["aim"] - cw.aim
            step = 80 * dt
            if abs(diff) <= step:
                cw.aim = plan["aim"]
                if b["t"] > 0.3:
                    if cw.weapon in CHARGE_WEAPONS:
                        b["stage"] = "charge"
                        self.charging = True
                        self.charge_power = CHARGE_START
                    else:
                        if "target" in plan:
                            self.target = plan["target"]
                        self.fire()
            else:
                cw.aim += step if diff > 0 else -step
        elif b["stage"] == "charge":
            target = b["plan"]["power"]
            self.charge_power += CHARGE_RATE * dt
            if self.charge_power >= target or target <= CHARGE_START:
                self.fire(target)

    # ---------------------------------------------------- mise à jour
    def update(self, dt):
        self.time += dt
        self.bg.update(dt, self.wind)
        if self.wheel_open:
            self.wheel_sel = wheel_pick_index((WIN_W // 2, WIN_H // 2), pygame.mouse.get_pos(), len(WEAPONS))
        if not self.paused:
            if not self.game_over:
                self.update_turn(dt)
            self.update_world(dt)
            self.update_effects(dt)
        self.update_camera(dt)

    def update_turn(self, dt):
        cw = self.current
        keys = pygame.key.get_pressed()
        if self.phase == "play":
            if cw is None or not cw.alive:
                self.phase, self.settle_t = "settle", 0.0
                return
            self.turn_time -= dt
            if self.turn_time <= 0:
                self.turn_time = 0.0
                self.charging = False
                self.wheel_open = False
                self.phase, self.settle_t = "settle", 0.0
                return
            if cw.is_bot:
                self.update_bot(dt)
            else:
                self.human_control(cw, keys, dt)
                if self.charging:
                    self.charge_power += CHARGE_RATE * dt
                    if self.charge_power >= POWER_MAX:
                        self.fire(POWER_MAX)
        elif self.phase == "retreat":
            if cw is None or not cw.alive:
                self.phase, self.settle_t = "settle", 0.0
                return
            busy = self.projectiles or self.burst or any(pl.drops for pl in self.planes)
            if not busy:
                self.retreat_t -= dt
            if not cw.is_bot and not self.burst:
                self.human_control(cw, keys, dt, allow_aim=False)
            if self.retreat_t <= 0:
                self.phase, self.settle_t = "settle", 0.0
        elif self.phase == "settle":
            self.settle_t += dt
            if (self.settle_t > 0.5 and self.world_calm()) or self.settle_t > SETTLE_TIMEOUT:
                if not self.check_game_over():
                    self.start_turn()

    def world_calm(self):
        if self.cam_focus is not None:
            return False
        if self.projectiles or self.dynamites or self.flames or self.burst:
            return False
        if any(pl.drops for pl in self.planes):
            return False
        if any(m.triggered for m in self.mines):
            return False
        for w in self.worms:
            if w.alive and (not w.on_ground or abs(w.vx) > 1):
                return False
            if w.hp <= 0 and not w.dead:
                return False
        return all(o.grounded for o in self.graves + self.mines)

    def update_worm(self, w, dt):
        t = self.terrain
        if w.on_ground and w.vy == 0 and abs(w.vx) < 1:
            w.vx = 0.0
            if is_solid(t, w.x, w.y + WORM_R + 1) or is_solid(t, w.x, w.y + WORM_R):
                return
            w.on_ground = False
        w.vy = min(w.vy + GRAVITY * dt, 1000.0)
        if w.vx != 0:
            nx = w.x + w.vx * dt
            side = nx + math.copysign(WORM_R * 0.6, w.vx)
            if (nx < WORM_R or nx > WORLD_W - WORM_R or is_solid(t, side, w.y)
                    or is_solid(t, side, w.y - WORM_R * 0.6)):
                w.vx = -w.vx * 0.25
            else:
                w.x = nx
        ny = w.y + w.vy * dt
        if w.vy >= 0:
            yy = w.y
            while yy < ny:
                yy = min(ny, yy + 3)
                if is_solid(t, w.x, yy + WORM_R):
                    impact = w.vy
                    w.y = float(settle_on_ground(t, w.x, yy, WORM_R))
                    w.vy = 0.0
                    w.vx *= 0.35
                    if abs(w.vx) < 20:
                        w.vx = 0.0
                    w.on_ground = True
                    if impact > FALL_SAFE_V:
                        self.damage(w, int((impact - FALL_SAFE_V) * FALL_DMG_PER_V))
                    return
            w.y = ny
            w.on_ground = False
        else:
            if is_solid(t, w.x, ny - WORM_R):
                w.vy = 0.0
            else:
                w.y = ny
            w.on_ground = False

    def fall_prop(self, o, dt, vmax=700.0):
        t = self.terrain
        r = o.r
        if is_solid(t, o.x, o.y + r):
            o.vy = 0.0
            o.grounded = True
            n = 0
            while n < 24 and is_solid(t, o.x, o.y + r - 1):
                o.y -= 1
                n += 1
            return
        o.grounded = False
        o.vy = min(o.vy + GRAVITY * dt, vmax)
        target = o.y + o.vy * dt
        y = o.y
        while y < target:
            y = min(target, y + 2)
            if is_solid(t, o.x, y + r):
                o.y, o.vy, o.grounded = y, 0.0, True
                return
        o.y = target

    def update_world(self, dt):
        # vers
        for w in self.worms:
            if w.alive:
                self.update_worm(w, dt)
                if w.y > WATER_Y + 4:
                    w.hp = 0
                    w.drowned = True
                    self.splash(w.x, WATER_Y, 1.5)
            w.disp_hp += clamp(w.hp - w.disp_hp, -45 * dt, 45 * dt)
            w.burn_cd = max(0.0, w.burn_cd - dt)

        # avions
        for pl in self.planes:
            pl.x += pl.dir * PLANE_SPEED * dt
            while pl.drops and (pl.x - pl.drops[0]) * pl.dir >= 0:
                pl.drops.pop(0)
                self.projectiles.append(Projectile(pl.x, pl.y + 12, pl.dir * PLANE_SPEED * BOMB_INHERIT, BOMB_DROP_VY, pl.bomb))
            if not pl.drops and (pl.x < -300 or pl.x > WORLD_W + 300):
                pl.alive = False
        self.planes = [pl for pl in self.planes if pl.alive]

        # rafale de mitraillette
        if self.burst:
            b = self.burst
            b["t"] -= dt
            if not b["shooter"].alive:
                self.burst = None
            elif b["t"] <= 0:
                b["t"] += UZI_INTERVAL
                b["left"] -= 1
                w = b["shooter"]
                self.hitscan(w, world_angle(w) + random.uniform(-UZI_SPREAD, UZI_SPREAD), UZI_RANGE,
                             UZI_DAMAGE, UZI_KNOCK, UZI_CRATER, 0, 0)
                self.shake = max(self.shake, 1.5)
                if b["left"] <= 0:
                    self.burst = None

        # projectiles
        new = []
        for p in self.projectiles:
            res = step_projectile(p, self.terrain, self.worms, self.wind, dt)
            if res is None:
                self.trail(p)
                new.append(p)
            elif res == "explode":
                new.extend(self.detonate(p))
            elif res == "water":
                self.splash(p.x, WATER_Y, 0.7)
        self.projectiles = new

        # mines
        for m in self.mines:
            if not m.alive:
                continue
            self.fall_prop(m, dt)
            if m.y > WATER_Y:
                m.alive = False
                self.splash(m.x, WATER_Y, 0.5)
                continue
            if not m.armed:
                m.arm -= dt
                if m.arm <= 0:
                    m.armed = True
            elif not m.triggered:
                for w in self.worms:
                    if w.alive and (m.owner is None or w.team != m.owner) and \
                            math.hypot(w.x - m.x, w.y - m.y) <= MINE_TRIGGER_R:
                        m.triggered = True
                        m.timer = MINE_FUSE
                        self.texts.append(FloatText(m.x, m.y - 25, "!", (255, 80, 80), life=0.8))
                        break
            else:
                m.timer -= dt
                if m.timer <= 0:
                    m.alive = False
                    self.explode(m.x, m.y, *EXPLOSIONS["mine"])
        self.mines = [m for m in self.mines if m.alive]

        # dynamite
        for d in self.dynamites:
            if not d.alive:
                continue
            self.fall_prop(d, dt)
            if d.y > WATER_Y:
                d.alive = False
                self.splash(d.x, WATER_Y, 0.5)
                continue
            d.fuse -= dt
            if random.random() < 0.6:
                self.particles.append(Particle(d.x + 4, d.y - 13, random.uniform(-40, 40), random.uniform(-90, -20),
                                               0.25, (255, 220, 120), 2, grav=200, kind="spark"))
            if d.fuse <= 0:
                d.alive = False
                self.explode(d.x, d.y, *EXPLOSIONS["dynamite"])
        self.dynamites = [d for d in self.dynamites if d.alive]

        # flammes de napalm
        for fl in self.flames:
            self.fall_prop(fl, dt, vmax=400.0)
            if fl.y > WATER_Y:
                fl.alive = False
                for _ in range(3):
                    self.particles.append(Particle(fl.x, WATER_Y, random.uniform(-15, 15), -40, 1.0,
                                                   (220, 220, 225), 4, grav=-20, kind="smoke", grow=10))
                continue
            fl.life -= dt
            if fl.life <= 0:
                fl.alive = False
                self.particles.append(Particle(fl.x, fl.y, 0, -30, 1.2, (90, 90, 90), 4, grav=-15, kind="smoke", grow=8))
                continue
            fl.carve_t -= dt
            if fl.carve_t <= 0 and fl.grounded:
                fl.carve_t = 0.9
                carve(self.terrain, fl.x, fl.y + fl.r, 4)
                self.minimap_dirty = True
            for w in self.worms:
                if w.alive and w.burn_cd <= 0 and abs(w.x - fl.x) < 14 and abs(w.y - fl.y) < WORM_R + 8:
                    self.damage(w, FLAME_DMG)
                    w.burn_cd = FLAME_TICK
            if random.random() < 0.3:
                self.particles.append(Particle(fl.x + random.uniform(-3, 3), fl.y - 4, random.uniform(-10, 10), -50,
                                               0.4, None, random.uniform(3, 5), grav=-40, kind="fire"))
        self.flames = [fl for fl in self.flames if fl.alive]

        # caisses
        for c in self.crates:
            if not c.alive:
                continue
            self.fall_prop(c, dt, vmax=75.0)
            if c.y > WATER_Y:
                c.alive = False
                self.splash(c.x, WATER_Y, 0.6)
                continue
            for w in self.worms:
                if w.alive and math.hypot(w.x - c.x, w.y - c.y) <= WORM_R + CRATE_PICKUP_R:
                    c.alive = False
                    if c.kind == "health":
                        w.hp = min(150, w.hp + c.amount)
                        msg = f"+{c.amount} PV"
                    else:
                        if w.ammo.get(c.kind, 0) >= 0:
                            w.ammo[c.kind] = w.ammo.get(c.kind, 0) + c.amount
                        msg = f"+{c.amount} {WEAPON_INFO[c.kind][1]}"
                    self.texts.append(FloatText(c.x, c.y - 30, msg, (120, 255, 140)))
                    for _ in range(14):
                        a = random.uniform(0, 2 * math.pi)
                        self.particles.append(Particle(c.x, c.y, math.cos(a) * 120, math.sin(a) * 120, 0.5,
                                                       (255, 240, 150), 2, drag=2, kind="spark"))
                    break
        self.crates = [c for c in self.crates if c.alive]

        # tombes
        for g in self.graves:
            self.fall_prop(g, dt)
            if g.y > WATER_Y:
                g.alive = False
        self.graves = [g for g in self.graves if g.alive]

        # morts
        for w in self.worms:
            if w.hp <= 0 and not w.dead:
                w.dead = True
                if w.drowned:
                    self.texts.append(FloatText(w.x, WATER_Y - 40, f"{w.name} s'est noyé", WHITE, life=2.2))
                else:
                    self.texts.append(FloatText(w.x, w.y - 45, f"R.I.P. {w.name}", WHITE, life=2.2))
                    self.graves.append(Grave(w.x, w.y, w.team))
                    self.explode(w.x, w.y, *EXPLOSIONS["death"])

    def trail(self, p):
        P = self.particles
        if p.kind in ("bazooka", "homing", "air_missile"):
            P.append(Particle(p.x, p.y, random.uniform(-10, 10), random.uniform(-10, 10), 0.7,
                              (200, 200, 200), 3, grav=-20, kind="smoke", grow=10))
            P.append(Particle(p.x, p.y, -p.vx * 0.1, -p.vy * 0.1, 0.12, None, 4, kind="fire"))
        elif p.kind == "napalm":
            P.append(Particle(p.x, p.y, random.uniform(-20, 20), random.uniform(-40, 0), 0.35, None,
                              random.uniform(4, 7), grav=-60, kind="fire"))
        elif p.kind == "holy_grenade" and random.random() < 0.4:
            P.append(Particle(p.x, p.y, random.uniform(-30, 30), random.uniform(-30, 30), 0.5,
                              (255, 235, 140), 2, kind="spark"))
        elif p.kind in ("cluster_bomb", "cluster_child") and random.random() < 0.5:
            P.append(Particle(p.x, p.y, 0, 0, 0.4, (130, 130, 130), 2, grav=-20, kind="smoke", grow=6))

    def update_effects(self, dt):
        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.drag:
                f = max(0.0, 1 - p.drag * dt)
                p.vx *= f
                p.vy *= f
            p.vy += p.grav * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.size += p.grow * dt
            if p.kind == "debris" and p.grav and is_solid(self.terrain, p.x, p.y):
                p.vx = p.vy = p.grav = 0.0
            elif p.kind == "dot" and p.y > WATER_Y + 5:
                continue
            alive.append(p)
        self.particles = alive[-MAX_PARTICLES:]

        for t in self.texts:
            t.age += dt
            t.y -= 32 * dt
        self.texts = [t for t in self.texts if t.age < t.life]
        for t in self.tracers:          # [x1, y1, x2, y2, vie]
            t[4] -= dt
        for f in self.flashes:          # [x, y, r, vie, vie_max, couleur]
            f[3] -= dt
        for r in self.rings:            # [x, y, r0, r1, vie, vie_max]
            r[4] -= dt
        self.tracers = [t for t in self.tracers if t[4] > 0]
        self.flashes = [f for f in self.flashes if f[3] > 0]
        self.rings = [r for r in self.rings if r[4] > 0]
        self.shake = max(0.0, self.shake - dt * (self.shake * 5 + 2))
        text, life, col = self.banner
        self.banner = (text, max(0.0, life - dt), col)

    def update_camera(self, dt):
        target = None
        f = self.cam_focus
        if f is not None and not self.paused and not self.projectiles:
            f["t"] -= dt
            if f["t"] <= 0:
                self.cam_focus = f = None
        approaching = [pl for pl in self.planes if pl.drops]
        if self.projectiles:
            p = self.projectiles[0]
            target = (p.x, p.y)
        elif approaching:
            target = approaching[0].focus
        elif f is not None and self.phase != "play":
            target = (f["worm"].x, f["worm"].y)
        elif not self.cam_free:
            trig = [m for m in self.mines if m.triggered]
            if trig:
                target = (trig[0].x, trig[0].y)
            elif self.dynamites and self.phase != "play":
                target = (self.dynamites[0].x, self.dynamites[0].y)
            elif self.current is not None and self.current.alive:
                target = (self.current.x, self.current.y)
        if target:
            k = min(1.0, 5.0 * dt)
            self.camx += (target[0] - WIN_W / 2 - self.camx) * k
            self.camy += (target[1] - WIN_H / 2 - self.camy) * k
        self.camx = clamp(self.camx, 0, WORLD_W - WIN_W)
        self.camy = clamp(self.camy, 0, WORLD_H - WIN_H)

    # ---------------------------------------------------- rendu
    def draw(self):
        s = self.screen
        cx = self.camx + random.uniform(-self.shake, self.shake)
        cy = self.camy + random.uniform(-self.shake, self.shake)

        self.bg.draw(s, cx, cy)
        s.blit(self.backdrop, (-cx, -cy))
        s.blit(self.terrain, (-cx, -cy))

        for g in self.graves:
            self.draw_grave(g, cx, cy)
        for c in self.crates:
            self.draw_crate(c, cx, cy)
        for m in self.mines:
            self.draw_mine(m, cx, cy)
        for d in self.dynamites:
            self.draw_dynamite(d, cx, cy)
        for fl in self.flames:
            self.draw_flame(fl, cx, cy)
        for w in self.worms:
            if w.alive:
                self.draw_worm(w, cx, cy)
        self.draw_aim(cx, cy)
        for w in self.worms:
            if w.alive:
                self.draw_tag(w, cx, cy)
        for p in self.projectiles:
            self.draw_projectile(p, cx, cy)
        for pl in self.planes:
            self.draw_plane(pl, cx, cy)
        for t in self.tracers:
            pygame.draw.line(s, (255, 240, 160), (t[0] - cx, t[1] - cy), (t[2] - cx, t[3] - cy),
                             max(1, int(t[4] * 16)))
        self.draw_particles(cx, cy)
        self.draw_water(cx, cy)
        for t in self.texts:
            a = 255 if t.life - t.age > 0.4 else 255 * (t.life - t.age) / 0.4
            blit_text(s, self.font_b if t.owner is None else self.big, t.text, (t.x - cx, t.y - cy),
                      t.color, anchor="center", alpha=a)

        self.draw_hud()
        if self.wheel_open and self.current is not None and not self.current.is_bot:
            self.draw_wheel()
        self.draw_overlays()

    def draw_particles(self, cx, cy):
        s = self.screen
        fire_cols = [(255, 245, 190), (255, 195, 80), (240, 110, 35), (140, 50, 30)]
        for p in self.particles:
            x, y = p.x - cx, p.y - cy
            if x < -40 or x > WIN_W + 40 or y < -40 or y > WIN_H + 40:
                continue
            f = p.life / p.max_life
            if p.kind == "fire":
                col = fire_cols[min(3, int((1 - f) * 4))]
                blit_glow(s, x, y, p.size * 1.8, col, 1 + int(f * 7))
            elif p.kind == "smoke":
                img = alpha_circle(p.size, p.color, 130 * f)
                s.blit(img, (x - img.get_width() / 2, y - img.get_height() / 2))
            elif p.kind == "spark":
                pygame.draw.line(s, p.color, (x, y), (x - p.vx * 0.03, y - p.vy * 0.03), 2)
            else:
                pygame.draw.circle(s, p.color, (int(x), int(y)), max(1, int(p.size)))
        for x, y, r, life, mx, col in self.flashes:
            blit_glow(s, x - cx, y - cy, r, col, 1 + int(7 * life / mx))
        for x, y, r0, r1, life, mx in self.rings:
            k = 1 - life / mx
            pygame.draw.circle(s, lerp_col((255, 250, 220), (255, 170, 90), k), (int(x - cx), int(y - cy)),
                               int(r0 + (r1 - r0) * k), max(1, int(4 * (1 - k))))

    def draw_water(self, cx, cy):
        top = WATER_Y - cy
        if top > WIN_H + 10:
            return
        surf = self.water_surf
        surf.fill((0, 0, 0, 0))
        off = top - 14
        pts = []
        for sx in range(0, WIN_W + 16, 16):
            wx = sx + cx
            yy = 14 + math.sin(wx * 0.025 + self.time * 2.2) * 4 + math.sin(wx * 0.06 - self.time * 1.3) * 2
            pts.append((sx, yy))
        pygame.draw.polygon(surf, (30, 90, 170, 175), pts + [(WIN_W, 90), (0, 90)])
        pygame.draw.lines(surf, (175, 215, 255, 230), False, pts, 3)
        s = self.screen
        s.blit(surf, (0, off))
        if off + 90 < WIN_H:
            pygame.draw.rect(s, (25, 75, 150), (0, off + 90, WIN_W, WIN_H - off - 90))

    def draw_worm(self, w, cx, cy):
        s = self.screen
        x, y = w.x - cx, w.y - cy
        f = w.facing
        team = TEAMS[w.team][1]
        if w.walking:
            bob = math.sin(w.walk_anim * 18) * 1.8
        else:
            bob = math.sin(self.time * 3 + w.x * 0.05) * 1.0 if w.on_ground else 0
        w.walking = False
        tail = (x - f * 8, y + 8)
        body = pygame.Rect(0, 0, 16, 15)
        body.midbottom = (int(x), int(y + WORM_R))
        head = (x + f * 2, y - 7 + bob)

        pygame.draw.circle(s, SKIN_DARK, tail, 6)
        pygame.draw.ellipse(s, SKIN_DARK, body.inflate(4, 4))
        pygame.draw.circle(s, SKIN_DARK, head, 10)
        pygame.draw.circle(s, SKIN, tail, 4)
        pygame.draw.ellipse(s, SKIN, body)
        pygame.draw.circle(s, SKIN, head, 8)
        pygame.draw.ellipse(s, (255, 210, 198), (x - 3 + f, y, 6, 9))
        # bandeau d'équipe
        band = pygame.Rect(0, 0, 17, 4)
        band.center = (int(head[0]), int(head[1] - 4))
        pygame.draw.rect(s, team, band, border_radius=2)
        pygame.draw.line(s, team, (head[0] - f * 8, head[1] - 4),
                         (head[0] - f * 14, head[1] - 2 + math.sin(self.time * 9 + w.x) * 2), 3)
        # yeux
        active = w is self.current and self.phase in ("play", "retreat")
        lx, ly = aim_vector(w) if active else (f, 0.0)
        ex, ey = head[0] + f * 3, head[1] + 1
        blink = (self.time + w.blink_offset) % 4.0 < 0.12
        for exx in (ex - 3, ex + 3):
            if blink:
                pygame.draw.line(s, DARK, (exx - 2, ey), (exx + 2, ey), 2)
            else:
                pygame.draw.circle(s, WHITE, (int(exx), int(ey)), 3)
                pygame.draw.circle(s, DARK, (int(exx + lx * 1.3), int(ey + ly * 1.3)), 1)
        # arme en main
        if w is self.current and self.phase == "play" and w.weapon in AIMED_WEAPONS:
            col = WEAPON_INFO[w.weapon][3]
            hx, hy = x + f * 2, y + 2
            ax, ay = aim_vector(w)
            pygame.draw.line(s, DARK, (hx, hy), (hx + ax * 20, hy + ay * 20), 8)
            pygame.draw.line(s, col, (hx, hy), (hx + ax * 19, hy + ay * 19), 5)

    def draw_tag(self, w, cx, cy):
        s = self.screen
        x, y = w.x - cx, w.y - cy
        team = TEAMS[w.team][1]
        img = self.font_b.render(f"{w.name}  {int(round(w.disp_hp))}", True, WHITE)
        r = img.get_rect(midbottom=(int(x), int(y - 24)))
        bg = r.inflate(10, 2)
        pygame.draw.rect(s, lerp_col(team, DARK, 0.35), bg, border_radius=6)
        pygame.draw.rect(s, DARK, bg, 1, border_radius=6)
        s.blit(img, r)
        frac = clamp(w.disp_hp / 100.0, 0, 1)
        pygame.draw.rect(s, DARK, (bg.x, bg.bottom + 1, bg.w, 4))
        pygame.draw.rect(s, lerp_col((230, 60, 50), (90, 220, 90), frac), (bg.x, bg.bottom + 1, int(bg.w * frac), 4))
        if w is self.current and self.phase == "play":
            ay = bg.top - 8 - abs(math.sin(self.time * 5)) * 6
            pygame.draw.polygon(s, DARK, [(x - 8, ay - 9), (x + 8, ay - 9), (x, ay + 1)])
            pygame.draw.polygon(s, YELLOW, [(x - 6, ay - 8), (x + 6, ay - 8), (x, ay - 1)])

    def draw_aim(self, cx, cy):
        cw = self.current
        if cw is None or not cw.alive or self.phase != "play" or self.game_over:
            return
        if cw.is_bot and self.bot.get("stage") == "think":
            return
        s = self.screen
        x, y = cw.x - cx, cw.y - cy
        team = TEAMS[cw.team][1]
        if cw.weapon in AIMED_WEAPONS:
            ax, ay = aim_vector(cw)
            if self.charging:
                frac = clamp((self.charge_power - POWER_MIN) / (POWER_MAX - POWER_MIN), 0, 1)
                n = 14
                for i in range(n):
                    t = i / (n - 1)
                    if t > frac:
                        break
                    d = 22 + t * 75
                    pygame.draw.circle(s, lerp_col((255, 235, 90), (235, 40, 30), t),
                                       (int(x + ax * d), int(y + ay * d)), int(2 + t * 5))
            chx, chy = int(x + ax * 80), int(y + ay * 80)
            pygame.draw.circle(s, DARK, (chx, chy), 8, 3)
            pygame.draw.circle(s, team, (chx, chy), 7, 2)
            pygame.draw.circle(s, WHITE, (chx, chy), 2)
        if cw.weapon in TARGET_WEAPONS:
            if not cw.is_bot and not self.wheel_open:
                gx, gy = self.mouse_world()
                self.draw_target_marker(cw.weapon, gx, gy, cx, cy, ghost=True)
            if self.target is not None:
                self.draw_target_marker(cw.weapon, self.target[0], self.target[1], cx, cy, ghost=False)
        elif cw.weapon == "uppercut":
            fx = x + cw.facing * (UPPERCUT_REACH * 0.6)
            pygame.draw.arc(s, YELLOW, (fx - 16, y - 22, 32, 36),
                            -math.pi / 2 if cw.facing > 0 else math.pi / 2,
                            math.pi / 2 if cw.facing > 0 else 3 * math.pi / 2, 2)

    def draw_target_marker(self, k, tx, ty, cx, cy, ghost):
        s = self.screen
        col = (235, 235, 235) if ghost else TEAMS[self.current.team][1]
        x, y = tx - cx, ty - cy
        if k in ("napalm", "airstrike"):
            spread = NAPALM_SPREAD_X if k == "napalm" else AIRSTRIKE_SPREAD
            gy = self.ground_top(tx) - cy
            zone = (255, 140, 40) if k == "napalm" else (230, 70, 60)
            if ghost:
                pygame.draw.line(s, col, (x - spread, gy - 6), (x + spread, gy - 6), 1)
                pygame.draw.line(s, col, (x, gy - 60), (x, gy - 6), 1)
                return
            for yy in range(int(max(0, gy - 400)), int(gy - 20), 14):
                pygame.draw.line(s, zone, (x, yy), (x, yy + 6), 2)
            pygame.draw.line(s, DARK, (x - spread, gy - 6), (x + spread, gy - 6), 6)
            pygame.draw.line(s, zone, (x - spread, gy - 6), (x + spread, gy - 6), 4)
            bob = math.sin(self.time * 6) * 4
            for ax in (x - spread, x, x + spread):
                ay = gy - 30 + bob
                pygame.draw.polygon(s, DARK, [(ax - 8, ay - 8), (ax + 8, ay - 8), (ax, ay + 4)])
                pygame.draw.polygon(s, zone, [(ax - 6, ay - 7), (ax + 6, ay - 7), (ax, ay + 2)])
        elif k == "homing":
            r = 10 if ghost else 13
            pygame.draw.circle(s, col, (int(x), int(y)), r, 1 if ghost else 2)
            a0 = 0 if ghost else self.time * 3
            for i in range(4):
                a = a0 + i * math.pi / 2
                pygame.draw.line(s, col, (x + math.cos(a) * (r - 4), y + math.sin(a) * (r - 4)),
                                 (x + math.cos(a) * (r + 5), y + math.sin(a) * (r + 5)), 2)
        elif k == "teleport":
            ok = self.teleport_ok(tx, ty)
            c = (90, 230, 120) if ok else (235, 70, 60)
            pygame.draw.circle(s, c, (int(x), int(y)), WORM_R + 2, 1 if ghost else 3)
            if not ok:
                pygame.draw.line(s, c, (x - 7, y - 7), (x + 7, y + 7), 2)
                pygame.draw.line(s, c, (x + 7, y - 7), (x - 7, y + 7), 2)
            elif not ghost:
                blit_glow(s, x, y, 22, (170, 110, 255), 3)

    def draw_projectile(self, p, cx, cy):
        s = self.screen
        x, y = p.x - cx, p.y - cy
        if p.kind == "bazooka":
            sp = math.hypot(p.vx, p.vy) or 1
            dx, dy = p.vx / sp, p.vy / sp
            tail, tip = (x - dx * 10, y - dy * 10), (x + dx * 7, y + dy * 7)
            pygame.draw.line(s, DARK, tail, tip, 8)
            pygame.draw.line(s, (125, 150, 75), tail, tip, 5)
            pygame.draw.circle(s, (210, 60, 50), (int(tip[0]), int(tip[1])), 3)
            pygame.draw.line(s, DARK, (tail[0] - dy * 5, tail[1] + dx * 5), (tail[0] + dy * 5, tail[1] - dx * 5), 3)
        elif p.kind == "napalm":
            blit_glow(s, x, y, 14, (255, 140, 40), 5 + int(math.sin(self.time * 30 + p.x) * 2))
            pygame.draw.circle(s, (255, 230, 140), (int(x), int(y)), 3)
        elif p.kind in ("homing", "air_missile"):
            sp = math.hypot(p.vx, p.vy) or 1
            dx, dy = p.vx / sp, p.vy / sp
            body = (160, 95, 210) if p.kind == "homing" else (95, 100, 110)
            tail, tip = (x - dx * 10, y - dy * 10), (x + dx * 7, y + dy * 7)
            pygame.draw.line(s, DARK, tail, tip, 8)
            pygame.draw.line(s, body, tail, tip, 5)
            pygame.draw.line(s, DARK, (tail[0] - dy * 5, tail[1] + dx * 5), (tail[0] + dy * 5, tail[1] - dx * 5), 3)
            if p.kind == "homing" and p.age > HOMING_DELAY and (self.time * 8) % 1 < 0.5:
                blit_glow(s, tip[0], tip[1], 10, (255, 60, 60), 6)
            pygame.draw.circle(s, (220, 60, 50), (int(tip[0]), int(tip[1])), 3)
        elif p.kind == "cluster_child":
            pygame.draw.circle(s, DARK, (int(x), int(y)), 4)
            pygame.draw.circle(s, (150, 50, 40), (int(x), int(y)), 3)
        else:
            if p.kind == "holy_grenade":
                blit_glow(s, x, y, 18, (255, 220, 120), 3)
            draw_weapon_icon(s, p.kind, x, y)
            if p.kind in FUSES and p.fuse > 0:
                blit_text(s, self.font_b, str(math.ceil(p.fuse)), (x, y - 20), WHITE, anchor="center")

    def draw_flame(self, fl, cx, cy):
        s = self.screen
        x, y = fl.x - cx, fl.y - cy + fl.r
        if x < -30 or x > WIN_W + 30:
            return
        k = min(1.0, fl.life / 0.8)
        h = (12 + 5 * math.sin(self.time * 18 + fl.seed)) * k
        w = 6 * k + 1
        sway = math.sin(self.time * 9 + fl.seed) * 2
        blit_glow(s, x, y - 5, 12 * k + 6, (255, 130, 40), 4)
        pygame.draw.polygon(s, (235, 90, 25), [(x - w, y), (x + sway, y - h), (x + w, y)])
        pygame.draw.polygon(s, (255, 215, 90), [(x - w * 0.5, y), (x + sway * 0.5, y - h * 0.55), (x + w * 0.5, y)])

    def draw_plane(self, pl, cx, cy):
        s = self.screen
        d = pl.dir
        x, y = pl.x - cx, pl.y - cy
        if x < -90 or x > WIN_W + 90:
            return

        def P(px, py):
            return (x + px * d, y + py)

        pygame.draw.polygon(s, DARK, [P(-26, -2), P(-40, -19), P(-31, -19), P(-18, -3)])
        pygame.draw.polygon(s, (150, 155, 165), [P(-25, -3), P(-37, -17), P(-32, -17), P(-20, -4)])
        pygame.draw.ellipse(s, DARK, (x - 34, y - 8, 68, 17))
        pygame.draw.ellipse(s, (185, 190, 200), (x - 32, y - 6, 64, 13))
        pygame.draw.line(s, TEAMS[pl.team][1], P(-26, 2), P(18, 2), 3)
        pygame.draw.ellipse(s, (150, 210, 240), (x + d * 14 - 7, y - 7, 14, 6))
        pygame.draw.polygon(s, DARK, [P(-8, 1), P(10, 1), P(-1, 14), P(-17, 14)])
        pygame.draw.polygon(s, (125, 130, 140), [P(-6, 2), P(8, 2), P(-2, 12), P(-14, 12)])
        pygame.draw.circle(s, DARK, (int(P(33, 0)[0]), int(y)), 5)
        px = P(38, 0)[0]
        if int(self.time * 30) % 2:
            pygame.draw.line(s, (210, 210, 215), (px, y - 12), (px, y + 12), 2)
        else:
            pygame.draw.ellipse(s, (200, 200, 205), (px - 2, y - 12, 4, 24), 1)

    def draw_grave(self, g, cx, cy):
        s = self.screen
        x, y = g.x - cx, g.y - cy
        r = pygame.Rect(0, 0, 16, 20)
        r.midbottom = (int(x), int(y + g.r))
        pygame.draw.rect(s, DARK, r.inflate(2, 2), border_radius=6)
        pygame.draw.rect(s, (150, 150, 160), r, border_radius=6)
        pygame.draw.line(s, DARK, (x, r.top + 4), (x, r.bottom - 5), 2)
        pygame.draw.line(s, DARK, (x - 4, r.top + 8), (x + 4, r.top + 8), 2)
        pygame.draw.line(s, TEAMS[g.team][1], (r.left + 2, r.bottom - 2), (r.right - 2, r.bottom - 2), 2)

    def draw_crate(self, c, cx, cy):
        s = self.screen
        x, y = c.x - cx, c.y - cy
        h = CRATE_SIZE // 2
        if not c.grounded:
            top = y - h - 34
            pts = [(x + math.cos(a) * 26, top + 16 - math.sin(a) * 18) for a in
                   [math.pi * i / 10 for i in range(11)]]
            pygame.draw.polygon(s, (235, 80, 70), pts)
            for i in range(1, 10, 2):
                a0, a1 = math.pi * i / 10, math.pi * (i + 1) / 10
                pygame.draw.polygon(s, WHITE, [(x, top + 16), (x + math.cos(a0) * 26, top + 16 - math.sin(a0) * 18),
                                               (x + math.cos(a1) * 26, top + 16 - math.sin(a1) * 18)])
            pygame.draw.polygon(s, DARK, pts, 1)
            for sx in (-26, -10, 10, 26):
                pygame.draw.line(s, DARK, (x + sx, top + 16), (x + (h - 2 if sx > 0 else -h + 2), y - h), 1)
        rect = pygame.Rect(int(x - h), int(y - h), CRATE_SIZE, CRATE_SIZE)
        if c.kind == "health":
            pygame.draw.rect(s, (240, 240, 240), rect, border_radius=4)
            pygame.draw.rect(s, (60, 180, 80), (x - 3, y - 7, 6, 14))
            pygame.draw.rect(s, (60, 180, 80), (x - 7, y - 3, 14, 6))
        else:
            pygame.draw.rect(s, (175, 120, 65), rect, border_radius=3)
            pygame.draw.line(s, (120, 80, 40), rect.topleft, rect.bottomright, 3)
            pygame.draw.line(s, (120, 80, 40), (rect.left, rect.centery), (rect.right, rect.centery), 2)
            blit_text(s, self.font_b, "?", rect.center, YELLOW, anchor="center")
        pygame.draw.rect(s, DARK, rect, 2, border_radius=4)

    def draw_mine(self, m, cx, cy):
        s = self.screen
        x, y = m.x - cx, m.y - cy
        pygame.draw.ellipse(s, DARK, (x - 9, y - 3, 18, 9))
        pygame.draw.ellipse(s, (80, 80, 88), (x - 8, y - 2, 16, 7))
        if m.triggered:
            on = (self.time * 12) % 1 < 0.5
        elif m.armed:
            on = (self.time * 1.5 + m.x) % 1 < 0.25
        else:
            on = False
        col = (255, 50, 40) if (m.armed or m.triggered) else (90, 200, 90)
        pygame.draw.circle(s, col if on or not m.armed else (90, 30, 30), (int(x), int(y - 2)), 2)
        if on:
            blit_glow(s, x, y - 2, 10, (255, 60, 40), 5)

    def draw_dynamite(self, d, cx, cy):
        s = self.screen
        x, y = d.x - cx, d.y - cy
        draw_weapon_icon(s, "dynamite", x, y - 1)
        blit_glow(s, x + 4, y - 14, 9, (255, 200, 80), 4 + int(math.sin(self.time * 40) * 2))
        blit_text(s, self.font_b, str(max(1, math.ceil(d.fuse))), (x, y - 28), WHITE, anchor="center")

    # ---------------------------------------------------- HUD
    def draw_hud(self):
        s = self.screen
        cw = self.current
        if cw is not None and not self.game_over:
            name, col = TEAMS[cw.team]
            panel(s, (10, 10, 340, 112))
            r = blit_text(s, self.big, cw.name, (24, 16), col)
            blit_text(s, self.font, f"Équipe {name}" + ("  ·  bot" if cw.is_bot else ""), (r.right + 12, 25), WHITE)
            draw_weapon_icon(s, cw.weapon, 38, 72)
            blit_text(s, self.font, f"{WEAPON_INFO[cw.weapon][1]}   ×{cw.ammo_str(cw.weapon)}", (62, 56), WHITE)
            blit_text(s, self.small, WEAPON_INFO[cw.weapon][2], (62, 78), (190, 200, 215))
            if cw.weapon in TARGET_WEAPONS and not cw.is_bot and self.phase == "play":
                fire_txt = "ESPACE (maintenir) : tirer" if cw.weapon in CHARGE_WEAPONS else "ESPACE : lancer"
                if self.target is None:
                    hint = "Clic gauche : choisir la cible (aussi sur la mini-carte)"
                else:
                    hint = f"Cible choisie  ·  {fire_txt}  ·  clic pour la déplacer"
                hw = self.small.size(hint)[0]
                panel(s, (10, 124, hw + 14, 24))
                blit_text(s, self.small, hint, (17, 128), YELLOW)
            if self.charging:
                frac = clamp((self.charge_power - POWER_MIN) / (POWER_MAX - POWER_MIN), 0, 1)
                pygame.draw.rect(s, (40, 45, 60), (24, 101, 312, 10), border_radius=4)
                pygame.draw.rect(s, lerp_col((255, 230, 90), (235, 50, 40), frac),
                                 (24, 101, int(312 * frac), 10), border_radius=4)

            # chrono
            tc = (382, 52)
            pygame.draw.circle(s, (15, 20, 32), tc, 34)
            if self.phase == "play":
                frac, txt = self.turn_time / TURN_TIME_LIMIT, str(math.ceil(self.turn_time))
                ccol = (240, 70, 60) if self.turn_time <= 5 else (120, 210, 255)
            elif self.phase == "retreat":
                frac, txt, ccol = max(0.0, self.retreat_t) / RETREAT_TIME, str(max(0, math.ceil(self.retreat_t))), YELLOW
            else:
                frac, txt, ccol = 0.0, "…", GRAY
            if frac > 0:
                pygame.draw.arc(s, ccol, (tc[0] - 31, tc[1] - 31, 62, 62), math.pi / 2,
                                math.pi / 2 + 2 * math.pi * frac, 5)
            blit_text(s, self.big, txt, tc, ccol, anchor="center")
            if self.phase == "retreat":
                blit_text(s, self.small, "Repli !", (tc[0], tc[1] + 46), YELLOW, anchor="center")

        # vent
        panel(s, (WIN_W - 250, 10, 240, 58))
        blit_text(s, self.font, f"Vent  {self.wind:+.0f}", (WIN_W - 238, 16), WHITE)
        bx, by, bw = WIN_W - 238, 44, 216
        mid = bx + bw // 2
        pygame.draw.rect(s, (40, 45, 60), (bx, by, bw, 12), border_radius=5)
        wl = int((self.wind / WIND_MAX) * bw / 2)
        if wl:
            x0 = min(mid, mid + wl)
            pygame.draw.rect(s, (120, 200, 255), (x0, by, abs(wl), 12), border_radius=5)
            sign = 1 if wl > 0 else -1
            off = (self.time * 30) % 12
            k = 0
            while k * 12 + off < abs(wl) - 4:
                cxp = mid + sign * (k * 12 + off + 4)
                pygame.draw.lines(s, (30, 70, 120), False,
                                  [(cxp - sign * 3, by + 2), (cxp + sign * 1, by + 6), (cxp - sign * 3, by + 10)], 2)
                k += 1
        pygame.draw.line(s, WHITE, (mid, by - 3), (mid, by + 14), 2)

        # barres d'équipe
        panel(s, (WIN_W // 2 - 170, WIN_H - 66, 340, 56))
        for i, (tname, tcol) in enumerate(TEAMS):
            members = [w for w in self.worms if w.team == i]
            total = sum(max(0.0, w.disp_hp) for w in members)
            frac = clamp(total / (100.0 * len(members)), 0, 1)
            y = WIN_H - 58 + i * 23
            blit_text(s, self.font_b, tname, (WIN_W // 2 - 158, y), tcol)
            pygame.draw.rect(s, (40, 45, 60), (WIN_W // 2 - 85, y + 2, 240, 14), border_radius=5)
            if frac > 0:
                pygame.draw.rect(s, tcol, (WIN_W // 2 - 85, y + 2, max(6, int(240 * frac)), 14), border_radius=5)
            blit_text(s, self.small, str(int(total)), (WIN_W // 2 + 150, y + 1), WHITE, anchor="topright")

        self.draw_minimap()
        blit_text(s, self.small, "H : aide   TAB : armes   P : pause", (14, WIN_H - 24), WHITE)

    def draw_minimap(self):
        s = self.screen
        x0, y0, mw, mh = MINIMAP_RECT
        if self.minimap is None or (self.minimap_dirty and self.time - self.minimap_t > 0.25):
            base = pygame.Surface((mw, mh)).convert()
            base.fill((125, 175, 220))
            base.blit(pygame.transform.smoothscale(self.terrain, (mw, mh)), (0, 0))
            wy = int(WATER_Y * mh / WORLD_H)
            pygame.draw.rect(base, (35, 85, 165), (0, wy, mw, mh - wy))
            self.minimap, self.minimap_dirty, self.minimap_t = base, False, self.time
        s.blit(self.minimap, (x0, y0))
        sx, sy = mw / WORLD_W, mh / WORLD_H
        for c in self.crates:
            pygame.draw.rect(s, ORANGE, (x0 + c.x * sx - 2, y0 + c.y * sy - 2, 4, 4))
        for w in self.worms:
            if w.alive:
                p = (int(x0 + w.x * sx), int(y0 + w.y * sy))
                if w is self.current:
                    pygame.draw.circle(s, WHITE, p, 5)
                pygame.draw.circle(s, TEAMS[w.team][1], p, 3)
        pygame.draw.rect(s, WHITE, (x0 + self.camx * sx, y0 + self.camy * sy, WIN_W * sx, WIN_H * sy), 1)
        if self.target is not None and self.current is not None and self.current.weapon in TARGET_WEAPONS:
            tp = (int(x0 + self.target[0] * sx), int(y0 + self.target[1] * sy))
            pygame.draw.line(s, YELLOW, (tp[0] - 4, tp[1]), (tp[0] + 4, tp[1]), 2)
            pygame.draw.line(s, YELLOW, (tp[0], tp[1] - 4), (tp[0], tp[1] + 4), 2)
        for pl in self.planes:
            pygame.draw.rect(s, WHITE, (x0 + pl.x * sx - 3, y0 + pl.y * sy - 1, 6, 3))
        pygame.draw.rect(s, DARK, (x0 - 1, y0 - 1, mw + 2, mh + 2), 2)

    def draw_wheel(self):
        s = self.screen
        cw = self.current
        overlay = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 110))
        c = (WIN_W // 2, WIN_H // 2)
        R1, R0 = 210, 70
        n = len(WEAPONS)
        for i in range(n):
            a0 = 2 * math.pi * i / n - math.pi / 2
            a1 = 2 * math.pi * (i + 1) / n - math.pi / 2
            pts = [(c[0] + math.cos(a0 + (a1 - a0) * j / 12) * R1, c[1] + math.sin(a0 + (a1 - a0) * j / 12) * R1)
                   for j in range(13)]
            pts += [(c[0] + math.cos(a1 - (a1 - a0) * j / 12) * R0, c[1] + math.sin(a1 - (a1 - a0) * j / 12) * R0)
                    for j in range(13)]
            fill = (255, 220, 90, 235) if i == self.wheel_sel else (35, 40, 58, 220)
            pygame.draw.polygon(overlay, fill, pts)
            pygame.draw.polygon(overlay, (255, 255, 255, 80), pts, 2)
        pygame.draw.circle(overlay, (20, 25, 38, 235), c, R0 - 4)
        s.blit(overlay, (0, 0))
        for i, k in enumerate(WEAPONS):
            mid = 2 * math.pi * (i + 0.5) / n - math.pi / 2
            ix = c[0] + math.cos(mid) * (R0 + R1) / 2
            iy = c[1] + math.sin(mid) * (R0 + R1) / 2
            sel = i == self.wheel_sel
            has = cw.can_use(k)
            tcol = DARK if sel else (WHITE if has else (120, 120, 130))
            draw_weapon_icon(s, k, ix, iy - 12)
            blit_text(s, self.small, WEAPON_INFO[k][0], (ix, iy + 6), tcol, anchor="center", shadow=not sel)
            blit_text(s, self.small, (f"tour {HOLY_UNLOCK_TURN}" if k in cw.locks else f"×{cw.ammo_str(k)}") + (f"  [{(i + 1) % 10}]" if i < 10 else ""), (ix, iy + 21), tcol, anchor="center",
                      shadow=not sel)
            if k == cw.weapon:
                pygame.draw.circle(s, (90, 220, 120), (int(ix + 22), int(iy - 20)), 4)
        k = WEAPONS[self.wheel_sel]
        blit_text(s, self.font_b, WEAPON_INFO[k][0], (c[0], c[1] - 8), WHITE, anchor="center")
        blit_text(s, self.small, f"×{cw.ammo_str(k)}", (c[0], c[1] + 12), YELLOW, anchor="center")
        blit_text(s, self.font, WEAPON_INFO[k][2], (c[0], c[1] + R1 + 22), WHITE, anchor="center")
        blit_text(s, self.small, "Clic gauche pour choisir", (c[0], c[1] + R1 + 44), (200, 205, 215), anchor="center")

    def draw_overlays(self):
        s = self.screen
        text, life, col = self.banner
        if life > 0 and not self.game_over:
            a = 255 * min(1.0, life / 0.5)
            blit_text(s, self.big, text, (WIN_W // 2, 110 - (2.0 - life) * 6), col, anchor="center", alpha=a)

        if self.show_help:
            lines = [
                "A / D  ou  ← / →      se déplacer",
                "W  ou  Entrée          sauter",
                "↑ / ↓                   viser  (Maj = précis)",
                "ESPACE                 maintenir pour charger / utiliser",
                "TAB + clic             roulette d'armes",
                "1 - 9, 0  /  molette  changer d'arme",
                "Clic gauche             choisir une cible (napalm, avion…)",
                "Clic sur la mini-carte  viser loin",
                "Clic droit + glisser  déplacer la caméra",
                "P pause   ·   F5 nouvelle partie   ·   Échap quitter",
            ]
            h = 50 + len(lines) * 26
            panel(s, (WIN_W // 2 - 260, WIN_H // 2 - h // 2, 520, h), alpha=220)
            blit_text(s, self.big, "Commandes", (WIN_W // 2, WIN_H // 2 - h // 2 + 24), YELLOW, anchor="center")
            for i, line in enumerate(lines):
                blit_text(s, self.font, line, (WIN_W // 2 - 235, WIN_H // 2 - h // 2 + 48 + i * 26), WHITE)

        if self.paused or self.game_over:
            dim = _cache.get("dim")
            if dim is None:
                dim = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 120))
                _cache["dim"] = dim
            s.blit(dim, (0, 0))
            if self.paused:
                blit_text(s, self.huge, "PAUSE", (WIN_W // 2, WIN_H // 2), WHITE, anchor="center")
                blit_text(s, self.font, "P pour reprendre", (WIN_W // 2, WIN_H // 2 + 48), WHITE, anchor="center")
            else:
                if self.winner is None:
                    msg, col = "Match nul !", WHITE
                else:
                    msg, col = f"Victoire de l'équipe {TEAMS[self.winner][0]} !", TEAMS[self.winner][1]
                blit_text(s, self.huge, msg, (WIN_W // 2, WIN_H // 2 - 20), col, anchor="center")
                blit_text(s, self.font, "R pour rejouer   ·   Échap pour quitter",
                          (WIN_W // 2, WIN_H // 2 + 36), WHITE, anchor="center")

# ============================================================
# Main
# ============================================================
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Worms Ultimate")
    clock = pygame.time.Clock()
    game = Game(screen)
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 30)
        game.handle_events()
        game.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
