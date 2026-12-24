"""Worms Ultimate — un seul fichier, trois façons de jouer.

    python worms.py                 écran titre : partie locale, héberger, rejoindre
    python worms.py --local         va droit au menu des options (solo / deux au clavier)
    python worms.py --host          héberge une partie sur le réseau local
    python worms.py --join [IP]     rejoint une partie (IP facultative : sinon, recherche)

Modes de jeu : mort subite, Armageddon (valise nucléaire), âge de pierre, armes
futuristes, cartes jusqu'à 4400 px, 20 scénarios. Dépendance unique : pygame.
"""
import json
import math
import random
import socket
import sys
import struct
import time
import zlib

import pygame

# ============================================================
# Configuration
# ============================================================
MAP_BASE_W = 1700               # largeur de référence : tout le relief s'y rapporte
WORLD_W, WORLD_H = MAP_BASE_W, 950
WIN_W, WIN_H = 1200, 700
FPS = 60
BASE_WATER_Y = WORLD_H - 40     # niveau de l'eau au début de la partie
WATER_Y = BASE_WATER_Y          # niveau courant (monte pendant la mort subite)
START_HP = 100                  # PV de départ (réglable dans le menu)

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
NAPALM_BURST_H = 115            # la bombe éclate à cette hauteur au-dessus du sol
NAPALM_BURST_VAR = 45           # variation aléatoire de cette hauteur
NAPALM_SCATTER = 165.0          # dispersion horizontale des flammes larguées
FLAMES_PER_BOMB = 4
FLAME_LIFE = (3.5, 5.0)
FLAME_DMG = 3                   # dégâts par « tic » de brûlure
FLAME_TICK = 0.45
MAX_FLAMES = 45

# Âge de pierre : armes primitives
ROCK_CRATER, ROCK_RADIUS, ROCK_DMG = 24, 82, 34
SPEAR_CRATER, SPEAR_RADIUS, SPEAR_DMG = 6, 32, 48     # perçant : gros dégâts, zone minuscule
SPEAR_SPEED_BONUS = 1.25        # la lance part plus vite que les autres jets
SLING_SHOTS = 3
SLING_SPREAD = 2.8              # dispersion en degrés
SLING_SPEED = 780.0
SLING_CRATER, SLING_RADIUS, SLING_DMG = 8, 42, 16
CLUB_REACH = 32
CLUB_DMG = 34
CLUB_VX, CLUB_VY = 540.0, 250.0
FIREPOT_FLAMES = 7
FIREPOT_SCATTER = 155.0
FIREPOT_CRATER, FIREPOT_RADIUS, FIREPOT_DMG = 10, 48, 12
PTERO_COUNT = 5                 # rochers lâchés par le ptérodactyle
PTERO_SPREAD = 78
TRAP_CRATER, TRAP_RADIUS, TRAP_DMG = 10, 64, 36   # fosse à pieux : pas d'explosion

# ---- armes futuristes
LASER_RANGE = 640               # fusil laser : transperce, insensible au vent
LASER_DMG = 26
LASER_PIERCE = 3                # nombre de vers traversés
LASER_DIG = 40                  # épaisseur de terrain fondue
LASER_WIDTH = 5
RAIL_RANGE = 1500               # railgun : traverse tout
RAIL_DMG = 46
RAIL_KNOCK = 150.0
RAIL_WIDTH = 9
RAIL_RECOIL = 190.0
PLASMA_CRATER, PLASMA_RADIUS, PLASMA_DMG = 46, 130, 52
PLASMA_FUSE = 2.4
SING_FUSE_LIFE = 2.6            # durée d'aspiration de la singularité
SING_PULL_R = 320.0
SING_PULL = 900.0
SING_CRATER, SING_RADIUS, SING_DMG = 62, 155, 42
ORBITAL_DELAY = 1.6             # temps de visée avant la frappe orbitale
ORBITAL_BORE = 24               # largeur de la colonne vaporisée
ORBITAL_CRATER, ORBITAL_RADIUS, ORBITAL_DMG = 54, 155, 58
DRONE_COUNT = 3
DRONE_SPREAD = 44
DRONE_CRATER, DRONE_RADIUS, DRONE_DMG = 18, 68, 28
REPULSOR_RADIUS = 215.0         # répulseur : peu de dégâts, grosse poussée
REPULSOR_DMG = 10
REPULSOR_PUSH = 640.0
BOLAS_RADIUS = 48
BOLAS_DMG = 12
BOLAS_TURNS = 1                 # nombre de tours d'équipe sautés par le ver entravé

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

# Armageddon : valise nucléaire
NUKE_FUSE = 3.2                 # compte à rebours après activation
NUKE_CRATER = 115
NUKE_RADIUS = 430
NUKE_MAX_DMG = 85
NUKE_PICKUP_R = 20
NUKE_FLASH = 1.7                # durée de l'éclair aveuglant
NUKE_CLOUD = 11.0               # durée du champignon atomique
NUKE_FALLOUT = 16.0             # durée des retombées
NUKE_HOLD = 3.4                 # temps pendant lequel la caméra reste sur le cratère
NUKE_BURY_CHANCE = 0.5          # probabilité qu'une valise soit enterrée
POISON_DMG = 5                  # PV perdus à chaque tour quand on est irradié

# Mort subite
SD_HP = 1                       # PV auxquels tout le monde tombe
WATER_RISE = 9.0                # montée de l'eau par tour (pixels)
WATER_RISE_SPEED = 30.0         # vitesse d'animation de la montée (px/s)
WATER_CEILING = WORLD_H * 0.30  # l'eau ne monte jamais plus haut

# IA
AI_THINK_TIME = 0.6
AI_WALK_TIME = 2.6          # temps maximum qu'un bot passe à marcher dans son tour
AI_GOOD_SHOT = 30.0         # au-dessus de ce score, il tire sans bouger
AI_KEEP_DIST = 240.0        # distance de tir confortable
AI_CRATE_R = 420.0          # une caisse plus proche que ça vaut le détour

MAX_PARTICLES = 900
MINIMAP_RECT = (WIN_W - 202, WIN_H - 118, 190, 106)   # recalculé par apply_settings
ZOOM_LEVELS = [0.5, 0.65, 0.8, 1.0, 1.25, 1.6]       # facteur d'agrandissement de la vue
ZOOM_DEFAULT = 3                                      # indice de 1.0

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
    # Âge de pierre
    "rock",
    "spear",
    "sling",
    "club",
    "firepot",
    "bolas",
    "trap",
    "pterodactyl",
    "laser",
    "railgun",
    "plasma",
    "singularity",
    "orbital",
    "drone",
    "repulsor",
    "nuke",
]
# armes de l'âge de la pierre : arsenal à part, absent des autres panoplies
STONE_WEAPONS = {"rock", "spear", "sling", "club", "firepot", "bolas", "trap", "pterodactyl"}
# armes du futur : même principe, un arsenal qui ne se mélange pas aux autres
FUTURE_WEAPONS = {"laser", "railgun", "plasma", "singularity", "orbital", "drone", "repulsor"}

CHARGE_WEAPONS = {"bazooka", "grenade", "holy_grenade", "cluster_bomb", "homing",
                  "rock", "spear", "firepot", "bolas",
                  "plasma", "singularity"}                       # maintenir / relâcher ESPACE
INSTANT_USE_WEAPONS = {"shotgun", "mine", "dynamite", "napalm", "airstrike", "uzi", "uppercut", "teleport",
                       "nuke", "sling", "club", "pterodactyl", "trap",
                       "laser", "railgun", "repulsor"}
AIMED_WEAPONS = CHARGE_WEAPONS | {"shotgun", "uzi", "sling", "laser", "railgun"}
TARGET_WEAPONS = {"napalm", "airstrike", "homing", "teleport", "pterodactyl",
                  "orbital", "drone"}                          # cible choisie au clic

# Armes les plus destructrices : une réserve pour toute l'équipe, pas par ver.
TEAM_STOCK_WEAPONS = {"holy_grenade": "holy", "nuke": "nuke",
                      "orbital": "orbital", "singularity": "singularity"}
TEAM_STOCK_BASE = {"holy": 1, "nuke": 0, "orbital": 1, "singularity": 1}
TEAM_STOCK = dict(TEAM_STOCK_BASE)          # recalculé par apply_settings
STOCK_EMPTY = {"holy": "Sainte grenade déjà utilisée par l'équipe",
               "nuke": "Trouvez la valise nucléaire sur la carte",
               "orbital": "Frappe orbitale : réserve d'équipe épuisée",
               "singularity": "Singularité : réserve d'équipe épuisée"}
# Autres armes puissantes : plafond de munitions par ver, quel que soit le réglage.
AMMO_CAP = {"airstrike": 1, "railgun": 2, "drone": 2, "napalm": 2, "dynamite": 2,
            "homing": 2, "repulsor": 2, "pterodactyl": 2, "plasma": 3,
            "cluster_bomb": 3, "laser": 3}
# certains projectiles sont trop lourds pour que le vent les dévie vraiment
WIND_FACTOR = {"rock": 0.3, "rock_bomb": 0.3, "spear": 0.5, "sling_stone": 0.65, "firepot": 0.8,
               "bolas": 0.75, "plasma": 0.55, "singularity": 0.35, "drone_bolt": 0.5}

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
    "nuke":         ("Valise", "Valise nucléaire", "ARMAGEDDON : amorce la bombe, tout le monde sera irradié",
                     (150, 230, 90)),
    "rock":         ("Rocher", "Rocher", "Lourd : à peine dévié par le vent, écrase à l'impact",
                     (142, 134, 124)),
    "spear":        ("Lance", "Lance", "Jet tendu et perçant : gros dégâts, presque pas de cratère",
                     (170, 125, 70)),
    "sling":        ("Fronde", "Fronde", "Trois cailloux rapides en éventail", (124, 118, 112)),
    "club":         ("Massue", "Massue", "Au contact : assomme et projette l'ennemi au loin", (155, 108, 56)),
    "firepot":      ("Brasier", "Pot de feu", "Se brise en brasier : des flammes couvrent le sol",
                     (220, 112, 45)),
    "pterodactyl":  ("Ptéro.", "Ptérodactyle", "Lâche une volée de rochers sur la cible", (118, 92, 136)),
    "bolas":        ("Bolas", "Bolas", "Entrave l'ennemi touché : il saute son tour", (185, 215, 240)),
    "trap":         ("Piège", "Piège à pieux", "Fosse camouflée : empale l'ennemi qui s'en approche",
                     (125, 95, 60)),
    "laser":        ("Laser", "Fusil laser", "Rayon instantané : transperce 3 vers et fond la roche",
                     (90, 240, 230)),
    "railgun":      ("Railgun", "Railgun", "Traverse la carte et tout ce qui s'y trouve. Fort recul",
                     (150, 200, 255)),
    "plasma":       ("Plasma", "Grenade plasma", "Rebondit puis libère une boule de plasma",
                     (190, 120, 255)),
    "singularity":  ("Singularité", "Singularité", "Trou noir : aspire tout le monde, puis implose",
                     (140, 90, 230)),
    "orbital":      ("Orbitale", "Frappe orbitale", "Désigne une cible : un rayon tombe du ciel",
                     (120, 220, 255)),
    "drone":        ("Drone", "Drone de combat", "Survole la cible et lâche 3 charges guidées",
                     (110, 180, 200)),
    "repulsor":     ("Répulseur", "Répulseur", "Onde de choc : projette au loin tout ce qui est proche",
                     (130, 210, 255)),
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
    "nuke": 0,              # uniquement en ramassant la valise sur la carte
    "rock": -1,             # on trouve toujours un caillou
    "spear": 4,
    "sling": 5,
    "club": 3,
    "firepot": 3,
    "pterodactyl": 1,
    "bolas": 3,
    "trap": 3,
    "laser": 3,
    "railgun": 2,
    "plasma": 3,
    "singularity": 1,
    "orbital": 1,
    "drone": 2,
    "repulsor": 2,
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
    "rock": (ROCK_CRATER, ROCK_RADIUS, ROCK_DMG),
    "rock_bomb": (ROCK_CRATER, ROCK_RADIUS, ROCK_DMG),
    "spear": (SPEAR_CRATER, SPEAR_RADIUS, SPEAR_DMG),
    "sling_stone": (SLING_CRATER, SLING_RADIUS, SLING_DMG),
    "firepot": (FIREPOT_CRATER, FIREPOT_RADIUS, FIREPOT_DMG),   # + flammes au sol
    "bolas": (0, BOLAS_RADIUS, BOLAS_DMG),                      # pas de cratère : ça entrave
    "trap": (TRAP_CRATER, TRAP_RADIUS, TRAP_DMG),
    "plasma": (PLASMA_CRATER, PLASMA_RADIUS, PLASMA_DMG),
    "singularity": (SING_CRATER, SING_RADIUS, SING_DMG),       # à l'effondrement du trou noir
    "orbital": (ORBITAL_CRATER, ORBITAL_RADIUS, ORBITAL_DMG),
    "drone_bolt": (DRONE_CRATER, DRONE_RADIUS, DRONE_DMG),
}
FUSES = {"grenade": 2.8, "holy_grenade": HOLY_FUSE, "cluster_bomb": CLUSTER_FUSE, "cluster_child": CLUSTER_CHILD_FUSE,
         "homing": HOMING_FUSE, "plasma": PLASMA_FUSE}
BOUNCY = {"grenade": 0.55, "holy_grenade": 0.35, "plasma": 0.62}      # coefficient de rebond

# ============================================================
# Options de partie et scénarios
# ============================================================
BASE_AMMO = dict(START_AMMO)         # munitions de référence (avant réglages)

# (libellé, (équipe 0 pilotée par un bot ?, équipe 1 pilotée par un bot ?))
PLAYER_MODES = [
    ("Humain vs Bot", (False, True)),
    ("Humain vs Humain", (False, False)),
    ("Bot vs Bot", (True, True)),
    ("Bot vs Humain", (True, False)),
]

# (libellé, multiplicateur de munitions)   -1 = illimitées
AMMO_MODES = [("Rares", 0.5), ("Normales", 1.0), ("Abondantes", 2.5), ("Illimitées", -1.0)]
# (libellé, probabilité qu'une caisse tombe au début d'un tour)
CRATE_MODES = [("Aucune", 0.0), ("Rares", 0.25), ("Normales", 0.55), ("Fréquentes", 0.9)]
# (libellé, vent maximum)
WIND_MODES = [("Aucun", 0.0), ("Faible", 60.0), ("Normal", 120.0), ("Fort", 220.0)]
MAP_SIZES = [                   # nom, largeur, hauteur
    ("Normale", 1700, 950),
    ("Grande", 2500, 1050),
    ("Immense", 3400, 1150),
    ("Colossale", 4400, 1250),
]

PLACEMENTS = [("Côtés opposés", "sides"), ("Mélangé", "mixed")]
# (libellé, montée de l'eau par tour)
RISE_MODES = [("Lente", 4.0), ("Normale", 9.0), ("Rapide", 18.0), ("Déluge", 30.0)]
# (libellé, effet)
SD_MODES = [
    ("Tout le monde à 1 PV", "hp"),
    ("Montée des eaux", "water"),
    ("1 PV + montée des eaux", "both"),
]
# (libellé, armes autorisées)   None = toutes
ARSENALS = [
    ("Complet", None),
    ("Léger", {"bazooka", "grenade", "shotgun", "uzi", "uppercut", "mine", "teleport"}),
    ("Explosifs", {"bazooka", "grenade", "holy_grenade", "cluster_bomb", "dynamite", "mine"}),
    ("Tir direct", {"bazooka", "shotgun", "uzi", "uppercut"}),
    ("Aérien", {"bazooka", "napalm", "airstrike", "homing", "teleport"}),
    ("Âge de pierre", set(STONE_WEAPONS)),
    ("Futur", set(FUTURE_WEAPONS)),
]

BASE_SETTINGS = {
    "scenario": 1,       # indice dans SCENARIOS
    "worms0": 2,         # vers dans l'équipe ROUGE
    "worms1": 2,         # vers dans l'équipe BLEUE
    "players": 0,        # indice dans PLAYER_MODES
    "hp": 100,
    "turn_time": 20,
    "arsenal": 0,        # indice dans ARSENALS
    "ammo": 1,           # indice dans AMMO_MODES
    "crates": 2,         # indice dans CRATE_MODES
    "mines": 3,          # mines neutres posées sur la carte
    "wind": 2,           # indice dans WIND_MODES
    "placement": 0,      # indice dans PLACEMENTS
    "nuke": 0,           # mode Armageddon : nombre de valises nucléaires sur la carte
    "sd_turn": 15,       # tour de la mort subite (0 = jamais)
    "sd_mode": 2,        # indice dans SD_MODES
    "rise": 1,           # indice dans RISE_MODES
    "size": 0,           # indice dans MAP_SIZES
    "zoom": ZOOM_DEFAULT,  # indice dans ZOOM_LEVELS
}

def _scen(**kw):
    s = dict(BASE_SETTINGS)
    s.update(kw)
    s.pop("scenario", None)
    return s

# (nom, description, réglages appliqués)
SCENARIOS = [
    ("Personnalisé", "Vos réglages à la carte : modifiez librement les lignes ci-dessous.", {}),
    ("Classique", "2 vs 2, arsenal complet, mort subite au tour 15. La partie de référence.",
     _scen()),
    ("Blitz", "Tours de 10 s, 3 vs 3 à 75 PV, caisses fréquentes et mort subite au tour 10.",
     _scen(worms0=3, worms1=3, hp=75, turn_time=10, crates=3, sd_turn=10, sd_mode=2, rise=2)),
    ("Duel de snipers", "1 contre 1, armes à tir direct, vent fort, 30 s par tour. Que le meilleur vise.",
     _scen(worms0=1, worms1=1, turn_time=30, arsenal=3, ammo=2, crates=0, mines=0, wind=3,
           sd_turn=20, sd_mode=1)),
    ("Arsenal total", "4 vs 4 sur grande carte : les 29 armes, munitions illimitées, "
     "caisses fréquentes et valise nucléaire.",
     _scen(worms0=4, worms1=4, hp=150, turn_time=25, ammo=3, crates=3, nuke=1,
           size=1, sd_turn=25, sd_mode=2)),
    ("Montée des eaux", "L'eau monte vite dès le premier tour : grimpez ou noyez-vous.",
     _scen(worms0=3, worms1=3, turn_time=20, crates=2, sd_turn=1, sd_mode=1, rise=2)),
    ("Déluge", "Mort subite immédiate, montée torrentielle et 50 PV. Survie pure.",
     _scen(worms0=3, worms1=3, hp=50, turn_time=15, crates=1, sd_turn=1, sd_mode=1, rise=3)),
    ("Champ de mines", "16 mines sur la carte, arsenal explosif, placement mélangé. Marchez doucement.",
     _scen(worms0=3, worms1=3, arsenal=2, ammo=2, mines=16, placement=1, sd_turn=15, sd_mode=2)),
    ("Guerre aérienne", "Napalm, frappes aériennes et missiles guidés en abondance.",
     _scen(worms0=3, worms1=3, turn_time=25, arsenal=4, ammo=2, crates=2, mines=0,
           sd_turn=18, sd_mode=2)),
    ("Survie", "1 ver humain contre 5 bots, 200 PV et munitions abondantes. Tenez bon.",
     _scen(worms0=1, worms1=5, hp=200, turn_time=30, ammo=2, crates=3, mines=0, sd_turn=0)),
    ("Corps à corps", "Placement mélangé, vers côte à côte, armes légères et tours courts.",
     _scen(worms0=3, worms1=3, hp=75, turn_time=15, arsenal=1, ammo=2, placement=1,
           wind=1, sd_turn=12, sd_mode=0)),
    ("Armageddon", "Une valise nucléaire est cachée en hauteur ou enterrée : à vous de la trouver. "
     "Son explosion irradie tout le monde.",
     _scen(worms0=3, worms1=3, hp=150, turn_time=30, ammo=2, crates=2, mines=2, nuke=1,
           sd_turn=25, sd_mode=1, rise=1)),
    ("Guerre froide", "Deux valises nucléaires, équipes nombreuses et munitions abondantes.",
     _scen(worms0=4, worms1=4, hp=120, turn_time=25, ammo=2, crates=3, mines=4, nuke=2,
           placement=1, sd_turn=20, sd_mode=2, rise=2)),
    ("Âge de pierre", "Rochers, lances, frondes, massues, pots de feu, bolas, pièges à pieux et "
     "ptérodactyles : aucune arme à poudre.",
     _scen(worms0=3, worms1=3, hp=110, turn_time=25, arsenal=5, ammo=2, crates=2, mines=4,
           sd_turn=18, sd_mode=2, rise=2)),
    ("Futur", "Lasers, railguns, plasma, singularités, frappes orbitales, drones et répulseurs "
     "sur une grande carte.",
     _scen(worms0=4, worms1=4, hp=150, turn_time=25, arsenal=6, ammo=2, crates=2, mines=2,
           size=1, sd_turn=22, sd_mode=2, rise=2)),
    ("Guerre totale", "6 contre 6 sur une carte immense : arsenal complet, munitions abondantes, "
     "tours de 35 s.",
     _scen(worms0=6, worms1=6, hp=150, turn_time=35, ammo=2, crates=3, mines=8, size=2,
           sd_turn=32, sd_mode=2, rise=2)),
    ("Odyssée", "5 contre 5 sur la carte colossale : armes du futur, longues distances, vent fort.",
     _scen(worms0=5, worms1=5, hp=140, turn_time=40, arsenal=6, ammo=3, crates=3, mines=6,
           size=3, wind=3, sd_turn=38, sd_mode=1, rise=2)),
    ("Grand champ de mines", "Carte immense truffée de 32 mines, 5 contre 5, placement mélangé.",
     _scen(worms0=5, worms1=5, hp=100, turn_time=25, arsenal=2, ammo=2, mines=32, size=2,
           placement=1, sd_turn=18, sd_mode=2, rise=3)),
    ("Démo bots", "Deux équipes de bots s'affrontent : idéal pour observer l'IA.",
     _scen(worms0=4, worms1=4, players=2, turn_time=20, ammo=2, crates=3, sd_turn=20, sd_mode=2)),
    ("Chaos", "Tous les réglages sont tirés au sort à chaque sélection (touche R pour relancer).", {}),
]
CHAOS_INDEX = len(SCENARIOS) - 1

def arsenal_set(idx):
    allowed = ARSENALS[idx][1]
    # « Complet » = les 29 armes des trois époques ; les autres arsenals ont leur liste
    return set(WEAPONS) if allowed is None else set(allowed)

def apply_settings(st):
    """Recopie les options du menu dans les constantes globales du jeu."""
    global START_HP, TURN_TIME_LIMIT, WIND_MAX, CRATE_CHANCE, MAP_MINES
    global WATER_Y, WATER_RISE, HOLY_PER_TEAM
    global WORLD_W, WORLD_H, BASE_WATER_Y, WATER_CEILING, MINIMAP_RECT
    _, WORLD_W, WORLD_H = MAP_SIZES[int(st.get("size", 0))]
    BASE_WATER_Y = WORLD_H - 40
    WATER_CEILING = WORLD_H * 0.30
    mw = 190 if WORLD_W <= 2200 else 250        # la mini-carte garde les proportions du monde
    mh = max(70, int(round(mw * WORLD_H / WORLD_W)))
    MINIMAP_RECT = (WIN_W - mw - 12, WIN_H - mh - 12, mw, mh)
    START_HP = int(st["hp"])
    TURN_TIME_LIMIT = float(st["turn_time"])
    WIND_MAX = WIND_MODES[st["wind"]][1]
    CRATE_CHANCE = CRATE_MODES[st["crates"]][1]
    MAP_MINES = int(st["mines"])
    WATER_RISE = RISE_MODES[st["rise"]][1]
    WATER_Y = float(BASE_WATER_Y)
    mult = AMMO_MODES[st["ammo"]][1]
    bonus = 1 if st["ammo"] >= 2 else 0   # réserves d'équipe : 2 au plus, même en illimité
    TEAM_STOCK.clear()
    TEAM_STOCK.update({c: (n + bonus if n > 0 else n) for c, n in TEAM_STOCK_BASE.items()})
    HOLY_PER_TEAM = TEAM_STOCK["holy"]
    START_AMMO.clear()
    for k, v in BASE_AMMO.items():
        cap = AMMO_CAP.get(k)
        if k in TEAM_STOCK_WEAPONS:
            START_AMMO[k] = 0            # gérés par la réserve d'équipe
        elif v < 0 or mult < 0:
            START_AMMO[k] = -1 if cap is None else cap     # jamais d'arme puissante illimitée
        else:
            START_AMMO[k] = max(1, int(round(v * mult)))
        if cap is not None and START_AMMO[k] > cap:
            START_AMMO[k] = cap          # les armes puissantes restent plafonnées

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

