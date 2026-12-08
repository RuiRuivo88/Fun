import pygame
import random
import math
import os

pygame.init()

# ---------- FENÊTRE ----------
WIDTH, HEIGHT = 400, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Motor Mania - Python Edition")
clock = pygame.time.Clock()
FPS = 60

# ---------- COULEURS ----------
WHITE = (255, 255, 255)
GRAY = (60, 60, 60)
DARK_GRAY = (30, 30, 30)
GRASS = (34, 95, 45)
BUSH = (24, 70, 32)
BLUE = (50, 120, 255)
RED = (220, 60, 60)
ORANGE = (255, 120, 0)
PURPLE = (200, 0, 200)
GREEN = (40, 190, 90)
SILVER = (200, 200, 210)
BLACK = (0, 0, 0)
YELLOW = (255, 200, 0)
SKID = (22, 22, 22)
SMOKE = (200, 200, 200)

TRAFFIC_COLORS = [RED, ORANGE, PURPLE, GREEN, SILVER]

# ---------- ROUTE ----------
ROAD_LEFT, ROAD_RIGHT = 80, WIDTH - 80
LANES = [120, 200, 280]            # centre de chaque voie
CAR_W, CAR_H = 40, 70
PLAYER_Y = HEIGHT - 110            # centre vertical du joueur

# ---------- RÉGLAGES ----------
START_SPEED = 420        # vitesse de départ (px/s)
MAX_SPEED = 1100         # vitesse max (px/s)
SPEED_GAIN = 12          # px/s gagnés chaque seconde

STEER_RESPONSE = 7.0     # rapidité avec laquelle le volant suit les touches
LAT_SPEED_BASE = 300     # vitesse latérale max = base + vitesse * 0.2
GRIP_LOW_SPEED = 10.0    # adhérence à basse vitesse (voiture "collée")
GRIP_HIGH_SPEED = 3.2    # adhérence à haute vitesse (=> plus de glisse)
HANDBRAKE_GRIP = 1.4     # adhérence au frein à main (gros dérapage)
MAX_TILT = 14            # inclinaison due au déplacement latéral (degrés)
DRIFT_TILT = 30          # inclinaison supplémentaire due à la glisse (degrés)
DRIFT_THRESHOLD = 0.32   # seuil de glisse pour considérer qu'on dérape

# Accélérateur / frein
THROTTLE_RATIO = 1.35    # en accélérant : jusqu'à 135% de la vitesse de croisière
ACCEL_RATE = 260         # px/s² gagnés en accélérant
BRAKE_RATE = 500         # px/s² perdus en freinant (on peut aller jusqu'à l'arrêt)
FULL_GRIP_SPEED = 250    # en dessous, la voiture tourne de moins en moins (0 à l'arrêt)
COAST_RATE = 200         # retour progressif vers la vitesse de croisière

# Trafic : comportement des voitures NPC (nom, probabilité)
NPC_BEHAVIORS = [("normal", 40), ("changer", 25), ("braker", 18), ("speeder", 17)]
NPC_LANE_CHANGE_SPEED = 120   # px/s
NPC_ACCEL = 250               # px/s²
NPC_BRAKE = 600               # px/s²

# Météo : chaque météo change l'adhérence ("grip" multiplie l'adhérence normale)
WEATHERS = {
    "clear": {"label": "BEAU TEMPS", "msg": "LE SOLEIL REVIENT", "grip": 1.0, "color": (255, 220, 120), "wind": 0},
    "rain":  {"label": "PLUIE",      "msg": "PLUIE : route glissante !", "grip": 0.7, "color": (120, 170, 255), "wind": 70},
    "snow":  {"label": "NEIGE",      "msg": "NEIGE : ça glisse !", "grip": 0.5, "color": (230, 240, 255), "wind": 90},
    "fog":   {"label": "BROUILLARD", "msg": "BROUILLARD !", "grip": 0.9, "color": (210, 210, 210), "wind": 0},
    "night": {"label": "NUIT",       "msg": "LA NUIT TOMBE...", "grip": 1.0, "color": (160, 150, 255), "wind": 0},
    "wind":  {"label": "VENT",       "msg": "VENT LATÉRAL : tiens bon !", "grip": 1.0, "color": (170, 235, 200), "wind": 150},
}
FIRST_WEATHER_DELAY = 15        # secondes de beau temps au début
WEATHER_DURATION = (20, 30)     # durée d'une météo (secondes)
CLEAR_DURATION = (10, 18)       # durée du beau temps entre deux météos
WEATHER_FADE = 3.0              # durée de la transition
# Vent : "wind" dans WEATHERS = poussée latérale moyenne (px/s). Les rafales s'y ajoutent.
GUST_CHANCE = 0.35              # probabilité de rafale par seconde
GUST_STRENGTH = 0.9             # une rafale ajoute jusqu'à 90% de la poussée de base

# Power-ups
POWERUPS = {
    "nitro":  {"label": "NITRO",    "letter": "N",  "color": (0, 200, 255),   "duration": 3.0,
               "desc": "Turbo 3 s : tu écrases le trafic"},
    "shield": {"label": "BOUCLIER", "letter": "B",  "color": (80, 255, 120),  "duration": 12.0,
               "desc": "Encaisse un choc (12 s)"},
    "slowmo": {"label": "RALENTI",  "letter": "R",  "color": (190, 110, 255), "duration": 5.0,
               "desc": "Le temps ralentit 5 s"},
    "double": {"label": "SCORE x2", "letter": "x2", "color": (255, 210, 0),   "duration": 8.0,
               "desc": "Points doublés 8 s"},
}
POWERUP_WEIGHTS = {"nitro": 30, "shield": 30, "slowmo": 20, "double": 20}

# ---------- MODE COURSE ----------
# Traverser les 5 étapes avant la fin du chrono. Chaque étape a sa météo et une mission bonus.
STAGES = [
    {"name": "Départ",              "length": 1200, "weather": "clear", "mission": ("overtake", 10)},
    {"name": "Côte venteuse",       "length": 1500, "weather": "wind",  "mission": ("nocrash", 1)},
    {"name": "Forêt sous la pluie", "length": 1800, "weather": "rain",  "mission": ("powerups", 2)},
    {"name": "Col enneigé",         "length": 2100, "weather": "snow",  "mission": ("drift", 300)},
    {"name": "Ville de nuit",       "length": 2500, "weather": "night", "mission": ("overtake", 25)},
]
START_TIME = 40.0               # secondes au départ
CHECKPOINT_TIME = [28, 28, 32, 36]   # secondes gagnées à chaque checkpoint
LIVES = 3
MISSION_BONUS = 1000            # points par mission réussie
TIME_BONUS = 100                # points par seconde restante à l'arrivée
PX_PER_METER = 14.4             # cohérent avec l'affichage en km/h

MENU_ITEMS = ["COURSE", "MODE LIBRE", "AIDE", "QUITTER"]
RECORD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "motor_mania_record.txt")

# ---------- POLICES ----------
font = pygame.font.SysFont(None, 36)
small_font = pygame.font.SysFont(None, 26)
tiny_font = pygame.font.SysFont(None, 22)
big_font = pygame.font.SysFont(None, 64)
title_font = pygame.font.SysFont(None, 62)


# ---------- OUTILS ----------
def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def load_records():
    records = {"race": 0, "free": 0}
    try:
        with open(RECORD_FILE) as f:
            for item in f.read().split():
                if "=" in item:
                    key, value = item.split("=", 1)
                    if key in records:
                        records[key] = int(value)
                else:
                    records["free"] = int(item)      # ancien format (un seul nombre)
    except (OSError, ValueError):
        pass
    return records


def save_records(records):
    try:
        with open(RECORD_FILE, "w") as f:
            f.write(f"race={records['race']}\nfree={records['free']}\n")
    except OSError:
        pass


