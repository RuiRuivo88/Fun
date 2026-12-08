import math
import json
import os
import random
from datetime import datetime
import pygame

# =============================
# Asteroids Ultra + Items System + Hall of Fame
# - Affiche Top 5 au GAME OVER
# - Sauvegarde 10 derniers scores (chronologique) avec date/heure
# - Écran "Hall of Fame" (touche H) accessible en jeu et au Game Over
# - Shield: bulle (boule) autour du vaisseau + indicateur de charges
# =============================

# -----------------------------
# Config
# -----------------------------
W, H = 1000, 700
FPS = 60

BG = (8, 10, 16)
WHITE = (230, 230, 240)
YELLOW = (240, 230, 120)
RED = (240, 90, 90)
CYAN = (120, 220, 240)
GREEN = (120, 240, 160)
MAGENTA = (240, 120, 240)

# Ship (true inertia: no friction)
SHIP_TURN_DEG = 4.5
SHIP_THRUST = 0.11
SHIP_MAX_SPEED = 8.2

SHOT_COOLDOWN = 10
BULLET_SPEED = 10.8
BULLET_LIFE = 55

# Hyperspace
HYPER_COOLDOWN = 120
HYPER_DEATH_CHANCE = 0.12  # base chance
INVULN_TIME = 120

# Asteroids
AST_SIZES = {3: 56, 2: 34, 1: 18}
AST_MIN_SPEED = 1.2
AST_MAX_SPEED = 3.6
START_ASTEROIDS = 4
SAFE_SPAWN_RADIUS = 160

# UFO
UFO_SPAWN_EVERY = (7 * FPS, 14 * FPS)
UFO_SPEED = 2.6
UFO_SHOT_EVERY = (40, 70)
UFO_BULLET_SPEED = 7.6
UFO_BULLET_LIFE = 90
UFO_AIM_ERROR_DEG = 10.0

# Score persistence
SCORES_FILE = "scores.json"
TOP_KEEP = 5
HISTORY_KEEP = 10

FONT_NAME = None

# -----------------------------
# Items
# -----------------------------
ITEM_SPAWN_EVERY = (4 * FPS, 12 * FPS)
ITEM_MAX_ON_SCREEN = 2
ITEM_SAFE_RADIUS = 140
ITEM_LIFETIME = 10 * FPS

# Power-up durations (frames)
GATLING_TIME = 9 * FPS
LASER_TIME = 8 * FPS
FLAME_TIME = 8 * FPS
SHOTGUN_TIME = 8 * FPS
MINE_TIME = 10 * FPS

AFTERBURNER_TIME = 10 * FPS
STABILIZER_TIME = 12 * FPS
MULTI_TIME = 12 * FPS

# Shield
SHIELD_CHARGES_ADD = 2
SHIELD_CHARGES_MAX = 4
SHIELD_TIME = 15 * FPS

# Laser hitscan
LASER_BEAM_LIFE = 8
LASER_RANGE = 1200
LASER_COOLDOWN = 18

# Mine
MINE_LIFETIME = 8 * FPS
MINE_RADIUS = 10
MINE_TRIGGER_RADIUS = 18
MINE_BLAST_RADIUS = 120
MINE_ARM_TIME = 18
MINE_COOLDOWN = 18

# Flame particles
FLAME_PARTICLES = 7
FLAME_SPREAD_DEG = 18
FLAME_PARTICLE_LIFE = 18

# -----------------------------
# Helpers
# -----------------------------
def wrap_pos(x, y):
    if x < 0: x += W
    if x >= W: x -= W
    if y < 0: y += H
    if y >= H: y -= H
    return x, y

def dist2(ax, ay, bx, by):
    dx, dy = ax - bx, ay - by
    return dx * dx + dy * dy

def rand_unit():
    a = random.random() * math.tau
    return math.cos(a), math.sin(a)

def clamp_speed(vx, vy, max_speed):
    sp = math.hypot(vx, vy)
    if sp > max_speed:
        k = max_speed / sp
        return vx * k, vy * k
    return vx, vy

def poly_points(cx, cy, ang, base_pts, scale=1.0):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for px, py in base_pts:
        x = (px * ca - py * sa) * scale + cx
        y = (px * sa + py * ca) * scale + cy
        pts.append((x, y))
    return pts