def puff_sprite(color):
    """Boule de fumée dégradée, mise à l'échelle pour le champignon atomique."""
    color = (color[0] // 32 * 32, color[1] // 32 * 32, color[2] // 32 * 32)
    key = ("puff", color)
    s = _cache.get(key)
    if s is None:
        if len(_cache) > 4000:
            _cache.clear()
        s = pygame.Surface((128, 128), pygame.SRCALPHA)
        for i in range(12):
            pygame.draw.circle(s, (*color, 8 + i * 22), (64, 64), 63 - i * 5)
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
    elif kind == "nuke":
        pygame.draw.rect(s, DARK, (x - 5, y - 12, 10, 5), border_radius=2)
        pygame.draw.rect(s, DARK, (x - 12, y - 8, 24, 18), border_radius=3)
        pygame.draw.rect(s, (190, 198, 210), (x - 11, y - 7, 22, 16), border_radius=3)
        pygame.draw.circle(s, (245, 225, 60), (x, y + 1), 7)
        for a in (-1.571, 0.524, 2.618):
            pygame.draw.line(s, DARK, (x + math.cos(a) * 3, y + 1 + math.sin(a) * 3),
                             (x + math.cos(a) * 7, y + 1 + math.sin(a) * 7), 4)
        pygame.draw.circle(s, DARK, (x, y + 1), 2)
    elif kind == "rock":
        pts = [(x - 9, y + 3), (x - 7, y - 6), (x + 1, y - 10), (x + 9, y - 3), (x + 7, y + 6), (x - 2, y + 9)]
        pygame.draw.polygon(s, DARK, pts)
        pygame.draw.polygon(s, col, [(x + (px - x) * 0.8, y + (py - y) * 0.8) for px, py in pts])
        pygame.draw.line(s, (104, 98, 92), (x - 4, y - 4), (x + 3, y + 2), 2)
        pygame.draw.line(s, (178, 170, 160), (x - 1, y - 7), (x + 5, y - 4), 1)
    elif kind == "spear":
        pygame.draw.line(s, DARK, (x - 12, y + 9), (x + 10, y - 8), 6)
        pygame.draw.line(s, col, (x - 11, y + 8), (x + 9, y - 7), 3)
        pygame.draw.polygon(s, DARK, [(x + 5, y - 10), (x + 14, y - 12), (x + 9, y - 2)])
        pygame.draw.polygon(s, (208, 208, 212), [(x + 6, y - 9), (x + 12, y - 10), (x + 9, y - 4)])
        pygame.draw.line(s, (240, 230, 205), (x + 3, y - 2), (x + 6, y - 5), 2)
    elif kind == "sling":
        pygame.draw.lines(s, DARK, False, [(x - 11, y - 10), (x - 1, y + 1), (x + 9, y - 10)], 3)
        pygame.draw.polygon(s, (118, 84, 54), [(x - 7, y - 1), (x + 6, y - 1), (x + 3, y + 8), (x - 4, y + 8)])
        pygame.draw.circle(s, DARK, (x, y + 3), 4)
        pygame.draw.circle(s, col, (x, y + 3), 3)
    elif kind == "club":
        pygame.draw.line(s, DARK, (x - 11, y + 10), (x + 6, y - 5), 7)
        pygame.draw.line(s, col, (x - 10, y + 9), (x + 5, y - 4), 4)
        pygame.draw.circle(s, DARK, (x + 8, y - 7), 8)
        pygame.draw.circle(s, (178, 128, 72), (x + 8, y - 7), 6)
        pygame.draw.circle(s, (122, 86, 46), (x + 10, y - 9), 2)
        pygame.draw.circle(s, (122, 86, 46), (x + 6, y - 5), 2)
    elif kind == "firepot":
        pygame.draw.ellipse(s, DARK, (x - 9, y - 2, 18, 14))
        pygame.draw.ellipse(s, (138, 88, 56), (x - 7, y - 1, 14, 11))
        pygame.draw.ellipse(s, DARK, (x - 8, y - 6, 16, 7))
        pygame.draw.ellipse(s, (96, 62, 42), (x - 6, y - 5, 12, 5))
        pygame.draw.polygon(s, (255, 168, 48), [(x - 5, y - 5), (x, y - 15), (x + 5, y - 5)])
        pygame.draw.polygon(s, (255, 238, 158), [(x - 2, y - 5), (x + 1, y - 11), (x + 3, y - 5)])
    elif kind == "pterodactyl":
        pygame.draw.polygon(s, DARK, [(x - 14, y - 7), (x - 2, y + 2), (x + 11, y - 8),
                                      (x + 3, y + 6), (x - 5, y + 6)])
        pygame.draw.polygon(s, col, [(x - 11, y - 5), (x - 2, y + 1), (x + 9, y - 6),
                                     (x + 2, y + 4), (x - 4, y + 4)])
        pygame.draw.polygon(s, (235, 205, 125), [(x + 2, y - 4), (x + 13, y - 1), (x + 2, y + 1)])
        pygame.draw.polygon(s, (95, 72, 112), [(x - 1, y - 9), (x + 4, y - 5), (x - 2, y - 4)])
        pygame.draw.circle(s, WHITE, (x + 1, y - 3), 2)
        pygame.draw.circle(s, DARK, (x + 1, y - 3), 1)
    elif kind == "laser":
        pygame.draw.line(s, DARK, (x - 11, y + 3), (x + 4, y - 3), 6)
        pygame.draw.line(s, (105, 125, 140), (x - 10, y + 3), (x + 3, y - 2), 3)
        pygame.draw.circle(s, (90, 240, 230), (x + 5, y - 3), 3)
        pygame.draw.line(s, (90, 240, 230), (x + 7, y - 4), (x + 13, y - 6), 3)
        pygame.draw.line(s, WHITE, (x + 7, y - 4), (x + 12, y - 6), 1)
    elif kind == "railgun":
        pygame.draw.line(s, DARK, (x - 12, y + 4), (x + 8, y - 4), 7)
        pygame.draw.line(s, (120, 140, 165), (x - 11, y + 4), (x + 7, y - 3), 4)
        for i in range(3):
            pygame.draw.circle(s, (150, 200, 255), (x - 6 + i * 6, y + 1 - i * 2), 2)
        pygame.draw.line(s, (190, 225, 255), (x + 9, y - 5), (x + 14, y - 7), 3)
    elif kind == "plasma":
        pygame.draw.circle(s, (120, 60, 190), (x, y), 9)
        pygame.draw.circle(s, (190, 120, 255), (x, y), 7)
        pygame.draw.circle(s, (235, 210, 255), (x - 2, y - 2), 3)
        for i in range(3):
            a = i * 2.1
            pygame.draw.circle(s, (215, 170, 255),
                               (int(x + math.cos(a) * 11), int(y + math.sin(a) * 11)), 2)
    elif kind == "singularity":
        pygame.draw.circle(s, (160, 110, 240), (x, y), 10, 2)
        pygame.draw.circle(s, (120, 70, 200), (x, y), 7)
        pygame.draw.circle(s, (14, 8, 24), (x, y), 5)
        pygame.draw.arc(s, (215, 180, 255), (x - 13, y - 5, 26, 10), 0.4, 3.1, 2)
    elif kind == "orbital":
        pygame.draw.line(s, (120, 220, 255), (x, y - 12), (x, y + 8), 5)
        pygame.draw.line(s, WHITE, (x, y - 12), (x, y + 8), 2)
        pygame.draw.circle(s, (120, 220, 255), (x, y + 9), 7, 2)
        pygame.draw.line(s, (120, 220, 255), (x - 11, y + 9), (x - 6, y + 9), 2)
        pygame.draw.line(s, (120, 220, 255), (x + 6, y + 9), (x + 11, y + 9), 2)
    elif kind == "drone":
        pygame.draw.line(s, DARK, (x - 11, y - 5), (x + 11, y - 5), 3)
        for sx2 in (x - 11, x + 11):
            pygame.draw.ellipse(s, (150, 210, 235), (sx2 - 6, y - 8, 12, 5), 1)
            pygame.draw.circle(s, (90, 150, 180), (sx2, y - 5), 2)
        pygame.draw.ellipse(s, DARK, (x - 8, y - 4, 16, 10))
        pygame.draw.ellipse(s, (108, 160, 190), (x - 7, y - 3, 14, 8))
        pygame.draw.circle(s, (170, 245, 255), (x, y + 1), 3)
    elif kind == "repulsor":
        pygame.draw.circle(s, (130, 210, 255), (x, y), 4)
        for r in (7, 11, 15):
            pygame.draw.arc(s, (130, 210, 255), (x - r, y - r, r * 2, r * 2), -0.9, 0.9, 2)
            pygame.draw.arc(s, (130, 210, 255), (x - r, y - r, r * 2, r * 2), math.pi - 0.9,
                            math.pi + 0.9, 2)
    elif kind == "bolas":
        pygame.draw.line(s, (225, 220, 205), (x, y - 1), (x - 9, y + 7), 2)
        pygame.draw.line(s, (225, 220, 205), (x, y - 1), (x + 9, y + 6), 2)
        pygame.draw.line(s, (225, 220, 205), (x, y - 1), (x + 1, y - 11), 2)
        for px, py in ((x - 9, y + 8), (x + 9, y + 7), (x + 1, y - 12)):
            pygame.draw.circle(s, DARK, (px, py), 5)
            pygame.draw.circle(s, (138, 132, 126), (px, py), 3)
        pygame.draw.circle(s, (205, 198, 182), (x, y - 1), 2)
    elif kind == "trap":
        pygame.draw.arc(s, DARK, (x - 11, y - 4, 22, 18), 3.34, 6.08, 3)
        for i in range(4):
            bx = x - 7 + i * 5
            pygame.draw.line(s, DARK, (bx, y + 6), (bx + 1, y - 4), 3)
            pygame.draw.line(s, (198, 198, 202), (bx, y + 5), (bx + 1, y - 3), 1)
        pygame.draw.line(s, DARK, (x - 12, y - 5), (x + 12, y - 5), 3)
        pygame.draw.line(s, (122, 92, 58), (x - 11, y - 5), (x + 11, y - 5), 2)
        pygame.draw.line(s, (96, 148, 66), (x - 8, y - 8), (x - 2, y - 5), 2)
        pygame.draw.line(s, (96, 148, 66), (x + 3, y - 5), (x + 9, y - 8), 2)
    elif kind == "health":
        pygame.draw.rect(s, WHITE, (x - 8, y - 8, 16, 16), border_radius=3)
        pygame.draw.rect(s, (60, 180, 80), (x - 2, y - 6, 4, 12))
        pygame.draw.rect(s, (60, 180, 80), (x - 6, y - 2, 12, 4))

# ============================================================
# Terrain
# ============================================================
def map_scale():
    """Rapport entre la carte courante et la carte de référence."""
    return WORLD_W / MAP_BASE_W

def generate_heights():
    sc = map_scale()
    ph = [random.uniform(0, 2 * math.pi) for _ in range(5)]
    # les fréquences suivent la largeur : une grande carte a plus de reliefs, pas des reliefs étirés
    freqs = [f * sc for f in (1.1, 2.3, 4.7, 9.5, 23.0)]
    amps = [95, 60, 28, 12, 4]
    base = WORLD_H * 0.60
    vallees = [random.uniform(0.12, 0.88) * WORLD_W
               for _ in range(max(1, int(round(sc)))) if random.random() < 0.6]
    heights = []
    for x in range(WORLD_W):
        t = x / WORLD_W
        h = base + sum(a * math.sin(2 * math.pi * f * t + p) for a, f, p in zip(amps, freqs, ph))
        for vx in vallees:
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
    sc = map_scale()
    caves = []
    for _ in range(random.randint(int(round(2 * sc)), int(round(4 * sc)))):
        cx = random.randint(150, W - 150)
        rx = random.randint(50, 110)
        ry = random.randint(22, 40)
        cy = heights[cx] + random.randint(ry + 45, ry + 150)
        if cy + ry < WATER_Y - 10:
            pygame.draw.ellipse(mask, (255, 255, 255, 0), (cx - rx, cy - ry, rx * 2, ry * 2))
            caves.append((cx - rx, cy - ry, rx * 2, ry * 2))

    # îles flottantes
    for _ in range(random.randint(int(round(1 * sc)), int(round(2 * sc)))):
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
    for _ in range(int(7000 * sc)):
        x = random.randrange(W)
        y = random.randrange(200, H)
        f = random.uniform(0.75, 1.2)
        c = tuple(int(clamp(v * f, 0, 255)) for v in base_col(y))
        pygame.draw.circle(tex, c, (x, y), random.randint(1, 4))
    for _ in range(int(220 * sc)):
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
        self.hp = START_HP
        self.disp_hp = float(START_HP)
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
        self.poison = 0
        self.tangled = 0             # tours sautés : entravé par les bolas                             # PV perdus par tour (retombées)
        # remplacé par le stock partagé de l'équipe
        self.team_stock = dict(TEAM_STOCK)
        self.locks = {}                             # arme -> raison du blocage

    @property
    def alive(self):
        return self.hp > 0

    def block_reason(self, k):
        """None si l'arme est utilisable, sinon un message."""
        if k in self.locks:
            return self.locks[k]
        c = TEAM_STOCK_WEAPONS.get(k)
        if c is not None:               # réserve commune à toute l'équipe
            return None if self.team_stock.get(c, 0) > 0 else STOCK_EMPTY[c]
        return None if self.ammo.get(k, 0) != 0 else "Pas de munitions"

    def can_use(self, k):
        return self.block_reason(k) is None

    def use_ammo(self, k):
        c = TEAM_STOCK_WEAPONS.get(k)
        if c is not None:
            self.team_stock[c] = max(0, self.team_stock.get(c, 0) - 1)
        elif self.ammo.get(k, 0) > 0:
            self.ammo[k] -= 1

    def ammo_str(self, k):
        c = TEAM_STOCK_WEAPONS.get(k)
        if c is not None:
            return str(self.team_stock.get(c, 0))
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
        self.trap = False                   # âge de pierre : fosse à pieux au lieu d'une mine


class Dynamite(Prop):
    r = 8

    def __init__(self, x, y, fuse=DYNAMITE_FUSE):
        super().__init__(x, y)
        self.fuse = float(fuse)


class Hole:
    """Singularité : aspire tout ce qui passe, puis implose."""

    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)
        self.t = SING_FUSE_LIFE
        self.age = 0.0
        self.alive = True


class Strike:
    """Frappe orbitale : le rayon tombe quand le compte à rebours s'achève."""

    def __init__(self, x, y, team):
        self.x, self.y = float(x), float(y)
        self.t = ORBITAL_DELAY
        self.team = team
        self.alive = True


class Crate(Prop):
    r = CRATE_SIZE // 2

    def __init__(self, x, y, kind, amount):
        super().__init__(x, y)
        self.kind = kind
        self.amount = amount


class NukeCase(Prop):
    """Valise nucléaire : perchée sur un sommet difficile d'accès, ou enterrée."""
    r = 11

    def __init__(self, x, y):
        super().__init__(x, y)
        self.t = random.uniform(0, 6.0)
        self.buried = False          # enfouie : il faut creuser pour la dégager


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
        self.vx = 0.0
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


_TEXT_ID = [0]


class FloatText:
    def __init__(self, x, y, text, color, owner=None, amount=0, life=1.6):
        self.x, self.y = x, y
        self.text, self.color = text, color
        self.owner, self.amount = owner, amount
        self.life = life
        self.age = 0.0
        _TEXT_ID[0] += 1
        self.nid = _TEXT_ID[0]          # identifiant réseau


def new_input():
    """État des commandes d'une équipe pour une image."""
    return {"move": 0, "aim": 0, "slow": False, "wheel": False, "acts": []}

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
            p.vx += wind * WIND_FACTOR.get(p.kind, 1.0) * h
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
    if kind == "spear":
        power *= SPEAR_SPEED_BONUS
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

def grid_pick_index(cells, mouse_pos, courant):
    """Case du tableau sous le pointeur ; hors du tableau, la sélection ne bouge pas."""
    for i, r in cells:
        if r.collidepoint(mouse_pos):
            return i
    return courant


# Sections du tableau des armes, dans l'ordre de WEAPONS
WEAPON_SECTIONS = [
    ("Armes modernes", lambda k: k not in STONE_WEAPONS and k not in FUTURE_WEAPONS and k != "nuke"),
    ("Âge de pierre", lambda k: k in STONE_WEAPONS),
    ("Armes du futur", lambda k: k in FUTURE_WEAPONS),
    ("Armageddon", lambda k: k == "nuke"),
]
CELL_W, CELL_H, CELL_GAP = 116, 70, 7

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
        self._skies = {}            # ciels redimensionnés pour les vues zoomées

        self.far = self.make_hills((160, 185, 215), WORLD_H * 0.44, 95)
        self.near = self.make_hills((115, 155, 170), WORLD_H * 0.56, 70)
        self.span = WIN_W + 300 + (WORLD_W - WIN_W) * 0.15
        self.clouds = []
        for _ in range(int(9 * max(1.0, map_scale() * 0.8))):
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

    def sky_for(self, size):
        """Ciel à la taille de la surface de rendu (la vue change avec le zoom)."""
        sky = self._skies.get(size)
        if sky is None:
            sky = pygame.transform.smoothscale(self.sky, size).convert()
            self._skies[size] = sky
        return sky

    def draw(self, s, camx, camy):
        size = s.get_size()
        s.blit(self.sky if size == self.sky.get_size() else self.sky_for(size), (0, 0))
        for c in self.clouds:
            s.blit(c[3], (c[0] - camx * 0.15, c[1] - camy * 0.15))
        s.blit(self.far, (-camx * 0.25, -camy * 0.25))
        s.blit(self.near, (-camx * 0.5, -camy * 0.5))

