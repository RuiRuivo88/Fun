import math
import random
import json
import os
import sys
from datetime import datetime
import pygame

# -------------------------
# Galaga-like mini clone + Inventory (slots) + Timed weapons + Stackable power-ups + Menu + Hall of Fame
# Shield is now a BALL (filled, semi-transparent).
# Controls:
#   In game: ← → move, Space shoot, 1/2/3 equip slot item
#   Menu: Enter start, H Hall of Fame, Esc back/quit
#   Game Over: Enter menu, R restart
# -------------------------

WIDTH, HEIGHT = 640, 800
FPS = 60

PLAYER_Y = HEIGHT - 70
BASE_PLAYER_SPEED = 6.0

BASE_BULLET_SPEED = -10.0
ENEMY_BULLET_SPEED = 6.0

BASE_MAX_PLAYER_BULLETS = 4
BASE_FIRE_COOLDOWN_MS = 180

WAVE_ROWS = 4
WAVE_COLS = 8

ENEMY_SIZE = 34
ENEMY_SPACING_X = 60
ENEMY_SPACING_Y = 52
ENEMY_TOP = 120

DIVE_CHANCE_PER_SEC = 0.35
ENEMY_SHOOT_CHANCE_PER_SEC = 0.40

START_LIVES = 3

SCORES_FILE = "scores_plus.json"
TOP_SCORES_KEEP = 10

# Drops
DROP_CHANCE = 0.10
ITEM_FALL_SPEED = 2.6

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Galaga+ (Inventory / Timers / Power-ups / Hall of Fame) - Shield Ball")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("consolas", 20)
SMALL = pygame.font.SysFont("consolas", 16)
BIG = pygame.font.SysFont("consolas", 46, bold=True)
MID = pygame.font.SysFont("consolas", 28, bold=True)

WHITE = (245, 245, 245)
GRAY = (140, 140, 140)
BLACK = (8, 8, 10)


def clamp(x, a, b):
    return max(a, min(b, x))


def draw_starfield(surf, stars, speed):
    for i, (x, y, r) in enumerate(stars):
        y += speed
        if y > HEIGHT:
            y = -10
            x = random.randint(0, WIDTH)
            r = random.choice([1, 1, 2])
        stars[i] = (x, y, r)
        pygame.draw.circle(surf, (200, 200, 200), (x, int(y)), r)