def seg_point_dist2(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    apx, apy = px - ax, py - ay
    ab2 = abx * abx + aby * aby
    if ab2 <= 1e-9:
        return dist2(px, py, ax, ay)
    t = (apx * abx + apy * aby) / ab2
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * abx, ay + t * aby
    return dist2(px, py, cx, cy)

def now_stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def load_scores():
    """
    Format:
    {
      "top": [int, ...],
      "history": [{"ts": "...", "score": int}, ...]  # oldest->newest
    }
    Backward compatible:
    - If file is a list of ints -> treated as top, history empty
    """
    if not os.path.exists(SCORES_FILE):
        return {"top": [], "history": []}
    try:
        with open(SCORES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            top = [int(x) for x in data][:TOP_KEEP]
            return {"top": top, "history": []}
        if isinstance(data, dict):
            top = data.get("top", [])
            hist = data.get("history", [])
            top2 = []
            for x in top:
                try:
                    top2.append(int(x))
                except Exception:
                    pass
            clean = []
            for e in hist:
                if isinstance(e, dict) and "score" in e:
                    try:
                        sc = int(e["score"])
                    except Exception:
                        continue
                    ts = str(e.get("ts", ""))
                    clean.append({"ts": ts, "score": sc})
            clean = clean[-HISTORY_KEEP:]
            all_scores = top2 + [e["score"] for e in clean]
            all_scores = sorted(all_scores, reverse=True)
            return {"top": all_scores[:TOP_KEEP], "history": clean}
    except Exception:
        return {"top": [], "history": []}
    return {"top": [], "history": []}

def save_scores(store):
    try:
        with open(SCORES_FILE, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def record_score(store, score_value):
    entry = {"ts": now_stamp(), "score": int(score_value)}
    store["history"] = (store.get("history", []) + [entry])[-HISTORY_KEEP:]
    all_scores = [e["score"] for e in store["history"]] + store.get("top", [])
    all_scores = sorted(all_scores, reverse=True)
    store["top"] = all_scores[:TOP_KEEP]
    save_scores(store)

def draw_panel(screen, rect, border_color=CYAN):
    x, y, w, h = rect
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.fill((0, 0, 0, 180))
    screen.blit(s, (x, y))
    pygame.draw.rect(screen, border_color, pygame.Rect(x, y, w, h), 2, border_radius=12)

# -----------------------------
# Entities
# -----------------------------
class Bullet:
    def __init__(self, x, y, vx, vy, life, color, radius):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.color = color
        self.r = radius

    @property
    def radius(self):
        return self.r

    def update(self, world_speed=1.0):
        self.x += self.vx * world_speed
        self.y += self.vy * world_speed
        self.x, self.y = wrap_pos(self.x, self.y)
        self.life -= 1

    def draw(self, screen):
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.r, 0)

class LaserBeam:
    def __init__(self, x1, y1, x2, y2):
        self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
        self.life = LASER_BEAM_LIFE

    def update(self):
        self.life -= 1

    def draw(self, screen):
        pygame.draw.line(screen, CYAN, (self.x1, self.y1), (self.x2, self.y2), 2)

class Mine:
    def __init__(self, x, y, vx, vy):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = MINE_LIFETIME
        self.arm = MINE_ARM_TIME

    @property
    def radius(self):
        return MINE_RADIUS

    def update(self, world_speed=1.0):
        self.x += self.vx * world_speed
        self.y += self.vy * world_speed
        self.x, self.y = wrap_pos(self.x, self.y)
        self.life -= 1
        if self.arm > 0:
            self.arm -= 1

    def draw(self, screen):
        col = MAGENTA if self.arm <= 0 else WHITE
        pygame.draw.circle(screen, col, (int(self.x), int(self.y)), MINE_RADIUS, 2)

class Asteroid:
    def __init__(self, x, y, size=3):
        self.x, self.y = x, y
        self.size = size
        ux, uy = rand_unit()
        speed = random.uniform(AST_MIN_SPEED, AST_MAX_SPEED) * (1.25 - 0.18 * size)
        self.vx, self.vy = ux * speed, uy * speed
        self.angle = random.random() * math.tau
        self.spin = random.uniform(-0.03, 0.03)
        self.r = AST_SIZES[size]
        n = random.randint(10, 15)
        self.base = []
        for i in range(n):
            t = (i / n) * math.tau
            rr = self.r * random.uniform(0.70, 1.10)
            self.base.append((math.cos(t) * rr, math.sin(t) * rr))

    @property
    def radius(self):
        return self.r * 0.9

    def update(self, world_speed=1.0):
        self.x += self.vx * world_speed
        self.y += self.vy * world_speed
        self.x, self.y = wrap_pos(self.x, self.y)
        self.angle += self.spin * world_speed

    def draw(self, screen):
        pts = poly_points(self.x, self.y, self.angle, self.base, 1.0)
        pygame.draw.lines(screen, WHITE, True, pts, 2)

class UFO:
    TOP = [(-18, 0), (-10, -8), (10, -8), (18, 0)]
    BOT = [(-24, 0), (-14, 8), (14, 8), (24, 0)]

    def __init__(self):
        side = random.choice(["L", "R"])
        self.x = -30 if side == "L" else W + 30
        self.y = random.uniform(80, H - 80)
        self.vx = UFO_SPEED if side == "L" else -UFO_SPEED
        self.vy = random.uniform(-0.6, 0.6)
        self.alive = True
        self.shot_timer = random.randint(*UFO_SHOT_EVERY)

    @property
    def radius(self):
        return 18

    def update(self, world_speed=1.0):
        self.x += self.vx * world_speed
        self.y += self.vy * world_speed
        if self.y < 50:
            self.y = 50
            self.vy = abs(self.vy) + 0.2
        if self.y > H - 50:
            self.y = H - 50
            self.vy = -abs(self.vy) - 0.2
        if self.x < -80 or self.x > W + 80:
            self.alive = False
        self.shot_timer -= 1

    def maybe_shoot(self, ship):
        if self.shot_timer > 0:
            return None
        self.shot_timer = random.randint(*UFO_SHOT_EVERY)

        dx = ship.x - self.x
        dy = ship.y - self.y
        ang = math.atan2(dy, dx)
        ang += math.radians(random.uniform(-UFO_AIM_ERROR_DEG, UFO_AIM_ERROR_DEG))
        bvx = math.cos(ang) * UFO_BULLET_SPEED
        bvy = math.sin(ang) * UFO_BULLET_SPEED
        return Bullet(self.x, self.y, bvx, bvy, life=UFO_BULLET_LIFE, color=RED, radius=3)

    def draw(self, screen):
        top = poly_points(self.x, self.y, 0.0, UFO.TOP, 1.0)
        bot = poly_points(self.x, self.y, 0.0, UFO.BOT, 1.0)
        pygame.draw.lines(screen, GREEN, False, top, 2)
        pygame.draw.lines(screen, GREEN, False, bot, 2)
        pygame.draw.line(screen, GREEN, (self.x - 24, self.y), (self.x + 24, self.y), 2)

class Item:
    GATLING = "gatling"
    LASER = "laser"
    FLAME = "flame"
    SHOTGUN = "shotgun"
    MINE = "mine"
    SHIELD = "shield"
    LIFE = "life"
    AFTERBURNER = "afterburner"
    STABILIZER = "stabilizer"
    MULTI = "multi"

    def __init__(self, x, y, kind):
        self.x, self.y = x, y
        self.kind = kind
        self.life = ITEM_LIFETIME
        self.r = 14

    @property
    def radius(self):
        return self.r

    def update(self):
        self.life -= 1
        self.x, self.y = wrap_pos(self.x, self.y)

    def draw(self, screen, font):
        col = {
            Item.GATLING: YELLOW,
            Item.LASER: CYAN,
            Item.FLAME: RED,
            Item.SHOTGUN: WHITE,
            Item.MINE: MAGENTA,
            Item.SHIELD: GREEN,
            Item.LIFE: WHITE,
            Item.AFTERBURNER: YELLOW,
            Item.STABILIZER: GREEN,
            Item.MULTI: CYAN,
        }.get(self.kind, WHITE)

        pygame.draw.circle(screen, col, (int(self.x), int(self.y)), self.r, 2)

        label = {
            Item.GATLING: "G",
            Item.LASER: "L",
            Item.FLAME: "F",
            Item.SHOTGUN: "SG",
            Item.MINE: "M",
            Item.SHIELD: "S",
            Item.LIFE: "+1",
            Item.AFTERBURNER: "AB",
            Item.STABILIZER: "HS",
            Item.MULTI: "x2",
        }.get(self.kind, "?")

        txt = font.render(label, True, col)
        screen.blit(txt, (self.x - txt.get_width() / 2, self.y - txt.get_height() / 2))

class Ship:
    SHAPE = [(0, -16), (12, 12), (0, 6), (-12, 12)]

    def __init__(self):
        self.reset(full=True)

    def reset(self, full=False):
        self.x, self.y = W / 2, H / 2
        self.vx, self.vy = 0.0, 0.0
        self.angle_deg = 0.0

        self.cooldown = 0
        self.invuln = INVULN_TIME
        self.hyper_cd = 0

        self.weapon = "normal"
        self.weapon_timer = 0

        self.shield_charges = 0
        self.shield_timer = 0

        self.afterburner_timer = 0
        self.stabilizer_timer = 0
        self.multi_timer = 0

        self.laser_cd = 0
        self.mine_cd = 0

        if full:
            self.lives = 3

    @property
    def radius(self):
        return 14

    def _forward_vec(self):
        a = math.radians(self.angle_deg)
        return math.sin(a), -math.cos(a)

    def effective_thrust(self):
        return SHIP_THRUST * (1.55 if self.afterburner_timer > 0 else 1.0)

    def effective_max_speed(self):
        return SHIP_MAX_SPEED * (1.35 if self.afterburner_timer > 0 else 1.0)

    def update(self, keys):
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.angle_deg -= SHIP_TURN_DEG
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.angle_deg += SHIP_TURN_DEG

        if keys[pygame.K_UP] or keys[pygame.K_w]:
            fx, fy = self._forward_vec()
            self.vx += fx * self.effective_thrust()
            self.vy += fy * self.effective_thrust()

        self.vx, self.vy = clamp_speed(self.vx, self.vy, self.effective_max_speed())

        self.x += self.vx
        self.y += self.vy
        self.x, self.y = wrap_pos(self.x, self.y)

        if self.cooldown > 0:
            self.cooldown -= 1
        if self.invuln > 0:
            self.invuln -= 1
        if self.hyper_cd > 0:
            self.hyper_cd -= 1

        if self.weapon_timer > 0:
            self.weapon_timer -= 1
            if self.weapon_timer == 0:
                self.weapon = "normal"

        if self.shield_timer > 0:
            self.shield_timer -= 1
            if self.shield_timer == 0:
                self.shield_charges = 0

        if self.afterburner_timer > 0:
            self.afterburner_timer -= 1
        if self.stabilizer_timer > 0:
            self.stabilizer_timer -= 1
        if self.multi_timer > 0:
            self.multi_timer -= 1

        if self.laser_cd > 0:
            self.laser_cd -= 1
        if self.mine_cd > 0:
            self.mine_cd -= 1

    def hyperspace(self):
        if self.hyper_cd > 0:
            return "cooldown"

        self.hyper_cd = HYPER_COOLDOWN
        chance = HYPER_DEATH_CHANCE
        if self.stabilizer_timer > 0:
            chance *= 0.2

        if random.random() < chance:
            return "dead"

        self.x = random.uniform(0, W)
        self.y = random.uniform(0, H)
        self.vx, self.vy = 0.0, 0.0
        self.invuln = max(self.invuln, 45)
        return "ok"

    def shoot(self):
        if self.cooldown > 0:
            return [], None, None

        fx, fy = self._forward_vec()
        a = math.radians(self.angle_deg)

        if self.weapon == "normal":
            self.cooldown = SHOT_COOLDOWN
            bx = self.x + fx * 18
            by = self.y + fy * 18
            bvx = self.vx + fx * BULLET_SPEED
            bvy = self.vy + fy * BULLET_SPEED
            return [Bullet(bx, by, bvx, bvy, life=BULLET_LIFE, color=YELLOW, radius=3)], None, None

        if self.weapon == "gatling":
            self.cooldown = 2
            shots = []
            for _ in range(2):
                ang = a + math.radians(random.uniform(-6, 6))
                sx = math.sin(ang)
                sy = -math.cos(ang)
                bx = self.x + sx * 18
                by = self.y + sy * 18
                bvx = self.vx + sx * (BULLET_SPEED * 1.05)
                bvy = self.vy + sy * (BULLET_SPEED * 1.05)
                shots.append(Bullet(bx, by, bvx, bvy, life=BULLET_LIFE, color=YELLOW, radius=2))
            return shots, None, None

        if self.weapon == "shotgun":
            self.cooldown = 12
            shots = []
            for _ in range(7):
                ang = a + math.radians(random.uniform(-20, 20))
                sx = math.sin(ang)
                sy = -math.cos(ang)
                bx = self.x + sx * 18
                by = self.y + sy * 18
                spd = random.uniform(BULLET_SPEED * 0.85, BULLET_SPEED * 1.15)
                bvx = self.vx + sx * spd
                bvy = self.vy + sy * spd
                shots.append(Bullet(bx, by, bvx, bvy, life=int(BULLET_LIFE * 0.75), color=WHITE, radius=2))
            return shots, None, None

        if self.weapon == "flame":
            self.cooldown = 3
            shots = []
            for _ in range(FLAME_PARTICLES):
                ang = a + math.radians(random.uniform(-FLAME_SPREAD_DEG, FLAME_SPREAD_DEG))
                sx = math.sin(ang)
                sy = -math.cos(ang)
                speed = random.uniform(5.0, 8.0)
                bx = self.x + sx * 16
                by = self.y + sy * 16
                bvx = self.vx + sx * speed
                bvy = self.vy + sy * speed
                shots.append(Bullet(bx, by, bvx, bvy, life=FLAME_PARTICLE_LIFE, color=RED, radius=2))
            return shots, None, None

        if self.weapon == "laser":
            if self.laser_cd > 0:
                return [], None, None
            self.laser_cd = LASER_COOLDOWN
            self.cooldown = 2
            x1 = self.x + fx * 18
            y1 = self.y + fy * 18
            x2 = x1 + fx * LASER_RANGE
            y2 = y1 + fy * LASER_RANGE
            return [], LaserBeam(x1, y1, x2, y2), None

        if self.weapon == "mine":
            if self.mine_cd > 0:
                return [], None, None
            self.mine_cd = MINE_COOLDOWN
            self.cooldown = 3
            bx = self.x - fx * 12
            by = self.y - fy * 12
            return [], None, Mine(bx, by, self.vx * 0.95, self.vy * 0.95)

        return [], None, None

    def draw(self, screen):
        # vaisseau
        ang = math.radians(self.angle_deg)
        pts = poly_points(self.x, self.y, ang, Ship.SHAPE, 1.0)
        col = CYAN if (self.invuln > 0 and (self.invuln // 6) % 2 == 0) else WHITE
        pygame.draw.lines(screen, col, True, pts, 2)

        # SHIELD: bulle autour du vaisseau + indicateur de charges
        if self.shield_charges > 0:
            cx, cy = int(self.x), int(self.y)
            r = self.radius + 16

            halo = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(halo, (120, 240, 160, 55), (r + 1, r + 1), r, 0)
            pygame.draw.circle(halo, (120, 240, 160, 170), (r + 1, r + 1), r, 2)
            screen.blit(halo, (cx - r - 1, cy - r - 1))

            for i in range(self.shield_charges):
                a = (i / max(1, SHIELD_CHARGES_MAX)) * math.tau
                px = cx + int(math.cos(a) * r)
                py = cy + int(math.sin(a) * r)
                pygame.draw.circle(screen, GREEN, (px, py), 3, 0)

# -----------------------------
# Game logic helpers
# -----------------------------
def spawn_asteroid_far(ship, size=3):
    for _ in range(250):
        x = random.uniform(0, W)
        y = random.uniform(0, H)
        if dist2(x, y, ship.x, ship.y) > SAFE_SPAWN_RADIUS ** 2:
            return Asteroid(x, y, size)
    return Asteroid(random.uniform(0, W), random.uniform(0, H), size)

def split_asteroid(ast):
    if ast.size <= 1:
        return []
    kids = []
    for _ in range(2):
        c = Asteroid(ast.x, ast.y, ast.size - 1)
        c.vx += random.uniform(-1.2, 1.2)
        c.vy += random.uniform(-1.2, 1.2)
        kids.append(c)
    return kids

def score_for_asteroid(size):
    return {3: 20, 2: 50, 1: 100}.get(size, 0)

def spawn_item_far_from(ship, items):
    kinds = [
        Item.GATLING, Item.LASER, Item.FLAME, Item.SHOTGUN, Item.MINE,
        Item.SHIELD, Item.AFTERBURNER, Item.STABILIZER, Item.MULTI, Item.LIFE
    ]
    weights = [14, 12, 12, 11, 10, 12, 10, 9, 8, 2]
    kind = random.choices(kinds, weights=weights, k=1)[0]

    for _ in range(220):
        x = random.uniform(0, W)
        y = random.uniform(0, H)
        if dist2(x, y, ship.x, ship.y) > ITEM_SAFE_RADIUS ** 2:
            items.append(Item(x, y, kind))
            return
    items.append(Item(random.uniform(0, W), random.uniform(0, H), kind))

# -----------------------------
# Main
# -----------------------------
def main():
    pygame.init()
    pygame.display.set_caption("Asteroids Ultra + Items + Hall of Fame")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()

    font = pygame.font.Font(FONT_NAME, 22)
    small = pygame.font.Font(FONT_NAME, 18)
    big = pygame.font.Font(FONT_NAME, 58)
    mid = pygame.font.Font(FONT_NAME, 28)

    store = load_scores()

    ship = Ship()
    bullets = []
    enemy_bullets = []
    beams = []
    mines = []

    asteroids = [spawn_asteroid_far(ship, 3) for _ in range(START_ASTEROIDS)]
    ufo = None
    ufo_spawn_in = random.randint(*UFO_SPAWN_EVERY)

    items = []
    item_spawn_in = random.randint(*ITEM_SPAWN_EVERY)

    score = 0
    level = 1
    game_over = False
    show_hof = False

    def score_mult():
        return 2 if ship.multi_timer > 0 else 1

    def add_score(base):
        nonlocal score
        score += base * score_mult()

    def start_level(new_level=False):
        nonlocal asteroids, bullets, enemy_bullets, beams, mines, items, level, ufo, item_spawn_in
        bullets = []
        enemy_bullets = []
        beams = []
        mines = []
        items = []
        ufo = None
        item_spawn_in = random.randint(*ITEM_SPAWN_EVERY)

        if new_level:
            level += 1

        n = START_ASTEROIDS + (level - 1)
        asteroids = [spawn_asteroid_far(ship, 3) for _ in range(n)]
        ship.invuln = INVULN_TIME

    def kill_ship():
        nonlocal game_over
        if ship.shield_charges > 0:
            ship.shield_charges -= 1
            ship.invuln = max(ship.invuln, 30)
            return

        ship.lives -= 1
        if ship.lives <= 0:
            game_over = True
        else:
            ship.reset(full=False)

    def apply_item(kind):
        if kind == Item.GATLING:
            ship.weapon = "gatling"
            ship.weapon_timer = max(ship.weapon_timer, GATLING_TIME)
        elif kind == Item.LASER:
            ship.weapon = "laser"
            ship.weapon_timer = max(ship.weapon_timer, LASER_TIME)
        elif kind == Item.FLAME:
            ship.weapon = "flame"
            ship.weapon_timer = max(ship.weapon_timer, FLAME_TIME)
        elif kind == Item.SHOTGUN:
            ship.weapon = "shotgun"
            ship.weapon_timer = max(ship.weapon_timer, SHOTGUN_TIME)
        elif kind == Item.MINE:
            ship.weapon = "mine"
            ship.weapon_timer = max(ship.weapon_timer, MINE_TIME)
        elif kind == Item.SHIELD:
            ship.shield_charges = min(SHIELD_CHARGES_MAX, ship.shield_charges + SHIELD_CHARGES_ADD)
            ship.shield_timer = max(ship.shield_timer, SHIELD_TIME)
        elif kind == Item.LIFE:
            ship.lives += 1
        elif kind == Item.AFTERBURNER:
            ship.afterburner_timer = max(ship.afterburner_timer, AFTERBURNER_TIME)
        elif kind == Item.STABILIZER:
            ship.stabilizer_timer = max(ship.stabilizer_timer, STABILIZER_TIME)
        elif kind == Item.MULTI:
            ship.multi_timer = max(ship.multi_timer, MULTI_TIME)

    running = True
    while running:
        clock.tick(FPS)
        world_speed = 1.0

        # Events
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False

            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False

                if e.key == pygame.K_h:
                    show_hof = not show_hof

                if not show_hof:
                    if not game_over:
                        if e.key == pygame.K_SPACE:
                            new_bullets, beam, mine = ship.shoot()
                            bullets.extend(new_bullets)
                            if beam:
                                beams.append(beam)
                            if mine:
                                mines.append(mine)

                        if e.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                            res = ship.hyperspace()
                            if res == "dead":
                                kill_ship()

                    else:
                        if e.key == pygame.K_r:
                            ship = Ship()
                            bullets = []
                            enemy_bullets = []
                            beams = []
                            mines = []
                            items = []
                            score = 0
                            level = 1
                            game_over = False
                            show_hof = False
                            asteroids = [spawn_asteroid_far(ship, 3) for _ in range(START_ASTEROIDS)]
                            ufo = None
                            ufo_spawn_in = random.randint(*UFO_SPAWN_EVERY)
                            item_spawn_in = random.randint(*ITEM_SPAWN_EVERY)
                            store = load_scores()

        keys = pygame.key.get_pressed()

        # Update
        if not show_hof and not game_over:
            ship.update(keys)

            if keys[pygame.K_SPACE]:
                new_bullets, beam, mine = ship.shoot()
                bullets.extend(new_bullets)
                if beam:
                    beams.append(beam)
                if mine:
                    mines.append(mine)

            ufo_spawn_in -= 1
            if ufo_spawn_in <= 0 and ufo is None:
                ufo = UFO()
                ufo_spawn_in = random.randint(*UFO_SPAWN_EVERY)

            if ufo is not None:
                ufo.update(world_speed=world_speed)
                if not ufo.alive:
                    ufo = None
                else:
                    eb = ufo.maybe_shoot(ship)
                    if eb:
                        enemy_bullets.append(eb)

            item_spawn_in -= 1
            if item_spawn_in <= 0 and len(items) < ITEM_MAX_ON_SCREEN:
                spawn_item_far_from(ship, items)
                item_spawn_in = random.randint(*ITEM_SPAWN_EVERY)

            for it in items:
                it.update()
            items = [it for it in items if it.life > 0]

            for b in bullets:
                b.update(world_speed=world_speed)
            bullets = [b for b in bullets if b.life > 0]

            for b in enemy_bullets:
                b.update(world_speed=world_speed)
            enemy_bullets = [b for b in enemy_bullets if b.life > 0]

            for beam in beams:
                beam.update()
            beams = [beam for beam in beams if beam.life > 0]

            for m in mines:
                m.update(world_speed=world_speed)
            mines = [m for m in mines if m.life > 0]

            for a in asteroids:
                a.update(world_speed=world_speed)

            # pickup items
            picked = []
            for i, it in enumerate(items):
                if dist2(ship.x, ship.y, it.x, it.y) <= (ship.radius + it.radius) ** 2:
                    apply_item(it.kind)
                    picked.append(i)
            if picked:
                s = set(picked)
                items = [it for idx, it in enumerate(items) if idx not in s]

            # bullets vs asteroids
            dead_ast = set()
            dead_bul = set()
            new_ast = []

            for ai, a in enumerate(asteroids):
                for bi, b in enumerate(bullets):
                    if bi in dead_bul or ai in dead_ast:
                        continue
                    if dist2(a.x, a.y, b.x, b.y) <= (a.radius + b.radius) ** 2:
                        dead_ast.add(ai)
                        dead_bul.add(bi)
                        new_ast.extend(split_asteroid(a))
                        add_score(score_for_asteroid(a.size))

            if dead_ast:
                asteroids = [a for i, a in enumerate(asteroids) if i not in dead_ast]
                asteroids.extend(new_ast)
            if dead_bul:
                bullets = [b for i, b in enumerate(bullets) if i not in dead_bul]

            # bullets vs UFO
            if ufo is not None:
                for b in bullets:
                    if dist2(ufo.x, ufo.y, b.x, b.y) <= (ufo.radius + b.radius) ** 2:
                        ufo = None
                        b.life = 0
                        add_score(200)
                        break

            # laser hitscan vs asteroids/ufo
            if beams:
                beam = beams[0]
                ax, ay, bx, by = beam.x1, beam.y1, beam.x2, beam.y2

                dead_ast2 = set()
                new_ast2 = []
                for i, a in enumerate(asteroids):
                    if seg_point_dist2(a.x, a.y, ax, ay, bx, by) <= (a.radius ** 2):
                        dead_ast2.add(i)
                        new_ast2.extend(split_asteroid(a))
                        add_score(score_for_asteroid(a.size))

                if dead_ast2:
                    asteroids = [a for i, a in enumerate(asteroids) if i not in dead_ast2]
                    asteroids.extend(new_ast2)

                if ufo is not None:
                    if seg_point_dist2(ufo.x, ufo.y, ax, ay, bx, by) <= (ufo.radius ** 2):
                        ufo = None
                        add_score(200)

            # mines trigger
            exploded_indices = []
            for mi, m in enumerate(mines):
                if m.arm > 0:
                    continue

                trigger = False
                for a in asteroids:
                    if dist2(a.x, a.y, m.x, m.y) <= (MINE_TRIGGER_RADIUS + a.radius) ** 2:
                        trigger = True
                        break
                if not trigger and ufo is not None:
                    if dist2(ufo.x, ufo.y, m.x, m.y) <= (MINE_TRIGGER_RADIUS + ufo.radius) ** 2:
                        trigger = True

                if trigger:
                    exploded_indices.append(mi)
                    dead_ast3 = set()
                    new_ast3 = []
                    for ai, a in enumerate(asteroids):
                        if dist2(a.x, a.y, m.x, m.y) <= (MINE_BLAST_RADIUS + a.radius) ** 2:
                            dead_ast3.add(ai)
                            new_ast3.extend(split_asteroid(a))
                            add_score(score_for_asteroid(a.size))
                    if dead_ast3:
                        asteroids = [a for i, a in enumerate(asteroids) if i not in dead_ast3]
                        asteroids.extend(new_ast3)

                    if ufo is not None and dist2(ufo.x, ufo.y, m.x, m.y) <= (MINE_BLAST_RADIUS + ufo.radius) ** 2:
                        ufo = None
                        add_score(200)

            if exploded_indices:
                s = set(exploded_indices)
                mines = [m for i, m in enumerate(mines) if i not in s]

            # enemy bullets vs ship
            if ship.invuln <= 0:
                for b in enemy_bullets:
                    if dist2(ship.x, ship.y, b.x, b.y) <= (ship.radius + b.radius) ** 2:
                        b.life = 0
                        kill_ship()
                        break

            # ship vs asteroid / ufo
            if ship.invuln <= 0 and not game_over:
                for a in asteroids:
                    if dist2(ship.x, ship.y, a.x, a.y) <= (ship.radius + a.radius) ** 2:
                        kill_ship()
                        break
                if ufo is not None and not game_over:
                    if dist2(ship.x, ship.y, ufo.x, ufo.y) <= (ship.radius + ufo.radius) ** 2:
                        kill_ship()

            # next level
            if len(asteroids) == 0:
                level += 1
                n = START_ASTEROIDS + (level - 1)
                bullets = []
                enemy_bullets = []
                beams = []
                mines = []
                items = []
                ufo = None
                item_spawn_in = random.randint(*ITEM_SPAWN_EVERY)
                asteroids = [spawn_asteroid_far(ship, 3) for _ in range(n)]
                ship.invuln = INVULN_TIME

        # Draw
        screen.fill(BG)

        for it in items:
            it.draw(screen, font)
        for a in asteroids:
            a.draw(screen)
        if ufo is not None:
            ufo.draw(screen)
        for m in mines:
            m.draw(screen)
        for b in bullets:
            b.draw(screen)
        for b in enemy_bullets:
            b.draw(screen)
        for beam in beams:
            beam.draw(screen)
        ship.draw(screen)

        lives = 0 if game_over else ship.lives
        screen.blit(font.render(f"Score: {score}   Lives: {lives}   Level: {level}", True, WHITE), (18, 14))
        screen.blit(font.render("Tir: SPACE   Hyperspace: SHIFT   Hall of Fame: H", True, WHITE), (18, 40))
        screen.blit(font.render("Top 5: " + ", ".join(str(s) for s in store.get("top", [])[:TOP_KEEP]), True, CYAN), (18, 66))

        def sec(fr): return f"{max(0, fr)//FPS}s"
        w = ship.weapon
        if ship.weapon_timer > 0:
            w = f"{ship.weapon} ({sec(ship.weapon_timer)})"
        else:
            w = "normal"

        st = [f"Weapon: {w}", f"Shield: {ship.shield_charges}"]
        if ship.afterburner_timer > 0:
            st.append(f"Afterburner: {sec(ship.afterburner_timer)}")
        if ship.stabilizer_timer > 0:
            st.append(f"Stabilizer: {sec(ship.stabilizer_timer)}")
        if ship.multi_timer > 0:
            st.append(f"Score x2: {sec(ship.multi_timer)}")
        screen.blit(font.render("   |   ".join(st), True, WHITE), (18, 92))

        # Game over
        if game_over:
            if not getattr(main, "_hs_done", False):
                main._hs_done = True
                record_score(store, score)

            t1 = big.render("GAME OVER", True, RED)
            t3 = mid.render(f"Score final: {score}", True, YELLOW)
            t2 = mid.render("R pour rejouer  |  ESC pour quitter  |  H Hall of Fame", True, WHITE)

            screen.blit(t1, (W / 2 - t1.get_width() / 2, H / 2 - 170))
            screen.blit(t3, (W / 2 - t3.get_width() / 2, H / 2 - 105))
            screen.blit(t2, (W / 2 - t2.get_width() / 2, H / 2 - 65))

            y0 = H / 2 - 20
            title = mid.render("Historique (Top 5)", True, CYAN)
            screen.blit(title, (W / 2 - title.get_width() / 2, y0))

            y = y0 + 38
            for i, s in enumerate(store.get("top", [])[:TOP_KEEP], start=1):
                line = font.render(f"{i}. {s}", True, WHITE)
                screen.blit(line, (W / 2 - line.get_width() / 2, y))
                y += 26
        else:
            if getattr(main, "_hs_done", False):
                main._hs_done = False

        # Hall of Fame overlay
        if show_hof:
            draw_panel(screen, (90, 60, W - 180, H - 120), border_color=CYAN)
            title = big.render("HALL OF FAME", True, CYAN)
            screen.blit(title, (W / 2 - title.get_width() / 2, 85))

            screen.blit(mid.render("Top 5", True, WHITE), (140, 175))
            y = 215
            top = store.get("top", [])[:TOP_KEEP]
            if not top:
                screen.blit(font.render("Aucun score enregistré.", True, WHITE), (140, y))
            else:
                for i, s in enumerate(top, start=1):
                    screen.blit(font.render(f"{i}. {s}", True, WHITE), (140, y))
                    y += 30

            screen.blit(mid.render("10 derniers scores (chronologique)", True, WHITE), (520, 175))
            y = 215
            hist = store.get("history", [])[-HISTORY_KEEP:]
            if not hist:
                screen.blit(font.render("Aucun historique.", True, WHITE), (520, y))
            else:
                for e in reversed(hist):
                    ts = e.get("ts", "")
                    sc = e.get("score", 0)
                    screen.blit(small.render(f"{ts}  —  {sc}", True, WHITE), (520, y))
                    y += 24

            hint = mid.render("H pour fermer  |  ESC pour quitter  |  (jeu en pause)", True, WHITE)
            screen.blit(hint, (W / 2 - hint.get_width() / 2, H - 105))

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