# ---------- DESSIN VOITURE ----------
def draw_car(surface, rect, color):
    pygame.draw.rect(surface, (20, 20, 20), rect.move(3, 3), border_radius=10)
    pygame.draw.rect(surface, color, rect, border_radius=10)

    # Pare-brise
    pygame.draw.rect(surface, (180, 220, 255),
                     (rect.x + 6, rect.y + 12, rect.width - 12, rect.height // 2),
                     border_radius=6)
    # Arrière
    pygame.draw.rect(surface,
                     (max(color[0] - 20, 0), max(color[1] - 20, 0), max(color[2] - 20, 0)),
                     (rect.x + 5, rect.y + rect.height - 20, rect.width - 10, 15),
                     border_radius=6)
    # Phares / feux arrière
    pygame.draw.rect(surface, (255, 250, 200), (rect.x + 5, rect.y + 2, 8, 4), border_radius=2)
    pygame.draw.rect(surface, (255, 250, 200), (rect.right - 13, rect.y + 2, 8, 4), border_radius=2)
    pygame.draw.rect(surface, (150, 20, 20), (rect.x + 5, rect.bottom - 5, 8, 3), border_radius=1)
    pygame.draw.rect(surface, (150, 20, 20), (rect.right - 13, rect.bottom - 5, 8, 3), border_radius=1)

    # Roues
    pygame.draw.rect(surface, BLACK, (rect.x - 4, rect.y + 10, 6, 14))
    pygame.draw.rect(surface, BLACK, (rect.x - 4, rect.y + rect.height - 24, 6, 14))
    pygame.draw.rect(surface, BLACK, (rect.x + rect.width - 2, rect.y + 10, 6, 14))
    pygame.draw.rect(surface, BLACK, (rect.x + rect.width - 2, rect.y + rect.height - 24, 6, 14))


def make_car_surface(color):
    """Pré-dessine une voiture sur une surface transparente (pour pouvoir la faire pivoter)."""
    pad = 8
    surf = pygame.Surface((CAR_W + pad * 2, CAR_H + pad * 2), pygame.SRCALPHA)
    draw_car(surf, pygame.Rect(pad, pad, CAR_W, CAR_H), color)
    return surf.convert_alpha()


def make_powerup_icon(info, size=40):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = info["color"]
    h = size // 2
    pygame.draw.circle(surf, (*c, 70), (h, h), h)
    pygame.draw.circle(surf, c, (h, h), int(h * 0.7))
    pygame.draw.circle(surf, WHITE, (h, h), int(h * 0.7), 2)
    fnt = small_font if size >= 32 else tiny_font
    txt = fnt.render(info["letter"], True, BLACK)
    surf.blit(txt, txt.get_rect(center=(h, h + 1)))
    return surf.convert_alpha()


def make_hitbox_surface():
    """Silhouette exacte d'une voiture (carrosserie + roues, sans l'ombre) pour les collisions."""
    pad = 8
    surf = pygame.Surface((CAR_W + pad * 2, CAR_H + pad * 2), pygame.SRCALPHA)
    rect = pygame.Rect(pad, pad, CAR_W, CAR_H)
    pygame.draw.rect(surf, WHITE, rect, border_radius=10)
    for wx in (rect.x - 4, rect.right - 2):
        for wy in (rect.y + 10, rect.bottom - 24):
            pygame.draw.rect(surf, WHITE, (wx, wy, 6, 14))
    return surf


PLAYER_SURF = make_car_surface(BLUE)
HITBOX_SURF = make_hitbox_surface()
HITBOX_MASK = pygame.mask.from_surface(HITBOX_SURF)
TRAFFIC_SURFS = {c: make_car_surface(c) for c in TRAFFIC_COLORS}
PU_ICONS = {k: make_powerup_icon(v) for k, v in POWERUPS.items()}
HUD_ICONS = {k: make_powerup_icon(v, 26) for k, v in POWERUPS.items()}


# ---------- INIT GAME ----------
def new_stage_stats():
    return {"overtake": 0, "powerups": 0, "drift": 0, "crashes": 0}


def init_game(state="play", mode="race"):
    g = {
        "state": state,               # menu / play / pause / crash / over / win
        "mode": mode,                 # race (course) / free (mode libre)
        "lives": LIVES if mode == "race" else 1,
        "stage": 0,
        "stage_m": 0.0,               # mètres parcourus dans l'étape
        "time_left": START_TIME,
        "total_time": 0.0,
        "time_flash": 0.0,
        "stage_stats": new_stage_stats(),
        "mission_done": False,
        "stars": [],                  # une entrée par étape terminée (True = mission réussie)
        "stage_intro": 0.0,
        "old_line": None,             # ligne de checkpoint qu'on vient de franchir
        "end_reason": "",
        "win_bonus": 0,
        "weather_next": None,
        "time": 0.0,
        "menu_index": 0,
        "show_help": 0,               # 0 = menu, 1 = but du jeu, 2 = commandes
        "player": {
            "x": float(LANES[1]),     # position horizontale (centre)
            "vx": 0.0,                # vitesse latérale
            "steer": 0.0,             # volant lissé (-1..1)
            "angle": 0.0,             # angle de la carrosserie (degrés)
            "slip": 0.0,              # quantité de glisse
            "spin": 0.0,
            "throttle": False,
            "braking": False,
            "drifting": False,
            "last_wheels": None,
        },
        "cruise": float(START_SPEED),  # vitesse de croisière (augmente avec le temps)
        "speed": float(START_SPEED),   # vitesse réelle
        "obstacles": [],
        "powerups": [],
        "particles": [],
        "skids": [],
        "spawn_timer": 0.8,
        "pu_timer": random.uniform(4, 7),
        "effects": {},                 # power-ups actifs : nom -> temps restant
        "invuln": 0.0,                 # invincibilité après un bouclier cassé
        "time_scale": 1.0,             # < 1 pendant le ralenti
        "distance": 0.0,
        "bonus": 0,
        "drift_points": 0.0,
        "drift_grace": 0.0,
        "popup": None,                 # (texte, temps restant, couleur)
        "road_offset": 0.0,
        "shake": 0.0,
        "crash_timer": 0.0,
        "recorded": False,
        "weather": "clear",
        "weather_k": 0.0,              # intensité de la météo (0..1)
        "weather_phase": "hold",       # in / hold / out
        "weather_timer": FIRST_WEATHER_DELAY,
        "wparticles": [],              # gouttes / flocons
        "lightning": 0.0,
        "wind": 0.0,                   # poussée latérale actuelle (px/s, + = vers la droite)
        "wind_dir": random.choice([-1, 1]),
        "gust": 0.0,                   # temps restant de la rafale
        "gust_len": 1.0,
        "gust_power": 0.0,
        "new_record": False,
    }
    if mode == "race" and state == "play":
        g["weather"] = STAGES[0]["weather"]
        g["weather_timer"] = 1e9
        g["stage_intro"] = 3.5
    return g


def init_menu():
    """Le menu affiche une météo au hasard en fond."""
    g = init_game("menu")
    g["weather"] = random.choice([w for w in WEATHERS if w != "clear"])
    g["weather_k"] = 1.0
    g["weather_timer"] = 10.0
    g["show_help"] = 0
    return g


def get_score(g):
    return int(g["distance"]) + g["bonus"]


def multiplier(g):
    return 2 if "double" in g["effects"] else 1


def speed_ratio(g):
    return clamp((g["speed"] - START_SPEED) / (MAX_SPEED - START_SPEED), 0, 1)


def popup(g, text, color=YELLOW, duration=1.2):
    g["popup"] = (text, duration, color, duration)


# ---------- PARTICULES ----------
def add_particle(g, x, y, vx, vy, life, size, grow, color, alpha=200):
    if len(g["particles"]) > 600:
        return
    g["particles"].append({"x": x, "y": y, "vx": vx, "vy": vy, "life": life, "max": life,
                           "size": size, "grow": grow, "color": color, "alpha": alpha})


def explode(g, x, y, amount=60):
    for _ in range(amount):
        a = random.uniform(0, math.tau)
        s = random.uniform(60, 380)
        color = random.choice([ORANGE, YELLOW, RED, SMOKE])
        add_particle(g, x, y, math.cos(a) * s, math.sin(a) * s,
                     random.uniform(0.4, 1.1), random.uniform(3, 7), 10, color, 230)


def burst(g, x, y, color):
    for _ in range(25):
        a = random.uniform(0, math.tau)
        s = random.uniform(80, 260)
        add_particle(g, x, y, math.cos(a) * s, math.sin(a) * s,
                     random.uniform(0.3, 0.6), 4, -3, color, 255)


def sparks(g, x, y, direction):
    for _ in range(10):
        add_particle(g, x, y + random.uniform(-25, 25),
                     direction * random.uniform(60, 220), random.uniform(-80, 200),
                     random.uniform(0.15, 0.35), 2, 0, YELLOW, 255)


# ---------- JOUEUR ----------
def rotate_offset(p, ox, oy):
    """Position écran d'un point de la voiture du joueur (décalage depuis le centre)."""
    a = math.radians(p["angle"])
    ca, sa = math.cos(a), math.sin(a)
    return p["x"] + ox * ca - oy * sa, PLAYER_Y + ox * sa + oy * ca


def wheel_positions(p):
    oy = CAR_H / 2 - 14
    return [rotate_offset(p, ox, oy) for ox in (-CAR_W / 2 + 1, CAR_W / 2 - 1)]


def update_player(g, dt, keys):
    p = g["player"]

    steer_in = 0
    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        steer_in -= 1
    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
        steer_in += 1
    handbrake = keys[pygame.K_SPACE]

    # Volant progressif (plus de saut de voie brutal)
    p["steer"] += (steer_in - p["steer"]) * min(1, STEER_RESPONSE * dt)

    # Physique latérale : la voiture "veut" aller à target_vx,
    # mais l'adhérence limite la vitesse à laquelle elle y arrive -> glisse
    max_lat = LAT_SPEED_BASE + g["speed"] * 0.2
    rolling = clamp(g["speed"] / FULL_GRIP_SPEED, 0, 1)   # à l'arrêt, on ne peut plus tourner
    # Le vent pousse la voiture sur le côté : il faut contre-braquer, et tourner face au vent est plus dur
    target_vx = (p["steer"] * max_lat + g["wind"]) * rolling
    grip = lerp(GRIP_LOW_SPEED, GRIP_HIGH_SPEED, speed_ratio(g))
    if p["braking"]:
        grip *= 0.8                     # freiner en tournant fait plus glisser
    if handbrake:
        grip = HANDBRAKE_GRIP
        if g["speed"] > g["cruise"] * 0.6:
            g["speed"] = max(g["cruise"] * 0.6, g["speed"] - 260 * dt)
    grip *= weather_grip(g)             # pluie / neige : moins d'adhérence
    p["vx"] += (target_vx - p["vx"]) * min(1, grip * dt)
    p["x"] += p["vx"] * dt

    # Angle : on s'oriente vers où on va + l'arrière décroche quand ça glisse
    p["slip"] = clamp((target_vx - p["vx"]) / max_lat, -1.5, 1.5)
    angle_target = p["vx"] / max_lat * MAX_TILT + p["slip"] * DRIFT_TILT
    p["angle"] += (angle_target - p["angle"]) * min(1, 12 * dt)

    p["drifting"] = g["speed"] > 120 and (
        abs(p["slip"]) > DRIFT_THRESHOLD and abs(p["vx"]) > 50 or (handbrake and abs(p["vx"]) > 80))

    # Rebord de la route : rebond + étincelles + perte de vitesse
    left_lim = ROAD_LEFT + CAR_W / 2 + 2
    right_lim = ROAD_RIGHT - CAR_W / 2 - 2
    if p["x"] < left_lim:
        p["x"] = left_lim
        if p["vx"] < -120:
            sparks(g, left_lim - CAR_W / 2, PLAYER_Y, 1)
            g["speed"] = max(min(g["speed"], g["cruise"] * 0.6), g["speed"] * 0.88)
            g["shake"] = max(g["shake"], 4)
            p["vx"] = abs(p["vx"]) * 0.35
        else:
            if p["vx"] < -20 and random.random() < 0.3:     # frottement (ex. poussé par le vent)
                sparks(g, left_lim - CAR_W / 2, PLAYER_Y, 1)
                g["speed"] = max(min(g["speed"], g["cruise"] * 0.6), g["speed"] - 60 * dt)
            p["vx"] = max(p["vx"], 0.0)
    elif p["x"] > right_lim:
        p["x"] = right_lim
        if p["vx"] > 120:
            sparks(g, right_lim + CAR_W / 2, PLAYER_Y, -1)
            g["speed"] = max(min(g["speed"], g["cruise"] * 0.6), g["speed"] * 0.88)
            g["shake"] = max(g["shake"], 4)
            p["vx"] = -abs(p["vx"]) * 0.35
        else:
            if p["vx"] > 20 and random.random() < 0.3:
                sparks(g, right_lim + CAR_W / 2, PLAYER_Y, -1)
                g["speed"] = max(min(g["speed"], g["cruise"] * 0.6), g["speed"] - 60 * dt)
            p["vx"] = min(p["vx"], 0.0)

    # Traces de pneus + fumée pendant le dérapage
    wheels = wheel_positions(p)
    if p["drifting"] and p["last_wheels"]:
        for (x1, y1), (x2, y2) in zip(p["last_wheels"], wheels):
            g["skids"].append([x1, y1, x2, y2])
            if random.random() < 0.6:
                add_particle(g, x2, y2, random.uniform(-40, 40), g["speed"] * 0.55,
                             random.uniform(0.4, 0.7), 4, 12, SMOKE, 110)
    p["last_wheels"] = wheels if p["drifting"] else None

    # Points de drift : cumulés pendant la glisse, encaissés à la fin
    if p["drifting"]:
        g["drift_points"] += g["speed"] * dt * 0.08 * (1 + abs(p["slip"]))
        g["drift_grace"] = 0.25
    elif g["drift_points"] > 0:
        g["drift_grace"] -= dt
        if g["drift_grace"] <= 0:
            pts = int(g["drift_points"]) * multiplier(g)
            if pts >= 5:
                g["bonus"] += pts
                g["stage_stats"]["drift"] += pts
                popup(g, f"DRIFT +{pts}")
            g["drift_points"] = 0


# ---------- MÉTÉO ----------
def weather_grip(g):
    return lerp(1.0, WEATHERS[g["weather"]]["grip"], g["weather_k"])


def weather_locked(g):
    """En course, la météo est imposée par l'étape (pas de changement au hasard)."""
    return g["mode"] == "race" and g["state"] != "menu"


def force_weather(g, weather):
    if g["weather"] == weather:
        return
    if g["weather"] == "clear" or g["weather_k"] <= 0:
        g["weather"] = weather
        g["weather_phase"] = "in"
        g["weather_k"] = 0.0
        g["wind_dir"] = random.choice([-1, 1])
    else:
        g["weather_phase"] = "out"            # la météo actuelle s'en va, puis la nouvelle arrive
        g["weather_next"] = weather


def update_weather(g, dt, wdt):
    phase = g["weather_phase"]
    if phase == "in":
        g["weather_k"] = min(1.0, g["weather_k"] + dt / WEATHER_FADE)
        if g["weather_k"] >= 1:
            g["weather_phase"] = "hold"
            g["weather_timer"] = 1e9 if weather_locked(g) else random.uniform(*WEATHER_DURATION)
    elif phase == "out":
        g["weather_k"] = max(0.0, g["weather_k"] - dt / WEATHER_FADE)
        if g["weather_k"] <= 0 and g["weather_next"]:
            nxt, g["weather_next"] = g["weather_next"], None
            g["weather"] = nxt
            g["wind_dir"] = random.choice([-1, 1])
            g["weather_phase"] = "in" if nxt != "clear" else "hold"
            g["weather_timer"] = 1e9
        elif g["weather_k"] <= 0:
            g["weather"] = "clear"
            g["weather_phase"] = "hold"
            g["weather_timer"] = random.uniform(*CLEAR_DURATION)
            if g["state"] == "play":
                popup(g, WEATHERS["clear"]["msg"], WEATHERS["clear"]["color"])
    else:
        g["weather_timer"] -= dt
        if g["weather_timer"] <= 0:
            if g["weather"] == "clear":
                g["weather"] = random.choice([w for w in WEATHERS if w != "clear"])
                g["wind_dir"] = random.choice([-1, 1])
                g["weather_phase"] = "in"
                g["weather_k"] = 0.0
                if g["state"] == "play":
                    info = WEATHERS[g["weather"]]
                    popup(g, info["msg"], info["color"])
            else:
                g["weather_phase"] = "out"

    w, k = g["weather"], g["weather_k"]

    # Éclairs pendant la pluie
    g["lightning"] = max(0.0, g["lightning"] - dt)
    if w == "rain" and k > 0.7 and random.random() < 0.12 * dt:
        g["lightning"] = 0.18
        g["shake"] = max(g["shake"], 2)

    # Vent : souffle de base qui ondule + rafales soudaines
    base = WEATHERS[w].get("wind", 0) * k
    g["gust"] = max(0.0, g["gust"] - dt)
    if base > 0 and g["gust"] <= 0 and random.random() < GUST_CHANCE * dt:
        g["gust_len"] = g["gust"] = random.uniform(0.8, 1.6)
        g["gust_power"] = random.uniform(0.6, 1.0)
    gust = 0.0
    if g["gust"] > 0:
        gust = base * GUST_STRENGTH * g["gust_power"] * math.sin(math.pi * g["gust"] / g["gust_len"])
    swell = 0.65 + 0.35 * math.sin(g["time"] * 0.9)
    target_wind = g["wind_dir"] * (base * swell + gust)
    g["wind"] += (target_wind - g["wind"]) * min(1, 3 * dt)
    wind = g["wind"]

    # Gouttes / flocons / traînées de vent / feuilles (coordonnées écran)
    parts = g["wparticles"]
    for d in parts:
        d["x"] += d["vx"] * wdt
        d["y"] += d["vy"] * wdt
        d["life"] -= wdt
        if d["kind"] == "snow":
            d["x"] += (math.sin(g["time"] * 2 + d["phase"]) * 30 + wind * 1.5) * wdt
    parts[:] = [d for d in parts if d["life"] > 0 and d["y"] < HEIGHT + 30 and -150 < d["x"] < WIDTH + 150]

    counts = {}
    for d in parts:
        counts[d["kind"]] = counts.get(d["kind"], 0) + 1
    spd = g["speed"]

    def spawn(kind, wanted, per_frame, make):
        for _ in range(min(per_frame, wanted - counts.get(kind, 0))):
            parts.append(make())

    if w == "rain":
        # Vue de dessus : les gouttes apparaissent partout et filent (penchées par le vent)
        spawn("rain", int(140 * k), 10, lambda: {
            "kind": "rain", "x": random.uniform(-60, WIDTH + 60), "y": random.uniform(-20, HEIGHT),
            "vx": -60.0 + wind * 3, "vy": 700 + spd * 0.4, "len": random.uniform(12, 22),
            "life": random.uniform(0.15, 0.35), "phase": 0.0})
    elif w == "snow":
        spawn("snow", int(110 * k), 4, lambda: {
            "kind": "snow", "x": random.uniform(-100, WIDTH + 100), "y": random.uniform(-40, -5),
            "vx": random.uniform(-20, 20), "vy": random.uniform(70, 130) + spd * 0.4,
            "r": random.uniform(1.5, 3.2), "life": 99.0, "phase": random.uniform(0, math.tau)})
    if abs(wind) > 25:
        spawn("streak", int(min(1.0, abs(wind) / 150) * 24), 2, lambda: {
            "kind": "streak", "x": random.uniform(-80, WIDTH + 80), "y": random.uniform(-40, HEIGHT),
            "vx": wind * 6, "vy": spd * 0.5, "len": random.uniform(30, 70),
            "life": random.uniform(0.3, 0.6), "phase": 0.0})
    if w == "wind":
        spawn("leaf", int(25 * k), 1, lambda: {
            "kind": "leaf", "x": -20.0 if wind > 0 else WIDTH + 20.0, "y": random.uniform(-40, HEIGHT - 100),
            "vx": wind * 4 + random.uniform(-30, 30), "vy": spd * 0.7 + random.uniform(-40, 40),
            "life": 4.0, "phase": random.uniform(0, math.tau),
            "color": random.choice([(170, 110, 40), (200, 140, 50), (110, 150, 50), (150, 80, 30)])})


def spray(g, x, y, chance):
    """Gerbe d'eau (pluie) ou de neige soulevée par les roues."""
    w, k = g["weather"], g["weather_k"]
    if w not in ("rain", "snow") or k < 0.2 or random.random() > chance * k:
        return
    color = (190, 200, 220) if w == "rain" else (240, 244, 250)
    add_particle(g, x, y, random.uniform(-30, 30), g["speed"] * 0.7,
                 random.uniform(0.2, 0.35), 2, 7, color, 100)


# ---------- TRAFIC (NPC) ----------
def lanes_of(o):
    return {o["lane"], o["target_lane"]}


def spawn_npc(g, from_behind=False):
    # On ne bloque jamais les 3 voies en même temps près du bord d'apparition
    busy = set()
    for o in g["obstacles"]:
        if (o["y"] > HEIGHT - 100) if from_behind else (o["y"] < 300):
            busy |= lanes_of(o)
    if len(busy) >= 2:
        return
    lane = random.choice([i for i in range(len(LANES)) if i not in busy])
    behavior = random.choices([b for b, _ in NPC_BEHAVIORS], [w for _, w in NPC_BEHAVIORS])[0]
    ratio = random.uniform(0.35, 0.55)       # vitesse propre = ratio * vitesse de croisière
    offset = random.uniform(-5, 5)
    g["obstacles"].append({
        "lane": lane, "target_lane": lane, "pending": lane, "offset": offset,
        "x": LANES[lane] + offset, "y": HEIGHT + 200.0 if from_behind else -CAR_H - 10.0,   # par derrière : hors écran, assez loin pour freiner
        "speed": g["cruise"] * ratio, "base_ratio": ratio, "ratio": ratio,
        "color": random.choice(TRAFFIC_COLORS),   # couleur fixe (plus de clignotement)
        "behavior": behavior,
        "timer": random.uniform(0.5, 1.8),        # prochaine décision
        "event": 0.0,                             # durée restante d'un freinage / d'une accélération
        "blink": 0.0, "blink_dir": 0,             # clignotant avant changement de voie
        "braking": False, "angle": 0.0,
        "passed": from_behind,                    # déjà derrière le joueur ?
    })


def lane_change_ok(g, o, lane):
    for other in g["obstacles"]:
        if other is not o and lane in lanes_of(other) and abs(other["y"] - o["y"]) < CAR_H + 60:
            return False
    # Toujours laisser au moins une voie libre autour de cette voiture
    near = {lane}
    for other in g["obstacles"]:
        if other is not o and abs(other["y"] - o["y"]) < 260:
            near |= lanes_of(other)
    return len(near) < len(LANES)


def find_leader(g, o):
    """Voiture juste devant (plus haut à l'écran) qui gêne celle-ci."""
    leader = None
    for other in g["obstacles"]:
        if other is o or other["y"] >= o["y"]:
            continue
        if abs(other["x"] - o["x"]) < CAR_W + 12 and (leader is None or other["y"] > leader["y"]):
            leader = other
    return leader


def update_npcs(g, dt):
    cruise = g["cruise"]
    for o in g["obstacles"]:
        # Fin d'un coup de frein / d'accélération
        if o["event"] > 0:
            o["event"] -= dt
            if o["event"] <= 0:
                o["ratio"] = o["base_ratio"]

        # Décisions
        o["timer"] -= dt
        if o["timer"] <= 0:
            o["timer"] = random.uniform(1.5, 3.0)
            b = o["behavior"]
            if b == "changer" and o["lane"] == o["target_lane"] and o["blink"] <= 0 \
                    and 30 < o["y"] < PLAYER_Y - 220:
                options = [l for l in (o["lane"] - 1, o["lane"] + 1)
                           if 0 <= l < len(LANES) and lane_change_ok(g, o, l)]
                if options:
                    o["pending"] = random.choice(options)
                    o["blink_dir"] = 1 if o["pending"] > o["lane"] else -1
                    o["blink"] = 0.8                      # clignote avant de tourner
            elif b == "braker" and o["event"] <= 0 and 0 < o["y"] < PLAYER_Y - 200:
                o["ratio"] = 0.08                         # pile !
                o["event"] = random.uniform(0.8, 1.4)
            elif b == "speeder" and o["event"] <= 0:
                o["ratio"] = min(0.85, o["base_ratio"] + 0.3)   # accélère
                o["event"] = random.uniform(1.2, 2.0)

        # Clignotant terminé -> changement de voie (si c'est toujours possible)
        if o["blink"] > 0:
            o["blink"] -= dt
            if o["blink"] <= 0 and lane_change_ok(g, o, o["pending"]):
                o["target_lane"] = o["pending"]

        # Déplacement latéral fluide vers la voie visée
        tx = LANES[o["target_lane"]] + o["offset"]
        dx = tx - o["x"]
        step = NPC_LANE_CHANGE_SPEED * dt
        if abs(dx) <= step:
            o["x"] = tx
            o["lane"] = o["target_lane"]
        else:
            o["x"] += math.copysign(step, dx)
        target_angle = math.copysign(min(10, abs(dx) * 0.4), dx) if abs(dx) > 1 else 0
        o["angle"] += (target_angle - o["angle"]) * min(1, 10 * dt)

        # Vitesse : suit sa consigne, mais freine derrière une voiture plus lente
        target = cruise * o["ratio"]
        leader = find_leader(g, o)
        if leader:
            gap = o["y"] - (leader["y"] + CAR_H)
            # Distance de sécurité qui grandit avec l'écart de vitesse (distance de freinage)
            rel = max(0.0, o["speed"] - leader["speed"])
            safe = 40 + rel * rel / (1.6 * NPC_BRAKE)
            if gap < safe:
                target = min(target, leader["speed"] - (safe - gap) * 2)
            if gap < 15:
                o["speed"] = min(o["speed"], leader["speed"])   # freinage d'urgence
        p = g["player"]
        if g["state"] == "play" and o["y"] > PLAYER_Y - CAR_H / 2 and abs(o["x"] - p["x"]) < CAR_W + 12:
            gap = o["y"] - (PLAYER_Y + CAR_H / 2)
            if gap < 240:
                target = min(target, g["speed"] - (240 - gap) * 4)
                # Bloqué derrière le joueur : clignotant puis dépassement par une voie libre
                if o["lane"] == o["target_lane"] and o["blink"] <= 0:
                    options = [l for l in (o["lane"] - 1, o["lane"] + 1)
                               if 0 <= l < len(LANES) and abs(LANES[l] - p["x"]) > CAR_W + 12
                               and lane_change_ok(g, o, l)]
                    if options:
                        o["pending"] = random.choice(options)
                        o["blink_dir"] = 1 if o["pending"] > o["lane"] else -1
                        o["blink"] = 0.5
        target = max(0.0, target)
        o["braking"] = target < o["speed"] - 10 or (o["behavior"] == "braker" and o["event"] > 0)
        rate = NPC_BRAKE if target < o["speed"] else NPC_ACCEL
        o["speed"] += clamp(target - o["speed"], -rate * dt, rate * dt)

        # À l'écran, elle descend de (notre vitesse - sa vitesse)
        o["y"] += (g["speed"] - o["speed"]) * dt
        if leader and o["y"] < leader["y"] + CAR_H + 2:      # jamais l'une dans l'autre
            o["y"] = leader["y"] + CAR_H + 2

        # Dépassements (pour les missions) : la voiture passe derrière le joueur
        if o["y"] + CAR_H < PLAYER_Y - CAR_H / 2:
            o["passed"] = False
        elif not o["passed"] and o["y"] > PLAYER_Y + CAR_H / 2:
            o["passed"] = True
            if g["state"] == "play":
                g["stage_stats"]["overtake"] += 1

    g["obstacles"] = [o for o in g["obstacles"] if -400 < o["y"] < HEIGHT + 220]


def car_mask(center, angle):
    """Masque de collision au pixel près, tourné comme l'image affichée."""
    if abs(angle) > 0.5:
        surf = pygame.transform.rotozoom(HITBOX_SURF, -angle, 1)
        mask = pygame.mask.from_surface(surf)
    else:
        surf, mask = HITBOX_SURF, HITBOX_MASK
    return mask, surf.get_rect(center=(int(center[0]), int(center[1])))


def obstacle_mask(o):
    return car_mask((o["x"], o["y"] + CAR_H / 2), o["angle"])


def player_mask(p):
    return car_mask((p["x"], PLAYER_Y), p["angle"])


def cars_touch(mask_a, rect_a, mask_b, rect_b):
    if not rect_a.colliderect(rect_b):
        return False
    return mask_a.overlap(mask_b, (rect_b.x - rect_a.x, rect_b.y - rect_a.y)) is not None


def obstacle_rect(o):
    """Rectangle englobant (carrosserie + roues) d'une voiture NPC."""
    return pygame.Rect(int(o["x"] - CAR_W / 2 - 4), int(o["y"]), CAR_W + 8, CAR_H)


# ---------- POWER-UPS ----------
def spawn_powerup(g):
    lanes = [l for l in range(len(LANES))
             if not any(l in lanes_of(o) and o["y"] < 160 for o in g["obstacles"])]
    if not lanes:
        return
    kind = random.choices(list(POWERUP_WEIGHTS), list(POWERUP_WEIGHTS.values()))[0]
    g["powerups"].append({"kind": kind, "x": float(LANES[random.choice(lanes)]), "y": -40.0})


def activate_powerup(g, kind):
    info = POWERUPS[kind]
    g["effects"][kind] = info["duration"]
    popup(g, info["label"] + " !", info["color"])
    burst(g, g["player"]["x"], PLAYER_Y, info["color"])
    if kind == "nitro":
        g["shake"] = max(g["shake"], 5)


def wreck_npc(g, o):
    if o in g["obstacles"]:
        g["obstacles"].remove(o)
    explode(g, o["x"], o["y"] + CAR_H / 2, 35)
    g["shake"] = max(g["shake"], 8)


def handle_collisions(g):
    p = g["player"]
    pm, pr = player_mask(p)

    for pu in list(g["powerups"]):
        if math.hypot(pu["x"] - p["x"], pu["y"] - PLAYER_Y) < 38:
            g["powerups"].remove(pu)
            g["stage_stats"]["powerups"] += 1
            activate_powerup(g, pu["kind"])

    for o in list(g["obstacles"]):
        om, orect = obstacle_mask(o)
        if not cars_touch(pm, pr, om, orect):
            continue
        if "nitro" in g["effects"]:
            # Nitro : on pulvérise tout sur notre passage
            wreck_npc(g, o)
            pts = 50 * multiplier(g)
            g["bonus"] += pts
            popup(g, f"BOUM ! +{pts}", ORANGE)
        elif g["invuln"] > 0:
            continue
        elif "shield" in g["effects"]:
            del g["effects"]["shield"]
            wreck_npc(g, o)
            g["invuln"] = 1.2
            g["speed"] = max(min(g["speed"], g["cruise"] * 0.6), g["speed"] * 0.8)
            popup(g, "BOUCLIER BRISÉ !", POWERUPS["shield"]["color"])
        else:
            g["state"] = "crash"
            g["lives"] -= 1
            g["stage_stats"]["crashes"] += 1
            g["crash_timer"] = 1.0
            g["shake"] = 14
            g["drift_points"] = 0          # drift en cours perdu
            g["effects"].clear()
            p["spin"] = random.choice([-1, 1]) * 520
            p["lamp_offset"] = p["angle"] * 0.5   # les phares suivent le tête-à-queue
            p["drifting"] = False
            explode(g, (p["x"] + o["x"]) / 2, PLAYER_Y - CAR_H / 2)
            return


# ---------- COURSE ----------
def mission_text(stage):
    kind, n = stage["mission"]
    return {"overtake": f"Double {n} voitures",
            "nocrash": "Aucun accident",
            "powerups": f"Ramasse {n} power-ups",
            "drift": f"Drift : {n} points"}[kind]


def mission_progress(g):
    kind, n = STAGES[g["stage"]]["mission"]
    if kind == "nocrash":
        return (0 if g["stage_stats"]["crashes"] else 1), 1
    return min(g["stage_stats"][kind], n), n


def complete_mission(g):
    g["mission_done"] = True
    g["bonus"] += MISSION_BONUS
    popup(g, f"MISSION RÉUSSIE ! +{MISSION_BONUS}", (120, 255, 140), 2.0)
    burst(g, g["player"]["x"], PLAYER_Y, YELLOW)


def finish_stage(g):
    kind, _ = STAGES[g["stage"]]["mission"]
    if kind == "nocrash" and not g["mission_done"] and g["stage_stats"]["crashes"] == 0:
        complete_mission(g)
    g["stars"].append(g["mission_done"])
    g["old_line"] = PLAYER_Y - CAR_H / 2
    for _ in range(3):
        burst(g, random.uniform(ROAD_LEFT, ROAD_RIGHT), PLAYER_Y - 60,
              random.choice([YELLOW, WHITE, (120, 255, 140), ORANGE]))

    if g["stage"] == len(STAGES) - 1:            # ligne d'arrivée !
        g["win_bonus"] = int(g["time_left"]) * TIME_BONUS
        g["bonus"] += g["win_bonus"]
        g["effects"].clear()
        g["state"] = "win"
        return

    extra = CHECKPOINT_TIME[g["stage"]]
    g["time_left"] += extra
    g["time_flash"] = 1.5
    g["stage"] += 1
    g["stage_m"] = 0.0
    g["stage_stats"] = new_stage_stats()
    g["mission_done"] = False
    g["stage_intro"] = 3.5
    force_weather(g, STAGES[g["stage"]]["weather"])
    popup(g, f"CHECKPOINT ! +{extra} s", YELLOW, 2.0)


def update_race(g, wdt):
    g["time_left"] -= wdt
    g["total_time"] += wdt
    g["stage_m"] += g["speed"] * wdt / PX_PER_METER

    kind, n = STAGES[g["stage"]]["mission"]
    if not g["mission_done"] and kind != "nocrash" and g["stage_stats"][kind] >= n:
        complete_mission(g)

    if g["stage_m"] >= STAGES[g["stage"]]["length"]:
        finish_stage(g)
    elif g["time_left"] <= 0:
        g["time_left"] = 0.0
        g["state"] = "over"
        g["end_reason"] = "TEMPS ÉCOULÉ !"


def respawn(g):
    """Après un accident (s'il reste des vies) : on repart dans la voie la plus proche."""
    p = g["player"]
    lane = min(range(len(LANES)), key=lambda i: abs(LANES[i] - p["x"]))
    p.update(x=float(LANES[lane]), vx=0.0, steer=0.0, angle=0.0, spin=0.0, slip=0.0,
             drifting=False, last_wheels=None)
    # On dégage les voitures autour du point de reprise
    g["obstacles"] = [o for o in g["obstacles"] if not (PLAYER_Y - 320 < o["y"] < HEIGHT + 220)]
    g["speed"] = g["cruise"] * 0.5
    g["invuln"] = 2.0
    g["state"] = "play"
    popup(g, "DERNIÈRE VIE !" if g["lives"] == 1 else f"ENCORE {g['lives']} VIES", RED, 1.5)


# ---------- MISE À JOUR ----------
def update(g, dt, keys):
    g["time"] += dt
    state = g["state"]

    if state == "pause":
        return

    if state == "menu":
        # Fond animé : la route défile, la voiture se balade
        g["road_offset"] += 260 * dt
        p = g["player"]
        p["x"] = WIDTH / 2 + math.sin(g["time"] * 0.8) * 45
        p["angle"] = math.cos(g["time"] * 0.8) * 8
        g["speed"] = 260.0
        update_weather(g, dt, dt)
        return

    # Ralenti : le monde est ralenti, mais pas le volant du joueur
    target_ts = 0.45 if "slowmo" in g["effects"] else 1.0
    g["time_scale"] += (target_ts - g["time_scale"]) * min(1, 6 * dt)
    wdt = dt * g["time_scale"]

    update_weather(g, dt, wdt)

    if state == "play":
        for k in list(g["effects"]):
            g["effects"][k] -= dt
            if g["effects"][k] <= 0:
                del g["effects"][k]
        g["invuln"] = max(0.0, g["invuln"] - dt)

        # Vitesse qui augmente progressivement (+ nitro)
        g["cruise"] = min(MAX_SPEED, g["cruise"] + SPEED_GAIN * wdt)
        p = g["player"]
        p["throttle"] = keys[pygame.K_UP] or keys[pygame.K_w]
        p["braking"] = keys[pygame.K_DOWN] or keys[pygame.K_s]
        if "nitro" in g["effects"]:
            target, rate = min(MAX_SPEED * 1.3, g["cruise"] * 1.55), 900
        elif p["braking"]:
            target, rate = 0.0, BRAKE_RATE * weather_grip(g)          # freiner longtemps = arrêt
        elif p["throttle"]:
            target, rate = min(MAX_SPEED * 1.15, g["cruise"] * THROTTLE_RATIO), ACCEL_RATE
        else:
            target, rate = g["cruise"], COAST_RATE
        g["speed"] += clamp(target - g["speed"], -rate * dt, rate * dt)

        update_player(g, dt, keys)

        # Gerbes d'eau / de neige derrière les voitures
        for wx, wy in wheel_positions(p):
            spray(g, wx, wy + 6, 0.5)
        for o in g["obstacles"]:
            spray(g, o["x"] + random.choice((-14, 14)), o["y"] + CAR_H, 0.15)

        if p["throttle"] and "nitro" not in g["effects"] and random.random() < 0.35:
            ex, ey = rotate_offset(p, random.choice((-10, 10)), CAR_H / 2 + 2)
            add_particle(g, ex, ey, random.uniform(-15, 15), g["speed"] * 0.5,
                         0.35, 2, 6, (150, 150, 150), 120)

        if "nitro" in g["effects"]:
            rx, ry = rotate_offset(p, 0, CAR_H / 2 + 4)
            for _ in range(3):
                add_particle(g, rx + random.uniform(-7, 7), ry, random.uniform(-20, 20),
                             g["speed"] * 0.3 + random.uniform(60, 160), random.uniform(0.1, 0.25),
                             random.uniform(4, 7), -3,
                             random.choice([(0, 200, 255), (150, 235, 255), (255, 160, 0)]), 230)

        # Apparitions : de plus en plus fréquentes avec la vitesse
        g["spawn_timer"] -= wdt
        if g["spawn_timer"] <= 0:
            # Si on roule beaucoup plus lentement que le trafic, il arrive par derrière
            spawn_npc(g, from_behind=g["speed"] < g["cruise"] * 0.3)
            g["spawn_timer"] = max(0.4, 1.05 - 0.6 * speed_ratio(g)) * random.uniform(0.85, 1.15)

        g["pu_timer"] -= wdt
        if g["pu_timer"] <= 0:
            spawn_powerup(g)
            g["pu_timer"] = random.uniform(7, 12)

        g["distance"] += g["speed"] * wdt * 0.1 * multiplier(g)

        if g["mode"] == "race":
            update_race(g, wdt)

    elif state == "crash":
        p = g["player"]
        g["speed"] = max(0.0, g["speed"] - 900 * dt)
        p["angle"] += p["spin"] * dt
        p["spin"] *= 1 - min(1, 2 * dt)
        p["x"] += p["vx"] * dt
        p["vx"] *= 1 - min(1, 3 * dt)
        if g["mode"] == "race":
            g["time_left"] = max(0.0, g["time_left"] - wdt)
            g["total_time"] += wdt
        g["crash_timer"] -= dt
        if g["crash_timer"] <= 0:
            if g["lives"] > 0 and g["time_left"] > 0:
                respawn(g)
            else:
                g["state"] = "over"
                if g["mode"] == "free":
                    g["end_reason"] = "ACCIDENT !"
                elif g["time_left"] <= 0:
                    g["end_reason"] = "TEMPS ÉCOULÉ !"
                else:
                    g["end_reason"] = "PLUS DE VIES !"

    if g["state"] == "over":
        g["speed"] = 0.0
    elif g["state"] == "win":
        g["speed"] = max(0.0, g["speed"] - 250 * dt)      # on ralentit après l'arrivée

    scroll = g["speed"] * wdt
    g["road_offset"] += scroll
    if g["old_line"] is not None:
        g["old_line"] += scroll
        if g["old_line"] > HEIGHT + 40:
            g["old_line"] = None

    update_npcs(g, wdt)

    for pu in g["powerups"]:
        pu["y"] += scroll
    g["powerups"] = [pu for pu in g["powerups"] if pu["y"] < HEIGHT + 40]

    if g["state"] == "play":
        handle_collisions(g)

    # Traces de pneus (elles défilent avec la route)
    for s in g["skids"]:
        s[1] += scroll
        s[3] += scroll
    g["skids"] = [s for s in g["skids"] if s[1] < HEIGHT + 10][-700:]

    # Particules
    for pa in g["particles"]:
        pa["x"] += pa["vx"] * wdt
        pa["y"] += pa["vy"] * wdt
        pa["life"] -= wdt
    g["particles"] = [pa for pa in g["particles"] if pa["life"] > 0]

    g["shake"] = max(0.0, g["shake"] - 30 * dt)
    if g["popup"]:
        text, t, color, duration = g["popup"]
        g["popup"] = (text, t - dt, color, duration) if t - dt > 0 else None
    g["stage_intro"] = max(0.0, g["stage_intro"] - dt)
    g["time_flash"] = max(0.0, g["time_flash"] - dt)


# ---------- DESSIN ----------
canvas = pygame.Surface((WIDTH, HEIGHT))
fx_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
dim_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
slowmo_tint = pygame.Surface((WIDTH, HEIGHT))
slowmo_tint.fill((110, 50, 200))


def make_fog_layer():
    surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fade_end = HEIGHT * 0.78
    for y in range(HEIGHT):
        a = max(45, 235 * clamp(1 - y / fade_end, 0, 1) ** 1.3)   # épais en haut, léger en bas
        pygame.draw.line(surf, (195, 200, 205, int(a)), (0, y), (WIDTH, y))
    return surf


night_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
fog_layer = make_fog_layer()
rain_tint = pygame.Surface((WIDTH, HEIGHT))
rain_tint.fill((25, 35, 60))
flash_layer = pygame.Surface((WIDTH, HEIGHT))
flash_layer.fill(WHITE)


def draw_road(surf, offset, g):
    w, k = g["weather"], g["weather_k"]
    grass, bush, road = GRASS, BUSH, GRAY
    if w == "snow":
        grass = lerp_color(GRASS, (225, 232, 240), k)
        bush = lerp_color(BUSH, (185, 198, 210), k)
        road = lerp_color(GRAY, (88, 90, 98), k)
    elif w == "rain":
        grass = lerp_color(GRASS, (24, 75, 38), k)
        road = lerp_color(GRAY, (42, 45, 55), k)

    surf.fill(grass)

    # Buissons sur les bas-côtés (donnent la sensation de vitesse)
    off = offset % 120
    for y in range(-120, HEIGHT + 120, 120):
        pygame.draw.circle(surf, bush, (35, int(y + off)), 16)
        pygame.draw.circle(surf, bush, (WIDTH - 40, int(y + off + 60)), 14)

    pygame.draw.rect(surf, road, (ROAD_LEFT, 0, ROAD_RIGHT - ROAD_LEFT, HEIGHT))

    # Flaques (pluie) / plaques de neige
    if w in ("rain", "snow") and k > 0.05:
        patch = lerp_color(road, (75, 85, 110) if w == "rain" else (215, 222, 232), k)
        off = offset % 170
        for i, y in enumerate(range(-170, HEIGHT + 170, 170)):
            x = ROAD_LEFT + 25 + (i * 73 + int(offset // 170) * 41) % 170
            pygame.draw.ellipse(surf, patch, (x, int(y + off), 40, 18))

    # Bordures rouge/blanc
    stripe = 30
    off = offset % (stripe * 2)
    for i, y in enumerate(range(-stripe * 2, HEIGHT + stripe, stripe)):
        color = RED if i % 2 else WHITE
        pygame.draw.rect(surf, color, (ROAD_LEFT - 8, int(y + off), 8, stripe))
        pygame.draw.rect(surf, color, (ROAD_RIGHT, int(y + off), 8, stripe))

    # Lignes de séparation des voies
    off = offset % 48
    for x in (160, 240):
        for y in range(-48, HEIGHT + 48, 48):
            pygame.draw.rect(surf, WHITE, (x - 3, int(y + off), 6, 24))


def draw_night(g, k):
    """Obscurité avec les phares qui « percent » le noir."""
    base = int(220 * k)
    dark = (5, 8, 30)
    night_layer.fill((*dark, base))
    for o in g["obstacles"]:
        cx, top = o["x"], o["y"]
        pygame.draw.circle(night_layer, (*dark, int(base * 0.6)), (int(cx), int(top + CAR_H / 2)), 40)
        pygame.draw.polygon(night_layer, (*dark, int(base * 0.55)),
                            [(cx - 12, top + 4), (cx + 12, top + 4), (cx + 50, top - 170), (cx - 50, top - 170)])
    p = g["player"]
    # En roulant, les phares tournent moitié moins que la carrosserie (plus stable en drift).
    # Après un accident, ils restent fixés à la voiture et tournent avec elle.
    if g["state"] in ("crash", "over"):
        lamp_angle = p["angle"] - p.get("lamp_offset", 0.0)
    else:
        lamp_angle = p["angle"] * 0.5
    lamp = {"x": p["x"], "angle": lamp_angle}
    front = -CAR_H / 2
    pygame.draw.circle(night_layer, (*dark, int(base * 0.5)), (int(p["x"]), PLAYER_Y), 48)
    pygame.draw.polygon(night_layer, (*dark, int(base * 0.4)),
                        [rotate_offset(lamp, ox, oy) for ox, oy in
                         ((-14, front), (14, front), (85, front - 280), (-85, front - 280))])
    pygame.draw.polygon(night_layer, (*dark, int(base * 0.1)),
                        [rotate_offset(lamp, ox, oy) for ox, oy in
                         ((-9, front), (9, front), (45, front - 260), (-45, front - 260))])
    canvas.blit(night_layer, (0, 0))


def draw_weather_back(g):
    """Effets qui recouvrent la route et les voitures (sous les lumières)."""
    w, k = g["weather"], g["weather_k"]
    if k <= 0:
        return
    if w == "night":
        draw_night(g, k)
    elif w == "fog":
        fog_layer.set_alpha(int(255 * k))
        canvas.blit(fog_layer, (0, 0))
    elif w == "rain":
        rain_tint.set_alpha(int(70 * k))
        canvas.blit(rain_tint, (0, 0))


def draw_weather_front(g):
    """Pluie / neige / éclairs par-dessus tout."""
    for d in g["wparticles"]:
        kind = d["kind"]
        if kind == "rain":
            pygame.draw.line(canvas, (170, 190, 230), (d["x"], d["y"]),
                             (d["x"] - d["vx"] * 0.02, d["y"] - d["len"]), 1)
        elif kind == "snow":
            pygame.draw.circle(canvas, (245, 248, 255), (int(d["x"]), int(d["y"])),
                               max(1, round(d["r"])))
        elif kind == "streak":
            n = math.hypot(d["vx"], d["vy"]) or 1
            pygame.draw.line(canvas, (225, 232, 238), (d["x"], d["y"]),
                             (d["x"] - d["vx"] / n * d["len"], d["y"] - d["vy"] / n * d["len"]), 1)
        else:   # feuille qui tourbillonne
            flip = math.sin(g["time"] * 10 + d["phase"]) > 0
            size = (7, 3) if flip else (3, 6)
            pygame.draw.ellipse(canvas, d["color"], (int(d["x"]), int(d["y"]), *size))
    if g["lightning"] > 0:
        flash_layer.set_alpha(int(200 * g["lightning"] / 0.18))
        canvas.blit(flash_layer, (0, 0))


def draw_npc(o, t, lights_k=0.0):
    img = TRAFFIC_SURFS[o["color"]]
    if abs(o["angle"]) > 0.5:
        img = pygame.transform.rotozoom(img, -o["angle"], 1)
    cx, cy = int(o["x"]), int(o["y"] + CAR_H / 2)
    canvas.blit(img, img.get_rect(center=(cx, cy)))

    left, right = cx - CAR_W // 2, cx + CAR_W // 2
    top, bottom = cy - CAR_H // 2, cy + CAR_H // 2

    # Feux stop
    if o["braking"]:
        for x in (left + 4, right - 14):
            pygame.draw.rect(canvas, (255, 30, 30), (x, bottom - 7, 10, 5), border_radius=2)
            pygame.draw.circle(fx_layer, (255, 40, 40, 90), (x + 5, bottom - 4), 12)

    # Clignotant
    changing = o["blink"] > 0 or o["lane"] != o["target_lane"]
    if changing and int(t * 7) % 2 == 0:
        x = left - 3 if o["blink_dir"] < 0 else right - 3
        for y in (top + 3, bottom - 8):
            pygame.draw.rect(canvas, (255, 170, 0), (x, y, 6, 5), border_radius=2)
            pygame.draw.circle(fx_layer, (255, 170, 0, 110), (x + 3, y + 2), 9)

    # Feux arrière bien visibles la nuit et dans le brouillard
    if lights_k > 0.05:
        for x in (left + 9, right - 9):
            pygame.draw.circle(fx_layer, (255, 30, 30, int(130 * lights_k)), (x, bottom - 3), 8)


def draw_finish_line(y, final):
    sq = 12
    y = int(y)
    for row in range(2):
        for i, x in enumerate(range(ROAD_LEFT, ROAD_RIGHT, sq)):
            color = WHITE if (i + row) % 2 == 0 else BLACK
            pygame.draw.rect(canvas, color, (x, y + row * sq, sq, sq))
    for x in (ROAD_LEFT - 16, ROAD_RIGHT + 8):
        pygame.draw.rect(canvas, YELLOW, (x, y - 34, 8, 58))
    text = "ARRIVÉE" if final else "CHECKPOINT"
    draw_text_shadow(canvas, text, small_font, YELLOW, (WIDTH // 2, y - 26), center=True)


def draw_world(g):
    p = g["player"]
    t = g["time"]
    fx_layer.fill((0, 0, 0, 0))
    lights_k = g["weather_k"] if g["weather"] in ("night", "fog") else 0.0

    draw_road(canvas, g["road_offset"], g)

    for s in g["skids"]:
        pygame.draw.line(canvas, SKID, (s[0], s[1]), (s[2], s[3]), 5)

    if g["mode"] == "race" and g["state"] != "menu":
        if g["old_line"] is not None:
            draw_finish_line(g["old_line"], g["state"] == "win")
        remaining = STAGES[g["stage"]]["length"] - g["stage_m"]
        line_y = PLAYER_Y - CAR_H / 2 - remaining * PX_PER_METER
        if remaining > 0 and -40 < line_y < HEIGHT + 20:
            draw_finish_line(line_y, g["stage"] == len(STAGES) - 1)

    for pu in g["powerups"]:
        bob = math.sin(t * 5 + pu["x"]) * 3
        img = pygame.transform.rotozoom(PU_ICONS[pu["kind"]], 0, 1 + 0.1 * math.sin(t * 8))
        canvas.blit(img, img.get_rect(center=(int(pu["x"]), int(pu["y"] + bob))))
        pygame.draw.circle(fx_layer, (*POWERUPS[pu["kind"]]["color"], 60),
                           (int(pu["x"]), int(pu["y"] + bob)), 24)

    for o in g["obstacles"]:
        draw_npc(o, t, lights_k)

    # Joueur (clignote quand il est invincible)
    if not (g["invuln"] > 0 and int(t * 14) % 2 == 0):
        car = pygame.transform.rotozoom(PLAYER_SURF, -p["angle"], 1)
        canvas.blit(car, car.get_rect(center=(int(p["x"]), PLAYER_Y)))
        if p["braking"] and g["state"] == "play":
            for ox in (-CAR_W / 2 + 9, CAR_W / 2 - 9):
                lx, ly = rotate_offset(p, ox, CAR_H / 2 - 4)
                pygame.draw.circle(canvas, (255, 40, 40), (int(lx), int(ly)), 4)
                pygame.draw.circle(fx_layer, (255, 40, 40, 100), (int(lx), int(ly)), 13)
        elif lights_k > 0.05:
            for ox in (-CAR_W / 2 + 9, CAR_W / 2 - 9):
                lx, ly = rotate_offset(p, ox, CAR_H / 2 - 4)
                pygame.draw.circle(fx_layer, (255, 30, 30, int(110 * lights_k)), (int(lx), int(ly)), 8)

    # Bouclier
    if "shield" in g["effects"]:
        rem = g["effects"]["shield"]
        if rem > 2 or int(t * 10) % 2 == 0:
            c = POWERUPS["shield"]["color"]
            a = int(45 + 25 * math.sin(t * 6))
            pygame.draw.circle(fx_layer, (*c, a), (int(p["x"]), PLAYER_Y), 50)
            pygame.draw.circle(fx_layer, (*c, 200), (int(p["x"]), PLAYER_Y), 50, 3)

    # Lignes de vitesse pendant le nitro
    if "nitro" in g["effects"]:
        for _ in range(10):
            x = random.randint(ROAD_LEFT, ROAD_RIGHT)
            y = random.randint(-60, HEIGHT)
            pygame.draw.line(fx_layer, (255, 255, 255, 90), (x, y), (x, y + 70), 2)

    # Fumée / étincelles / explosions / flammes
    for pa in g["particles"]:
        k = pa["life"] / pa["max"]
        r = max(1, int(pa["size"] + pa["grow"] * (1 - k)))
        pygame.draw.circle(fx_layer, (*pa["color"], int(pa["alpha"] * k)),
                           (int(pa["x"]), int(pa["y"])), r)
    draw_weather_back(g)
    canvas.blit(fx_layer, (0, 0))
    draw_weather_front(g)

    # Teinte violette pendant le ralenti
    if g["time_scale"] < 0.97:
        slowmo_tint.set_alpha(int((1 - g["time_scale"]) / 0.55 * 55))
        canvas.blit(slowmo_tint, (0, 0))


def draw_text_shadow(surf, text, fnt, color, pos, center=False):
    img = fnt.render(text, True, color)
    shadow = fnt.render(text, True, BLACK)
    x, y = pos
    if center:
        x -= img.get_width() // 2
    surf.blit(shadow, (x + 2, y + 2))
    surf.blit(img, (x, y))


def dim(alpha):
    dim_layer.fill((0, 0, 0, alpha))
    screen.blit(dim_layer, (0, 0))


def draw_title(g):
    scale = 1 + 0.04 * math.sin(g["time"] * 3)
    for color, off in ((BLACK, 4), (RED, 0)):
        img = pygame.transform.rotozoom(title_font.render("MOTOR MANIA", True, color), 0, scale)
        screen.blit(img, img.get_rect(center=(WIDTH // 2 + off, 110 + off)))
    draw_text_shadow(screen, "Python Edition", small_font, YELLOW, (WIDTH // 2, 150), center=True)


def draw_help():
    panel = pygame.Rect(20, 168, WIDTH - 40, 424)
    pygame.draw.rect(screen, (15, 15, 25), panel, border_radius=14)
    pygame.draw.rect(screen, YELLOW, panel, 2, border_radius=14)

    y = panel.y + 14
    draw_text_shadow(screen, "COMMANDES", font, YELLOW, (WIDTH // 2, y), center=True)
    y += 36
    for line in ("Gauche / Droite ou A / D : tourner",
                 "Haut / W : accélérer",
                 "Bas / S : freiner (jusqu'à l'arrêt)",
                 "Espace : frein à main (drift !)",
                 "Échap ou P : pause"):
        draw_text_shadow(screen, line, small_font, WHITE, (40, y))
        y += 24

    y += 8
    draw_text_shadow(screen, "POWER-UPS", font, YELLOW, (WIDTH // 2, y), center=True)
    y += 38
    for kind, info in POWERUPS.items():
        screen.blit(HUD_ICONS[kind], (38, y))
        draw_text_shadow(screen, info["label"], small_font, info["color"], (72, y))
        draw_text_shadow(screen, info["desc"], tiny_font, WHITE, (72, y + 20))
        y += 44

    draw_text_shadow(screen, "Appuie sur une touche pour revenir", tiny_font, (180, 180, 180),
                     (WIDTH // 2, panel.bottom - 22), center=True)


def draw_goal_help():
    panel = pygame.Rect(20, 168, WIDTH - 40, 424)
    pygame.draw.rect(screen, (15, 15, 25), panel, border_radius=14)
    pygame.draw.rect(screen, YELLOW, panel, 2, border_radius=14)

    y = panel.y + 12
    draw_text_shadow(screen, "BUT DU JEU", font, YELLOW, (WIDTH // 2, y), center=True)
    y += 36
    draw_text_shadow(screen, "COURSE", small_font, YELLOW, (36, y))
    y += 24
    for line in ("Traverse les 5 étapes avant que",
                 "le chrono n'arrive à zéro.",
                 "Chaque checkpoint rajoute du temps.",
                 "3 vies : un accident en coûte une.",
                 "Mission réussie = 1 étoile + 1000 pts."):
        draw_text_shadow(screen, line, tiny_font, WHITE, (36, y))
        y += 21
    y += 6
    for i, stage in enumerate(STAGES):
        info = WEATHERS[stage["weather"]]
        draw_text_shadow(screen, f"{i + 1}. {stage['name']}", tiny_font, info["color"], (36, y))
        draw_text_shadow(screen, info["label"].lower(), tiny_font, (170, 170, 170), (260, y))
        y += 21
    y += 8
    draw_text_shadow(screen, "MODE LIBRE", small_font, YELLOW, (36, y))
    y += 24
    for line in ("Roule le plus loin possible :",
                 "un seul accident et c'est fini."):
        draw_text_shadow(screen, line, tiny_font, WHITE, (36, y))
        y += 21

    draw_text_shadow(screen, "Touche suivante : commandes", tiny_font, (180, 180, 180),
                     (WIDTH // 2, panel.bottom - 22), center=True)


def draw_menu(g, best):
    dim(110)
    draw_title(g)

    if g["show_help"] == 1:
        draw_goal_help()
        return
    if g["show_help"] == 2:
        draw_help()
        return

    for i, item in enumerate(MENU_ITEMS):
        y = 262 + i * 56
        selected = i == g["menu_index"]
        if selected:
            box = pygame.Rect(WIDTH // 2 - 110, y - 10, 220, 46)
            pygame.draw.rect(screen, (20, 20, 30), box, border_radius=12)
            pygame.draw.rect(screen, YELLOW, box, 3, border_radius=12)
        draw_text_shadow(screen, item, font, YELLOW if selected else WHITE, (WIDTH // 2, y), center=True)

    draw_text_shadow(screen, f"Record course : {best['race']}", small_font, YELLOW, (WIDTH // 2, 498), center=True)
    draw_text_shadow(screen, f"Record mode libre : {best['free']}", small_font, YELLOW, (WIDTH // 2, 524), center=True)
    draw_text_shadow(screen, "Haut / Bas : choisir    Entrée : valider", tiny_font, WHITE,
                     (WIDTH // 2, 555), center=True)


def draw_wind_indicator(g):
    """Flèche qui montre la direction et la force du vent (orange pendant une rafale)."""
    wind = g["wind"]
    if abs(wind) < 15:
        return
    gusting = g["gust"] > 0 and abs(wind) > 40
    color = ORANGE if gusting else WHITE
    y = 80
    x0 = WIDTH - 70
    length = 12 + min(1.0, abs(wind) / 250) * 48
    d = 1 if wind > 0 else -1
    x_start = x0 - d * length / 2
    x_end = x0 + d * length / 2
    pygame.draw.line(screen, BLACK, (x_start + 1, y + 1), (x_end + 1, y + 1), 4)
    pygame.draw.line(screen, color, (x_start, y), (x_end, y), 3)
    pygame.draw.polygon(screen, color, [(x_end + d * 8, y), (x_end - d * 2, y - 6), (x_end - d * 2, y + 6)])
    draw_text_shadow(screen, "RAFALE !" if gusting else "VENT", tiny_font, color, (x0, y + 10), center=True)


def draw_star(surf, cx, cy, r, color, width=0):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    pygame.draw.polygon(surf, color, pts, width)


def draw_stars(surf, cx, cy, r, earned, total):
    gap = r * 2.4
    x0 = cx - gap * (total - 1) / 2
    for i in range(total):
        x = x0 + i * gap
        if i < len(earned) and earned[i]:
            draw_star(surf, x, cy, r, YELLOW)
        else:
            draw_star(surf, x, cy, r, (110, 110, 110), 2)


def format_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def draw_race_hud(g):
    # Chrono
    secs = math.ceil(g["time_left"])
    if g["time_flash"] > 0:
        color = (120, 255, 140)
    elif secs <= 10 and int(g["time"] * 4) % 2 == 0:
        color = RED
    else:
        color = WHITE
    draw_text_shadow(screen, f"{secs} s", font, color, (WIDTH // 2, 40), center=True)

    # Bandeau du bas : étape, vies, mission, progression
    stage = STAGES[g["stage"]]
    band = pygame.Surface((WIDTH, 52), pygame.SRCALPHA)
    band.fill((0, 0, 0, 150))
    screen.blit(band, (0, HEIGHT - 52))
    y = HEIGHT - 49
    draw_text_shadow(screen, f"ÉTAPE {g['stage'] + 1}/{len(STAGES)} - {stage['name']}", small_font,
                     WEATHERS[stage["weather"]]["color"], (10, y))
    for i in range(g["lives"]):
        x = WIDTH - 18 - i * 16
        pygame.draw.rect(screen, BLUE, (x, y + 1, 10, 18), border_radius=3)
        pygame.draw.rect(screen, (180, 220, 255), (x + 2, y + 4, 6, 6), border_radius=2)

    done, total = mission_progress(g)
    kind, _ = stage["mission"]
    if g["mission_done"]:
        text, color = "MISSION RÉUSSIE !", (120, 255, 140)
    elif kind == "nocrash":
        ok = g["stage_stats"]["crashes"] == 0
        text = f"Mission : {mission_text(stage)}" + ("" if ok else " - RATÉE")
        color = WHITE if ok else (255, 110, 110)
    else:
        text, color = f"Mission : {mission_text(stage)} ({done}/{total})", WHITE
    draw_text_shadow(screen, text, tiny_font, color, (10, y + 23))
    draw_stars(screen, WIDTH - 52, y + 31, 6, g["stars"], len(STAGES))

    frac = clamp(g["stage_m"] / stage["length"], 0, 1)
    pygame.draw.rect(screen, DARK_GRAY, (0, HEIGHT - 4, WIDTH, 4))
    pygame.draw.rect(screen, YELLOW, (0, HEIGHT - 4, int(WIDTH * frac), 4))

    # Présentation de l'étape
    if g["stage_intro"] > 0 and g["state"] == "play":
        draw_text_shadow(screen, f"ÉTAPE {g['stage'] + 1}/{len(STAGES)}", font, YELLOW,
                         (WIDTH // 2, 150), center=True)
        draw_text_shadow(screen, stage["name"], small_font, WEATHERS[stage["weather"]]["color"],
                         (WIDTH // 2, 180), center=True)
        draw_text_shadow(screen, "Mission : " + mission_text(stage), tiny_font, WHITE,
                         (WIDTH // 2, 204), center=True)


def draw_hud(g, best):
    draw_text_shadow(screen, f"Score: {get_score(g)}", font, YELLOW, (10, 10))
    if multiplier(g) > 1:
        draw_text_shadow(screen, "x2", font, POWERUPS["double"]["color"],
                         (20 + font.size(f"Score: {get_score(g)}")[0], 10))

    kmh = int(g["speed"] * 0.25)
    draw_text_shadow(screen, f"{kmh} km/h", font, WHITE, (WIDTH - 125, 10))
    ratio = speed_ratio(g)
    pygame.draw.rect(screen, DARK_GRAY, (WIDTH - 125, 40, 110, 8), border_radius=4)
    bar_color = (int(lerp(80, 255, ratio)), int(lerp(220, 60, ratio)), 60)
    pygame.draw.rect(screen, bar_color, (WIDTH - 125, 40, int(110 * ratio), 8), border_radius=4)
    if g["weather"] != "clear" and g["weather_k"] > 0:
        info = WEATHERS[g["weather"]]
        draw_text_shadow(screen, info["label"], tiny_font, info["color"], (WIDTH - 125, 54))
    draw_wind_indicator(g)

    # Power-ups actifs avec leur temps restant
    y = 42
    for kind, rem in g["effects"].items():
        info = POWERUPS[kind]
        screen.blit(HUD_ICONS[kind], (10, y))
        frac = clamp(rem / info["duration"], 0, 1)
        pygame.draw.rect(screen, DARK_GRAY, (40, y + 9, 70, 8), border_radius=4)
        pygame.draw.rect(screen, info["color"], (40, y + 9, int(70 * frac), 8), border_radius=4)
        y += 28

    if g["mode"] == "race":
        draw_race_hud(g)

    if g["drift_points"] >= 1 and g["state"] == "play":
        draw_text_shadow(screen, f"DRIFT {int(g['drift_points'])}", font, ORANGE,
                         (WIDTH // 2, 72), center=True)
    if g["popup"]:
        text, t, color, duration = g["popup"]
        rise = min(20, int((duration - t) * 20))
        draw_text_shadow(screen, text, font, color, (WIDTH // 2, 106 - rise), center=True)

    if g["state"] == "play" and g["distance"] < 40:
        draw_text_shadow(screen, "Gauche/Droite : tourner", small_font, WHITE,
                         (WIDTH // 2, HEIGHT // 2 - 68), center=True)
        draw_text_shadow(screen, "Haut : accélérer   Bas : freiner", small_font, WHITE,
                         (WIDTH // 2, HEIGHT // 2 - 40), center=True)
        draw_text_shadow(screen, "ESPACE : frein à main (drift !)", small_font, WHITE,
                         (WIDTH // 2, HEIGHT // 2 - 12), center=True)

    if g["state"] == "pause":
        dim(150)
        draw_text_shadow(screen, "PAUSE", big_font, YELLOW, (WIDTH // 2, 220), center=True)
        draw_text_shadow(screen, "Échap / P = Reprendre", font, WHITE, (WIDTH // 2, 310), center=True)
        draw_text_shadow(screen, "M = Menu principal", font, WHITE, (WIDTH // 2, 350), center=True)

    if g["state"] in ("over", "win"):
        dim(170)
        if g["state"] == "win":
            draw_text_shadow(screen, "VICTOIRE !", big_font, YELLOW, (WIDTH // 2, 120), center=True)
            draw_stars(screen, WIDTH // 2, 200, 16, g["stars"], len(STAGES))
            draw_text_shadow(screen, f"Missions : {sum(g['stars'])}/{len(STAGES)}", small_font, WHITE,
                             (WIDTH // 2, 226), center=True)
            draw_text_shadow(screen, f"Temps : {format_time(g['total_time'])}", small_font, WHITE,
                             (WIDTH // 2, 252), center=True)
            draw_text_shadow(screen, f"Bonus chrono : +{g['win_bonus']}", small_font, (120, 255, 140),
                             (WIDTH // 2, 278), center=True)
        else:
            draw_text_shadow(screen, "GAME OVER", big_font, RED, (WIDTH // 2, 120), center=True)
            draw_text_shadow(screen, g["end_reason"], font, WHITE, (WIDTH // 2, 180), center=True)
            if g["mode"] == "race":
                draw_text_shadow(screen, f"Étape atteinte : {g['stage'] + 1}/{len(STAGES)}", small_font,
                                 WHITE, (WIDTH // 2, 222), center=True)
                draw_stars(screen, WIDTH // 2, 262, 12, g["stars"], len(STAGES))
        draw_text_shadow(screen, f"Score: {get_score(g)}", font, WHITE, (WIDTH // 2, 310), center=True)
        if g["new_record"]:
            draw_text_shadow(screen, "NOUVEAU RECORD !", font, YELLOW, (WIDTH // 2, 345), center=True)
        else:
            draw_text_shadow(screen, f"Record: {best[g['mode']]}", font, YELLOW, (WIDTH // 2, 345),
                             center=True)
        draw_text_shadow(screen, "R = Rejouer", font, WHITE, (WIDTH // 2, 410), center=True)
        draw_text_shadow(screen, "M = Menu principal", font, WHITE, (WIDTH // 2, 450), center=True)


def draw(g, best):
    draw_world(g)

    # Tremblement de l'écran
    sx = random.uniform(-g["shake"], g["shake"])
    sy = random.uniform(-g["shake"], g["shake"])
    screen.fill(BLACK)
    screen.blit(canvas, (int(sx), int(sy)))

    if g["state"] == "menu":
        draw_menu(g, best)
    else:
        draw_hud(g, best)


# ---------- BOUCLE DE JEU ----------
def main():
    best = load_records()
    game = init_menu()
    running = True

    while running:
        # dt en secondes : mouvements indépendants du framerate (plus fluides)
        dt = min(clock.tick(FPS) / 1000, 1 / 30)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                key = event.key
                state = game["state"]

                if state == "menu":
                    if game["show_help"]:
                        game["show_help"] = (game["show_help"] + 1) % 3   # page suivante / retour
                    elif key in (pygame.K_UP, pygame.K_w):
                        game["menu_index"] = (game["menu_index"] - 1) % len(MENU_ITEMS)
                    elif key in (pygame.K_DOWN, pygame.K_s):
                        game["menu_index"] = (game["menu_index"] + 1) % len(MENU_ITEMS)
                    elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        choice = MENU_ITEMS[game["menu_index"]]
                        if choice == "COURSE":
                            game = init_game("play", "race")
                        elif choice == "MODE LIBRE":
                            game = init_game("play", "free")
                        elif choice == "AIDE":
                            game["show_help"] = 1
                        else:
                            running = False
                    elif key == pygame.K_ESCAPE:
                        running = False

                elif state == "play":
                    if key in (pygame.K_ESCAPE, pygame.K_p):
                        game["state"] = "pause"

                elif state == "pause":
                    if key in (pygame.K_ESCAPE, pygame.K_p):
                        game["state"] = "play"
                    elif key == pygame.K_m:
                        game = init_menu()

                elif state in ("over", "win"):
                    if key in (pygame.K_r, pygame.K_RETURN):
                        game = init_game("play", game["mode"])
                    elif key in (pygame.K_m, pygame.K_ESCAPE):
                        game = init_menu()

        update(game, dt, pygame.key.get_pressed())

        # Enregistrement du record à la fin de la partie
        if game["state"] in ("over", "win") and not game["recorded"]:
            game["recorded"] = True
            mode = game["mode"]
            if get_score(game) > best[mode]:
                best[mode] = get_score(game)
                game["new_record"] = True
                save_records(best)

        draw(game, best)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