def draw_shield_ball(surf, x, y, radius, color=(160, 220, 255), alpha=80):
    # Boule semi-transparente (per-pixel alpha)
    tmp = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
    cx, cy = radius + 2, radius + 2

    # Corps
    pygame.draw.circle(tmp, (*color, alpha), (cx, cy), radius, 0)

    # Bord léger
    pygame.draw.circle(tmp, (*color, min(220, alpha + 120)), (cx, cy), radius, 2)

    # Reflet (petite bulle en haut-gauche)
    pygame.draw.circle(
        tmp,
        (255, 255, 255, 70),
        (cx - radius // 3, cy - radius // 3),
        max(6, radius // 3),
        0,
    )

    surf.blit(tmp, (int(x - cx), int(y - cy)))


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_scores():
    if not os.path.exists(SCORES_FILE):
        return []
    try:
        with open(SCORES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            out = []
            for x in data:
                if isinstance(x, dict) and "score" in x:
                    out.append(x)
            out.sort(key=lambda d: int(d.get("score", 0)), reverse=True)
            return out[:TOP_SCORES_KEEP]
    except Exception:
        return []
    return []


def save_scores(scores):
    try:
        with open(SCORES_FILE, "w", encoding="utf-8") as f:
            json.dump(scores[:TOP_SCORES_KEEP], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------- Items / Effects ----------------

class EffectType:
    # base weapons (mutually exclusive as "primary")
    WPN_SINGLE = "WPN_SINGLE"
    WPN_DOUBLE = "WPN_DOUBLE"
    WPN_SPREAD = "WPN_SPREAD"
    WPN_LASER = "WPN_LASER"
    # stackable mods
    MOD_SECONDARY_LASER = "MOD_SECONDARY_LASER"
    MOD_PIERCE = "MOD_PIERCE"
    MOD_RAPID = "MOD_RAPID"
    MOD_CAPACITY = "MOD_CAPACITY"
    MOD_SPEED = "MOD_SPEED"
    MOD_SCOREX = "MOD_SCOREX"
    SHIELD_CHARGE = "SHIELD_CHARGE"


EFFECT_DURATION_MS = {
    EffectType.WPN_DOUBLE: 14000,
    EffectType.WPN_SPREAD: 14000,
    EffectType.WPN_LASER: 12000,
    EffectType.MOD_SECONDARY_LASER: 12000,
    EffectType.MOD_PIERCE: 14000,
    EffectType.MOD_RAPID: 14000,
    EffectType.MOD_CAPACITY: 16000,
    EffectType.MOD_SPEED: 16000,
    EffectType.MOD_SCOREX: 12000,
}

ITEM_LABEL = {
    EffectType.WPN_DOUBLE: "W:DOUBLE",
    EffectType.WPN_SPREAD: "W:SPREAD",
    EffectType.WPN_LASER: "W:LASER",
    EffectType.MOD_SECONDARY_LASER: "MOD:2LAS",
    EffectType.MOD_PIERCE: "MOD:PRC",
    EffectType.MOD_RAPID: "MOD:RPD",
    EffectType.MOD_CAPACITY: "MOD:CAP",
    EffectType.MOD_SPEED: "MOD:SPD",
    EffectType.MOD_SCOREX: "MOD:X",
    EffectType.SHIELD_CHARGE: "SHIELD+",
}


def roll_drop():
    if random.random() > DROP_CHANCE:
        return None
    pool = [
        (EffectType.SHIELD_CHARGE, 18),
        (EffectType.MOD_RAPID, 14),
        (EffectType.MOD_CAPACITY, 12),
        (EffectType.MOD_SPEED, 10),
        (EffectType.MOD_SCOREX, 12),
        (EffectType.MOD_PIERCE, 10),
        (EffectType.MOD_SECONDARY_LASER, 8),
        (EffectType.WPN_DOUBLE, 8),
        (EffectType.WPN_SPREAD, 8),
        (EffectType.WPN_LASER, 6),
    ]
    total = sum(w for _, w in pool)
    r = random.randint(1, total)
    acc = 0
    for it, w in pool:
        acc += w
        if r <= acc:
            return it
    return None


class Item:
    def __init__(self, x, y, itype):
        self.x = float(x)
        self.y = float(y)
        self.itype = itype
        self.r = 14

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.r), int(self.y - self.r), self.r * 2, self.r * 2)

    def update(self, dt_s):
        self.y += ITEM_FALL_SPEED * (dt_s * 60)

    def offscreen(self):
        return self.y > HEIGHT + 40

    def draw(self, surf):
        pygame.draw.circle(surf, (220, 220, 220), (int(self.x), int(self.y)), self.r, 2)
        txt = SMALL.render(ITEM_LABEL.get(self.itype, "?"), True, WHITE)
        surf.blit(txt, (int(self.x - txt.get_width() // 2), int(self.y - txt.get_height() // 2)))


class ActiveEffect:
    def __init__(self, etype, duration_ms):
        self.etype = etype
        self.remaining_ms = duration_ms

    def tick(self, dt_ms):
        self.remaining_ms -= dt_ms

    def expired(self):
        return self.remaining_ms <= 0


# ---------------- Entities ----------------

class Bullet:
    def __init__(self, x, y, vy, friendly=True, vx=0.0, damage=1, laser=False, pierce=0):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.friendly = friendly
        self.damage = damage
        self.laser = laser
        self.pierce = pierce
        self.r = 4 if not laser else 3

    @property
    def rect(self):
        if self.laser:
            return pygame.Rect(int(self.x - 2), int(self.y - 16), 4, 32)
        return pygame.Rect(int(self.x - self.r), int(self.y - self.r), self.r * 2, self.r * 2)

    def update(self, dt_s):
        self.x += self.vx * (dt_s * 60)
        self.y += self.vy * (dt_s * 60)

    def offscreen(self):
        return self.y < -70 or self.y > HEIGHT + 70 or self.x < -70 or self.x > WIDTH + 70

    def draw(self, surf):
        col = (255, 230, 120) if self.friendly else (255, 120, 140)
        if self.laser:
            pygame.draw.rect(surf, col, self.rect, 0)
        else:
            pygame.draw.circle(surf, col, (int(self.x), int(self.y)), self.r)


class Enemy:
    FORMATION = "formation"
    DIVE = "dive"

    def __init__(self, fx, fy, kind=0):
        self.fx = fx
        self.fy = fy
        self.x = fx
        self.y = fy
        self.kind = kind
        self.state = Enemy.FORMATION
        self.alive = True

        self.hp = 1 if kind < 2 else 2

        self.t = 0.0
        self.dive_from = (fx, fy)
        self.dive_target_x = fx
        self.dive_amp = random.randint(80, 160)
        self.dive_speed = random.uniform(0.9, 1.25)
        self.dive_drop = random.randint(420, 520)

        self.w = ENEMY_SIZE
        self.h = ENEMY_SIZE

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w // 2), int(self.y - self.h // 2), self.w, self.h)

    def choose_dive(self, player_x):
        self.state = Enemy.DIVE
        self.t = 0.0
        self.dive_from = (self.x, self.y)
        self.dive_target_x = clamp(player_x + random.randint(-90, 90), 40, WIDTH - 40)
        self.dive_amp = random.randint(90, 170)
        self.dive_speed = random.uniform(1.0, 1.35)
        self.dive_drop = random.randint(450, 560)

    def update(self, dt_s, formation_dx, formation_dy):
        if not self.alive:
            return
        if self.state == Enemy.FORMATION:
            self.x = self.fx + formation_dx
            self.y = self.fy + formation_dy
        else:
            self.t += dt_s * self.dive_speed
            progress = self.t
            sx, sy = self.dive_from
            y = sy + progress * (self.dive_drop)
            blend = clamp(progress / 1.0, 0.0, 1.0)
            base_x = (1 - blend) * sx + blend * self.dive_target_x
            x = base_x + math.sin(progress * 7.0) * self.dive_amp * (1 - 0.4 * blend)
            self.x, self.y = x, y
            if self.y > HEIGHT + 80 or progress > 1.9:
                self.state = Enemy.FORMATION
                self.x = self.fx
                self.y = self.fy

    def take_damage(self, dmg):
        self.hp -= dmg
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def draw(self, surf):
        if not self.alive:
            return
        cx, cy = int(self.x), int(self.y)
        if self.kind == 0:
            col = (120, 220, 255)
        elif self.kind == 1:
            col = (180, 255, 160)
        else:
            col = (255, 170, 220)

        pygame.draw.circle(surf, col, (cx, cy), 14, 2)
        pygame.draw.line(surf, col, (cx - 18, cy), (cx - 6, cy + 10), 2)
        pygame.draw.line(surf, col, (cx + 18, cy), (cx + 6, cy + 10), 2)
        pygame.draw.circle(surf, col, (cx, cy), 4, 2)

        if self.hp > 1:
            pygame.draw.rect(surf, col, pygame.Rect(cx - 16, cy - 24, 32, 5), 1)
            pygame.draw.rect(surf, col, pygame.Rect(cx - 16, cy - 24, int(32 * (self.hp / 2)), 5), 0)


class Player:
    def __init__(self):
        self.x = WIDTH // 2
        self.y = PLAYER_Y
        self.w = 40
        self.h = 28

        self.lives = START_LIVES
        self.invuln_ms = 0

        self.base_speed = BASE_PLAYER_SPEED
        self.base_cooldown = BASE_FIRE_COOLDOWN_MS
        self.base_capacity = BASE_MAX_PLAYER_BULLETS

        self.cooldown = 0

        self.inventory = [None, None, None]

        self.primary_weapon = EffectType.WPN_SINGLE
        self.active = []

        self.shield_charges = 0
        self.score_mult = 1.0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w // 2), int(self.y - self.h // 2), self.w, self.h)

    def update(self, dt_ms, keys):
        speed = self.get_speed()
        if keys[pygame.K_LEFT]:
            self.x -= speed
        if keys[pygame.K_RIGHT]:
            self.x += speed
        self.x = clamp(self.x, 30, WIDTH - 30)

        if self.cooldown > 0:
            self.cooldown -= dt_ms
        if self.invuln_ms > 0:
            self.invuln_ms -= dt_ms

        for ef in self.active:
            ef.tick(dt_ms)
        self.active = [ef for ef in self.active if not ef.expired()]

        if self.has_effect(EffectType.MOD_SCOREX):
            count = sum(1 for ef in self.active if ef.etype == EffectType.MOD_SCOREX)
            self.score_mult = 1.0 + 0.5 * count
        else:
            self.score_mult = 1.0

        # if weapon effect expired, fall back to SINGLE
        if self.primary_weapon != EffectType.WPN_SINGLE and not self.has_effect(self.primary_weapon):
            self.primary_weapon = EffectType.WPN_SINGLE

    def add_to_inventory(self, itype):
        for i in range(3):
            if self.inventory[i] is None:
                self.inventory[i] = itype
                return
        self.inventory[0] = itype

    def equip_slot(self, idx):
        it = self.inventory[idx]
        if it is None:
            return

        if it == EffectType.SHIELD_CHARGE:
            self.shield_charges = min(5, self.shield_charges + 1)
            self.inventory[idx] = None
            return

        if it in (EffectType.WPN_DOUBLE, EffectType.WPN_SPREAD, EffectType.WPN_LASER):
            self.primary_weapon = it
            self.add_or_refresh_effect(it, EFFECT_DURATION_MS[it])
            self.inventory[idx] = None
            return

        dur = EFFECT_DURATION_MS.get(it, 12000)
        self.add_or_refresh_effect(it, dur, stackable=True)
        self.inventory[idx] = None

    def add_or_refresh_effect(self, etype, dur_ms, stackable=False):
        if stackable:
            self.active.append(ActiveEffect(etype, dur_ms))
            return
        for ef in self.active:
            if ef.etype == etype:
                ef.remaining_ms = max(ef.remaining_ms, dur_ms)
                return
        self.active.append(ActiveEffect(etype, dur_ms))

    def has_effect(self, etype):
        return any(ef.etype == etype for ef in self.active)

    def get_capacity(self):
        cap = self.base_capacity
        cap += sum(1 for ef in self.active if ef.etype == EffectType.MOD_CAPACITY)
        return min(9, cap)

    def get_speed(self):
        spd = self.base_speed
        spd += 0.6 * sum(1 for ef in self.active if ef.etype == EffectType.MOD_SPEED)
        return min(11.0, spd)

    def get_cooldown_ms(self):
        cd = self.base_cooldown
        cd -= 18 * sum(1 for ef in self.active if ef.etype == EffectType.MOD_RAPID)
        return max(80, cd)

    def can_fire(self):
        return self.cooldown <= 0

    def fired(self):
        self.cooldown = self.get_cooldown_ms()

    def hit(self):
        if self.shield_charges > 0:
            self.shield_charges -= 1
            self.invuln_ms = 450
            return True
        if self.invuln_ms > 0:
            return False
        self.lives -= 1
        self.invuln_ms = 1200
        return True

    def current_build_str(self):
        mods = [ef.etype for ef in self.active if ef.etype.startswith("MOD_")]
        mods_short = ",".join(m.replace("MOD_", "") for m in mods) if mods else "none"
        w = self.primary_weapon.replace("WPN_", "")
        return f"{w} | mods:{mods_short} | shield:{self.shield_charges}"

    def draw(self, surf):
        blink = (self.invuln_ms > 0) and ((self.invuln_ms // 120) % 2 == 0)
        cx, cy = int(self.x), int(self.y)

        if not blink:
            pts = [(cx, cy - 18), (cx - 22, cy + 14), (cx, cy + 6), (cx + 22, cy + 14)]
            pygame.draw.polygon(surf, WHITE, pts, 2)
            pygame.draw.circle(surf, WHITE, (cx, cy + 6), 6, 2)

        # Shield BALL
        if self.shield_charges > 0:
            a = clamp(55 + 18 * self.shield_charges, 55, 160)
            draw_shield_ball(surf, cx, cy, radius=30, color=(160, 220, 255), alpha=int(a))


# ---------------- Game States ----------------

class State:
    MENU = "MENU"
    PLAY = "PLAY"
    HOF = "HOF"
    GAMEOVER = "GAMEOVER"


class Game:
    def __init__(self):
        self.top_scores = load_scores()
        self.state = State.MENU
        self.reset_run()

    def reset_run(self):
        self.player = Player()
        self.player_bullets = []
        self.enemy_bullets = []
        self.enemies = []
        self.items = []

        self.score = 0
        self.wave = 1

        self.formation_phase = 0.0
        self.formation_dx = 0.0
        self.formation_dy = 0.0

        self.spawn_wave(self.wave)

        self.stars = [(random.randint(0, WIDTH), random.randint(0, HEIGHT), random.choice([1, 1, 2]))
                      for _ in range(90)]
        self.finalized_score = False

    def spawn_wave(self, wave_idx):
        self.enemies.clear()
        base_x = (WIDTH // 2) - ((WAVE_COLS - 1) * ENEMY_SPACING_X // 2)
        for r in range(WAVE_ROWS):
            for c in range(WAVE_COLS):
                fx = base_x + c * ENEMY_SPACING_X
                fy = ENEMY_TOP + r * ENEMY_SPACING_Y
                kind = 0 if r < 1 else (1 if r < 3 else 2)
                e = Enemy(fx, fy, kind=kind)
                if wave_idx >= 4 and random.random() < 0.25:
                    e.hp += 1
                self.enemies.append(e)

    def add_score(self, base_points):
        gained = int(base_points * self.player.score_mult)
        self.score += gained

    def spawn_item_drop(self, x, y):
        itype = roll_drop()
        if itype:
            self.items.append(Item(x, y, itype))

    def finalize_score(self):
        if self.finalized_score:
            return
        self.finalized_score = True
        entry = {
            "score": int(self.score),
            "wave": int(self.wave),
            "at": now_str(),
            "build": self.player.current_build_str(),
        }
        self.top_scores.append(entry)
        self.top_scores.sort(key=lambda d: int(d.get("score", 0)), reverse=True)
        self.top_scores = self.top_scores[:TOP_SCORES_KEEP]
        save_scores(self.top_scores)

    def weapon_fire(self):
        bullets = []
        x, y = self.player.x, self.player.y - 18

        pierce = sum(1 for ef in self.player.active if ef.etype == EffectType.MOD_PIERCE)
        primary = self.player.primary_weapon

        if primary == EffectType.WPN_SINGLE:
            bullets.append(Bullet(x, y, BASE_BULLET_SPEED, True, pierce=pierce))
        elif primary == EffectType.WPN_DOUBLE:
            bullets.append(Bullet(x - 10, y, BASE_BULLET_SPEED, True, pierce=pierce))
            bullets.append(Bullet(x + 10, y, BASE_BULLET_SPEED, True, pierce=pierce))
        elif primary == EffectType.WPN_SPREAD:
            bullets.append(Bullet(x, y, BASE_BULLET_SPEED, True, vx=0, pierce=pierce))
            bullets.append(Bullet(x, y, BASE_BULLET_SPEED, True, vx=-2.2, pierce=pierce))
            bullets.append(Bullet(x, y, BASE_BULLET_SPEED, True, vx=2.2, pierce=pierce))
        elif primary == EffectType.WPN_LASER:
            bullets.append(Bullet(x, y, BASE_BULLET_SPEED * 1.3, True, damage=2, laser=True, pierce=pierce))

        sec_count = sum(1 for ef in self.player.active if ef.etype == EffectType.MOD_SECONDARY_LASER)
        if sec_count > 0:
            chance = 0.18 + 0.10 * (sec_count - 1)
            if random.random() < min(0.45, chance):
                bullets.append(Bullet(x, y, BASE_BULLET_SPEED * 1.35, True, damage=1, laser=True, pierce=pierce))

        return bullets

    def update_play(self, dt_ms, keys):
        dt_s = dt_ms / 1000.0

        self.formation_phase += dt_s * (0.9 + 0.05 * self.wave)
        self.formation_dx = math.sin(self.formation_phase) * (40 + 5 * self.wave)
        self.formation_dy = math.sin(self.formation_phase * 0.7) * 8

        self.player.update(dt_ms, keys)

        if keys[pygame.K_1]:
            self.player.equip_slot(0)
        if keys[pygame.K_2]:
            self.player.equip_slot(1)
        if keys[pygame.K_3]:
            self.player.equip_slot(2)

        if keys[pygame.K_SPACE]:
            cap = self.player.get_capacity()
            if self.player.can_fire() and len(self.player_bullets) < cap:
                new_bullets = self.weapon_fire()
                room = cap - len(self.player_bullets)
                self.player_bullets.extend(new_bullets[:max(0, room)])
                self.player.fired()

        alive_enemies = [e for e in self.enemies if e.alive]
        if alive_enemies:
            dive_prob = DIVE_CHANCE_PER_SEC * dt_s * (1.0 + 0.12 * self.wave)
            if random.random() < dive_prob:
                cand = random.choice(alive_enemies)
                if cand.state == Enemy.FORMATION:
                    cand.choose_dive(self.player.x)

            shoot_prob = ENEMY_SHOOT_CHANCE_PER_SEC * dt_s * (1.0 + 0.10 * self.wave)
            if random.random() < shoot_prob:
                shooter = random.choice(alive_enemies)
                if abs(shooter.x - self.player.x) < 240:
                    self.enemy_bullets.append(Bullet(shooter.x, shooter.y + 12, ENEMY_BULLET_SPEED, False))

        for e in self.enemies:
            e.update(dt_s, self.formation_dx, self.formation_dy)

        for b in self.player_bullets:
            b.update(dt_s)
        for b in self.enemy_bullets:
            b.update(dt_s)

        self.player_bullets = [b for b in self.player_bullets if not b.offscreen()]
        self.enemy_bullets = [b for b in self.enemy_bullets if not b.offscreen()]

        for it in self.items:
            it.update(dt_s)
        self.items = [it for it in self.items if not it.offscreen()]

        # bullets vs enemies
        for b in list(self.player_bullets):
            br = b.rect
            hit_enemy = None
            for e in self.enemies:
                if e.alive and br.colliderect(e.rect):
                    hit_enemy = e
                    break
            if hit_enemy:
                killed = hit_enemy.take_damage(b.damage)

                if b.pierce > 0:
                    b.pierce -= 1
                else:
                    if not b.laser and b in self.player_bullets:
                        self.player_bullets.remove(b)

                if killed:
                    base = 120 if hit_enemy.kind < 2 else 180
                    base += 10 * self.wave
                    self.add_score(base)
                    self.spawn_item_drop(hit_enemy.x, hit_enemy.y)

        # enemy bullets vs player
        pr = self.player.rect
        for b in list(self.enemy_bullets):
            if b.rect.colliderect(pr):
                self.player.hit()
                if b in self.enemy_bullets:
                    self.enemy_bullets.remove(b)

        # ramming
        for e in self.enemies:
            if e.alive and e.state == Enemy.DIVE and e.rect.colliderect(pr):
                e.alive = False
                self.add_score(60)
                self.spawn_item_drop(e.x, e.y)
                self.player.hit()

        # pick items -> inventory
        for it in list(self.items):
            if it.rect.colliderect(pr):
                self.player.add_to_inventory(it.itype)
                self.add_score(20)
                self.items.remove(it)

        if all(not e.alive for e in self.enemies):
            self.wave += 1
            self.spawn_wave(self.wave)
            self.add_score(250)

        if self.player.lives <= 0:
            self.state = State.GAMEOVER
            self.finalize_score()

    # -------- Drawing --------

    def draw_hud(self, surf):
        hud1 = FONT.render(f"SCORE {self.score}   WAVE {self.wave}   LIVES {self.player.lives}", True, WHITE)
        surf.blit(hud1, (16, 14))

        build = self.player.current_build_str()
        hud2 = SMALL.render(build, True, GRAY)
        surf.blit(hud2, (16, 40))

        x0, y0 = 16, 64
        for i in range(3):
            r = pygame.Rect(x0 + i * 120, y0, 110, 28)
            pygame.draw.rect(surf, GRAY, r, 1)
            it = self.player.inventory[i]
            label = ITEM_LABEL.get(it, "empty") if it else "empty"
            t = SMALL.render(f"{i + 1}:{label}", True, WHITE if it else GRAY)
            surf.blit(t, (r.x + 6, r.y + 6))

        ax, ay = 16, 100
        active = self.player.active[:6]
        for ef in active:
            sec = max(0, ef.remaining_ms // 1000)
            nm = ITEM_LABEL.get(ef.etype, ef.etype)
            t = SMALL.render(f"{nm} {sec}s", True, GRAY)
            surf.blit(t, (ax, ay))
            ay += 18

        sh = SMALL.render(f"Shield charges: {self.player.shield_charges}", True, GRAY)
        surf.blit(sh, (WIDTH - sh.get_width() - 16, 14))

        mult = SMALL.render(f"x{self.player.score_mult:.1f}", True, GRAY if self.player.score_mult == 1.0 else WHITE)
        surf.blit(mult, (WIDTH - mult.get_width() - 16, 34))

    def draw_play(self, surf):
        surf.fill(BLACK)
        draw_starfield(surf, self.stars, speed=2 + 0.2 * self.wave)
        self.draw_hud(surf)

        for e in self.enemies:
            e.draw(surf)
        for b in self.player_bullets:
            b.draw(surf)
        for b in self.enemy_bullets:
            b.draw(surf)
        for it in self.items:
            it.draw(surf)
        self.player.draw(surf)

    def draw_menu(self, surf):
        surf.fill(BLACK)
        draw_starfield(surf, self.stars, speed=1.8)

        t = BIG.render("GALAGA+", True, WHITE)
        surf.blit(t, (WIDTH // 2 - t.get_width() // 2, 160))

        a = MID.render("Enter: Start", True, GRAY)
        b = MID.render("H: Hall of Fame", True, GRAY)
        c = MID.render("Esc: Quit", True, GRAY)
        surf.blit(a, (WIDTH // 2 - a.get_width() // 2, 300))
        surf.blit(b, (WIDTH // 2 - b.get_width() // 2, 350))
        surf.blit(c, (WIDTH // 2 - c.get_width() // 2, 400))

        help1 = SMALL.render("In game: Space shoot, 1/2/3 equip slot items", True, GRAY)
        surf.blit(help1, (WIDTH // 2 - help1.get_width() // 2, 500))

    def draw_hof(self, surf):
        surf.fill(BLACK)
        draw_starfield(surf, self.stars, speed=1.6)

        t = MID.render("HALL OF FAME (Top 10)", True, WHITE)
        surf.blit(t, (WIDTH // 2 - t.get_width() // 2, 90))

        y = 150
        if not self.top_scores:
            n = MID.render("No scores yet.", True, GRAY)
            surf.blit(n, (WIDTH // 2 - n.get_width() // 2, y))
        else:
            for i, e in enumerate(self.top_scores, start=1):
                line = SMALL.render(
                    f"{i:02d}. {e.get('score', 0)}  wave {e.get('wave', 0)}  {e.get('at', '')}  {e.get('build', '')}",
                    True,
                    GRAY,
                )
                surf.blit(line, (24, y))
                y += 20
                if y > HEIGHT - 80:
                    break

        back = MID.render("Esc: Back", True, GRAY)
        surf.blit(back, (WIDTH // 2 - back.get_width() // 2, HEIGHT - 70))

    def draw_gameover(self, surf):
        surf.fill(BLACK)
        draw_starfield(surf, self.stars, speed=2.0)

        t1 = BIG.render("GAME OVER", True, WHITE)
        surf.blit(t1, (WIDTH // 2 - t1.get_width() // 2, 170))

        t2 = MID.render(f"Score: {self.score}", True, WHITE)
        surf.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 235))

        t3 = SMALL.render(f"Wave: {self.wave} | Build: {self.player.current_build_str()}", True, GRAY)
        surf.blit(t3, (WIDTH // 2 - t3.get_width() // 2, 270))

        t4 = MID.render("Enter: Menu   R: Restart", True, GRAY)
        surf.blit(t4, (WIDTH // 2 - t4.get_width() // 2, 330))

        title = MID.render("Top Scores:", True, WHITE)
        surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 420))
        y = 465
        for i, e in enumerate(self.top_scores[:5], start=1):
            line = FONT.render(f"{i}. {e.get('score', 0)} (wave {e.get('wave', 0)})", True, GRAY)
            surf.blit(line, (WIDTH // 2 - line.get_width() // 2, y))
            y += 26

    def draw(self, surf):
        if self.state == State.MENU:
            self.draw_menu(surf)
        elif self.state == State.PLAY:
            self.draw_play(surf)
        elif self.state == State.HOF:
            self.draw_hof(surf)
        elif self.state == State.GAMEOVER:
            self.draw_gameover(surf)


def main():
    game = Game()
    running = True

    while running:
        dt_ms = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if game.state == State.MENU:
                    if event.key == pygame.K_RETURN:
                        game.reset_run()
                        game.state = State.PLAY
                    elif event.key == pygame.K_h:
                        game.top_scores = load_scores()
                        game.state = State.HOF
                    elif event.key == pygame.K_ESCAPE:
                        running = False

                elif game.state == State.HOF:
                    if event.key == pygame.K_ESCAPE:
                        game.state = State.MENU

                elif game.state == State.GAMEOVER:
                    if event.key == pygame.K_RETURN:
                        game.state = State.MENU
                    elif event.key == pygame.K_r:
                        game.reset_run()
                        game.state = State.PLAY
                    elif event.key == pygame.K_ESCAPE:
                        running = False

                elif game.state == State.PLAY:
                    if event.key == pygame.K_ESCAPE:
                        game.state = State.MENU

        keys = pygame.key.get_pressed()

        if game.state == State.PLAY:
            game.update_play(dt_ms, keys)

        game.draw(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