# ============================================================
# Jeu
# ============================================================
class Game:
    def __init__(self, screen, settings=None, is_client=False, record_fx=False, seed=None,
                 local_teams=None, force_human=()):
        self.screen = screen
        self.st = dict(BASE_SETTINGS if settings is None else settings)
        self.is_client = is_client          # client LAN : n'exécute aucune simulation
        self.net_fx = [] if record_fx else None
        self.inputs = {}                    # équipe -> état des commandes
        # équipes pilotées par le clavier de cette machine
        self.local_teams = set(range(len(TEAMS))) if local_teams is None else set(local_teams)
        self.force_human = set(force_human)  # équipes tenues par un joueur distant
        self.net_msg = ""                   # message réseau affiché dans le HUD
        self.font = pygame.font.SysFont(FONT_NAMES, 16)
        self.font_b = pygame.font.SysFont(FONT_NAMES, 14, bold=True)
        self.small = pygame.font.SysFont(FONT_NAMES, 13)
        self.big = pygame.font.SysFont(FONT_NAMES, 26, bold=True)
        self.huge = pygame.font.SysFont(FONT_NAMES, 50, bold=True)
        self.water_surf = pygame.Surface((WIN_W, 90), pygame.SRCALPHA)
        self.running = True
        self.back_to_menu = False
        self.show_help = False
        self.zoom_i = ZOOM_DEFAULT
        self.zoom = 1.0
        self.view = None            # surface de rendu quand la vue n'est pas à l'échelle 1
        self.vw, self.vh = float(WIN_W), float(WIN_H)
        self.zoom_msg = 0.0
        self.reset(seed)

    # ---------------------------------------------------- zoom
    def update_view(self):
        """Dimensions de la portion de monde visible, selon le zoom."""
        self.vw, self.vh = WIN_W / self.zoom, WIN_H / self.zoom
        if abs(self.zoom - 1.0) < 1e-6:
            self.view = None
        else:
            size = (int(math.ceil(self.vw)), int(math.ceil(self.vh)))
            if self.view is None or self.view.get_size() != size:
                self.view = pygame.Surface(size).convert()
        self.water_surf = pygame.Surface((int(self.vw) + 2, 90), pygame.SRCALPHA)

    def clamp_camera(self):
        """Garde la vue dans le monde ; carte plus petite que l'écran : on centre."""
        hx, hy = WORLD_W - self.vw, WORLD_H - self.vh
        self.camx = hx / 2 if hx < 0 else clamp(self.camx, 0, hx)
        self.camy = hy / 2 if hy < 0 else clamp(self.camy, 0, hy)

    def set_zoom(self, delta):
        i = int(clamp(self.zoom_i + delta, 0, len(ZOOM_LEVELS) - 1))
        if i == self.zoom_i:
            return
        cx, cy = self.camx + self.vw / 2, self.camy + self.vh / 2   # on garde le centre de l'image
        self.zoom_i = i
        self.zoom = ZOOM_LEVELS[i]
        self.update_view()
        self.camx, self.camy = cx - self.vw / 2, cy - self.vh / 2
        self.clamp_camera()
        self.zoom_msg = 1.4

    # ---------------------------------------------------- partie
    def reset(self, seed=None):
        st = self.st
        apply_settings(st)
        # la carte est tirée d'une graine, pour que l'hôte et les clients aient le même terrain
        self.map_seed = random.randrange(1 << 30) if seed is None else int(seed)
        state = random.getstate()
        random.seed(self.map_seed)
        terrain, caves = make_terrain(generate_heights())
        random.setstate(state)
        self.terrain = terrain.convert_alpha()
        self.backdrop = make_backdrop(caves)
        self.bg = Background()

        self.allowed = arsenal_set(st["arsenal"])
        if st.get("nuke"):
            self.allowed.add("nuke")        # la valise est toujours utilisable en Armageddon
        else:
            self.allowed.discard("nuke")
        self.bots = PLAYER_MODES[st["players"]][1]
        self.counts = (max(1, int(st["worms0"])), max(1, int(st["worms1"])))

        self.worms = []
        for team, x, idx in self.spawn_layout():
            is_bot = self.bots[team] and team not in self.force_human
            w = Worm(x, team, f"{'RB'[team]}{idx + 1}", is_bot=is_bot)
            w.place(self.terrain)
            for k in WEAPONS:
                if k not in self.allowed:
                    w.locks[k] = "Arme absente de cet arsenal"
            if not st.get("nuke"):
                w.locks["nuke"] = "Mode Armageddon désactivé"
            if not w.can_use(w.weapon):
                w.weapon = next((k for k in WEAPONS if w.can_use(k)), "bazooka")
            self.worms.append(w)

        self.projectiles, self.mines, self.dynamites, self.crates, self.graves = [], [], [], [], []
        self.holes, self.strikes, self.beams = [], [], []       # singularités, frappes, rayons
        self.particles, self.texts, self.tracers, self.flashes, self.rings = [], [], [], [], []
        self.flames, self.planes = [], []
        self.burst = None            # rafale de mitraillette en cours
        self.target = None           # cible choisie à la souris

        self.nukes = []                 # valises posées sur la carte
        self.pending_nuke = 0           # valises à reposer (tombées à l'eau)
        self.nuke_timer = 0.0           # compte à rebours de la valise amorcée
        self.nuke_pos = None            # position de la valise amorcée
        self.nuke_hold = 0.0            # temps de contemplation du cratère
        self.nuke_focus = None
        self.nuked = False              # le monde est-il irradié ?
        self.white_flash = 0.0
        self.fallout_t = 0.0
        self.mushrooms = []             # champignons atomiques [x, y, âge]
        self.poison_round = 0
        self.pending_msg = None         # message à afficher au prochain tour (entrave)
        for _ in range(int(st.get("nuke", 0))):
            self.spawn_nuke_case()

        self.place_map_mines(MAP_MINES)

        self.turn_team = 0
        self.turn_count = 0
        self.round_no = 0
        self.sd_active = False
        self.sd_round = 0
        self.water_target = float(WATER_Y)
        stocks = [dict(TEAM_STOCK) for _ in TEAMS]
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
        self.inputs = {t: new_input() for t in range(len(TEAMS))}
        if self.net_fx is not None:
            self.net_fx = []
        self.start_turn()
        cw = self.current
        self.zoom_i = int(clamp(self.st.get("zoom", ZOOM_DEFAULT), 0, len(ZOOM_LEVELS) - 1))
        self.zoom = ZOOM_LEVELS[self.zoom_i]
        self.update_view()
        self.camx, self.camy = cw.x - self.vw / 2, cw.y - self.vh / 2
        self.clamp_camera()

    def spawn_layout(self):
        """Renvoie [(équipe, x, indice dans l'équipe)] selon le mode de placement."""
        mode = PLACEMENTS[self.st["placement"]][1]
        taken, out = [], []
        if mode == "mixed":
            n = self.counts[0] + self.counts[1]
            slots = [0.06 + 0.88 * (i + 0.5) / n for i in range(n)]
            random.shuffle(slots)
            k = 0
            for team in (0, 1):
                for i in range(self.counts[team]):
                    out.append((team, self.pick_spawn_x(slots[k], taken, 0.02), i))
                    k += 1
        else:
            for team in (0, 1):
                n = self.counts[team]
                for i in range(n):
                    base = 0.05 if team == 0 else 0.57
                    out.append((team, self.pick_spawn_x(base + 0.38 * (i + 0.5) / n, taken), i))
        return out

    def pick_spawn_x(self, frac, taken, spread=0.05):
        """Cherche un x praticable (hors de l'eau, sans voisin trop proche)."""
        found = None
        for _ in range(60):
            x = clamp(WORLD_W * (frac + random.uniform(-spread, spread)), 45, WORLD_W - 45)
            if any(abs(x - t) < 42 for t in taken):
                continue
            if settle_on_ground(self.terrain, x, 0, WORM_R) > WATER_Y - 26:
                continue
            found = x
            break
        if found is None:
            found = clamp(WORLD_W * frac, 45, WORLD_W - 45)
        taken.append(found)
        return found

    def pick_next_worm(self):
        """Alterne les équipes ; chaque équipe fait tourner ses vers.
        Un ver entravé par les bolas saute son tour."""
        for strict in (True, False):        # 2e passe sans entrave : jamais de blocage
            for _ in range(2):
                team = self.turn_team
                self.turn_team = 1 - self.turn_team
                members = [w for w in self.worms if w.team == team]
                if not any(w.alive for w in members):
                    continue
                libres = [w for w in members if w.alive and w.tangled <= 0]
                if strict:
                    for w in members:       # l'entrave se dissipe d'un tour d'équipe
                        if w.alive and w.tangled > 0:
                            w.tangled -= 1
                    if not libres:
                        self.pending_msg = (f"Équipe {TEAMS[team][0]} entravée : tour sauté",
                                            (190, 225, 255))
                        continue
                for i in range(len(members)):
                    idx = (self.team_next[team] + i) % len(members)
                    w = members[idx]
                    if w.alive and (not strict or w in libres):
                        self.team_next[team] = idx + 1
                        return w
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
        self.bot = {"stage": "think", "t": 0.0, "plan": None, "moved": False,
                    "goal": None, "jumps": 0}
        self.cam_focus = None
        self.target = None
        self.turn_count += 1
        self.round_no = (self.turn_count + 1) // 2
        if "holy_grenade" in self.allowed:
            for worm in self.worms:
                if self.turn_count < HOLY_UNLOCK_TURN:
                    worm.locks["holy_grenade"] = f"Sainte grenade : dispo au tour {HOLY_UNLOCK_TURN}"
                else:
                    worm.locks.pop("holy_grenade", None)
            if self.turn_count == HOLY_UNLOCK_TURN:
                self.texts.append(FloatText(w.x, w.y - 80, "Sainte grenade disponible !", YELLOW, life=2.5))
        if not w.can_use(w.weapon):
            w.weapon = next((k for k in WEAPONS if w.can_use(k)), "bazooka")
        self.banner = (f"Au tour de {w.name}" + (" (bot)" if w.is_bot else ""), 2.0, TEAMS[w.team][1])
        if self.pending_msg is not None:            # une équipe vient de sauter son tour
            self.banner = (self.pending_msg[0], 2.6, self.pending_msg[1])
            self.pending_msg = None
        if len([c for c in self.crates if c.alive]) < CRATE_MAX and random.random() < CRATE_CHANCE:
            self.spawn_crate()
        while self.pending_nuke > 0:    # une valise tombée à l'eau est remplacée
            self.pending_nuke -= 1
            if self.spawn_nuke_case() is not None:
                self.texts.append(FloatText(self.nukes[-1].x, self.nukes[-1].y - 40,
                                            "Nouvelle valise larguée", (170, 255, 150), life=2.6))
        if self.round_no > self.poison_round:
            self.poison_round = self.round_no
            self.apply_poison()
        self.update_sudden_death()      # après la bannière de tour : elle peut la remplacer

    def place_map_mines(self, count):
        """Sème les mines (les pièges à l'âge de pierre) sur toute la largeur de la carte.

        Une bande par mine : la carte est découpée en tranches égales et chacune
        reçoit la sienne. Sans ça, un simple tirage au hasard refusé près des vers
        laissait tous les engins s'entasser dans le seul couloir resté libre.
        """
        if count <= 0:
            return
        trap = "trap" in self.allowed       # à l'âge de pierre, ce sont des pièges
        x0, x1 = 80.0, float(WORLD_W - 80)
        band = (x1 - x0) / count
        for i in range(count):
            for essai in range(36):
                if essai < 22:              # d'abord dans sa propre bande
                    x = random.uniform(x0 + band * i, x0 + band * (i + 1))
                else:                       # puis n'importe où si la bande est impraticable
                    x = random.uniform(x0, x1)
                near = 80 if essai < 30 else 46      # distance mini à un ver, relâchée en fin de course
                if any(abs(x - w.x) < near for w in self.worms if w.alive):
                    continue
                if any(abs(x - m.x) < 34 for m in self.mines):
                    continue
                y = settle_on_ground(self.terrain, x, 0, MINE_R)
                if y >= WATER_Y - 10:       # tombée à l'eau : on retente ailleurs
                    continue
                m = Mine(x, y, None)
                m.armed = True
                m.trap = trap
                self.mines.append(m)
                break

    # ---------------------------------------------------- Armageddon
    def worm_gap(self, x):
        """Distance horizontale au ver vivant le plus proche."""
        d = [abs(w.x - x) for w in self.worms if w.alive]
        return min(d) if d else WORLD_W

    def dig_depth(self, x, y, limit=175):
        """Épaisseur de matière sous la surface, en partant du point (x, y)."""
        thick, yy = 0, y + 2
        while thick < limit and is_solid(self.terrain, x, yy):
            yy += 5
            thick += 5
        return thick

    def nuke_spot(self, buried=False):
        """Un perchoir difficile d'accès, ou un massif assez épais pour y enterrer la valise."""
        step = 10
        xs = list(range(95, WORLD_W - 95, step))      # jamais collée au bord de la carte
        top = {x: self.ground_top(x) for x in xs}        # relevé grossier du terrain
        # on cherche d'abord un coin bien à l'écart, puis on assouplit si la carte est étroite
        for min_gap, min_apart in ((170, 220), (110, 140), (60, 80), (0, 0)):
            best, best_score = None, -1e9
            for x in xs:
                y = top[x]
                if y >= WATER_Y - (100 if buried else 40):   # sous l'eau ou presque
                    continue
                if any(abs(x - n.x) < min_apart for n in self.nukes):
                    continue
                gap = self.worm_gap(x)
                if gap < min_gap:                        # jamais à portée de main
                    continue
                # il faut un minimum de replat pour y poser la valise (inutile si elle est enterrée)
                flat = sum(1 for d in (-30, -20, 20, 30) if abs(top.get(x + d, y + 99) - y) < 16)
                if flat == 0 and min_gap > 0 and not buried:
                    continue
                # relief local : de combien ce point domine-t-il ses environs ?
                around = [top[x + d] for d in (-180, -120, -70, 70, 120, 180) if x + d in top]
                if not around:
                    continue
                relief = clamp(sum(a - y for a in around) / len(around), -250.0, 420.0)
                # épaisseur de matière sous le point : une île flottante est fine,
                # un massif profond est au contraire idéal pour enfouir la valise
                thick = self.dig_depth(x, y, 175 if buried else 110)
                if buried:
                    if thick < 95:                       # pas assez de matière pour l'enfouir
                        continue
                    score = relief * 0.85                # sous une butte plutôt qu'en plaine
                    score += min(thick, 175) * 1.15      # le plus profond possible
                    score += min(gap, 600) * 0.16        # à l'écart des vers
                    score += random.uniform(0, 60)
                else:
                    score = relief * 1.35                # dominer le terrain alentour
                    score += (WATER_Y - y) * 0.26        # haut au-dessus de l'eau
                    score += (4 - flat) * 45             # perchoir étroit
                    score += min(gap, 600) * 0.12        # à l'écart des vers
                    if thick < 75:
                        score += 230                     # île flottante : jackpot
                    score += random.uniform(0, 60)
                if score > best_score:
                    best, best_score = (float(x), y), score
            if best is not None:
                return best
        return None

    def spawn_nuke_case(self, buried=None):
        """Pose une valise : perchée en hauteur, ou enterrée dans un massif."""
        if buried is None:
            buried = random.random() < NUKE_BURY_CHANCE
        spot = self.nuke_spot(buried)
        if spot is None and buried:                  # aucun massif assez épais : on la perche
            buried = False
            spot = self.nuke_spot(False)
        if spot is None:
            return None
        x, y = spot
        if buried:
            thick = self.dig_depth(x, y)
            depth = clamp(random.uniform(38, 78), 26.0, max(26.0, thick - 24.0))
            case = NukeCase(x, min(y + depth, WATER_Y - 18))
            case.buried = True
        else:
            case = NukeCase(x, settle_on_ground(self.terrain, x, 0, NukeCase.r))
        case.grounded = True
        self.nukes.append(case)
        self.minimap_dirty = True
        return case

    def arm_nuke(self, cw):
        self.nuke_pos = (cw.x, cw.y + 4)
        self.nuke_timer = NUKE_FUSE
        self.banner = (f"{cw.name} amorce la valise nucléaire !", 3.0, (160, 255, 120))
        self.shake = max(self.shake, 4.0)
        self.texts.append(FloatText(cw.x, cw.y - 60, "ARMAGEDDON", (170, 255, 140), life=2.4))

    def nuke_blast(self, x, y):
        self.nuked = True
        self.nuke_hold = NUKE_HOLD
        self.nuke_focus = (x, y)
        self.fx("nuke_fx", x, y)
        self.explode(x, y, NUKE_CRATER, NUKE_RADIUS, NUKE_MAX_DMG)
        for w in self.worms:
            if w.alive:
                w.poison = max(w.poison, POISON_DMG)
        self.banner = ("RETOMBÉES RADIOACTIVES — tout le monde est irradié", 4.5, (150, 255, 120))

    def nuke_fx(self, x, y):
        """Éclair, souffle, champignon, débris et retombées."""
        self.white_flash = NUKE_FLASH
        self.fallout_t = max(self.fallout_t, NUKE_FALLOUT)
        self.mushrooms.append([x, y, 0.0])
        self.shake = max(self.shake, 30.0)
        self.flashes.append([x, y, NUKE_RADIUS * 0.8, 1.0, 1.0, (255, 252, 235)])
        for i in range(4):                                  # ondes de choc successives
            self.rings.append([x, y, 30 + i * 45, NUKE_RADIUS * (1.1 + 0.45 * i),
                               0.85 + i * 0.35, 0.85 + i * 0.35])
        col = self.ground_color(x, y, 40)
        P = self.particles
        for _ in range(150):                                # boule de feu
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(60, 620)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.5, 1.4),
                              None, random.uniform(7, 20), grav=-150, drag=2.0, kind="fire"))
        for _ in range(120):                                # débris projetés très loin
            a = random.uniform(math.pi * 1.02, math.pi * 1.98)
            sp = random.uniform(220, 780)
            f = random.uniform(0.6, 1.2)
            c = tuple(int(clamp(v * f, 0, 255)) for v in col)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(1.2, 2.6),
                              c, random.uniform(2, 6), grav=GRAVITY, kind="debris"))
        for _ in range(70):                                 # poussière au ras du sol
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(120, 520)
            g = random.randint(95, 150)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp * 0.25, random.uniform(1.6, 3.4),
                              (g, g - 10, g - 25), random.uniform(10, 22), grav=-18, drag=0.9,
                              kind="smoke", grow=26))
        for _ in range(45):                                 # éclats verts radioactifs
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(80, 420)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.6, 1.5),
                              (150, 255, 130), 3, grav=120, drag=1.2, kind="spark"))

    def apply_poison(self):
        """Dégâts des retombées, au début de chaque tour."""
        for w in self.worms:
            if w.alive and w.poison > 0:
                self.damage(w, w.poison)
                for _ in range(8):
                    a = random.uniform(-math.pi, 0)
                    self.particles.append(Particle(w.x, w.y - 4, math.cos(a) * 45, math.sin(a) * 45,
                                                   random.uniform(0.6, 1.1), (130, 240, 120), 3,
                                                   grav=-30, drag=1.5, kind="smoke", grow=7))

    def spawn_crate(self):
        x = random.randint(60, WORLD_W - 60)
        # ni sainte grenade ni valise nucléaire dans les caisses
        pool = [k for k in WEAPONS[1:] if k not in TEAM_STOCK_WEAPONS and k in self.allowed]
        limites = [k for k in pool if START_AMMO.get(k, 0) >= 0]   # inutile d'offrir l'arme infinie
        pool = limites or pool
        if random.random() < 0.3 or not pool:
            kind, amount = "health", HEALTH_CRATE_HP
        else:
            # une arme puissante sort deux fois moins souvent, et jamais par deux
            poids = [1 if k in AMMO_CAP else 2 for k in pool]
            kind = random.choices(pool, weights=poids)[0]
            amount = 1 if kind in AMMO_CAP or kind in ("teleport", "mine", "trap") \
                else random.choice([1, 2])
        self.crates.append(Crate(x, -30, kind, amount))

    # ---------------------------------------------------- mort subite
    def sd_mode(self):
        """'hp', 'water', 'both' ou None si la mort subite est désactivée."""
        if not self.st["sd_turn"]:
            return None
        return SD_MODES[self.st["sd_mode"]][1]

    def sd_label(self):
        """Texte affiché dans le HUD."""
        mode = self.sd_mode()
        if mode is None:
            return None, GRAY
        if self.sd_active:
            return "MORT SUBITE", (255, 95, 85)
        left = self.st["sd_turn"] - self.round_no
        col = (255, 170, 70) if left <= 3 else (190, 200, 215)
        return f"Mort subite dans {max(0, left)} tour(s)", col

    def update_sudden_death(self):
        """Déclenche la mort subite puis fait monter l'eau à chaque nouveau tour."""
        mode = self.sd_mode()
        if mode is None:
            return
        if not self.sd_active:
            if self.round_no < self.st["sd_turn"]:
                return
            self.sd_active = True
            self.sd_round = self.round_no
            self.banner = ("MORT SUBITE !", 3.2, (255, 80, 70))
            self.shake = 9.0
            if mode in ("hp", "both"):
                for w in self.worms:
                    if w.alive and w.hp > SD_HP:
                        w.hp = SD_HP
                        self.texts.append(FloatText(w.x, w.y - 52, f"{SD_HP} PV !", (255, 95, 85), life=2.2))
            if mode in ("water", "both"):
                self.raise_water()
            self.fx("spark_burst", self.current.x, self.current.y - 20, 40, (255, 90, 80),
                    40, 220, 0.8, 0.0, 1.5, 0.0, 6.2832, 3)
            return
        if mode in ("water", "both") and self.round_no > self.sd_round:
            self.sd_round = self.round_no
            self.raise_water()

    def raise_water(self):
        self.water_target = max(WATER_CEILING, self.water_target - WATER_RISE)

    def update_water(self, dt):
        global WATER_Y
        if WATER_Y > self.water_target:
            WATER_Y = max(self.water_target, WATER_Y - WATER_RISE_SPEED * dt)
            self.minimap_dirty = True
            if random.random() < 0.5:
                x = self.camx + random.uniform(0, self.vw)
                self.particles.append(Particle(x, WATER_Y + 2, random.uniform(-20, 20), -random.uniform(20, 70),
                                               0.6, (190, 225, 255), 2, grav=260))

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

    def to_menu(self):
        self.back_to_menu = True
        self.running = False

    def match_summary(self):
        st = self.st
        return (f"{self.counts[0]} vs {self.counts[1]}  ·  {st['hp']} PV  ·  "
                f"{st['turn_time']} s/tour  ·  {max(1, self.round_no)} tours joués")

    # ---------------------------------------------------- entrées
    def local_turn(self):
        """Le ver qui joue est-il piloté par le clavier de cette machine ?"""
        cw = self.current
        return (cw is not None and cw.alive and not cw.is_bot and not self.game_over
                and not self.paused and cw.team in self.local_teams)

    def host_only(self):
        """Les commandes de partie (pause, relance) sont réservées à l'hôte."""
        return not self.is_client

    def act(self, action):
        """Empile une commande pour le ver courant (jouée ici ou envoyée à l'hôte)."""
        cw = self.current
        if cw is None:
            return
        self.inputs.setdefault(cw.team, new_input())["acts"].append(action)

    def read_keys(self):
        """Relit l'état continu du clavier pour les équipes locales."""
        keys = pygame.key.get_pressed()
        move = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        aim = int(keys[pygame.K_UP]) - int(keys[pygame.K_DOWN])
        slow = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        if self.wheel_open or not self.local_turn():
            move = aim = 0
        for team in self.local_teams:
            inp = self.inputs.setdefault(team, new_input())
            inp["move"], inp["aim"], inp["slow"] = move, aim, slow
            inp["wheel"] = self.wheel_open

    def handle_events(self):
        cw = self.current
        human = self.local_turn()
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
                        self.to_menu()
                elif k == pygame.K_m and (self.paused or self.game_over):
                    self.to_menu()
                elif k == pygame.K_q and (self.paused or self.game_over):
                    self.running = False
                elif k == pygame.K_p and not self.game_over and self.host_only():
                    self.paused = not self.paused
                elif k == pygame.K_h:
                    self.show_help = not self.show_help
                elif (k == pygame.K_F5 or (k == pygame.K_r and self.game_over)) and self.host_only():
                    self.restart()
                    return
                elif not human:
                    continue
                elif k in (pygame.K_KP_PLUS, pygame.K_PLUS, pygame.K_EQUALS):
                    self.set_zoom(1)
                elif k in (pygame.K_KP_MINUS, pygame.K_MINUS):
                    self.set_zoom(-1)
                elif k == pygame.K_TAB and self.phase == "play" and not self.charging:
                    self.wheel_open = True
                elif k == pygame.K_SPACE and self.phase == "play" and not self.wheel_open:
                    self.act(["fire_down"])
                elif k in (pygame.K_w, pygame.K_RETURN) and self.phase in ("play", "retreat") and not self.charging:
                    self.act(["jump"])
                elif pygame.K_0 <= k <= pygame.K_9 and self.phase == "play" and not self.charging:
                    idx = 9 if k == pygame.K_0 else k - pygame.K_1
                    keys = self.weapon_keys()
                    if idx < len(keys):
                        self.act(["weapon", keys[idx]])
            elif ev.type == pygame.KEYUP:
                if ev.key == pygame.K_TAB:
                    self.wheel_open = False
                elif ev.key == pygame.K_SPACE and human and self.phase == "play":
                    self.act(["fire_up"])
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1 and self.wheel_open and human:
                    self.act(["weapon", self.wheel_list()[min(self.wheel_sel, len(self.wheel_list()) - 1)]])
                    self.wheel_open = False
                elif ev.button == 1 and human and self.phase == "play" and cw.weapon in TARGET_WEAPONS \
                        and not self.charging:
                    tx, ty = self.mouse_world(ev.pos)
                    self.act(["target", tx, ty])
            elif ev.type == pygame.MOUSEMOTION:
                if ev.buttons[2]:
                    self.camx -= ev.rel[0] / self.zoom
                    self.camy -= ev.rel[1] / self.zoom
                    self.cam_free = True
            elif ev.type == pygame.MOUSEWHEEL:
                arme = (self.wheel_open or (pygame.key.get_mods() & pygame.KMOD_CTRL)) \
                    and human and self.phase == "play" and not self.charging
                if arme:                        # roulette ouverte ou Ctrl : on change d'arme
                    i = WEAPONS.index(cw.weapon)
                    for _ in range(len(WEAPONS)):
                        i = (i - (1 if ev.y > 0 else -1)) % len(WEAPONS)
                        if cw.can_use(WEAPONS[i]):
                            break
                    self.act(["weapon", WEAPONS[i]])
                else:                           # sinon la molette zoome
                    self.set_zoom(1 if ev.y > 0 else -1)
        self.read_keys()

    def restart(self):
        self.reset()

    # ---------------------------------------------------- application des commandes
    def do_action(self, cw, a):
        kind = a[0]
        if kind == "jump":
            if self.phase in ("play", "retreat") and not self.charging:
                self.jump(cw)
        elif kind == "weapon":
            if self.phase == "play" and not self.charging and a[1] in WEAPONS:
                self.select_weapon(cw, a[1])
        elif kind == "target":
            if self.phase == "play" and cw.weapon in TARGET_WEAPONS and not self.charging:
                self.target = (clamp(a[1], 20, WORLD_W - 20), clamp(a[2], 0, WORLD_H - 1))
        elif kind == "fire_down":
            if self.phase != "play" or self.charging:
                return
            if not cw.can_use(cw.weapon):
                self.texts.append(FloatText(cw.x, cw.y - 60, cw.block_reason(cw.weapon), WHITE))
            elif self.target_problem(cw.weapon):
                self.texts.append(FloatText(cw.x, cw.y - 60, self.target_problem(cw.weapon), WHITE))
            elif cw.weapon in CHARGE_WEAPONS:
                self.charging = True
                self.charge_power = CHARGE_START
            else:
                self.fire()
        elif kind == "fire_up":
            if self.charging and self.phase == "play":
                self.fire(self.charge_power)

    def drive(self, cw, dt, allow_aim=True):
        """Applique les commandes (locales ou réseau) de l'équipe du ver courant."""
        inp = self.inputs.setdefault(cw.team, new_input())
        acts, inp["acts"] = inp["acts"], []
        for a in acts:
            try:
                self.do_action(cw, a)
            except Exception:
                pass
        if inp["wheel"]:
            return
        if not self.charging and inp["move"]:
            self.walk(cw, 1 if inp["move"] > 0 else -1, dt)
        if allow_aim and inp["aim"]:
            speed = 25 if inp["slow"] else 70
            cw.aim = clamp(cw.aim + (1 if inp["aim"] > 0 else -1) * speed * dt, -85.0, 90.0)

    def wheel_list(self):
        """Armes présentées dans le tableau : celles de l'arsenal de la partie."""
        lst = [k for k in WEAPONS if k in self.allowed]
        return lst or list(WEAPONS)

    def weapon_keys(self):
        """Armes accessibles aux touches 1-9 et 0."""
        return self.wheel_list()[:10]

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

    # ---------------------------------------------------- tir
    def mouse_world(self, pos=None):
        """Position de la souris dans le monde (un clic sur la mini-carte vise loin)."""
        mx, my = pos if pos is not None else pygame.mouse.get_pos()
        x0, y0, mw, mh = MINIMAP_RECT
        if x0 <= mx < x0 + mw and y0 <= my < y0 + mh:
            wx, wy = (mx - x0) * WORLD_W / mw, (my - y0) * WORLD_H / mh
        else:
            wx, wy = mx / self.zoom + self.camx, my / self.zoom + self.camy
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
        self.phase = "retreat"      # avant de résoudre l'arme : les dégâts immédiats cadrent la cible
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
        elif k in ("mine", "trap"):
            m = Mine(cw.x + cw.facing * 16, cw.y, cw.team)
            m.trap = k == "trap"
            self.mines.append(m)
        elif k == "dynamite":
            self.dynamites.append(Dynamite(cw.x + cw.facing * 12, cw.y))
        elif k in ("napalm", "airstrike", "pterodactyl", "drone"):
            self.planes.append(self.make_plane(cw, k))
        elif k == "sling":
            base = world_angle(cw)
            for _ in range(SLING_SHOTS):
                a = math.radians(base + random.uniform(-SLING_SPREAD, SLING_SPREAD))
                sdx, sdy = math.cos(a), -math.sin(a)
                self.projectiles.append(Projectile(cw.x + sdx * (WORM_R + 6), cw.y + sdy * (WORM_R + 6),
                                                   sdx * SLING_SPEED, sdy * SLING_SPEED, "sling_stone",
                                                   owner=cw))
            self.shake = max(self.shake, 1.5)
        elif k == "laser":
            self.laser_shot(cw)
        elif k == "railgun":
            self.rail_shot(cw)
        elif k == "repulsor":
            self.repulsor(cw)
        elif k == "orbital":
            cible = self.target or (cw.x + cw.facing * 200, cw.y)
            tx = clamp(cible[0], 30, WORLD_W - 30)
            self.strikes.append(Strike(tx, self.ground_top(tx), cw.team))
            retreat = ORBITAL_DELAY + 0.8
        elif k == "uppercut":
            self.uppercut(cw)
        elif k == "club":
            self.club(cw)
        elif k == "nuke":
            self.arm_nuke(cw)
            retreat = NUKE_FUSE + 0.6
        elif k == "teleport":
            self.teleport(cw)
            retreat = 0.6
        self.retreat_t = (min(0.8, retreat) if k not in ("nuke", "orbital") else retreat) \
            if cw.is_bot else retreat

    def make_plane(self, cw, k):
        cible = self.target or (cw.x + cw.facing * 200, cw.y)
        tx = clamp(cible[0], 30, WORLD_W - 30)
        direction = 1 if tx >= cw.x else -1
        ground = self.ground_top(tx)
        highest = min(self.ground_top(x) for x in range(0, WORLD_W, 25))
        py = clamp(ground - 300, 30, max(30, highest - 70))
        if k == "napalm":
            count, spread, bomb = NAPALM_COUNT, NAPALM_SPREAD_X, "napalm"
        elif k == "pterodactyl":
            count, spread, bomb = PTERO_COUNT, PTERO_SPREAD, "rock_bomb"
        elif k == "drone":
            count, spread, bomb = DRONE_COUNT, DRONE_SPREAD, "drone_bolt"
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
        self.fx("hitscan_fx", sx + dx * 14, sy + dy * 14, ex, ey, crater, bool(hit))
        if not hit:
            return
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

    def hitscan_fx(self, sx, sy, ex, ey, crater, hit):
        self.tracers.append([sx, sy, ex, ey, 0.18])
        self.flashes.append([sx, sy, 16, 0.08, 0.08, (255, 220, 140)])
        if not hit:
            return
        self.carve_at(ex, ey, crater)
        self.spark_burst(ex, ey, 8, (255, 220, 120), 60, 220, 0.3)

    # ---------------------------------------------------- armes futuristes
    def beam(self, shooter, rng, dmg, pierce, dig, width, col, knock=0.0):
        """Rayon continu : il traverse les vers au lieu de s'arrêter au premier."""
        ang = math.radians(world_angle(shooter))
        dx, dy = math.cos(ang), -math.sin(ang)
        x0, y0 = shooter.x + dx * 16, shooter.y + dy * 16
        x, y = x0, y0
        touches, fondu, step = [], 0.0, 4.0
        for _ in range(int(rng / step)):
            nx, ny = x + dx * step, y + dy * step
            if nx < 0 or nx >= WORLD_W or ny < 0 or ny >= WORLD_H:
                break
            if is_solid(self.terrain, nx, ny):
                fondu += step
                if dig >= 0 and fondu > dig:        # le laser finit par être absorbé
                    break
            x, y = nx, ny
            for w in self.worms:
                if (w.alive and w is not shooter and w not in touches
                        and math.hypot(w.x - x, w.y - y) <= WORM_R + 2):
                    touches.append(w)
                    self.damage(w, dmg)
                    if knock:
                        w.vx += dx * knock
                        w.vy += dy * knock * 0.6 - 40
                        w.on_ground = False
            if len(touches) >= pierce:
                break
        self.fx("beam_carve", x0, y0, x, y, width)
        self.fx("beam_fx", x0, y0, x, y, width, col)
        return touches

    def beam_carve(self, x0, y0, x1, y1, width):
        """Perce le terrain le long du rayon (rejoué à l'identique chez les clients)."""
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(d / max(2.0, width * 0.5)))
        touche = False
        for i in range(n + 1):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            if is_solid(self.terrain, x, y):
                carve(self.terrain, x, y, width)
                touche = True
        if touche:
            self.minimap_dirty = True

    def beam_fx(self, x0, y0, x1, y1, width, col):
        self.beams.append([x0, y0, x1, y1, 0.42, 0.42, tuple(col), width])
        self.flashes.append([x1, y1, width * 5.0, 0.2, 0.2, tuple(col)])
        for _ in range(14):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(70, 260)
            self.particles.append(Particle(x1, y1, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.2, 0.5), col, 2, grav=160, kind="spark"))

    def laser_shot(self, cw):
        self.beam(cw, LASER_RANGE, LASER_DMG, LASER_PIERCE, LASER_DIG, LASER_WIDTH, (90, 240, 230))
        self.shake = max(self.shake, 2)

    def rail_shot(self, cw):
        self.beam(cw, RAIL_RANGE, RAIL_DMG, 99, -1, RAIL_WIDTH, (170, 210, 255), knock=RAIL_KNOCK)
        ang = math.radians(world_angle(cw))
        cw.vx -= math.cos(ang) * RAIL_RECOIL            # le recul repousse le tireur
        cw.vy += math.sin(ang) * RAIL_RECOIL * 0.5 - 60
        cw.on_ground = False
        self.shake = max(self.shake, 9)

    def repulsor(self, cw):
        """Onde de choc : peu de dégâts, mais elle envoie tout le monde valser."""
        for w in self.worms:
            if not w.alive or w is cw:
                continue
            d = math.hypot(w.x - cw.x, w.y - cw.y)
            if d > REPULSOR_RADIUS:
                continue
            k = 1.0 - d / REPULSOR_RADIUS
            dx, dy = (w.x - cw.x) / (d or 1.0), (w.y - cw.y) / (d or 1.0)
            dmg = int(REPULSOR_DMG * k)
            if dmg > 0:
                self.damage(w, dmg)
            w.vx += dx * REPULSOR_PUSH * k
            w.vy += dy * REPULSOR_PUSH * k * 0.55 - 150 * k
            w.on_ground = False
        for p in self.projectiles:                      # même les projectiles sont déviés
            d = math.hypot(p.x - cw.x, p.y - cw.y)
            if d < REPULSOR_RADIUS and d > 1:
                k = 1.0 - d / REPULSOR_RADIUS
                p.vx += (p.x - cw.x) / d * REPULSOR_PUSH * k
                p.vy += (p.y - cw.y) / d * REPULSOR_PUSH * k
        self.fx("repulsor_fx", cw.x, cw.y)
        self.shake = max(self.shake, 7)

    def repulsor_fx(self, x, y):
        for i in range(4):
            self.rings.append([x, y, 10.0 + i * 12, REPULSOR_RADIUS, 0.5 + i * 0.08,
                               0.5 + i * 0.08, (140, 215, 255)])
        self.flashes.append([x, y, 90, 0.25, 0.25, (190, 235, 255)])
        for _ in range(34):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(140, 440)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.3, 0.8), (150, 220, 255),
                                           random.uniform(2, 4), grav=120, drag=1.6, kind="spark"))

    def sing_open(self, x, y):
        self.flashes.append([x, y, 120, 0.3, 0.3, (190, 140, 255)])
        for i in range(3):
            self.rings.append([x, y, 120.0 - i * 20, 12.0, 0.45, 0.45, (175, 120, 250)])
        self.shake = max(self.shake, 5)

    def sing_collapse(self, x, y):
        self.flashes.append([x, y, 260, 0.45, 0.45, (215, 180, 255)])
        for i in range(4):
            self.rings.append([x, y, 10.0, SING_RADIUS * 1.2, 0.55 + i * 0.07,
                               0.55 + i * 0.07, (190, 150, 255)])
        for _ in range(60):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(120, 520)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.4, 1.1), (185, 135, 250),
                                           random.uniform(2, 5), grav=200, drag=1.1, kind="spark"))

    def orbital_blast(self, x):
        """Colonne de lumière : elle vaporise tout sur sa verticale."""
        ground = self.ground_top(x)
        self.fx("beam_carve", x, max(0.0, ground - 260), x, ground + 30, ORBITAL_BORE)
        for w in self.worms:                            # pris dans le rayon
            if w.alive and abs(w.x - x) < ORBITAL_BORE + WORM_R and w.y < ground + 40:
                self.damage(w, ORBITAL_DMG // 2)
        self.explode(x, ground, *EXPLOSIONS["orbital"])
        self.fx("orbital_fx", x, ground)

    def orbital_fx(self, x, ground):
        self.beams.append([x, max(0.0, ground - 1400), x, ground, 0.9, 0.9, (150, 230, 255),
                           ORBITAL_BORE])
        self.flashes.append([x, ground, 260, 0.5, 0.5, (200, 245, 255)])
        for i in range(3):
            self.rings.append([x, ground, 12.0, ORBITAL_RADIUS * 1.15, 0.6 + i * 0.1,
                               0.6 + i * 0.1, (150, 230, 255)])
        for _ in range(45):
            a = random.uniform(-math.pi, 0)
            sp = random.uniform(120, 420)
            self.particles.append(Particle(x, ground, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.4, 1.0), (170, 235, 255),
                                           random.uniform(2, 5), grav=260, kind="spark"))
        self.shake = max(self.shake, 11)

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
        px, py = cw.x + f * 18, cw.y - 6
        self.fx("flash_fx", px, py, 24, 0.15, (255, 230, 170))
        self.fx("spark_burst", px, py, 10, (255, 240, 180), 200, 200, 0.3, 0.0, 3.0,
                -math.pi * 0.9, -math.pi * 0.1)
        self.texts.append(FloatText(px, py - 30, "POW !" if hit else "Raté", YELLOW if hit else WHITE, life=1.0))
        if hit:
            self.shake = max(self.shake, 6)
        cw.vy = -150
        cw.on_ground = False

    def teleport(self, cw):
        tx, ty = self.target
        for x, y in ((cw.x, cw.y), (tx, ty)):
            self.fx("flash_fx", x, y, 40, 0.3, (200, 140, 255))
            self.fx("spark_burst", x, y, 18, (215, 170, 255), 40, 160, 0.6, 0.0, 2.0)
        cw.x, cw.y = float(tx), float(ty)
        cw.vx = cw.vy = 0.0
        cw.on_ground = False

    # ---------------------------------------------------- dégâts / explosions
    def club(self, cw):
        """Massue : un grand coup qui envoie l'adversaire à l'autre bout du décor."""
        f = cw.facing
        hit = False
        for w in self.worms:
            if w.alive and w is not cw:
                if -6 <= (w.x - cw.x) * f <= CLUB_REACH and abs(w.y - cw.y) <= 26:
                    self.damage(w, CLUB_DMG)
                    w.vx = f * CLUB_VX
                    w.vy = -CLUB_VY
                    w.on_ground = False
                    hit = True
        fx, fy = cw.x + f * 20, cw.y - 4
        self.flashes.append([fx, fy, 28, 0.18, 0.18, (235, 205, 150)])
        self.spark_burst(fx, fy, 14, (215, 180, 130), 80.0, 260.0, 0.35, grav=260, drag=2)
        for _ in range(8):
            self.particles.append(Particle(fx, fy + 6, random.uniform(-70, 70), random.uniform(-110, -30),
                                           random.uniform(0.4, 0.8), (150, 125, 95), random.uniform(3, 6),
                                           grav=GRAVITY * 0.4, kind="smoke", grow=8))
        self.texts.append(FloatText(fx, fy - 32, "BOUM !" if hit else "Raté",
                                    YELLOW if hit else WHITE, life=1.0))
        if hit:
            self.shake = max(self.shake, 8)
        cw.vx = -f * 60
        cw.vy = -110
        cw.on_ground = False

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

    # ---------------------------------------------------- effets visuels répliqués
    def fx(self, name, *args):
        """Joue un effet visuel et, côté hôte, l'envoie aux clients."""
        getattr(self, name)(*args)
        if self.net_fx is not None:
            self.net_fx.append([name, list(args)])

    def carve_at(self, x, y, r):
        carve(self.terrain, x, y, r)
        self.minimap_dirty = True

    def flash_fx(self, x, y, r, life, col):
        self.flashes.append([x, y, r, life, life, tuple(col)])

    def spark_burst(self, x, y, n, col, smin=60.0, smax=220.0, life=0.35,
                    grav=300.0, drag=0.0, a0=0.0, a1=6.2832, size=2):
        for _ in range(int(n)):
            a = random.uniform(a0, a1)
            sp = random.uniform(smin, smax)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           life * random.uniform(0.7, 1.3), tuple(col), size,
                                           grav=grav, drag=drag, kind="spark"))

    def ground_color(self, x, y, r):
        for yy in (y + r + 3, y, y - r - 3):
            if is_solid(self.terrain, x, yy):
                c = self.terrain.get_at((int(x), int(yy)))
                return (c[0], c[1], c[2])
        return (120, 85, 55)

    def explode(self, x, y, crater, radius, max_dmg):
        col = self.ground_color(x, y, crater)
        if crater > 0:
            self.fx("carve_at", x, y, crater)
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
        self.fx("explosion_fx", x, y, radius, col)

    def trap_spring(self, x, y):
        """Fosse à pieux : elle empale, elle n'explose pas."""
        crater, radius, dmg = EXPLOSIONS["trap"]
        if crater > 0:
            carve(self.terrain, x, y + 4, crater)
            self.minimap_dirty = True
        for w in self.worms:
            if not w.alive:
                continue
            d = math.hypot(w.x - x, w.y - y)
            if d > radius:
                continue
            k = 1.0 - d / radius
            hit = int(dmg * k)
            if hit > 0:
                self.damage(w, hit)
                w.vx += ((w.x - x) / (d or 1.0)) * 90 * k       # un sursaut, pas un souffle
                w.vy -= 120 * k
                w.on_ground = False
        self.shake = max(self.shake, 5)
        self.fx("trap_fx", x, y)

    def trap_fx(self, x, y):
        """Les pieux jaillissent, le camouflage vole en éclats."""
        P = self.particles
        for _ in range(16):                                      # pieux et branchages
            a = random.uniform(-math.pi * 0.85, -math.pi * 0.15)
            sp = random.uniform(110, 330)
            P.append(Particle(x + random.uniform(-10, 10), y, math.cos(a) * sp, math.sin(a) * sp,
                              random.uniform(0.5, 1.1), (128, 94, 56), random.uniform(2, 5),
                              grav=GRAVITY, kind="debris"))
        for _ in range(12):                                      # feuillage
            a = random.uniform(-math.pi, 0)
            sp = random.uniform(60, 190)
            P.append(Particle(x, y - 2, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.7, 1.4),
                              (86, 140, 60), random.uniform(2, 4), grav=GRAVITY * 0.5, drag=0.8,
                              kind="debris"))
        col = self.ground_color(x, y, 20)
        for _ in range(14):                                      # poussière de la fosse
            a = random.uniform(-math.pi, 0)
            sp = random.uniform(40, 150)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp * 0.5, random.uniform(0.6, 1.2),
                              col, random.uniform(5, 11), grav=-25, drag=1.2, kind="smoke", grow=14))
        self.texts.append(FloatText(x, y - 34, "PIÈGE !", (210, 170, 110), life=1.4))

    def bolas_hit(self, x, y):
        """Les lanières s'enroulent : le ver touché saute son tour."""
        for w in self.worms:
            if not w.alive or math.hypot(w.x - x, w.y - y) > BOLAS_RADIUS:
                continue
            self.damage(w, BOLAS_DMG)
            w.tangled = max(w.tangled, BOLAS_TURNS)
            w.vx *= 0.15
            self.texts.append(FloatText(w.x, w.y - 46, "ENTRAVÉ !", (190, 225, 255), life=2.0))
        self.fx("bolas_fx", x, y)

    def bolas_fx(self, x, y):
        P = self.particles
        for i in range(3):                                       # les trois pierres se détachent
            a = -math.pi / 2 + (i - 1) * 1.1 + random.uniform(-0.2, 0.2)
            sp = random.uniform(90, 200)
            P.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.5, 0.9),
                              (120, 114, 108), 3, grav=GRAVITY, kind="debris"))
        self.spark_burst(x, y, 12, (215, 232, 250), 50.0, 170.0, 0.4, grav=180, drag=1.5)
        for _ in range(8):
            a = random.uniform(0, 2 * math.pi)
            P.append(Particle(x, y, math.cos(a) * random.uniform(20, 70),
                              math.sin(a) * random.uniform(20, 70), random.uniform(0.5, 1.0),
                              (165, 150, 130), random.uniform(4, 8), grav=-15, drag=1.0,
                              kind="smoke", grow=10))
        self.shake = max(self.shake, 3)

    def explosion_fx(self, x, y, radius, debris_col):
        debris_col = tuple(debris_col)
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
        self.fx("splash_fx", x, y, scale)

    def splash_fx(self, x, y, scale=1.0):
        for _ in range(int(14 * scale)):
            self.particles.append(Particle(x + random.uniform(-6, 6), y, random.uniform(-90, 90),
                                           random.uniform(-260, -90) * scale, random.uniform(0.5, 0.9),
                                           (170, 210, 255), random.uniform(2, 4), grav=GRAVITY, kind="dot"))

    def air_burst(self, p):
        """Vrai quand la bombe incendiaire arrive à hauteur d'éclatement du sol ou de l'eau."""
        if p.vy <= 0 or p.age < 0.15:
            return False
        h = getattr(p, "burst_h", NAPALM_BURST_H)
        if p.y + h >= WATER_Y:
            return True
        y = p.y + 16
        while y < p.y + h:
            if is_solid(self.terrain, p.x, y):
                return True
            y += 7
        return False

    def firepot_burst(self, x, y):
        """Le pot de terre se brise : le brasier se répand sur le sol."""
        for _ in range(FIREPOT_FLAMES):
            if len(self.flames) >= MAX_FLAMES:
                break
            fl = Flame(x + random.uniform(-12, 12), y - random.uniform(0, 10))
            fl.vx = random.uniform(-FIREPOT_SCATTER, FIREPOT_SCATTER)
            fl.vy = random.uniform(-150, -40)
            self.flames.append(fl)
        self.flashes.append([x, y, 60, 0.28, 0.28, (255, 185, 85)])
        for _ in range(14):
            a = random.uniform(math.pi, 2 * math.pi)
            sp = random.uniform(50, 210)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.3, 0.7), None, random.uniform(4, 9),
                                           grav=-40, drag=1.4, kind="fire"))
        for _ in range(8):                               # tessons du pot
            a = random.uniform(math.pi * 1.05, math.pi * 1.95)
            sp = random.uniform(90, 240)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.6, 1.2), (128, 82, 52), 3,
                                           grav=GRAVITY, kind="debris"))

    def napalm_burst(self, x, y):
        """Boule de feu en vol : les flammes retombent en pluie sur le sol."""
        for _ in range(FLAMES_PER_BOMB):
            if len(self.flames) >= MAX_FLAMES:
                break
            fl = Flame(x + random.uniform(-10, 10), y + random.uniform(-8, 8))
            fl.vx = random.uniform(-NAPALM_SCATTER, NAPALM_SCATTER)
            fl.vy = random.uniform(-60, 70)
            self.flames.append(fl)
        self.flashes.append([x, y, 80, 0.3, 0.3, (255, 190, 90)])
        for _ in range(22):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(40, 210)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp * 0.7,
                                           random.uniform(0.3, 0.8), None, random.uniform(5, 11),
                                           grav=-60, drag=1.6, kind="fire"))
        for _ in range(10):
            a = random.uniform(0, 2 * math.pi)
            self.particles.append(Particle(x, y, math.cos(a) * random.uniform(30, 120),
                                           math.sin(a) * 40 + 40, random.uniform(0.8, 1.6),
                                           (255, 170, 60), 3, grav=260, drag=0.4, kind="spark"))

    def detonate(self, p):
        if p.kind == "bolas":
            self.bolas_hit(p.x, p.y)
            return []
        if p.kind == "singularity":
            self.holes.append(Hole(p.x, p.y))
            self.fx("sing_open", p.x, p.y)
            return []
        c, r, d = EXPLOSIONS[p.kind]
        self.explode(p.x, p.y, c, r, d)
        if p.kind == "holy_grenade":
            self.flashes.append([p.x, p.y, 190, 0.45, 0.45, (255, 240, 170)])
            self.shake = max(self.shake, 22)
            self.texts.append(FloatText(p.x, p.y - 60, "Alléluia !", YELLOW))
        if p.kind == "napalm":
            self.napalm_burst(p.x, p.y)
        if p.kind == "firepot":
            self.firepot_burst(p.x, p.y)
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

        for kind, rng, dmg, val in (("laser", LASER_RANGE, LASER_DMG, 2.4),
                                    ("railgun", RAIL_RANGE, RAIL_DMG, 2.0)):
            if not bot.can_use(kind):
                continue
            for e in enemies:
                d = math.hypot(e.x - bot.x, e.y - bot.y)
                if d > rng * 0.9:
                    continue
                # le railgun traverse la roche : inutile d'exiger une ligne dégagée
                if kind == "laser" and not self.line_clear(bot.x, bot.y, e.x, e.y):
                    continue
                facing, elev = angle_to_facing(math.degrees(math.atan2(bot.y - e.y, e.x - bot.x)))
                # on compte les ennemis alignés : le rayon les transperce
                sc = dmg * val + (30 if e.hp <= dmg else 0)
                for o in enemies:
                    if o is not e and abs((o.x - bot.x) * (e.y - bot.y) - (o.y - bot.y) * (e.x - bot.x)) \
                            / max(1.0, d) < WORM_R + 4:
                        sc += dmg
                consider(sc, {"weapon": kind, "facing": facing, "aim": elev, "power": 0})

        penalty = {"bazooka": 0, "grenade": 2, "holy_grenade": 35, "cluster_bomb": 6,
                   "rock": 0, "spear": 3, "firepot": -10,       # le brasier vaut mieux que son explosion
                   "bolas": -16,                                # entraver vaut mieux que 12 dégâts
                   "plasma": 4, "singularity": -30}             # le trou noir rassemble les cibles
        for kind in ("bazooka", "grenade", "holy_grenade", "cluster_bomb", "rock", "spear", "firepot",
                     "bolas", "plasma", "singularity"):
            if not bot.can_use(kind):
                continue
            n = 40 if kind in ("bazooka", "grenade", "rock") else 24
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

        if bot.can_use("sling"):
            local = [None, -1e9]
            for _ in range(26):
                facing = toward if random.random() < 0.8 else -toward
                elev = random.uniform(-15, 55)
                sc = self.eval_shot(bot, "sling_stone", facing, elev, SLING_SPEED)
                if sc > local[1]:
                    local = [(facing, elev), sc]
            if local[0] is not None and local[1] > 0:
                f, e = local[0]
                consider(local[1] * 1.6, {"weapon": "sling", "facing": f, "aim": e, "power": 0})

        # avions : on vise l'ennemi qui a le plus d'ennemis (et le moins d'alliés) autour de lui
        for kind, spread, val, pen in (("napalm", NAPALM_SPREAD_X, 22, 4), ("airstrike", AIRSTRIKE_SPREAD, 28, 8),
                                       ("pterodactyl", PTERO_SPREAD, 26, 6),
                                       ("drone", DRONE_SPREAD, 30, 6),
                                       ("orbital", ORBITAL_BORE + 30, 55, 10)):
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

        if bot.can_use("nuke"):
            mine = sum(w.hp for w in self.worms if w.alive and w.team == bot.team)
            theirs = sum(w.hp for w in self.worms if w.alive and w.team != bot.team)
            near = sum(1 for e in enemies if math.hypot(e.x - bot.x, e.y - bot.y) < NUKE_RADIUS * 0.55)
            if theirs > mine * 1.1 or near >= 2 or bot.hp <= 25:
                consider(420, {"weapon": "nuke", "facing": bot.facing, "aim": bot.aim, "power": 0})

        if bot.can_use("repulsor"):
            for e in enemies:
                d = math.hypot(e.x - bot.x, e.y - bot.y)
                if d > REPULSOR_RADIUS * 0.85:
                    continue
                f = 1 if e.x >= bot.x else -1
                loin = self.ground_top(clamp(e.x + f * 150, 10, WORLD_W - 10))
                k = 1.0 - d / REPULSOR_RADIUS
                bonus = 75 if loin > WATER_Y - 40 else (30 if loin > e.y + 110 else 0)
                consider(REPULSOR_DMG * k + 10 + bonus * k,
                         {"weapon": "repulsor", "facing": f, "aim": bot.aim, "power": 0})

        if bot.can_use("uppercut"):
            for e in enemies:
                f = 1 if e.x >= bot.x else -1
                if -6 <= (e.x - bot.x) * f <= UPPERCUT_REACH and abs(e.y - bot.y) <= 24:
                    consider(UPPERCUT_DMG + 10 + (35 if e.hp <= UPPERCUT_DMG else 0),
                             {"weapon": "uppercut", "facing": f, "aim": bot.aim, "power": 0})

        if bot.can_use("club"):
            for e in enemies:
                f = 1 if e.x >= bot.x else -1
                if -6 <= (e.x - bot.x) * f <= CLUB_REACH and abs(e.y - bot.y) <= 26:
                    consider(CLUB_DMG + 12 + (35 if e.hp <= CLUB_DMG else 0),
                             {"weapon": "club", "facing": f, "aim": bot.aim, "power": 0})

        plan, note = best[0], best[1]
        if plan is None:
            fallback = next((k for k in ("bazooka", "rock", "laser", "grenade", "plasma", "cluster_bomb",
                                         "shotgun", "spear", "railgun", "sling", "uzi", "dynamite",
                                         "mine", "trap", "uppercut", "club", "repulsor")
                             if bot.can_use(k)), None)
            if fallback is None:
                return None
            plan = {"weapon": fallback, "facing": toward, "aim": 45.0, "power": 520.0}
            note = 0.0
        # un peu d'imprécision humaine
        plan["aim"] = clamp(plan["aim"] + random.uniform(-1.5, 1.5), -85, 90)
        if plan["power"]:
            plan["power"] = clamp(plan["power"] * random.uniform(0.97, 1.03), POWER_MIN, POWER_MAX)
        plan["score"] = note          # sert à décider s'il vaut mieux se déplacer
        return plan

    def bot_step_ok(self, w, direction):
        """Le terrain devant permet-il d'avancer sans plonger ni tomber de haut ?"""
        x = clamp(w.x + direction * 26, 20, WORLD_W - 20)
        sol = self.ground_top(x)
        return sol < WATER_Y - 6 and sol - w.y < 130

    def bot_walk_goal(self, bot, plan):
        """Abscisse où le bot a intérêt à se rendre avant de tirer, ou None."""
        enemies = [w for w in self.worms if w.alive and w.team != bot.team]
        if not enemies:
            return None
        # 1. une caisse à portée de marche : toujours bon à prendre
        caisse = None
        for c in self.crates:
            if not c.alive or abs(c.x - bot.x) > AI_CRATE_R or abs(c.y - bot.y) > 140:
                continue
            if caisse is None or abs(c.x - bot.x) < abs(caisse.x - bot.x):
                caisse = c
        if caisse is not None and abs(caisse.x - bot.x) > 20:
            return caisse.x
        e = min(enemies, key=lambda w: math.hypot(w.x - bot.x, w.y - bot.y))
        d = abs(e.x - bot.x)
        note = plan.get("score", 0.0) if plan else 0.0
        vers = 1 if e.x > bot.x else -1
        if note < AI_GOOD_SHOT and d > AI_KEEP_DIST:
            return e.x - vers * AI_KEEP_DIST       # 2. rien en vue : on se rapproche
        if note < AI_GOOD_SHOT and d < 95:
            return bot.x - vers * 160              # 3. collé à l'ennemi : on prend du champ
        if random.random() < 0.5:                  # 4. sinon, un pas de côté
            return bot.x + random.choice((-1, 1)) * random.uniform(70, 180)
        return None

    def bot_nuke_target(self, bot):
        """Valise à portée de marche, sur le même palier et sans obstacle."""
        if not self.nukes or bot.team_stock.get("nuke", 0) > 0:
            return None
        best = None
        for n in self.nukes:
            if n.buried or abs(n.x - bot.x) > 320 or abs(n.y - bot.y) > 45:
                continue
            if not self.line_clear(bot.x, bot.y - 4, n.x, n.y - 4):
                continue
            if best is None or abs(n.x - bot.x) < abs(best.x - bot.x):
                best = n
        return best

    def update_bot(self, dt):
        b = self.bot
        cw = self.current
        b["t"] += dt
        if b["stage"] == "walk":
            case, goal = b.get("case"), b.get("goal")
            fini = goal is None or b["t"] > b.get("walk_max", AI_WALK_TIME)
            if case is not None and (not case.alive or cw.team_stock.get("nuke", 0) > 0):
                fini = True
            if not fini:
                goal = clamp(goal, 30, WORLD_W - 30)
                sens = 1 if goal > cw.x else -1
                if abs(goal - cw.x) < 16 or not self.bot_step_ok(cw, sens):
                    fini = True
            if fini:
                b.update(stage="think", t=0.0, case=None, goal=None)
                return
            before = cw.x
            self.walk(cw, sens, dt)
            if abs(cw.x - before) < 0.01 and cw.on_ground:
                b["stuck"] = b.get("stuck", 0.0) + dt
                if b["stuck"] > 0.25 and b.get("jumps", 0) < 3:
                    self.jump(cw)                   # un obstacle : on saute par-dessus
                    b["jumps"] = b.get("jumps", 0) + 1
                    b["stuck"] = 0.0
                elif b["stuck"] > 0.9:
                    b.update(stage="think", t=0.0, case=None, goal=None)
            else:
                b["stuck"] = 0.0
            return
        if b["stage"] == "think":
            case = self.bot_nuke_target(cw)
            if case is not None and b["t"] >= AI_THINK_TIME * 0.5:
                b.update(stage="walk", t=0.0, case=case, goal=case.x, walk_max=5.0,
                         stuck=0.0, jumps=0)
                return
            if b["t"] >= AI_THINK_TIME:
                plan = self.bot_make_plan(cw)
                if plan is None:
                    self.phase = "settle"
                    self.settle_t = 0.0
                    return
                if not b.get("moved"):              # un seul déplacement par tour
                    goal = self.bot_walk_goal(cw, plan)
                    if goal is not None:
                        b.update(stage="walk", t=0.0, case=None, goal=goal,
                                 walk_max=AI_WALK_TIME, stuck=0.0, jumps=0, moved=True)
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
            cells = self.wheel_layout()[1]
            self.wheel_sel = grid_pick_index(cells, pygame.mouse.get_pos(), self.wheel_sel)
        if self.is_client:
            self.update_client(dt)
            self.update_camera(dt)
            return
        if not self.paused:
            self.update_water(dt)
            if not self.game_over:
                self.update_turn(dt)
            self.update_world(dt)
            self.update_effects(dt)
        self.update_camera(dt)

    def update_turn(self, dt):
        cw = self.current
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
                self.drive(cw, dt)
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
                self.drive(cw, dt, allow_aim=False)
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
        if self.nuke_timer > 0 or self.nuke_hold > 0:
            return False
        if WATER_Y > self.water_target + 0.5:
            return False
        if self.projectiles or self.dynamites or self.flames or self.burst:
            return False
        if self.holes or self.strikes:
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

    def update_singularities(self, dt):
        """Aspiration des trous noirs, puis implosion."""
        for h in self.holes:
            h.t -= dt
            h.age += dt
            force = SING_PULL * clamp(h.age / 0.35, 0.0, 1.0)
            for w in self.worms:
                if not w.alive:
                    continue
                d = math.hypot(w.x - h.x, w.y - h.y)
                if d > SING_PULL_R or d < 1.0:
                    continue
                k = 1.0 - d / SING_PULL_R
                w.vx += (h.x - w.x) / d * force * k * dt
                w.vy += (h.y - w.y) / d * force * k * dt
                if k > 0.25:
                    w.on_ground = False
            for p in self.projectiles:              # les projectiles aussi sont déviés
                d = math.hypot(p.x - h.x, p.y - h.y)
                if 1.0 < d < SING_PULL_R:
                    k = 1.0 - d / SING_PULL_R
                    p.vx += (h.x - p.x) / d * force * k * dt
                    p.vy += (h.y - p.y) / d * force * k * dt
            for c in self.crates:                   # les caisses décollent du sol
                d = math.hypot(c.x - h.x, c.y - h.y)
                if 1.0 < d < SING_PULL_R * 0.7 and h.y < c.y:
                    k = 1.0 - d / (SING_PULL_R * 0.7)
                    c.vy += (h.y - c.y) / d * force * k * dt * 0.7
                    c.grounded = False
            if random.random() < 0.9:               # matière happée en spirale
                a = random.uniform(0, 2 * math.pi)
                r = random.uniform(70, SING_PULL_R * 0.8)
                sp = random.uniform(160, 300)
                self.particles.append(
                    Particle(h.x + math.cos(a) * r, h.y + math.sin(a) * r,
                             -math.cos(a) * sp, -math.sin(a) * sp, r / 260.0,
                             (185, 135, 250), random.uniform(2, 4), grav=0, drag=0.2,
                             kind="spark"))
            if h.t <= 0:
                h.alive = False
                self.explode(h.x, h.y, *EXPLOSIONS["singularity"])
                self.fx("sing_collapse", h.x, h.y)
        self.holes = [h for h in self.holes if h.alive]

        for sk in self.strikes:
            sk.t -= dt
            if sk.t <= 0:
                sk.alive = False
                self.orbital_blast(sk.x)
        self.strikes = [sk for sk in self.strikes if sk.alive]

    def update_world(self, dt):
        self.update_singularities(dt)
        # valise amorcée
        if self.nuke_timer > 0:
            self.nuke_timer -= dt
            if self.nuke_timer <= 0:
                self.nuke_timer = 0.0
                x, y = self.nuke_pos or (WORLD_W / 2, WORLD_H / 2)
                self.nuke_pos = None
                self.nuke_blast(x, y)
        # valises à ramasser
        for n in self.nukes:
            if not n.alive:
                continue
            if n.buried:
                # la valise se dégage dès que le terrain autour d'elle a sauté
                libre = sum(1 for dx, dy in ((0, 0), (-n.r, 0), (n.r, 0), (0, -n.r), (0, n.r))
                            if not is_solid(self.terrain, n.x + dx, n.y + dy))
                if libre >= 3:
                    n.buried = False
                    n.grounded = False
                    self.banner = ("La valise nucléaire est déterrée !", 3.0, (150, 255, 120))
                    self.texts.append(FloatText(n.x, n.y - 34, "DÉTERRÉE !", (170, 255, 140), life=2.4))
                    self.fx("spark_burst", n.x, n.y, 34, (150, 255, 130), 70.0, 250.0, 0.6)
                    self.minimap_dirty = True
                else:
                    if random.random() < 0.22:       # la radioactivité suinte en surface
                        sx = n.x + random.uniform(-10, 10)
                        self.particles.append(
                            Particle(sx, self.ground_top(sx) - 2, random.uniform(-8, 8),
                                     random.uniform(-30, -14), random.uniform(0.9, 1.7),
                                     (140, 245, 125), 2, grav=-10, drag=0.8, kind="spark"))
                    continue
            self.fall_prop(n, dt, vmax=90.0)
            if n.y > WATER_Y:
                n.alive = False
                self.splash(n.x, WATER_Y, 0.8)
                self.texts.append(FloatText(n.x, WATER_Y - 40, "La valise a coulé…", (170, 255, 150), life=2.6))
                self.pending_nuke += 1
                self.minimap_dirty = True
                continue
            for w in self.worms:
                if w.alive and math.hypot(w.x - n.x, w.y - n.y) <= WORM_R + NUKE_PICKUP_R:
                    n.alive = False
                    w.team_stock["nuke"] += 1
                    w.locks.pop("nuke", None)
                    self.texts.append(FloatText(n.x, n.y - 34, "VALISE NUCLÉAIRE !", (170, 255, 140), life=2.6))
                    self.banner = (f"{w.name} s'empare de la valise nucléaire !", 3.0, (150, 255, 120))
                    for _ in range(26):
                        a = random.uniform(0, 2 * math.pi)
                        sp = random.uniform(60, 200)
                        self.particles.append(Particle(n.x, n.y, math.cos(a) * sp, math.sin(a) * sp,
                                                       0.7, (170, 255, 140), 3, drag=2, kind="spark"))
                    self.minimap_dirty = True
                    break
        self.nukes = [n for n in self.nukes if n.alive]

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
                bomb = Projectile(pl.x, pl.y + 12, pl.dir * PLANE_SPEED * BOMB_INHERIT,
                                  BOMB_DROP_VY, pl.bomb)
                bomb.burst_h = NAPALM_BURST_H + random.uniform(-NAPALM_BURST_VAR, NAPALM_BURST_VAR)
                self.projectiles.append(bomb)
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
            if p.kind == "napalm" and self.air_burst(p):
                new.extend(self.detonate(p))        # la bombe éclate en l'air
                continue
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
                    if m.trap:
                        self.trap_spring(m.x, m.y)
                    else:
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

        # flammes de napalm : elles tombent du ciel puis brûlent au sol
        for fl in self.flames:
            if not fl.grounded and abs(fl.vx) > 1.0:
                nx = fl.x + fl.vx * dt
                if is_solid(self.terrain, nx, fl.y):
                    fl.vx *= -0.3                      # ricoche sur une paroi
                else:
                    fl.x = clamp(nx, 4.0, WORLD_W - 4.0)
                fl.vx *= max(0.0, 1.0 - 0.9 * dt)
            if not fl.grounded and random.random() < 0.7:
                tr = Particle(fl.x, fl.y, random.uniform(-20, 20), random.uniform(-20, 10),
                              0.4, None, random.uniform(4, 7), grav=-30, drag=1.0, kind="fire")
                tr.max_life *= 2.0          # la traînée démarre orange, pas blanche
                self.particles.append(tr)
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
                self.fx("carve_at", fl.x, fl.y + fl.r, 4)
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
                        avant = w.ammo.get(c.kind, 0)
                        cap = AMMO_CAP.get(c.kind)
                        if avant >= 0:
                            n = avant + c.amount
                            if cap is not None:
                                n = min(n, max(cap, avant))   # plafond des armes puissantes
                            w.ammo[c.kind] = n
                        gain = w.ammo.get(c.kind, 0) - avant
                        msg = f"+{gain} {WEAPON_INFO[c.kind][1]}" if gain > 0 else \
                            f"{WEAPON_INFO[c.kind][1]} : réserve pleine"
                    self.texts.append(FloatText(c.x, c.y - 30, msg, (120, 255, 140)))
                    self.fx("spark_burst", c.x, c.y, 14, (255, 240, 150), 120, 120, 0.5, 0.0, 2.0)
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
        elif p.kind in ("plasma", "singularity", "drone_bolt"):
            P.append(Particle(p.x, p.y, random.uniform(-14, 14), random.uniform(-14, 14),
                              random.uniform(0.25, 0.5),
                              (120, 220, 255) if p.kind == "drone_bolt" else (190, 120, 255),
                              random.uniform(2, 4), grav=-20, drag=1.4, kind="spark"))
        elif p.kind == "firepot":
            P.append(Particle(p.x, p.y - 8, random.uniform(-15, 15), random.uniform(-45, -10), 0.3, None,
                              random.uniform(3, 6), grav=-60, kind="fire"))
        elif p.kind in ("rock", "rock_bomb") and random.random() < 0.35:
            P.append(Particle(p.x, p.y, random.uniform(-12, 12), random.uniform(-8, 8), 0.45,
                              (160, 150, 138), 2, grav=60, kind="dot"))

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
        for b in self.beams:            # [x0, y0, x1, y1, vie, vie_max, couleur, largeur]
            b[4] -= dt
        self.beams = [b for b in self.beams if b[4] > 0]
        self.tracers = [t for t in self.tracers if t[4] > 0]
        self.flashes = [f for f in self.flashes if f[3] > 0]
        self.rings = [r for r in self.rings if r[4] > 0]
        self.shake = max(0.0, self.shake - dt * (self.shake * 5 + 2))
        self.zoom_msg = max(0.0, self.zoom_msg - dt)
        text, life, col = self.banner
        self.banner = (text, max(0.0, life - dt), col)

        # --- Armageddon : éclair, champignon, retombées, bulles de poison
        self.white_flash = max(0.0, self.white_flash - dt)
        self.nuke_hold = max(0.0, self.nuke_hold - dt)
        self.fallout_t = max(0.0, self.fallout_t - dt)
        for m in self.mushrooms:
            m[2] += dt
        self.mushrooms = [m for m in self.mushrooms if m[2] < NUKE_CLOUD]
        for n in self.nukes:
            n.t += dt
        if self.fallout_t > 0:
            n_drop = 3 if self.fallout_t > NUKE_FALLOUT * 0.5 else 1
            for _ in range(n_drop):
                fx = self.camx + random.uniform(-40, self.vw + 40)
                self.particles.append(Particle(fx, self.camy - 20, random.uniform(-14, 14),
                                               random.uniform(18, 45), random.uniform(3.0, 5.5),
                                               (150, 250, 140), random.uniform(1.5, 3.0),
                                               grav=10, kind="dot"))
        for w in self.worms:
            if w.alive and w.poison > 0 and random.random() < dt * 2.4:
                self.particles.append(Particle(w.x + random.uniform(-7, 7), w.y - 6,
                                               random.uniform(-10, 10), -random.uniform(18, 40),
                                               random.uniform(0.7, 1.3), (130, 235, 115),
                                               random.uniform(2, 4), grav=-14, kind="smoke", grow=5))

    # ---------------------------------------------------- client LAN
    def update_client(self, dt):
        """Le client n'anime que le décor et les effets : l'hôte fait la simulation."""
        for w in self.worms:
            w.disp_hp += clamp(w.hp - w.disp_hp, -45 * dt, 45 * dt)
            w.walking = getattr(w, "net_walk", False)
            if w.walking:
                w.walk_anim += dt
            w.burn_cd = max(0.0, w.burn_cd - dt)
        for p in self.projectiles:
            p.age += dt
            self.trail(p)
        self.update_effects(dt)

    def snapshot(self):
        """État complet du monde, envoyé par l'hôte à chaque image."""
        cw = self.current
        r1 = lambda v: round(float(v), 1)
        snap = {
            "t": "s",
            "w": [[r1(w.x), r1(w.y), w.hp, w.facing, r1(w.aim), WEAPONS.index(w.weapon),
                   int(w.walking), int(w.dead), int(w.drowned), int(w.on_ground), w.poison,
                   w.tangled] for w in self.worms],
            "p": [[r1(p.x), r1(p.y), r1(p.vx), r1(p.vy), p.kind, round(p.fuse, 2), round(p.age, 2)]
                  for p in self.projectiles],
            "m": [[r1(m.x), r1(m.y), int(m.armed), int(m.triggered), int(m.trap)]
                  for m in self.mines if m.alive],
            "d": [[r1(d.x), r1(d.y), round(d.fuse, 2)] for d in self.dynamites if d.alive],
            "c": [[r1(c.x), r1(c.y), c.kind, c.amount] for c in self.crates if c.alive],
            "g": [[r1(o.x), r1(o.y), o.team] for o in self.graves if o.alive],
            "f": [[r1(o.x), r1(o.y), round(o.life, 2), round(o.seed, 2)] for o in self.flames if o.alive],
            "a": [[r1(o.x), r1(o.y), o.dir, o.team, o.bomb] for o in self.planes if o.alive],
            "ho": [[r1(h.x), r1(h.y), round(h.t, 2), round(h.age, 2)] for h in self.holes],
            "sk": [[r1(k.x), r1(k.y), round(k.t, 2), k.team] for k in self.strikes],
            "x": [[t.nid, r1(t.x), r1(t.y), t.text, list(t.color), round(t.life, 2), round(t.age, 2),
                   int(t.owner is not None)] for t in self.texts],
            "ph": self.phase, "tt": round(self.turn_time, 2), "rt": round(self.retreat_t, 2),
            "wd": r1(self.wind), "wy": r1(WATER_Y), "cx": r1(self.camx), "cy": r1(self.camy),
            "cur": self.worms.index(cw) if cw in self.worms else -1,
            "ch": int(self.charging), "cp": r1(self.charge_power),
            "tg": [r1(self.target[0]), r1(self.target[1])] if self.target else None,
            "go": int(self.game_over), "wn": self.winner, "pa": int(self.paused),
            "rd": self.round_no, "tc": self.turn_count, "sd": int(self.sd_active),
            "bn": [self.banner[0], round(self.banner[1], 2), list(self.banner[2])],
            "nk": [[r1(n.x), r1(n.y), round(n.t, 2), int(n.buried)] for n in self.nukes if n.alive],
            "ntm": round(self.nuke_timer, 2),
            "npo": [r1(self.nuke_pos[0]), r1(self.nuke_pos[1])] if self.nuke_pos else None,
            "nrd": int(self.nuked),
        }
        if cw is not None:
            snap["am"] = cw.ammo
            snap["lk"] = cw.locks
            snap["hl"] = dict(cw.team_stock)      # réserves d'équipe (sainte, valise, orbitale...)
        return snap

    def apply_snapshot(self, s):
        """Recopie l'état reçu de l'hôte (client uniquement)."""
        global WATER_Y
        WATER_Y = s["wy"]
        self.water_target = s["wy"]
        for w, d in zip(self.worms, s["w"]):
            w.x, w.y, w.hp, w.facing, w.aim = d[0], d[1], d[2], d[3], d[4]
            w.weapon = WEAPONS[d[5]]
            w.net_walk = bool(d[6])
            w.dead, w.drowned, w.on_ground = bool(d[7]), bool(d[8]), bool(d[9])
            w.poison = d[10] if len(d) > 10 else 0
            w.tangled = d[11] if len(d) > 11 else 0
        self.projectiles = []
        for d in s["p"]:
            p = Projectile(d[0], d[1], d[2], d[3], d[4], d[5])
            p.age = d[6]
            self.projectiles.append(p)
        self.mines = []
        for d in s["m"]:
            m = Mine(d[0], d[1], None)
            m.armed, m.triggered, m.arm = bool(d[2]), bool(d[3]), 0.0
            m.trap = bool(d[4]) if len(d) > 4 else False
            self.mines.append(m)
        self.dynamites = [Dynamite(d[0], d[1], d[2]) for d in s["d"]]
        self.crates = [Crate(d[0], d[1], d[2], d[3]) for d in s["c"]]
        self.graves = [Grave(d[0], d[1], d[2]) for d in s["g"]]
        self.flames = []
        for d in s["f"]:
            fl = Flame(d[0], d[1])
            fl.life, fl.seed = d[2], d[3]
            self.flames.append(fl)
        self.planes = [Plane(d[0], d[1], d[2], [], d[4] if len(d) > 4 else "napalm", d[3],
                             (d[0], d[1])) for d in s["a"]]
        self.holes = []
        for d in s.get("ho", []):
            h = Hole(d[0], d[1])
            h.t, h.age = d[2], d[3]
            self.holes.append(h)
        self.strikes = []
        for d in s.get("sk", []):
            k = Strike(d[0], d[1], d[3])
            k.t = d[2]
            self.strikes.append(k)
        self.nukes = []
        for d in s.get("nk", []):
            case = NukeCase(d[0], d[1])
            case.t, case.grounded = d[2], True
            case.buried = bool(d[3]) if len(d) > 3 else False
            self.nukes.append(case)
        self.nuke_timer = s.get("ntm", 0.0)
        self.nuke_pos = tuple(s["npo"]) if s.get("npo") else None
        self.nuked = bool(s.get("nrd", 0))
        # textes flottants : on conserve ceux déjà affichés (identifiés par nid)
        known = {t.nid: t for t in self.texts}
        texts = []
        for d in s["x"]:
            t = known.get(d[0])
            if t is None:
                t = FloatText(d[1], d[2], d[3], tuple(d[4]), owner=(True if d[7] else None), life=d[5])
                t.nid = d[0]
            t.x, t.y, t.text, t.color, t.life, t.age = d[1], d[2], d[3], tuple(d[4]), d[5], d[6]
            texts.append(t)
        self.texts = texts
        self.phase, self.turn_time, self.retreat_t = s["ph"], s["tt"], s["rt"]
        self.wind, self.charging, self.charge_power = s["wd"], bool(s["ch"]), s["cp"]
        self.target = tuple(s["tg"]) if s["tg"] else None
        self.game_over, self.winner, self.paused = bool(s["go"]), s["wn"], bool(s["pa"])
        self.round_no, self.turn_count, self.sd_active = s["rd"], s["tc"], bool(s["sd"])
        prev = self.current
        self.current = self.worms[s["cur"]] if 0 <= s["cur"] < len(self.worms) else None
        if self.current is not prev:
            self.cam_free = False
            self.wheel_open = False
        if self.current is not None and "am" in s:
            self.current.ammo.update(s["am"])
            self.current.locks = dict(s["lk"])
            self.current.team_stock = dict(s["hl"]) if isinstance(s["hl"], dict) else \
                {"holy": s["hl"][0], "nuke": s["hl"][1]}
        if not self.cam_free:
            self.camx, self.camy = s["cx"], s["cy"]
            self.clamp_camera()     # le client peut avoir son propre zoom
        text, life, col = s["bn"]
        if text != self.banner[0] or life > self.banner[1]:
            self.banner = (text, life, tuple(col))

    def play_fx(self, events):
        """Rejoue les effets visuels envoyés par l'hôte."""
        for name, args in events:
            if name in NET_FX:
                try:
                    getattr(self, name)(*args)
                except Exception:
                    pass

    def update_camera(self, dt):
        if self.is_client:
            if self.cam_free:
                self.camx = clamp(self.camx, 0, WORLD_W - WIN_W)
                self.camy = clamp(self.camy, 0, WORLD_H - WIN_H)
            return
        target = None
        f = self.cam_focus
        if f is not None and not self.paused and not self.projectiles:
            f["t"] -= dt
            if f["t"] <= 0:
                self.cam_focus = f = None
        approaching = [pl for pl in self.planes if pl.drops]
        if self.nuke_hold > 0 and self.nuke_focus is not None:
            target = self.nuke_focus
        elif self.nuke_timer > 0 and self.nuke_pos is not None and self.nuke_timer < NUKE_FUSE * 0.45:
            target = self.nuke_pos
        elif self.projectiles:
            p = self.projectiles[0]
            target = (p.x, p.y)
        elif self.strikes:                      # la frappe orbitale se regarde tomber
            target = (self.strikes[0].x, self.strikes[0].y)
        elif self.holes:                        # et la singularité, qui déplace tout le monde
            target = (self.holes[0].x, self.holes[0].y)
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
            self.camx += (target[0] - self.vw / 2 - self.camx) * k
            self.camy += (target[1] - self.vh / 2 - self.camy) * k
        self.clamp_camera()

    # ---------------------------------------------------- rendu
    def draw(self):
        vue = self.view is not None
        if vue:                     # le monde est dessiné dans la vue, puis mis à l'échelle
            ecran, self.screen = self.screen, self.view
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
        for n in self.nukes:
            self.draw_nuke_case(n, cx, cy)
        for m in self.mines:
            self.draw_mine(m, cx, cy)
        for d in self.dynamites:
            self.draw_dynamite(d, cx, cy)
        for fl in self.flames:
            self.draw_flame(fl, cx, cy)
        for sk in self.strikes:
            self.draw_strike(sk, cx, cy)
        for w in self.worms:
            if w.alive:
                self.draw_worm(w, cx, cy)
        self.draw_armed_nuke(cx, cy)
        self.draw_aim(cx, cy)
        for w in self.worms:
            if w.alive:
                self.draw_tag(w, cx, cy)
        for p in self.projectiles:
            self.draw_projectile(p, cx, cy)
        for pl in self.planes:
            self.draw_plane(pl, cx, cy)
        for h in self.holes:
            self.draw_hole(h, cx, cy)
        self.draw_beams(cx, cy)
        for t in self.tracers:
            pygame.draw.line(s, (255, 240, 160), (t[0] - cx, t[1] - cy), (t[2] - cx, t[3] - cy),
                             max(1, int(t[4] * 16)))
        self.draw_mushrooms(cx, cy)
        self.draw_particles(cx, cy)
        self.draw_water(cx, cy)
        self.draw_fallout()
        for t in self.texts:
            a = 255 if t.life - t.age > 0.4 else 255 * (t.life - t.age) / 0.4
            blit_text(s, self.font_b if t.owner is None else self.big, t.text, (t.x - cx, t.y - cy),
                      t.color, anchor="center", alpha=a)

        if vue:
            self.screen = s = ecran
            pygame.transform.scale(self.view, (WIN_W, WIN_H), s)

        self.draw_hud()
        self.draw_overlays()
        if self.wheel_open and self.current is not None and not self.current.is_bot:
            self.draw_wheel()       # le tableau passe au-dessus des bandeaux

    def draw_particles(self, cx, cy):
        s = self.screen
        fire_cols = [(255, 245, 190), (255, 195, 80), (240, 110, 35), (140, 50, 30)]
        for p in self.particles:
            x, y = p.x - cx, p.y - cy
            if x < -40 or x > self.vw + 40 or y < -40 or y > self.vh + 40:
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
        for r in self.rings:            # couleur optionnelle en 7e position
            x, y, r0, r1, life, mx = r[:6]
            k = 1 - life / mx
            if len(r) > 6:
                col = lerp_col(r[6], (255, 255, 255), k * 0.5)
            else:
                col = lerp_col((255, 250, 220), (255, 170, 90), k)
            pygame.draw.circle(s, col, (int(x - cx), int(y - cy)),
                               int(r0 + (r1 - r0) * k), max(1, int(4 * (1 - k))))

    def draw_water(self, cx, cy):
        top = WATER_Y - cy
        if top > self.vh + 10:
            return
        surf = self.water_surf
        surf.fill((0, 0, 0, 0))
        off = top - 14
        pts = []
        for sx in range(0, int(self.vw) + 16, 16):
            wx = sx + cx
            yy = 14 + math.sin(wx * 0.025 + self.time * 2.2) * 4 + math.sin(wx * 0.06 - self.time * 1.3) * 2
            pts.append((sx, yy))
        pygame.draw.polygon(surf, (30, 90, 170, 175), pts + [(self.vw, 90), (0, 90)])
        pygame.draw.lines(surf, (175, 215, 255, 230), False, pts, 3)
        s = self.screen
        s.blit(surf, (0, off))
        if off + 90 < self.vh:
            pygame.draw.rect(s, (25, 75, 150), (0, off + 90, self.vw, self.vh - off - 90))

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

        if w.poison > 0:                       # irradié : teint verdâtre qui respire
            k = 0.62 + 0.22 * math.sin(self.time * 3.5 + w.x * 0.07)
            skin = lerp_col(SKIN, (95, 215, 85), k)
            skin_d = lerp_col(SKIN_DARK, (28, 92, 34), k)
            belly = lerp_col((255, 210, 198), (160, 240, 140), k)
        else:
            skin, skin_d, belly = SKIN, SKIN_DARK, (255, 210, 198)
        pygame.draw.circle(s, skin_d, tail, 6)
        pygame.draw.ellipse(s, skin_d, body.inflate(4, 4))
        pygame.draw.circle(s, skin_d, head, 10)
        pygame.draw.circle(s, skin, tail, 4)
        pygame.draw.ellipse(s, skin, body)
        pygame.draw.circle(s, skin, head, 8)
        pygame.draw.ellipse(s, belly, (x - 3 + f, y, 6, 9))
        if w.tangled > 0:                           # lanières des bolas enroulées
            for dy2, wd in ((-2, 13), (3, 14), (8, 12)):
                pygame.draw.line(s, (232, 226, 210), (x - wd // 2 - 1, y + dy2 + 1),
                                 (x + wd // 2 + 1, y + dy2 - 1), 2)
            for px, py in ((x - 9, y + 1), (x + 9, y + 6), (x - 4, y + 11)):
                pygame.draw.circle(s, DARK, (int(px), int(py)), 4)
                pygame.draw.circle(s, (142, 136, 130), (int(px), int(py)), 2)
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
        if k in ("napalm", "airstrike", "pterodactyl"):
            spread = {"napalm": NAPALM_SPREAD_X, "airstrike": AIRSTRIKE_SPREAD}.get(k, PTERO_SPREAD)
            gy = self.ground_top(tx) - cy
            zone = {"napalm": (255, 140, 40), "airstrike": (230, 70, 60)}.get(k, (175, 165, 150))
            if ghost:
                pygame.draw.line(s, DARK, (x - spread, gy - 6), (x + spread, gy - 6), 4)
                pygame.draw.line(s, zone, (x - spread, gy - 6), (x + spread, gy - 6), 2)
                for ax in (x - spread, x + spread):     # bornes de la zone touchée
                    pygame.draw.line(s, zone, (ax, gy - 15), (ax, gy - 2), 2)
                for yy in range(int(max(0, y)), int(gy - 12), 16):   # chute depuis le curseur
                    pygame.draw.line(s, zone, (x, yy), (x, yy + 7), 2)
                r = 11                                  # réticule sous le pointeur
                pygame.draw.circle(s, col, (int(x), int(y)), r, 1)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    pygame.draw.line(s, col, (x + dx * (r - 4), y + dy * (r - 4)),
                                     (x + dx * (r + 6), y + dy * (r + 6)), 1)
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
        elif k in ("orbital", "drone"):
            gros = k == "orbital"
            zone = (130, 235, 255) if gros else (180, 215, 255)
            ep = 1 if ghost else 2
            r = 22 if gros else 15
            # colonne descendue du ciel jusqu'à la cible
            haut = int(max(-20, y - (460 if gros else 260)))
            for yy in range(haut, int(y - r - 6), 18):
                pygame.draw.line(s, col, (x, yy), (x, yy + (9 if gros else 6)), 3 if gros else 2)
            pygame.draw.circle(s, col, (int(x), int(y)), r, ep)
            a0 = 0.0 if ghost else self.time * 2.2
            for i in range(4):                      # équerres tournantes
                a = a0 + i * math.pi / 2
                pygame.draw.line(s, col, (x + math.cos(a) * (r - 7), y + math.sin(a) * (r - 7)),
                                 (x + math.cos(a) * (r + 8), y + math.sin(a) * (r + 8)), ep + 1)
            pygame.draw.circle(s, col, (int(x), int(y)), 2)
            souffle = ORBITAL_RADIUS if gros else DRONE_RADIUS
            pas = 12 if ghost else 8
            for i in range(0, 360, pas * 2):        # cercle de souffle en pointillés
                a1, a2 = math.radians(i), math.radians(i + pas)
                pygame.draw.line(s, zone, (x + math.cos(a1) * souffle, y + math.sin(a1) * souffle),
                                 (x + math.cos(a2) * souffle, y + math.sin(a2) * souffle), ep)
            if not gros:                            # les trois tirs du drone
                for dx in (-DRONE_SPREAD, 0, DRONE_SPREAD):
                    gy = min(self.ground_top(tx + dx) - cy, y + 120)
                    pygame.draw.line(s, zone, (x + dx, gy - 2), (x + dx, gy - 14), ep + 1)
            if not ghost:
                blit_glow(s, x, y, r + 16, zone, 3)
                bob = math.sin(self.time * 5) * 3
                for dx in (-1, 1):                  # chevrons « ça tombe »
                    px = x + dx * (r + 20)
                    pygame.draw.polygon(s, zone, [(px, y - 10 + bob), (px, y + 10 + bob),
                                                  (px - dx * 10, y + bob)])
        elif k == "teleport":
            ok = self.teleport_ok(tx, ty)
            c = (90, 230, 120) if ok else (235, 70, 60)
            pygame.draw.circle(s, c, (int(x), int(y)), WORM_R + 2, 1 if ghost else 3)
            if not ok:
                pygame.draw.line(s, c, (x - 7, y - 7), (x + 7, y + 7), 2)
                pygame.draw.line(s, c, (x + 7, y - 7), (x - 7, y + 7), 2)
            elif not ghost:
                blit_glow(s, x, y, 22, (170, 110, 255), 3)
        else:                                       # réticule par défaut : aucune arme sans cible
            r = 12 if ghost else 15
            pygame.draw.circle(s, col, (int(x), int(y)), r, 1 if ghost else 2)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                pygame.draw.line(s, col, (x + dx * (r - 5), y + dy * (r - 5)),
                                 (x + dx * (r + 7), y + dy * (r + 7)), 2)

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
        elif p.kind in ("rock", "rock_bomb"):
            spin = p.age * 5.0 * (1 if p.vx >= 0 else -1)
            pts = [(x + math.cos(a + spin) * r, y + math.sin(a + spin) * r)
                   for r, a in ((9.5, 0.25), (8.0, 1.25), (9.5, 2.35), (7.5, 3.45), (9.5, 4.5), (8.0, 5.5))]
            pygame.draw.polygon(s, DARK, pts)
            pygame.draw.polygon(s, (152, 144, 134), [(x + (px - x) * 0.78, y + (py - y) * 0.78)
                                                     for px, py in pts])
            pygame.draw.line(s, (108, 101, 95), (x - 3, y - 2), (x + 3, y + 3), 2)
        elif p.kind == "spear":
            sp = math.hypot(p.vx, p.vy) or 1
            dx, dy = p.vx / sp, p.vy / sp
            tail, tip = (x - dx * 13, y - dy * 13), (x + dx * 13, y + dy * 13)
            pygame.draw.line(s, DARK, tail, tip, 6)
            pygame.draw.line(s, (170, 125, 70), tail, tip, 3)
            head = (x + dx * 18, y + dy * 18)
            pygame.draw.polygon(s, DARK, [head, (tip[0] - dy * 4, tip[1] + dx * 4),
                                          (tip[0] + dy * 4, tip[1] - dx * 4)])
            pygame.draw.polygon(s, (210, 210, 215), [head, (tip[0] - dy * 2.5, tip[1] + dx * 2.5),
                                                     (tip[0] + dy * 2.5, tip[1] - dx * 2.5)])
        elif p.kind == "plasma":
            r = 8 + math.sin(self.time * 18) * 1.5
            blit_glow(s, x, y, 30, (190, 120, 255), 4)
            pygame.draw.circle(s, (150, 80, 230), (int(x), int(y)), int(r))
            pygame.draw.circle(s, (225, 190, 255), (int(x), int(y)), int(r * 0.5))
            for i in range(3):
                a = self.time * 9 + i * 2.1
                pygame.draw.circle(s, (215, 170, 255),
                                   (int(x + math.cos(a) * (r + 4)), int(y + math.sin(a) * (r + 4))), 2)
        elif p.kind == "singularity":
            blit_glow(s, x, y, 26, (150, 90, 235), 3)
            pygame.draw.circle(s, (190, 150, 250), (int(x), int(y)), 8)
            pygame.draw.circle(s, (18, 10, 30), (int(x), int(y)), 5)
            ang = self.time * 7
            rect = pygame.Rect(0, 0, 28, 10)
            rect.center = (int(x), int(y))
            pygame.draw.arc(s, (210, 175, 255), rect, ang, ang + 3.0, 2)
        elif p.kind == "drone_bolt":
            blit_glow(s, x, y, 16, (120, 220, 255), 3)
            ang = math.atan2(p.vy, p.vx)
            tip = (x + math.cos(ang) * 8, y + math.sin(ang) * 8)
            back = (x - math.cos(ang) * 7, y - math.sin(ang) * 7)
            pygame.draw.line(s, (150, 235, 255), back, tip, 4)
            pygame.draw.line(s, WHITE, back, tip, 2)
        elif p.kind == "bolas":
            spin = p.age * 13.0
            pts = [(x + math.cos(spin + i * 2.094) * 11, y + math.sin(spin + i * 2.094) * 11)
                   for i in range(3)]
            for px, py in pts:
                pygame.draw.line(s, (225, 220, 205), (x, y), (px, py), 2)
            for px, py in pts:
                pygame.draw.circle(s, DARK, (int(px), int(py)), 5)
                pygame.draw.circle(s, (140, 134, 128), (int(px), int(py)), 3)
        elif p.kind == "sling_stone":
            sp = math.hypot(p.vx, p.vy) or 1
            dx, dy = p.vx / sp, p.vy / sp
            pygame.draw.line(s, (150, 145, 138), (x - dx * 9, y - dy * 9), (x, y), 2)
            pygame.draw.circle(s, DARK, (int(x), int(y)), 4)
            pygame.draw.circle(s, (138, 132, 124), (int(x), int(y)), 3)
        elif p.kind == "firepot":
            blit_glow(s, x, y - 10, 11, (255, 160, 50), 4)
            draw_weapon_icon(s, "firepot", x, y)
        else:
            if p.kind == "holy_grenade":
                blit_glow(s, x, y, 18, (255, 220, 120), 3)
            draw_weapon_icon(s, p.kind, x, y)
            if p.kind in FUSES and p.fuse > 0:
                blit_text(s, self.font_b, str(math.ceil(p.fuse)), (x, y - 20), WHITE, anchor="center")

    def draw_flame(self, fl, cx, cy):
        s = self.screen
        x, y = fl.x - cx, fl.y - cy + fl.r
        if x < -30 or x > self.vw + 30:
            return
        k = min(1.0, fl.life / 0.8)
        h = (12 + 5 * math.sin(self.time * 18 + fl.seed)) * k
        w = 6 * k + 1
        sway = math.sin(self.time * 9 + fl.seed) * 2
        blit_glow(s, x, y - 5, 12 * k + 6, (255, 130, 40), 4)
        pygame.draw.polygon(s, (235, 90, 25), [(x - w, y), (x + sway, y - h), (x + w, y)])
        pygame.draw.polygon(s, (255, 215, 90), [(x - w * 0.5, y), (x + sway * 0.5, y - h * 0.55), (x + w * 0.5, y)])

    def draw_beams(self, cx, cy):
        """Rayons : un cœur blanc enveloppé de couleur, qui s'efface."""
        s = self.screen
        for x0, y0, x1, y1, life, mx, col, width in self.beams:
            k = clamp(life / mx, 0.0, 1.0)
            a, b = (x0 - cx, y0 - cy), (x1 - cx, y1 - cy)
            w = max(1, int(width * k))
            blit_glow(s, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, max(24, width * 4), col, int(3 + 4 * k))
            pygame.draw.line(s, col, a, b, max(1, int(w * 2.1)))
            pygame.draw.line(s, lerp_col(col, WHITE, 0.75), a, b, w)

    def draw_hole(self, h, cx, cy):
        """Singularité : un disque noir cerné d'un anneau d'accrétion."""
        s = self.screen
        x, y = h.x - cx, h.y - cy
        k = clamp(h.t / SING_FUSE_LIFE, 0.0, 1.0)
        pulse = 0.85 + 0.15 * math.sin(self.time * 11)
        r = (12 + 10 * (1 - k)) * pulse
        blit_glow(s, x, y, int(SING_PULL_R * 0.42), (120, 70, 200), 3)
        for i in range(3):                              # disque d'accrétion en rotation
            ang = self.time * (2.4 + i * 0.9)
            rr = r * (2.3 + i * 0.75)
            rect = pygame.Rect(0, 0, int(rr * 2), int(rr * 0.75))
            rect.center = (int(x), int(y))
            col = lerp_col((205, 160, 255), (120, 60, 190), i / 2)
            pygame.draw.arc(s, col, rect, ang, ang + 2.4, max(1, int(4 - i)))
            pygame.draw.arc(s, col, rect, ang + math.pi, ang + math.pi + 2.0, max(1, int(3 - i)))
        pygame.draw.circle(s, (185, 140, 250), (int(x), int(y)), int(r) + 3)
        pygame.draw.circle(s, (12, 6, 22), (int(x), int(y)), int(r))

    def draw_strike(self, sk, cx, cy):
        """Frappe orbitale : la cible est désignée, puis le ciel s'ouvre."""
        s = self.screen
        x, y = sk.x - cx, sk.y - cy
        k = 1.0 - clamp(sk.t / ORBITAL_DELAY, 0.0, 1.0)
        col = (120, 220, 255)
        w = max(1, int(1 + 7 * k * k))
        if int(self.time * 14) % 2 == 0 or k > 0.6:     # rayon de visée clignotant
            pygame.draw.line(s, lerp_col(col, WHITE, k), (x, max(-10, y - 1400)), (x, y), w)
            blit_glow(s, x, y, int(26 + 60 * k), col, 2 + int(4 * k))
        rr = int(34 - 18 * k)
        pygame.draw.circle(s, col, (int(x), int(y)), rr, 2)
        pygame.draw.circle(s, lerp_col(col, WHITE, 0.5), (int(x), int(y)), max(2, rr // 3), 2)
        for i in range(4):
            a = self.time * 3 + i * math.pi / 2
            px, py = x + math.cos(a) * (rr + 10), y + math.sin(a) * (rr + 10) * 0.5
            pygame.draw.circle(s, col, (int(px), int(py)), 2)
        blit_text(s, self.small, f"{sk.t:.1f}", (x, y + rr + 10), col, anchor="center")

    def draw_plane(self, pl, cx, cy):
        s = self.screen
        d = pl.dir
        x, y = pl.x - cx, pl.y - cy
        if x < -90 or x > self.vw + 90:
            return

        def P(px, py):
            return (x + px * d, y + py)

        if pl.bomb == "drone_bolt":                # futur : un drone quadrirotor
            bob = math.sin(self.time * 6.0) * 2.0
            y += bob
            for sgn in (-1, 1):                    # bras et hélices
                ax, ay = P(sgn * 20, -4)
                pygame.draw.line(s, DARK, P(sgn * 5, 0), (ax, ay), 4)
                pygame.draw.line(s, (120, 190, 215), P(sgn * 5, 0), (ax, ay), 2)
                spin = abs(math.sin(self.time * 26 + sgn))
                pygame.draw.ellipse(s, (150, 210, 235), (ax - 13, ay - 3 - spin * 2,
                                                         26, 5 + spin * 4), 1)
                pygame.draw.circle(s, (90, 150, 180), (int(ax), int(ay)), 3)
            pygame.draw.ellipse(s, DARK, (x - 15, y - 7, 30, 15))
            pygame.draw.ellipse(s, (108, 160, 190), (x - 13, y - 5, 26, 11))
            pygame.draw.ellipse(s, (58, 92, 120), (x - 9, y - 2, 18, 8))
            pygame.draw.line(s, TEAMS[pl.team][1], P(-9, 4), P(9, 4), 3)
            eye = P(11 if d > 0 else -11, -1)
            glow = 0.5 + 0.5 * math.sin(self.time * 8)
            blit_glow(s, eye[0], eye[1], 12, (120, 230, 255), 2 + int(2 * glow))
            pygame.draw.circle(s, (170, 245, 255), (int(eye[0]), int(eye[1])), 3)
            pygame.draw.circle(s, WHITE, (int(eye[0]), int(eye[1])), 1)
            return

        if pl.bomb == "rock_bomb":                 # âge de pierre : un ptérodactyle
            flap = math.sin(self.time * 9.0)
            wy = -16 * flap
            for sgn in (-1, 1):                    # aile arrière puis aile avant
                tip = P(sgn * 30, wy - 4)
                pygame.draw.polygon(s, DARK, [P(sgn * 4, -2), tip, P(sgn * 20, 10)])
                pygame.draw.polygon(s, (118, 92, 136), [P(sgn * 5, -1), (tip[0] - d * sgn * 3, tip[1] + 2),
                                                        P(sgn * 17, 8)])
            pygame.draw.ellipse(s, DARK, (x - 17, y - 8, 34, 16))
            pygame.draw.ellipse(s, (136, 108, 152), (x - 15, y - 6, 30, 12))
            pygame.draw.polygon(s, DARK, [P(-16, -2), P(-34, 4), P(-16, 4)])        # queue
            pygame.draw.polygon(s, (118, 92, 136), [P(-16, -1), P(-30, 4), P(-16, 3)])
            pygame.draw.circle(s, DARK, (int(P(15, -5)[0]), int(y - 5)), 7)         # tête
            pygame.draw.circle(s, (146, 118, 162), (int(P(15, -5)[0]), int(y - 5)), 5)
            pygame.draw.polygon(s, DARK, [P(12, -14), P(22, -6), P(10, -8)])        # crête
            pygame.draw.polygon(s, (95, 72, 112), [P(13, -12), P(20, -7), P(12, -8)])
            pygame.draw.polygon(s, (235, 205, 125), [P(18, -7), P(36, -2), P(18, -1)])   # bec
            pygame.draw.line(s, TEAMS[pl.team][1], P(-10, 6), P(8, 6), 3)
            pygame.draw.circle(s, WHITE, (int(P(17, -7)[0]), int(y - 7)), 2)
            pygame.draw.circle(s, DARK, (int(P(18, -7)[0]), int(y - 7)), 1)
            return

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

    def draw_nuke_case(self, n, cx, cy):
        s = self.screen
        x, y = int(n.x - cx), int(n.y - cy)
        if x < -50 or x > self.vw + 50 or y < -60 or y > self.vh + 50:
            return
        pulse = 0.5 + 0.5 * math.sin(n.t * 3.0)
        if n.buried:
            # la radioactivité filtre à travers le sol : à vous de creuser
            blit_glow(s, x, y, 30 + 10 * pulse, (110, 250, 100), 2 + int(3 * pulse))
            gy = int(self.ground_top(n.x) - cy)
            blit_glow(s, x, gy - 2, 15 + 6 * pulse, (135, 255, 120), 1 + int(2 * pulse))
            pygame.draw.line(s, (90, 210, 90), (x - 1, gy), (x - 1, y), 1)
            return
        blit_glow(s, x, y, 36, (120, 255, 110), 2 + int(4 * pulse))
        pygame.draw.ellipse(s, (95, 205, 95), (x - 17, y + 5, 34, 8), 1)
        case = pygame.Rect(x - 11, y - 8, 22, 16)
        pygame.draw.rect(s, DARK, case.inflate(4, 4), border_radius=3)
        pygame.draw.rect(s, (178, 186, 198), case, border_radius=3)
        pygame.draw.rect(s, (120, 128, 142), (x - 11, y - 1, 22, 2))
        pygame.draw.rect(s, DARK, (x - 4, y - 12, 8, 4), border_radius=2)
        pygame.draw.circle(s, (245, 230, 70), (x, y), 6)
        for a in (-1.571, 0.524, 2.618):
            pygame.draw.line(s, DARK, (x + math.cos(a) * 2.5, y + math.sin(a) * 2.5),
                             (x + math.cos(a) * 6.5, y + math.sin(a) * 6.5), 4)
        pygame.draw.circle(s, DARK, (x, y), 2)
        ay = y - 32 - math.sin(n.t * 2.4) * 4
        pygame.draw.polygon(s, (150, 255, 130), [(x - 7, ay - 9), (x + 7, ay - 9), (x, ay)])

    def draw_armed_nuke(self, cx, cy):
        if self.nuke_pos is None:
            return
        s = self.screen
        x, y = int(self.nuke_pos[0] - cx), int(self.nuke_pos[1] - cy)
        blink = int(self.nuke_timer * 9) % 2 == 0
        blit_glow(s, x, y - 6, 34, (255, 70, 55) if blink else (255, 205, 90), 6)
        case = pygame.Rect(x - 12, y - 17, 24, 17)
        pygame.draw.rect(s, DARK, case.inflate(4, 4), border_radius=3)
        pygame.draw.rect(s, (178, 186, 198), case, border_radius=3)
        pygame.draw.rect(s, (18, 24, 20), (x - 9, y - 14, 12, 8), border_radius=1)
        pygame.draw.circle(s, (255, 60, 50) if blink else (95, 32, 30), (x + 7, y - 11), 3)
        txt = str(max(1, int(math.ceil(self.nuke_timer))))
        tw = self.big.size(txt)[0] + 18
        panel(s, (x - tw // 2, y - 78, tw, 34), alpha=190)
        blit_text(s, self.big, txt, (x, y - 62), (255, 95, 75) if blink else (255, 220, 120),
                  anchor="center")

    def draw_mushrooms(self, cx, cy):
        """Champignon atomique : colonne montante puis chapeau qui s'étale."""
        s = self.screen
        for mx, my, t in self.mushrooms:
            x, y = mx - cx, my - cy
            y = min(y, self.vh + 120)                       # la colonne part toujours du sol visible
            fade = clamp(1.0 - (t - NUKE_CLOUD * 0.55) / (NUKE_CLOUD * 0.45), 0.0, 1.0)
            if fade <= 0.03 or x < -760 or x > self.vw + 760:
                continue
            rise = 1.0 - math.exp(-t * 0.8)
            cap_y = y - 40 - 268 * rise
            cap_r = 26 + 160 * min(1.0, t / 3.2)
            hot = clamp(1.45 - t * 0.6, 0.0, 1.0)
            blobs = []
            for i in range(16):                             # colonne
                u = (i + 0.5) / 16.0
                blobs.append((x + math.sin(t * 1.25 + u * 5.5) * 16 * u,
                              y - (y - cap_y) * u,
                              (56 + 66 * (1 - u) ** 2 + 86 * u ** 3) * (0.72 + 0.28 * rise), u))
            for ox, oy, rr in ((0.0, -0.26, 1.00), (-0.62, -0.06, 0.74), (0.62, -0.06, 0.74),
                               (-1.02, 0.14, 0.54), (1.02, 0.14, 0.54), (0.0, 0.22, 0.86),
                               (-0.34, 0.30, 0.56), (0.34, 0.30, 0.56)):
                blobs.append((x + ox * cap_r, cap_y + oy * cap_r, rr * cap_r * 1.35, 1.0))
            for bx, by, bw, u in blobs:
                d = max(8, int(bw))
                if by < -d or by > self.vh + d or bx < -d or bx > self.vw + d:
                    continue
                h = hot * (1.0 - 0.5 * u)
                img = pygame.transform.scale(puff_sprite(lerp_col((128, 125, 120), (255, 175, 70), h)),
                                             (d, d))
                img.set_alpha(int(225 * fade))
                s.blit(img, (bx - d / 2, by - d / 2))
            if hot > 0.05:
                blit_glow(s, x, cap_y, cap_r, (255, 190, 90), 1 + int(6 * hot * fade))
                blit_glow(s, x, y - 24, 80, (255, 165, 60), 1 + int(6 * hot * fade))

    def draw_fallout(self):
        """Teinte verdâtre du monde irradié."""
        if not self.nuked:
            return
        a = 14 + int(46 * clamp(self.fallout_t / NUKE_FALLOUT, 0, 1))
        a = a // 4 * 4
        key = ("fallout", a)
        surf = _cache.get(key)
        if surf is None:
            surf = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            surf.fill((75, 185, 65, a))
            _cache[key] = surf
        self.screen.blit(surf, (0, 0))

    def draw_mine(self, m, cx, cy):
        s = self.screen
        x, y = m.x - cx, m.y - cy
        if m.trap:                                  # fosse camouflée de l'âge de pierre
            shake = 0.0
            if m.triggered:
                shake = math.sin(self.time * 40) * 2.0
            pygame.draw.ellipse(s, (32, 26, 20), (x - 13, y - 3, 26, 11))
            for i in range(5):                      # branchages du camouflage
                bx = x - 10 + i * 5 + shake
                pygame.draw.line(s, (112, 84, 52), (bx, y - 2), (bx + 4, y + 4), 3)
            pygame.draw.line(s, (92, 146, 64), (x - 9 + shake, y - 3), (x - 3 + shake, y - 1), 2)
            pygame.draw.line(s, (92, 146, 64), (x + 4 + shake, y - 1), (x + 10 + shake, y - 4), 2)
            if m.triggered:
                blit_glow(s, x, y - 4, 16, (235, 180, 90), 4)
            elif m.armed and (self.time * 1.2 + m.x) % 1 < 0.12:
                blit_glow(s, x, y - 3, 10, (190, 160, 110), 2)
            return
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
            part = "  (équipe)" if cw.weapon in TEAM_STOCK_WEAPONS else ""   # réserve commune
            blit_text(s, self.font, f"{WEAPON_INFO[cw.weapon][1]}   ×{cw.ammo_str(cw.weapon)}{part}",
                      (62, 56), WHITE)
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
        wl = int((self.wind / (WIND_MAX or 1.0)) * bw / 2)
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

        # tour courant, mort subite, valise nucléaire
        sd_txt, sd_col = self.sd_label()
        nuke_txt, nuke_col = None, (150, 235, 130)
        if self.st.get("nuke"):
            if cw is not None and cw.team_stock.get("nuke", 0) > 0 and not self.game_over:
                nuke_txt = "VALISE NUCLÉAIRE PRÊTE"
                nuke_col = lerp_col((150, 255, 120), (255, 240, 120), 0.5 + 0.5 * math.sin(self.time * 7))
            elif self.nukes:
                ent = sum(1 for n in self.nukes if n.buried)
                nuke_txt = ("Valise enterrée : creusez !" if ent == len(self.nukes)
                            else f"{len(self.nukes)} valise(s) à récupérer")
                nuke_col = (150, 215, 140)
            elif self.nuked:
                nuke_txt = "Monde irradié"
                nuke_col = (140, 225, 125)
        hh = 26 + (20 if sd_txt else 0) + (20 if nuke_txt else 0)
        panel(s, (WIN_W - 250, 74, 240, hh))
        blit_text(s, self.small, f"Tour {max(1, self.round_no)}", (WIN_W - 238, 78), WHITE)
        blit_text(s, self.small, SCENARIOS[self.st["scenario"]][0], (WIN_W - 22, 78), (170, 185, 205),
                  anchor="topright")
        yy = 98
        if sd_txt:
            if self.sd_active:
                sd_col = lerp_col((255, 95, 85), (255, 215, 90), 0.5 + 0.5 * math.sin(self.time * 6))
            blit_text(s, self.font_b, sd_txt, (WIN_W - 238, yy), sd_col)
            yy += 20
        if nuke_txt:
            blit_text(s, self.font_b, nuke_txt, (WIN_W - 238, yy), nuke_col)

        # barres d'équipe
        panel(s, (WIN_W // 2 - 170, WIN_H - 66, 340, 56))
        for i, (tname, tcol) in enumerate(TEAMS):
            members = [w for w in self.worms if w.team == i]
            total = sum(max(0.0, w.disp_hp) for w in members)
            frac = clamp(total / max(1.0, START_HP * len(members)), 0, 1)
            y = WIN_H - 58 + i * 23
            blit_text(s, self.font_b, tname, (WIN_W // 2 - 158, y), tcol)
            pygame.draw.rect(s, (40, 45, 60), (WIN_W // 2 - 85, y + 2, 240, 14), border_radius=5)
            if frac > 0:
                pygame.draw.rect(s, tcol, (WIN_W // 2 - 85, y + 2, max(6, int(240 * frac)), 14), border_radius=5)
            blit_text(s, self.small, str(int(total)), (WIN_W // 2 + 150, y + 1), WHITE, anchor="topright")

        self.draw_minimap()
        hint = "H : aide   TAB : armes   Échap : menu" if self.is_client else \
            "H : aide   TAB : armes   P : pause   Échap : menu"
        if abs(self.zoom - 1.0) > 1e-6:
            hint += f"   ·   Zoom {self.zoom * 100:.0f} %"
        blit_text(s, self.small, hint, (14, WIN_H - 24), WHITE)
        if self.zoom_msg > 0:                   # retour visuel bref après un changement
            a = 255 if self.zoom_msg > 0.4 else 255 * self.zoom_msg / 0.4
            blit_text(s, self.big, f"Zoom {self.zoom * 100:.0f} %", (WIN_W // 2, WIN_H - 110),
                      (255, 235, 150), anchor="center", alpha=a)
        if self.net_msg:
            blit_text(s, self.small, self.net_msg, (14, WIN_H - 44), (255, 215, 120))
        if self.current is not None and not self.game_over and not self.current.is_bot:
            mine = self.current.team in self.local_teams
            blit_text(s, self.font_b, "À vous de jouer !" if mine else "Tour de l'adversaire",
                      (WIN_W // 2, 86), (140, 240, 150) if mine else (210, 215, 225), anchor="center")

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
        for n in self.nukes:                        # la valise est repérable de loin
            px, py = int(x0 + n.x * sx), int(y0 + n.y * sy)
            if n.buried:                            # enterrée : signal plus discret
                if int(self.time * 1.3) % 2 == 0:
                    pygame.draw.circle(s, (95, 190, 95), (px, py), 3)
            else:
                if int(self.time * 3) % 2 == 0:
                    pygame.draw.circle(s, (150, 255, 130), (px, py), 4)
                pygame.draw.circle(s, (40, 120, 40), (px, py), 2)
        for w in self.worms:
            if w.alive:
                p = (int(x0 + w.x * sx), int(y0 + w.y * sy))
                if w is self.current:
                    pygame.draw.circle(s, WHITE, p, 5)
                pygame.draw.circle(s, TEAMS[w.team][1], p, 3)
        cadre = pygame.Rect(int(x0 + self.camx * sx), int(y0 + self.camy * sy),
                            max(3, int(self.vw * sx)), max(3, int(self.vh * sy)))
        cadre = cadre.clip(pygame.Rect(x0, y0, mw, mh))     # jamais hors de la mini-carte
        if cadre.w > 1 and cadre.h > 1:
            pygame.draw.rect(s, WHITE, cadre, 1)
        if self.target is not None and self.current is not None and self.current.weapon in TARGET_WEAPONS:
            tp = (int(x0 + self.target[0] * sx), int(y0 + self.target[1] * sy))
            pygame.draw.line(s, YELLOW, (tp[0] - 4, tp[1]), (tp[0] + 4, tp[1]), 2)
            pygame.draw.line(s, YELLOW, (tp[0], tp[1] - 4), (tp[0], tp[1] + 4), 2)
        for pl in self.planes:
            pygame.draw.rect(s, WHITE, (x0 + pl.x * sx - 3, y0 + pl.y * sy - 1, 6, 3))
        pygame.draw.rect(s, DARK, (x0 - 1, y0 - 1, mw + 2, mh + 2), 2)

    def wheel_layout(self):
        """Tableau des armes : (cadre, [(indice, case)], [(titre, y)])."""
        wl = self.wheel_list()
        n = len(wl)
        cols = int(clamp(math.ceil(math.sqrt(n * 1.6)), 4, 7))
        sections = []
        for titre, test in WEAPON_SECTIONS:
            idx = [i for i, k in enumerate(wl) if test(k)]
            if idx:
                sections.append((titre, idx))
        largeur = cols * CELL_W + (cols - 1) * CELL_GAP + 40
        hauteur = 38 + sum(26 + ((len(idx) + cols - 1) // cols) * (CELL_H + CELL_GAP)
                           for _, idx in sections) + 56
        cadre = pygame.Rect(20, max(10, (WIN_H - hauteur) // 2 - 10),   # aligné à gauche
                            largeur, hauteur)
        cells, titres, y = [], [], cadre.y + 38
        for titre, idx in sections:
            titres.append((titre, y))
            y += 26
            for j, i in enumerate(idx):
                cx = cadre.x + 20 + (j % cols) * (CELL_W + CELL_GAP)
                cy = y + (j // cols) * (CELL_H + CELL_GAP)
                cells.append((i, pygame.Rect(cx, cy, CELL_W, CELL_H)))
            y += ((len(idx) + cols - 1) // cols) * (CELL_H + CELL_GAP)
        return cadre, cells, titres

    def draw_wheel(self):
        s = self.screen
        cw = self.current
        wl = self.wheel_list()
        cadre, cells, titres = self.wheel_layout()
        voile = _cache.get("wheel_veil")
        if voile is None:
            voile = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
            voile.fill((0, 0, 0, 130))
            _cache["wheel_veil"] = voile
        s.blit(voile, (0, 0))
        panel(s, cadre, alpha=236)
        blit_text(s, self.font_b, "ARMES", (cadre.x + 20, cadre.y + 9), YELLOW)
        for titre, y in titres:
            blit_text(s, self.small, titre, (cadre.x + 20, y + 2), (170, 190, 220))
            x0 = cadre.x + 26 + self.small.size(titre)[0]
            pygame.draw.line(s, (85, 100, 130), (x0, y + 11), (cadre.right - 20, y + 11), 1)
        for i, r in cells:
            k = wl[i]
            sel = i == self.wheel_sel
            has = cw.can_use(k)
            if sel:
                pygame.draw.rect(s, (255, 220, 90), r, border_radius=8)
                pygame.draw.rect(s, (255, 250, 210), r, 2, border_radius=8)
            else:
                pygame.draw.rect(s, (40, 46, 66) if has else (29, 32, 44), r, border_radius=8)
                pygame.draw.rect(s, (120, 135, 170) if has else (62, 68, 84), r, 1, border_radius=8)
            tcol = DARK if sel else (WHITE if has else (118, 122, 136))
            draw_weapon_icon(s, k, r.centerx, r.y + 19)
            nom = WEAPON_INFO[k][0]
            if self.small.size(nom)[0] > CELL_W - 10:
                while nom and self.small.size(nom + ".")[0] > CELL_W - 10:
                    nom = nom[:-1]
                nom += "."
            blit_text(s, self.small, nom, (r.centerx, r.y + 33), tcol, anchor="center", shadow=not sel)
            mun = f"tour {HOLY_UNLOCK_TURN}" if k in cw.locks else f"×{cw.ammo_str(k)}"
            blit_text(s, self.small, mun, (r.centerx, r.y + 50),
                      (DARK if sel else (255, 225, 140) if has else (118, 122, 136)),
                      anchor="center", shadow=not sel)
            if i < 10:                                  # touche directe
                blit_text(s, self.small, str((i + 1) % 10), (r.right - 7, r.y + 3),
                          (DARK if sel else (150, 165, 195)), anchor="topright", shadow=not sel)
            if k == cw.weapon:                          # arme en main
                pygame.draw.circle(s, (90, 220, 120), (r.x + 9, r.y + 9), 4)
        k = wl[min(self.wheel_sel, len(wl) - 1)]
        by = cadre.bottom - 50
        pygame.draw.line(s, (85, 100, 130), (cadre.x + 20, by - 6), (cadre.right - 20, by - 6), 1)
        blit_text(s, self.font, f"{WEAPON_INFO[k][0]}  ×{cw.ammo_str(k)}", (cadre.x + 20, by), YELLOW)
        blit_text(s, self.small, WEAPON_INFO[k][2], (cadre.right - 20, by + 3), WHITE, anchor="topright")
        blit_text(s, self.small, "Clic gauche pour choisir  ·  molette : arme suivante  ·  TAB : fermer",
                  (cadre.centerx, by + 24), (195, 205, 220), anchor="midtop")

    def draw_overlays(self):
        s = self.screen
        if self.white_flash > 0:                 # éclair aveuglant de la bombe
            k = clamp(self.white_flash / NUKE_FLASH, 0, 1)
            a = int(255 * min(1.0, k ** 1.5)) // 8 * 8
            if a > 0:
                key = ("nflash", a)
                fl = _cache.get(key)
                if fl is None:
                    fl = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
                    fl.fill((255, 255, 250, a))
                    _cache[key] = fl
                s.blit(fl, (0, 0))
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
                "TAB + clic             tableau des armes",
                "1 - 9, 0                changer d'arme  (Ctrl + molette aussi)",
                "Clic gauche             choisir une cible (napalm, avion…)",
                "Clic sur la mini-carte  viser loin",
                "Valise nucléaire        la ramasser (creuser si enterrée), ESPACE",
                "Bolas                   l'ennemi touché saute son tour",
                "Frappe orbitale, drone  désigner la cible, le ciel s'en charge",
                "Singularité             aspire tout le monde pendant 2,6 s, puis implose",
                "Clic droit + glisser  déplacer la caméra",
                "Molette  ou  + / -      zoomer / dézoomer",
                "P pause   ·   F5 nouvelle partie (mêmes réglages)",
                "Échap : menu des options   ·   Q (en pause) : quitter",
            ]
            if self.is_client:
                lines[-2] = "Partie en réseau : pause et relance sont réservées à l'hôte"
                lines[-1] = "Échap : quitter la partie et revenir au menu"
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
                blit_text(s, self.font, "P : reprendre   ·   M : menu   ·   Q : quitter",
                          (WIN_W // 2, WIN_H // 2 + 48), WHITE, anchor="center")
            else:
                if self.winner is None:
                    msg, col = "Match nul !", WHITE
                else:
                    msg, col = f"Victoire de l'équipe {TEAMS[self.winner][0]} !", TEAMS[self.winner][1]
                blit_text(s, self.huge, msg, (WIN_W // 2, WIN_H // 2 - 20), col, anchor="center")
                tip = "En attente de l'hôte…   ·   Échap : quitter la partie" if self.is_client else \
                    "R : rejouer   ·   M ou Échap : menu des options   ·   Q : quitter"
                blit_text(s, self.font, tip, (WIN_W // 2, WIN_H // 2 + 36), WHITE, anchor="center")
                blit_text(s, self.small, self.match_summary(), (WIN_W // 2, WIN_H // 2 + 72),
                          (200, 210, 225), anchor="center")

# ============================================================
# Réseau LAN : protocole et sockets
# ============================================================
NET_PORT = 50555                 # port TCP de la partie
NET_BEACON_PORT = 50556          # port UDP d'annonce des parties
NET_PROTO = 1                    # version du protocole
NET_BEACON_PERIOD = 1.0
NET_BEACON_TTL = 4.0
# effets visuels que l'hôte peut rejouer chez les clients
NET_FX = {"explosion_fx", "splash_fx", "carve_at", "hitscan_fx", "spark_burst", "flash_fx",
          "nuke_fx", "trap_fx", "bolas_fx", "beam_carve", "beam_fx", "repulsor_fx",
          "sing_open", "sing_collapse", "orbital_fx"}

_HEAD = struct.Struct("!I")


def net_encode(obj):
    body = zlib.compress(json.dumps(obj, separators=(",", ":")).encode("utf-8"), 1)
    return _HEAD.pack(len(body)) + body


def local_ips():
    """Adresses IPv4 probables de cette machine sur le réseau local."""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))     # n'envoie rien : choisit juste la route
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


class Link:
    """Socket TCP non bloquant avec messages préfixés par leur longueur."""

    def __init__(self, sock, addr=None):
        self.sock = sock
        self.addr = addr
        self.inbuf = b""
        self.outbuf = b""
        self.alive = True
        self.error = ""
        sock.setblocking(False)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    def send(self, obj):
        if not self.alive:
            return
        self.outbuf += net_encode(obj)
        self.flush()

    def flush(self):
        while self.outbuf and self.alive:
            try:
                n = self.sock.send(self.outbuf)
            except BlockingIOError:
                return
            except OSError as e:
                self.fail(str(e))
                return
            self.outbuf = self.outbuf[n:]

    def recv(self):
        """Renvoie la liste des messages complets reçus."""
        msgs = []
        for _ in range(64):
            if not self.alive:
                break
            try:
                chunk = self.sock.recv(65536)
            except BlockingIOError:
                break
            except OSError as e:
                self.fail(str(e))
                break
            if not chunk:
                self.fail("connexion fermée")
                break
            self.inbuf += chunk
        while len(self.inbuf) >= 4:
            n = _HEAD.unpack(self.inbuf[:4])[0]
            if n > (8 << 20):
                self.fail("message invalide")
                break
            if len(self.inbuf) < 4 + n:
                break
            body, self.inbuf = self.inbuf[4:4 + n], self.inbuf[4 + n:]
            try:
                msgs.append(json.loads(zlib.decompress(body).decode("utf-8")))
            except Exception:
                self.fail("message illisible")
                break
        self.flush()
        return msgs

    def fail(self, why):
        if self.alive:
            self.alive = False
            self.error = why
        try:
            self.sock.close()
        except OSError:
            pass

    def close(self):
        self.fail("fermé")


class NetServer:
    """Hôte : accepte les joueurs, relaie l'état du monde, annonce la partie en UDP."""

    def __init__(self, name, port=NET_PORT):
        self.name = name
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("", port))
        self.sock.listen(8)
        self.sock.setblocking(False)
        self.links = {}
        self.players = {}          # pid -> {"name", "team", "addr", "ready"}
        self.dropped = []
        self.next_id = 1
        self.state = "lobby"
        self.beacon_t = 0.0
        try:
            self.beacon = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.beacon.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.beacon.setblocking(False)
        except OSError:
            self.beacon = None

    # -------------------------------------------------- joueurs
    def free_team(self):
        taken = {p["team"] for p in self.players.values() if p["team"] is not None}
        for t in range(len(TEAMS)):
            if t != 0 and t not in taken:          # l'équipe 0 est celle de l'hôte
                return t
        return None

    def poll(self):
        """Accepte les connexions et renvoie [(pid, message)]."""
        while True:
            try:
                sock, addr = self.sock.accept()
            except (BlockingIOError, OSError):
                break
            pid = self.next_id
            self.next_id += 1
            self.links[pid] = Link(sock, addr)
            self.players[pid] = {"name": f"Joueur {pid}", "team": None, "addr": addr[0]}
        out = []
        for pid, link in list(self.links.items()):
            for msg in link.recv():
                out.append((pid, msg))
            if not link.alive:
                self.drop(pid)
        return out

    def drop(self, pid):
        link = self.links.pop(pid, None)
        if link is not None:
            link.close()
        p = self.players.pop(pid, None)
        if p is not None:
            self.dropped.append(p)

    def send(self, pid, obj):
        link = self.links.get(pid)
        if link is not None:
            link.send(obj)

    def broadcast(self, obj):
        data = net_encode(obj)
        for pid, link in list(self.links.items()):
            if link.alive:
                link.outbuf += data
                link.flush()
            if not link.alive:
                self.drop(pid)

    def lobby_state(self, settings):
        players = [{"name": "Hôte", "team": 0, "host": True}]
        for p in self.players.values():
            players.append({"name": p["name"], "team": p["team"], "host": False})
        return {"t": "lobby", "players": players, "settings": settings}

    # -------------------------------------------------- annonce UDP
    def tick_beacon(self, dt):
        if self.beacon is None:
            return
        self.beacon_t -= dt
        if self.beacon_t > 0:
            return
        self.beacon_t = NET_BEACON_PERIOD
        msg = json.dumps({"w": "worms-lan", "v": NET_PROTO, "n": self.name, "p": self.port,
                          "c": len(self.players) + 1, "s": self.state}).encode("utf-8")
        for host in ("255.255.255.255", "<broadcast>", "127.0.0.1"):
            try:
                self.beacon.sendto(msg, (host, NET_BEACON_PORT))
                if host != "127.0.0.1":
                    break
            except OSError:
                continue

    def close(self):
        for pid in list(self.links):
            self.drop(pid)
        for s in (self.sock, self.beacon):
            try:
                if s is not None:
                    s.close()
            except OSError:
                pass


class NetClient:
    """Client : une connexion TCP vers l'hôte."""

    def __init__(self, host, port=NET_PORT, timeout=4.0):
        sock = socket.create_connection((host, port), timeout)
        self.link = Link(sock, (host, port))
        self.host = host

    @property
    def alive(self):
        return self.link.alive

    @property
    def error(self):
        return self.link.error

    def send(self, obj):
        self.link.send(obj)

    def poll(self):
        return self.link.recv()

    def close(self):
        self.link.close()


class Discovery:
    """Écoute les annonces UDP des parties du réseau local."""

    def __init__(self):
        self.sock = None
        self.found = {}
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError:
                    pass
            s.bind(("", NET_BEACON_PORT))
            s.setblocking(False)
            self.sock = s
        except OSError:
            self.sock = None

    def poll(self):
        if self.sock is None:
            return
        now = time.monotonic()
        for _ in range(32):
            try:
                data, addr = self.sock.recvfrom(2048)
            except (BlockingIOError, OSError):
                break
            try:
                m = json.loads(data.decode("utf-8"))
            except Exception:
                continue
            if m.get("w") != "worms-lan" or m.get("v") != NET_PROTO:
                continue
            key = (addr[0], int(m.get("p", NET_PORT)))
            self.found[key] = {"name": str(m.get("n", "Partie"))[:40], "players": m.get("c", 1),
                               "state": m.get("s", "lobby"), "t": now}

    def servers(self):
        now = time.monotonic()
        live = [(k, v) for k, v in self.found.items() if now - v["t"] < NET_BEACON_TTL]
        live.sort(key=lambda kv: (kv[1]["name"], kv[0]))
        return live

    def close(self):
        try:
            if self.sock is not None:
                self.sock.close()
        except OSError:
            pass


# ============================================================
# Menu des options
# ============================================================
class Option:
    """Une ligne du menu : une clé de réglage et ses valeurs possibles."""

    def __init__(self, key, label, values, labels=None, hint=""):
        self.key = key
        self.label = label
        self.values = list(values)
        self.labels = labels          # callable(valeur) -> texte, ou None
        self.hint = hint

    def text(self, st):
        v = st[self.key]
        return self.labels(v) if self.labels else str(v)

    def shift(self, st, d):
        try:
            i = self.values.index(st[self.key])
        except ValueError:
            i = 0
        st[self.key] = self.values[(i + d) % len(self.values)]


MENU_OPTIONS = [
    Option("scenario", "Scénario", range(len(SCENARIOS)), lambda v: SCENARIOS[v][0],
           "← → pour changer de scénario (les lignes suivantes s'adaptent)"),
    Option("worms0", "Vers équipe ROUGE", range(1, 7), hint="Nombre de vers de l'équipe rouge"),
    Option("worms1", "Vers équipe BLEUE", range(1, 7), hint="Nombre de vers de l'équipe bleue"),
    Option("players", "Joueurs", range(len(PLAYER_MODES)), lambda v: PLAYER_MODES[v][0],
           "Qui pilote chaque équipe"),
    Option("hp", "Points de vie", [25, 50, 75, 100, 150, 200], lambda v: f"{v} PV",
           "Points de vie de chaque ver au départ"),
    Option("turn_time", "Temps par tour", [10, 15, 20, 30, 45, 60, 90], lambda v: f"{v} s",
           "Durée maximale d'un tour"),
    Option("arsenal", "Arsenal", range(len(ARSENALS)), lambda v: ARSENALS[v][0],
           "Armes disponibles pendant la partie"),
    Option("ammo", "Munitions", range(len(AMMO_MODES)), lambda v: AMMO_MODES[v][0],
           "Quantité au départ · les armes puissantes restent plafonnées"),
    Option("crates", "Caisses", range(len(CRATE_MODES)), lambda v: CRATE_MODES[v][0],
           "Fréquence des largages de caisses"),
    Option("zoom", "Zoom de la caméra", range(len(ZOOM_LEVELS)),
           lambda v: f"{ZOOM_LEVELS[v] * 100:.0f} %" + ("  (normal)" if v == ZOOM_DEFAULT else ""),
           "Vue plus large ou plus rapprochée · en jeu : molette de la souris ou + / -"),
    Option("size", "Taille de la carte", range(len(MAP_SIZES)),
           lambda v: f"{MAP_SIZES[v][0]} ({MAP_SIZES[v][1]}x{MAP_SIZES[v][2]})",
           "Plus la carte est grande, plus il y a de relief, de grottes et d'îles"),
    Option("mines", "Mines sur la carte", [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32],
           hint="Mines neutres posées au début de la partie"),
    Option("wind", "Vent", range(len(WIND_MODES)), lambda v: WIND_MODES[v][0],
           "Force du vent qui dévie les projectiles"),
    Option("placement", "Placement", range(len(PLACEMENTS)), lambda v: PLACEMENTS[v][0],
           "Côtés opposés, ou vers entremêlés sur toute la carte"),
    Option("nuke", "Mode Armageddon", [0, 1, 2],
           lambda v: "Désactivé" if not v else f"{v} valise(s) nucléaire(s)",
           "Une valise cachée en hauteur ou enterrée : celui qui l'active irradie tout le monde"),
    Option("sd_turn", "Mort subite", [0, 1, 3, 5, 8, 10, 15, 20, 25, 30, 40],
           lambda v: "jamais" if not v else f"au tour {v}",
           "Tour à partir duquel la mort subite se déclenche"),
    Option("sd_mode", "Effet de la mort subite", range(len(SD_MODES)), lambda v: SD_MODES[v][0],
           "Ce qui se passe quand la mort subite arrive"),
    Option("rise", "Montée de l'eau", range(len(RISE_MODES)), lambda v: RISE_MODES[v][0],
           "Hauteur gagnée par l'eau à chaque tour de mort subite"),
]

MENU_X, MENU_W = 250, 700
MENU_Y0, MENU_RH = 92, 25


class Menu:
    """Écran de réglages : scénarios, conditions initiales, mort subite."""

    def __init__(self, screen, clock, settings=None):
        self.screen = screen
        self.clock = clock
        self.st = dict(BASE_SETTINGS if settings is None else settings)
        self.sel = 0
        self.time = 0.0
        self.bg = Background()
        self.title = pygame.font.SysFont(FONT_NAMES, 44, bold=True)
        self.font = pygame.font.SysFont(FONT_NAMES, 17)
        self.font_b = pygame.font.SysFont(FONT_NAMES, 17, bold=True)
        self.small = pygame.font.SysFont(FONT_NAMES, 14)
        self.big = pygame.font.SysFont(FONT_NAMES, 22, bold=True)
        self.play_rect = pygame.Rect(WIN_W // 2 - 120, MENU_Y0 + len(MENU_OPTIONS) * MENU_RH + 72, 240, 42)

    # ------------------------------------------------ logique
    def row_rect(self, i):
        return pygame.Rect(MENU_X, MENU_Y0 + i * MENU_RH, MENU_W, MENU_RH - 2)

    def row_at(self, pos):
        for i in range(len(MENU_OPTIONS)):
            if self.row_rect(i).collidepoint(pos):
                return i
        return None

    def change(self, i, d):
        opt = MENU_OPTIONS[i]
        opt.shift(self.st, d)
        if opt.key == "scenario":
            self.apply_scenario()
        else:
            self.st["scenario"] = 0        # « Personnalisé »

    def apply_scenario(self):
        idx = self.st["scenario"]
        if idx == CHAOS_INDEX:
            self.randomize()
            self.st["scenario"] = CHAOS_INDEX
        else:
            self.st.update(SCENARIOS[idx][2])

    def randomize(self):
        for opt in MENU_OPTIONS:
            if opt.key in ("scenario", "worms0", "worms1"):
                continue
            self.st[opt.key] = random.choice(opt.values)
        n = random.randint(1, 5)
        self.st["worms0"] = n
        self.st["worms1"] = n if random.random() < 0.75 else random.randint(1, 5)
        self.st["players"] = random.choice([0, 0, 0, 1, 2])
        self.st["scenario"] = 0

    def run(self):
        """Renvoie True pour lancer la partie, False pour quitter."""
        while True:
            dt = min(self.clock.tick(FPS) / 1000.0, 1 / 30)
            self.time += dt
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return False
                elif ev.type == pygame.KEYDOWN:
                    k = ev.key
                    if k in (pygame.K_ESCAPE, pygame.K_q):
                        return False
                    elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        return True
                    elif k in (pygame.K_DOWN, pygame.K_s):
                        self.sel = (self.sel + 1) % len(MENU_OPTIONS)
                    elif k in (pygame.K_UP, pygame.K_w):
                        self.sel = (self.sel - 1) % len(MENU_OPTIONS)
                    elif k in (pygame.K_RIGHT, pygame.K_d):
                        self.change(self.sel, 1)
                    elif k in (pygame.K_LEFT, pygame.K_a):
                        self.change(self.sel, -1)
                    elif k == pygame.K_r:
                        self.randomize()
                    elif k == pygame.K_BACKSPACE:
                        self.st = dict(BASE_SETTINGS)
                elif ev.type == pygame.MOUSEBUTTONDOWN:
                    if self.play_rect.collidepoint(ev.pos):
                        return True
                    row = self.row_at(ev.pos)
                    if row is not None:
                        self.sel = row
                        self.change(row, -1 if ev.button == 3 else 1)
                elif ev.type == pygame.MOUSEMOTION:
                    row = self.row_at(ev.pos)
                    if row is not None:
                        self.sel = row
                elif ev.type == pygame.MOUSEWHEEL:
                    self.change(self.sel, 1 if ev.y > 0 else -1)
            self.bg.update(dt, 30.0)
            self.draw()
            pygame.display.flip()

    # ------------------------------------------------ rendu
    @staticmethod
    def summary_of(st):
        sd = "sans mort subite" if not st["sd_turn"] else \
            f"mort subite t.{st['sd_turn']} ({SD_MODES[st['sd_mode']][0].lower()})"
        nuke = f"  ·  Armageddon ×{st['nuke']}" if st.get("nuke") else ""
        return (f"{st['worms0']} vs {st['worms1']}  ·  {st['hp']} PV  ·  {st['turn_time']} s/tour  ·  "
                f"{PLAYER_MODES[st['players']][0]}  ·  arsenal {ARSENALS[st['arsenal']][0].lower()}"
                f"{nuke}  ·  {sd}")

    def summary(self):
        return Menu.summary_of(self.st)

    def draw(self):
        s = self.screen
        self.bg.draw(s, 300, 260)
        veil = _cache.get("menu_veil")
        if veil is None:
            veil = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
            veil.fill((8, 12, 22, 120))
            _cache["menu_veil"] = veil
        s.blit(veil, (0, 0))

        blit_text(s, self.title, "WORMS ULTIMATE", (WIN_W // 2, 8), YELLOW, anchor="midtop")
        blit_text(s, self.small, "Scénarios, cartes géantes, âge de pierre, futur, Armageddon et mort subite",
                  (WIN_W // 2, 58), (205, 215, 230), anchor="midtop")

        panel(s, (MENU_X - 16, MENU_Y0 - 10, MENU_W + 32, len(MENU_OPTIONS) * MENU_RH + 18), alpha=200)
        for i, opt in enumerate(MENU_OPTIONS):
            r = self.row_rect(i)
            sel = i == self.sel
            if sel:
                hl = _cache.get(("menu_hl", r.w, r.h))
                if hl is None:
                    hl = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
                    pygame.draw.rect(hl, (255, 220, 90, 38), (0, 0, r.w, r.h), border_radius=7)
                    pygame.draw.rect(hl, (255, 220, 90, 120), (0, 0, r.w, r.h), 1, border_radius=7)
                    _cache[("menu_hl", r.w, r.h)] = hl
                s.blit(hl, r.topleft)
            lab_col = YELLOW if sel else WHITE
            blit_text(s, self.font_b if sel else self.font, opt.label, (r.x + 14, r.y + 5), lab_col)
            val = opt.text(self.st)
            vx = r.right - 32
            blit_text(s, self.font_b if sel else self.font, val, (vx, r.y + 5),
                      (255, 235, 150) if sel else (190, 210, 235), anchor="topright")
            if sel:
                w = self.font_b.size(val)[0]
                blit_text(s, self.font_b, "‹", (vx - w - 12, r.y + 5), YELLOW, anchor="topright")
                blit_text(s, self.font_b, "›", (vx + 12, r.y + 5), YELLOW)

        # description du scénario + réglage survolé
        dy = MENU_Y0 + len(MENU_OPTIONS) * MENU_RH + 16
        desc = SCENARIOS[self.st["scenario"]][1]
        line1 = desc if self.sel == 0 else (MENU_OPTIONS[self.sel].hint or desc)
        line2 = self.summary()
        bw = max(self.small.size(line1)[0], self.small.size(line2)[0]) + 40
        bw = min(WIN_W - 40, max(bw, MENU_W + 32))
        panel(s, (WIN_W // 2 - bw // 2, dy, bw, 52), alpha=200)
        blit_text(s, self.small, line1, (WIN_W // 2, dy + 7), (225, 232, 245), anchor="midtop")
        blit_text(s, self.small, line2, (WIN_W // 2, dy + 28), (165, 180, 200), anchor="midtop")

        # bouton jouer
        r = self.play_rect
        hover = r.collidepoint(pygame.mouse.get_pos())
        pulse = 0.5 + 0.5 * math.sin(self.time * 3.4)
        col = lerp_col((70, 170, 95), (120, 230, 140), pulse if hover else 0.25)
        pygame.draw.rect(s, col, r, border_radius=12)
        pygame.draw.rect(s, (255, 255, 255, 60), r, 2, border_radius=12)
        blit_text(s, self.big, "JOUER  (Entrée)", r.center, DARK, anchor="center", shadow=False)

        blit_text(s, self.small,
                  "↑ ↓ choisir un réglage   ·   ← → changer la valeur   ·   clic gauche / droit sur une ligne   ·   "
                  "R réglages au hasard   ·   Retour arrière : valeurs par défaut   ·   Échap quitter",
                  (WIN_W // 2, WIN_H - 32), (200, 210, 225), anchor="midtop")


# ============================================================
# Écrans réseau (titre, salon de l'hôte, recherche de parties)
# ============================================================
class Screen:
    """Base commune aux écrans hors jeu : fond, titre, polices."""

    def __init__(self, screen, clock, title, subtitle=""):
        self.screen = screen
        self.clock = clock
        self.title_txt = title
        self.subtitle = subtitle
        self.time = 0.0
        self.bg = Background()
        self.f_title = pygame.font.SysFont(FONT_NAMES, 44, bold=True)
        self.font = pygame.font.SysFont(FONT_NAMES, 18)
        self.font_b = pygame.font.SysFont(FONT_NAMES, 18, bold=True)
        self.small = pygame.font.SysFont(FONT_NAMES, 14)
        self.big = pygame.font.SysFont(FONT_NAMES, 22, bold=True)

    def backdrop(self):
        s = self.screen
        self.bg.draw(s, 300, 260)
        veil = _cache.get("menu_veil")
        if veil is None:
            veil = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
            veil.fill((8, 12, 22, 120))
            _cache["menu_veil"] = veil
        s.blit(veil, (0, 0))
        blit_text(s, self.f_title, self.title_txt, (WIN_W // 2, 26), YELLOW, anchor="midtop")
        if self.subtitle:
            blit_text(s, self.small, self.subtitle, (WIN_W // 2, 80), (205, 215, 230), anchor="midtop")

    def footer(self, text):
        blit_text(self.screen, self.small, text, (WIN_W // 2, WIN_H - 32), (200, 210, 225), anchor="midtop")

    def tick(self):
        dt = min(self.clock.tick(FPS) / 1000.0, 1 / 30)
        self.time += dt
        self.bg.update(dt, 30.0)
        return dt

    def rows(self, items, y0, sel=-1, rh=34, w=640):
        """Dessine une liste d'entrées et renvoie leurs rectangles."""
        s = self.screen
        rects = []
        x0 = WIN_W // 2 - w // 2
        panel(s, (x0 - 14, y0 - 10, w + 28, len(items) * rh + 18), alpha=200)
        for i, (label, right) in enumerate(items):
            r = pygame.Rect(x0, y0 + i * rh, w, rh - 4)
            if i == sel:
                hl = _cache.get(("hl", r.w, r.h))
                if hl is None:
                    hl = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
                    pygame.draw.rect(hl, (255, 220, 90, 38), (0, 0, r.w, r.h), border_radius=7)
                    pygame.draw.rect(hl, (255, 220, 90, 120), (0, 0, r.w, r.h), 1, border_radius=7)
                    _cache[("hl", r.w, r.h)] = hl
                s.blit(hl, r.topleft)
            blit_text(s, self.font_b if i == sel else self.font, label, (r.x + 14, r.y + 6),
                      YELLOW if i == sel else WHITE)
            if right:
                blit_text(s, self.small, right, (r.right - 14, r.y + 9), (190, 210, 235), anchor="topright")
            rects.append(r)
        return rects


class TitleScreen(Screen):
    CHOICES = [
        ("Partie locale", "solo contre l'IA ou à deux sur le même clavier", "local"),
        ("Héberger une partie LAN", "les autres joueurs vous rejoignent sur le réseau", "host"),
        ("Rejoindre une partie LAN", "chercher une partie sur le réseau local", "join"),
        ("Quitter", "", "quit"),
    ]

    def __init__(self, screen, clock):
        Screen.__init__(self, screen, clock, "WORMS ULTIMATE",
                        "Vers explosifs, seul au clavier ou à plusieurs sur le réseau local")
        self.sel = 0

    def run(self):
        while True:
            self.tick()
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return "quit"
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        return "quit"
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        self.sel = (self.sel + 1) % len(self.CHOICES)
                    elif ev.key in (pygame.K_UP, pygame.K_w):
                        self.sel = (self.sel - 1) % len(self.CHOICES)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        return self.CHOICES[self.sel][2]
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    for i, r in enumerate(self.last_rects):
                        if r.collidepoint(ev.pos):
                            return self.CHOICES[i][2]
                elif ev.type == pygame.MOUSEMOTION:
                    for i, r in enumerate(self.last_rects):
                        if r.collidepoint(ev.pos):
                            self.sel = i
            self.draw()
            pygame.display.flip()

    last_rects = []

    def draw(self):
        self.backdrop()
        items = [(label, hint) for label, hint, _ in self.CHOICES]
        self.last_rects = self.rows(items, 230, self.sel, rh=52, w=720)
        self.footer("↑ ↓ choisir   ·   Entrée valider   ·   Échap quitter")


class HostLobby(Screen):
    """Salon de l'hôte : attend les joueurs puis lance la partie."""

    def __init__(self, screen, clock, settings, server):
        Screen.__init__(self, screen, clock, "SALON DE LA PARTIE",
                        "Les joueurs du réseau local voient votre partie dans « Rejoindre »")
        self.st = settings
        self.server = server
        self.ips = local_ips()
        self.push_t = 0.0

    def run(self):
        while True:
            dt = self.tick()
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return "quit"
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        return "cancel"
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        return "start"
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.play_rect.collidepoint(ev.pos):
                    return "start"
            self.pump(dt)
            self.draw()
            pygame.display.flip()

    def pump(self, dt):
        srv = self.server
        srv.tick_beacon(dt)
        changed = False
        for pid, p in srv.players.items():          # un spectateur reprend une place libre
            if p["team"] is None and p.get("greeted"):
                t = srv.free_team()
                if t is not None:
                    p["team"] = t
                    srv.send(pid, {"t": "welcome", "team": t, "name": p["name"]})
                    changed = True
        for pid, msg in srv.poll():
            if msg.get("t") == "hello":
                if msg.get("v") != NET_PROTO:
                    srv.send(pid, {"t": "deny", "why": "version du jeu différente"})
                    srv.drop(pid)
                    continue
                p = srv.players.get(pid)
                if p is None:
                    continue
                p["name"] = str(msg.get("name", "Joueur"))[:18] or "Joueur"
                p["team"] = srv.free_team()
                p["greeted"] = True
                srv.send(pid, {"t": "welcome", "team": p["team"], "name": p["name"]})
                changed = True
        if srv.dropped:
            srv.dropped.clear()
            changed = True
        self.push_t -= dt
        if changed or self.push_t <= 0:
            self.push_t = 0.6
            srv.broadcast(srv.lobby_state(self.st))

    play_rect = pygame.Rect(WIN_W // 2 - 140, 560, 280, 46)

    def draw(self):
        self.backdrop()
        srv = self.server
        rows = [(f"{TEAMS[0][0]} — Vous (hôte)", "prêt")]
        used = {0}
        for p in sorted(srv.players.values(), key=lambda q: (q["team"] is None, q["team"] or 0)):
            if p["team"] is None:
                rows.append((f"{p['name']} — spectateur", p["addr"]))
            else:
                used.add(p["team"])
                rows.append((f"{TEAMS[p['team']][0]} — {p['name']}", p["addr"]))
        for t in range(len(TEAMS)):
            if t not in used:
                who = "bot" if PLAYER_MODES[self.st["players"]][1][t] else "clavier local"
                rows.append((f"{TEAMS[t][0]} — libre", f"sera joué par : {who}"))
        self.rows(rows, 170, -1, rh=34, w=720)

        y = 170 + len(rows) * 34 + 26
        panel(self.screen, (WIN_W // 2 - 360, y, 720, 86), alpha=200)
        blit_text(self.screen, self.font_b, f"Adresse de la partie : {self.ips[0]}  ·  port {srv.port}",
                  (WIN_W // 2, y + 10), WHITE, anchor="midtop")
        if len(self.ips) > 1:
            blit_text(self.screen, self.small, "autres adresses : " + ", ".join(self.ips[1:]),
                      (WIN_W // 2, y + 36), (170, 185, 205), anchor="midtop")
        blit_text(self.screen, self.small, Menu.summary_of(self.st),
                  (WIN_W // 2, y + 58), (190, 205, 225), anchor="midtop")

        r = self.play_rect
        r.y = y + 100
        hover = r.collidepoint(pygame.mouse.get_pos())
        col = lerp_col((70, 170, 95), (120, 230, 140), 0.5 + 0.5 * math.sin(self.time * 3.4) if hover else 0.25)
        pygame.draw.rect(self.screen, col, r, border_radius=12)
        blit_text(self.screen, self.big, "LANCER LA PARTIE", r.center, DARK, anchor="center", shadow=False)
        self.footer("Entrée : lancer   ·   Échap : revenir au menu   ·   "
                    "les retardataires rejoindront en spectateurs")


class JoinScreen(Screen):
    """Liste les parties annoncées sur le réseau et permet la saisie d'une adresse."""

    def __init__(self, screen, clock, last_ip=""):
        Screen.__init__(self, screen, clock, "REJOINDRE UNE PARTIE",
                        "Recherche des parties sur le réseau local…")
        self.disc = Discovery()
        self.sel = 0
        self.typing = False
        self.text = last_ip
        self.error = ""
        self.rects = []

    def run(self):
        """Renvoie (client, adresse) ou (None, "")."""
        try:
            while True:
                self.tick()
                self.disc.poll()
                servers = self.disc.servers()
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        return None, ""
                    elif ev.type == pygame.KEYDOWN:
                        if self.typing:
                            if ev.key == pygame.K_ESCAPE:
                                self.typing = False
                            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                                got = self.connect(self.text.strip())
                                if got:
                                    return got, self.text.strip()
                            elif ev.key == pygame.K_BACKSPACE:
                                self.text = self.text[:-1]
                            elif ev.unicode and len(self.text) < 24 and ev.unicode in "0123456789.:abcdefABCDEF-_":
                                self.text += ev.unicode
                            continue
                        if ev.key == pygame.K_ESCAPE:
                            return None, ""
                        elif ev.key in (pygame.K_DOWN, pygame.K_s):
                            self.sel = min(self.sel + 1, max(0, len(servers) - 1))
                        elif ev.key in (pygame.K_UP, pygame.K_w):
                            self.sel = max(0, self.sel - 1)
                        elif ev.key == pygame.K_t:
                            self.typing = True
                        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            if servers:
                                (ip, port), _ = servers[min(self.sel, len(servers) - 1)]
                                got = self.connect(f"{ip}:{port}")
                                if got:
                                    return got, ip
                            else:
                                self.typing = True
                    elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        for i, r in enumerate(self.rects):
                            if r.collidepoint(ev.pos) and i < len(servers):
                                (ip, port), _ = servers[i]
                                got = self.connect(f"{ip}:{port}")
                                if got:
                                    return got, ip
                self.draw(servers)
                pygame.display.flip()
        finally:
            self.disc.close()

    def connect(self, addr):
        if not addr:
            return None
        host, _, port = addr.partition(":")
        try:
            port = int(port) if port else NET_PORT
        except ValueError:
            port = NET_PORT
        self.error = f"Connexion à {host}…"
        self.draw(self.disc.servers())
        pygame.display.flip()
        try:
            return NetClient(host, port)
        except OSError as e:
            self.error = f"Connexion impossible : {e}"
            return None

    def draw(self, servers):
        self.backdrop()
        if servers:
            rows = [(f"{v['name']}", f"{k[0]}:{k[1]}  ·  {v['players']} joueur(s)  ·  "
                                     f"{'en jeu' if v['state'] != 'lobby' else 'salon'}")
                    for k, v in servers]
        else:
            rows = [("Aucune partie trouvée pour l'instant…", "l'hôte doit être dans son salon")]
        self.rects = self.rows(rows, 180, self.sel if servers else -1, rh=36, w=760)

        y = 180 + len(rows) * 36 + 30
        panel(self.screen, (WIN_W // 2 - 300, y, 600, 76), alpha=200)
        blit_text(self.screen, self.font, "Adresse manuelle (touche T)", (WIN_W // 2, y + 8),
                  WHITE, anchor="midtop")
        box = pygame.Rect(WIN_W // 2 - 200, y + 34, 400, 30)
        pygame.draw.rect(self.screen, (28, 34, 50), box, border_radius=6)
        pygame.draw.rect(self.screen, YELLOW if self.typing else (90, 100, 120), box, 2, border_radius=6)
        caret = "|" if (self.typing and int(self.time * 2) % 2 == 0) else ""
        blit_text(self.screen, self.font, (self.text or "192.168.1.10") + caret,
                  (box.x + 10, box.y + 5), WHITE if self.text else (120, 130, 145))
        if self.error:
            blit_text(self.screen, self.small, self.error, (WIN_W // 2, y + 92), (255, 170, 120), anchor="midtop")
        self.footer("↑ ↓ choisir   ·   Entrée rejoindre   ·   T saisir une adresse   ·   Échap retour")


class ClientLobby(Screen):
    """Attente côté client : affiche le salon transmis par l'hôte."""

    def __init__(self, screen, clock, client, name, greet=True, team=None):
        Screen.__init__(self, screen, clock, "EN ATTENTE DE L'HÔTE",
                        "La partie démarrera quand l'hôte la lancera")
        self.client = client
        self.name = name
        self.team = team
        self.players = []
        self.settings = None
        self.info = "Connexion établie." if greet else "Manche terminée : l'hôte prépare la suivante."
        if greet:
            client.send({"t": "hello", "v": NET_PROTO, "name": name})

    def run(self):
        """Renvoie le message « map » de démarrage, ou None."""
        while True:
            self.tick()
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return None
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    return None
            for msg in self.client.poll():
                t = msg.get("t")
                if t == "welcome":
                    self.team = msg.get("team")
                    self.info = ("Vous jouez l'équipe " + TEAMS[self.team][0]) if self.team is not None \
                        else "Partie complète : vous serez spectateur."
                elif t == "lobby":
                    self.players = msg.get("players", [])
                    self.settings = msg.get("settings")
                elif t == "deny":
                    self.info = "Refusé : " + str(msg.get("why", ""))
                elif t == "map":
                    return msg
            if not self.client.alive:
                self.info = "Connexion perdue : " + (self.client.error or "hôte injoignable")
                self.draw()
                pygame.display.flip()
                pygame.time.wait(1200)
                return None
            self.draw()
            pygame.display.flip()

    def draw(self):
        self.backdrop()
        rows = []
        for p in self.players:
            team = p.get("team")
            tag = TEAMS[team][0] if team is not None else "spectateur"
            rows.append((f"{tag} — {p.get('name', '?')}" + ("  (hôte)" if p.get("host") else ""), ""))
        if not rows:
            rows = [("Connexion au salon…", "")]
        self.rows(rows, 190, -1, rh=34, w=680)
        y = 190 + len(rows) * 34 + 26
        panel(self.screen, (WIN_W // 2 - 340, y, 680, 72), alpha=200)
        blit_text(self.screen, self.font_b, self.info, (WIN_W // 2, y + 10), YELLOW, anchor="midtop")
        if self.settings:
            blit_text(self.screen, self.small, Menu.summary_of(self.settings),
                      (WIN_W // 2, y + 40), (190, 205, 225), anchor="midtop")
        self.footer("Échap : quitter le salon")


def message_screen(screen, clock, title, lines, color=WHITE):
    """Petit écran d'information bloquant (connexion perdue, erreur…)."""
    sc = Screen(screen, clock, title)
    while True:
        sc.tick()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or ev.type == pygame.KEYDOWN or ev.type == pygame.MOUSEBUTTONDOWN:
                return
        sc.backdrop()
        for i, line in enumerate(lines):
            blit_text(screen, sc.font, line, (WIN_W // 2, 260 + i * 30), color, anchor="center")
        sc.footer("Appuyez sur une touche pour continuer")
        pygame.display.flip()


# ============================================================
# Boucles de jeu
# ============================================================
def map_message(game, settings):
    return {"t": "map", "seed": game.map_seed, "settings": settings,
            "worms": [[w.team, w.name, int(w.is_bot)] for w in game.worms]}


def apply_worm_defs(game, defs):
    for w, d in zip(game.worms, defs):
        w.team, w.name, w.is_bot = int(d[0]), str(d[1]), bool(d[2])


def run_local(screen, clock, settings):
    game = Game(screen, settings)
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 30)
        game.handle_events()
        game.update(dt)
        game.draw()
        pygame.display.flip()
    return game.back_to_menu


def run_host(screen, clock, settings, server):
    remote = {p["team"] for p in server.players.values() if p["team"] is not None}
    all_teams = set(range(len(TEAMS)))
    game = Game(screen, settings, record_fx=True, force_human=remote, local_teams=all_teams - remote)
    server.state = "en jeu"
    sent_seed = None
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 30)
        if game.map_seed != sent_seed:
            sent_seed = game.map_seed
            server.broadcast(map_message(game, settings))
        game.handle_events()

        server.tick_beacon(dt)
        for pid, msg in server.poll():
            t = msg.get("t")
            if t == "hello":
                p = server.players.get(pid)
                if p is None:
                    continue
                p["name"] = str(msg.get("name", "Joueur"))[:18] or "Joueur"
                p["team"] = None                      # partie commencée : spectateur
                server.send(pid, {"t": "welcome", "team": None, "name": p["name"]})
                server.send(pid, map_message(game, settings))
                game.net_msg = f"{p['name']} regarde la partie"
            elif t == "in":
                p = server.players.get(pid)
                team = p["team"] if p else None
                if team is None:
                    continue
                inp = game.inputs.setdefault(team, new_input())
                st = msg.get("s") or [0, 0, 0, 0]
                try:
                    inp["move"], inp["aim"] = int(st[0]), int(st[1])
                    inp["slow"], inp["wheel"] = bool(st[2]), bool(st[3])
                except (TypeError, ValueError, IndexError):
                    continue
                for a in (msg.get("k") or [])[:16]:
                    if isinstance(a, list) and a and isinstance(a[0], str):
                        inp["acts"].append(a)
        for p in server.dropped:
            team = p["team"]
            if team is not None:
                for w in game.worms:
                    if w.team == team:
                        w.is_bot = True
                game.force_human.discard(team)
                game.inputs[team] = new_input()
                game.net_msg = f"{p['name']} s'est déconnecté — l'équipe {TEAMS[team][0]} passe à l'IA"
            else:
                game.net_msg = f"{p['name']} a quitté"
        server.dropped.clear()

        game.update(dt)
        if game.net_fx:
            server.broadcast({"t": "fx", "e": game.net_fx})
            game.net_fx = []
        server.broadcast(game.snapshot())
        game.draw()
        pygame.display.flip()
    server.broadcast({"t": "wait"} if game.back_to_menu else {"t": "end"})
    server.state = "lobby"
    return game.back_to_menu


def run_client(screen, clock, client, start, team, name):
    settings = dict(BASE_SETTINGS)
    settings.update(start.get("settings") or {})
    local = {team} if team is not None else set()
    game = Game(screen, settings, is_client=True, seed=start["seed"],
                local_teams=local, force_human=local)
    apply_worm_defs(game, start.get("worms") or [])
    game.net_msg = (f"Vous jouez l'équipe {TEAMS[team][0]}" if team is not None
                    else "Mode spectateur")
    last, keep, lost, result = None, 0.0, "", "quit"
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 30)
        game.handle_events()
        if team is not None:
            inp = game.inputs.setdefault(team, new_input())
            acts, inp["acts"] = inp["acts"], []
            state = [inp["move"], inp["aim"], int(inp["slow"]), int(inp["wheel"])]
            keep -= dt
            if acts or state != last or keep <= 0:
                client.send({"t": "in", "s": state, "k": acts})
                last, keep = state, 0.25
        for msg in client.poll():
            t = msg.get("t")
            if t == "s":
                game.apply_snapshot(msg)
            elif t == "fx":
                game.play_fx(msg.get("e") or [])
            elif t == "map":
                game.reset(msg.get("seed"))
                apply_worm_defs(game, msg.get("worms") or [])
                game.net_msg = "Nouvelle partie lancée par l'hôte"
            elif t == "wait":
                game.running = False
                result = "wait"
                break
            elif t == "end":
                lost = "L'hôte a quitté la partie."
                break
        if lost or not client.alive:
            lost = lost or ("Connexion perdue : " + (client.error or "hôte injoignable"))
            result = "end"
            break
        game.update(dt)
        game.draw()
        pygame.display.flip()
    if result != "wait":
        client.close()
    if lost:
        message_screen(screen, clock, "PARTIE TERMINÉE", [lost], (255, 180, 140))
    return result


# ============================================================
# Main
# ============================================================
def player_name():
    try:
        return (socket.gethostname() or "Joueur").split(".")[0][:18]
    except OSError:
        return "Joueur"


def cli_mode(argv):
    """Mode demandé en ligne de commande : (mode, adresse)."""
    args = [a for a in argv[1:] if a]
    mode, ip = None, ""
    for i, a in enumerate(args):
        bas = a.lower()
        if bas in ("--local", "--solo"):
            mode = "local"
        elif bas == "--host":
            mode = "host"
        elif bas == "--join":
            mode = "join"
            if i + 1 < len(args) and not args[i + 1].startswith("-"):
                ip = args[i + 1]
    return mode, ip


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Worms Ultimate")
    clock = pygame.time.Clock()
    settings = dict(BASE_SETTINGS)
    name = player_name()
    direct, last_ip = cli_mode(sys.argv)
    while True:
        mode = direct or TitleScreen(screen, clock).run()
        direct = None                   # la ligne de commande ne vaut qu'au lancement
        if mode == "quit":
            break

        if mode == "local":
            menu = Menu(screen, clock, settings)
            if not menu.run():
                continue
            settings = dict(menu.st)
            while run_local(screen, clock, settings):
                menu = Menu(screen, clock, settings)
                if not menu.run():
                    break
                settings = dict(menu.st)

        elif mode == "host":
            menu = Menu(screen, clock, settings)
            if not menu.run():
                continue
            settings = dict(menu.st)
            try:
                server = NetServer(f"{name} — Worms LAN")
            except OSError as e:
                message_screen(screen, clock, "HÉBERGEMENT IMPOSSIBLE",
                               [f"Le port {NET_PORT} n'a pas pu être ouvert :", str(e),
                                "Une autre partie tourne peut-être déjà sur cette machine."],
                               (255, 170, 140))
                continue
            try:
                while True:
                    lobby = HostLobby(screen, clock, settings, server)
                    choice = lobby.run()
                    if choice != "start":
                        break
                    if not run_host(screen, clock, settings, server):
                        break
                    menu = Menu(screen, clock, settings)
                    if not menu.run():
                        break
                    settings = dict(menu.st)
            finally:
                server.close()

        elif mode == "join":
            ecran = JoinScreen(screen, clock, last_ip)
            client = ecran.connect(last_ip) if last_ip else None   # --join IP : direct
            addr = last_ip if client is not None else ""
            if client is None:
                client, addr = ecran.run()
            if client is None:
                continue
            last_ip = addr
            greet, team = True, None
            while True:
                lobby = ClientLobby(screen, clock, client, name, greet=greet, team=team)
                start = lobby.run()
                if start is None:
                    client.close()
                    break
                greet, team = False, lobby.team
                if run_client(screen, clock, client, start, lobby.team, name) != "wait":
                    break
    pygame.quit()


if __name__ == "__main__":
    main()
