#!/usr/bin/env python3
"""
Chat de bureau animé — Windows & Linux (PySide6)

  python minou.py            -> toujours au-dessus des fenêtres
  python minou.py --dessous  -> reste en dessous (sur le bureau)

Interactions :
  clic gauche   : caresser (il ronronne… mais trop de caresses d'un coup et il te mordille)
  double-clic   : lui parler
  glisser       : le porter / le déplacer (il retombe sur ses pattes)
  clic droit    : menu (état, parler, nourrir, jouer à la pelote, dodo, nom, quitter)
  souris rapide : il la chasse (s'il a de l'énergie)

Jeu de la pelote (clic droit -> Jouer à la pelote) :
  la pelote se colle à ton pointeur ; souris immobile = il se met à l'affût en remuant
  le derrière, souris qui bouge = il court derrière et bondit, clic = tu la lances.
  Il la rattrape, la garde parfois un peu pour la mordiller, puis te la rapporte.
  Clic sur une pelote qui roule = tu la reprends. Clic droit sur le chat pour arrêter.

Si tu ne touches plus à rien (souris et clavier), il vient s'asseoir sous ton pointeur
et te fixe, puis miaule, puis finit par te tourner le dos et aller dormir.

Il se promène sur tous tes écrans, fait sa toilette, a faim, dort beaucoup (c'est un chat),
et se souvient de son nom, de sa faim et de son énergie entre deux lancements.

Lance Rex.py en même temps : le chat et le chien se voient et vivent ensemble
(reniflages, courses-poursuites, gros dos, siestes l'un contre l'autre…).
"""
import sys, os, re, json, math, time, random, signal, threading
import importlib, importlib.util, unicodedata, ctypes, ctypes.util
from collections import deque
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QRect, QObject, Signal
from PySide6.QtGui import (QPainter, QColor, QCursor, QPen, QFont, QPainterPath,
                           QFontMetrics, QKeySequence, QShortcut, QPolygonF,
                           QRadialGradient)
from PySide6.QtWidgets import (QApplication, QWidget, QMenu, QInputDialog,
                               QLineEdit, QHBoxLayout)

# ============================================================ RÉGLAGES
# Cerveau pour la parole :
#   "hors_ligne" : réponses intégrées, sans IA ni installation (par défaut)
#   "ollama"     : modèle local gratuit (https://ollama.com, puis `ollama pull llama3.2`)
#   "claude"     : API Claude (pip install anthropic, puis `ant auth login` ou ANTHROPIC_API_KEY)
#   "auto"       : essaie Claude, puis Ollama, puis le mode hors ligne
CERVEAU = os.environ.get("CHAT_CERVEAU", "hors_ligne")
CLAUDE_MODELE = "claude-opus-5-5"     # "claude-haiku-5-5" coûte environ 40× moins cher
OLLAMA_MODELE = "llama3.2"
OLLAMA_URL = "http://localhost:11434/api/chat"
SAUVEGARDE = Path.home() / ".chat_compagnon.json"

# Attention : secondes sans toucher souris/clavier avant qu'il réagisse
ATTENTION_APRES = 90      # il vient s'asseoir sous ta souris et te fixe
MIAULE_APRES = 180        # il miaule pour te faire réagir
ABANDON_APRES = 420       # il te tourne le dos et va dormir
JEU_ENNUI = 45            # jeu de la pelote : souris immobile trop longtemps -> fin du jeu
TROP_DE_CARESSES = 7      # caresses en moins de 8 s avant qu'il te mordille

W, H = 240, 180
BOUCHE_X = 74             # distance entre le centre du chat et sa gueule
VITESSE_COURSE = 1.5      # multiplie la vitesse quand il court (1 = vitesse d'origine)
TICK = 0.03   # secondes par pas de logique (le comportement du chat)
IMAGE_MS = 15  # millisecondes par image affichée (~60 images/s, deux images par pas de logique)

PELAGE   = QColor("#e8a25a")   # chat roux tigré
OMBRE    = QColor("#c27b38")
RAYURE   = QColor("#a95d22")
VENTRE   = QColor("#fbe6c8")
OREILLE  = QColor("#f4a3b4")   # intérieur des oreilles
TRUFFE   = QColor("#ee7f98")
YEUX     = QColor("#a8cf3a")
COLLIER  = QColor("#2f6fdc")
GRELOT   = QColor("#f5c542")
CONTOUR  = QColor("#5a3415")
LANGUE   = QColor("#ff7b9c")
MOUSTACHE = QColor(80, 50, 30, 170)

# comportements spontanés : (poids, durée min, durée max) en ticks de 30 ms
COMPORTEMENTS = {
    "assis":    (26, 120, 350),
    "debout":   (10,  60, 150),
    "marche":   (20,  80, 250),
    "renifle":  (8,   60, 140),
    "toilette": (14,  90, 220),
    "miaule":   (4,   30,  60),
    "dort":     (16, 500, 1200),   # c'est un chat : il dort beaucoup
    "explore":  (6, 9999, 9999),   # part visiter un autre écran
    "reclame":  (0,  120, 250),    # réclame à manger (poids calculé selon la faim)
}

# dépense par minute : (faim, énergie)  — faim 0 = repu, 100 = affamé
DEPENSE = {
    "dort": (0.3, +25), "marche": (0.8, -1.0), "explore": (0.8, -1.0),
    "chasse": (2.0, -5.0), "rapporte": (2.0, -5.0), "content": (0.8, -1.0),
    "miaule": (0.8, -1.5), "mange": (0.0, -0.2), "porte": (0.0, 0.0),
    "poursuit": (2.0, -5.0), "cherche": (2.0, -5.0), "observe": (0.6, -0.8),
    "attention": (0.8, -1.0), "toilette": (0.5, -0.2), "garde": (0.6, -0.5),
    "fuit": (2.0, -5.0), "gros_dos": (0.6, -1.0),
}
DEPENSE_DEFAUT = (0.6, -0.4)

# queue : (vitesse, amplitude) — un chat content garde la queue haute et calme,
# un chat qui chasse la fouette
QUEUE = {
    "content": (0.25, 0.12), "chasse": (0.7, 0.35), "rapporte": (0.4, 0.2),
    "mange": (0.2, 0.1), "miaule": (0.3, 0.15), "ecoute": (0.25, 0.15),
    "reclame": (0.3, 0.15), "assis": (0.12, 0.12), "debout": (0.15, 0.15),
    "marche": (0.18, 0.12), "explore": (0.18, 0.12), "renifle": (0.2, 0.15),
    "toilette": (0.1, 0.08), "garde": (0.5, 0.25),
    "dort": (0.02, 0.04), "porte": (0.6, 0.3),
    "observe": (0.9, 0.3), "poursuit": (0.6, 0.3), "cherche": (0.6, 0.3),
    "attention": (0.2, 0.12), "attend": (0.15, 0.15), "etire": (0.2, 0.15),
    "gros_dos": (0.05, 0.03), "fuit": (0.6, 0.3), "rejoint": (0.18, 0.12), "va_voir": (0.2, 0.12),
}
ASSIS = ("assis", "toilette", "ecoute", "reclame", "attend", "garde")

# Poses clés (coordonnées depuis le sol, sous le centre du chat, regard vers la droite).
# Le dessin mélange ces poses selon des poids qui évoluent doucement : transitions fluides.
#   corps_* : ellipse du corps (centre, taille, rotation) ; cuisse_* : cuisse (assis/couché)
#   av/av2 : pattes avant proche/éloignée ; ar/ar2 : pattes arrière (x, y = épaule/hanche, l = longueur, a = angle ; -90 = vers l'avant)
#   tete_* : point d'attache du cou et inclinaison ; queue_* : base, angle (radians), courbure
POSES = {
    "debout": dict(corps_x=-2, corps_y=-46, corps_w=90, corps_h=31, corps_a=0,
                   cuisse_x=-28, cuisse_y=-46, cuisse_r=0,
                   ar_x=-24, ar_y=-38, ar_l=36, ar_a=0, ar2_x=-31, ar2_y=-38, ar2_l=36, ar2_a=0,
                   av_x=30, av_y=-38, av_l=36, av_a=0, av2_x=23, av2_y=-38, av2_l=36, av2_a=0,
                   tete_x=36, tete_y=-60, tete_a=0,
                   queue_x=-42, queue_y=-52, queue_a=4.45, queue_c=0.4),
    "assis": dict(corps_x=-8, corps_y=-34, corps_w=72, corps_h=38, corps_a=-58,
                  cuisse_x=-18, cuisse_y=-20, cuisse_r=20,
                  ar_x=-14, ar_y=-5, ar_l=22, ar_a=-90, ar2_x=-9, ar2_y=-7, ar2_l=20, ar2_a=-90,
                  av_x=18, av_y=-58, av_l=56, av_a=0, av2_x=11, av2_y=-58, av2_l=56, av2_a=0,
                  tete_x=16, tete_y=-80, tete_a=0,
                  queue_x=-32, queue_y=-6, queue_a=0.0, queue_c=-0.3),
    "couche": dict(corps_x=-2, corps_y=-16, corps_w=88, corps_h=32, corps_a=0,
                   cuisse_x=-28, cuisse_y=-17, cuisse_r=17,
                   ar_x=-26, ar_y=-6, ar_l=18, ar_a=-90, ar2_x=-20, ar2_y=-8, ar2_l=16, ar2_a=-90,
                   av_x=22, av_y=-6, av_l=28, av_a=-90, av2_x=18, av2_y=-8, av2_l=28, av2_a=-90,
                   tete_x=32, tete_y=-28, tete_a=14,
                   queue_x=-42, queue_y=-8, queue_a=3.1, queue_c=0.7),
    "jeu": dict(corps_x=-2, corps_y=-36, corps_w=90, corps_h=30, corps_a=22,    # grand étirement
                cuisse_x=-28, cuisse_y=-50, cuisse_r=0,
                ar_x=-26, ar_y=-50, ar_l=48, ar_a=0, ar2_x=-33, ar2_y=-50, ar2_l=48, ar2_a=0,
                av_x=26, av_y=-12, av_l=34, av_a=-84, av2_x=20, av2_y=-13, av2_l=34, av2_a=-84,
                tete_x=38, tete_y=-26, tete_a=0,
                queue_x=-44, queue_y=-58, queue_a=4.4, queue_c=0.35),
    "affut": dict(corps_x=-4, corps_y=-24, corps_w=90, corps_h=28, corps_a=5,    # à l'affût
                  cuisse_x=-30, cuisse_y=-24, cuisse_r=14,
                  ar_x=-26, ar_y=-20, ar_l=18, ar_a=0, ar2_x=-32, ar2_y=-20, ar2_l=18, ar2_a=0,
                  av_x=28, av_y=-16, av_l=14, av_a=0, av2_x=22, av2_y=-16, av2_l=14, av2_a=0,
                  tete_x=36, tete_y=-30, tete_a=0,
                  queue_x=-46, queue_y=-24, queue_a=3.3, queue_c=0.25),
    "gros_dos": dict(corps_x=-4, corps_y=-64, corps_w=80, corps_h=48, corps_a=-3,  # dos rond, poils hérissés
                     cuisse_x=-28, cuisse_y=-60, cuisse_r=0,
                     ar_x=-26, ar_y=-50, ar_l=48, ar_a=0, ar2_x=-32, ar2_y=-50, ar2_l=48, ar2_a=0,
                     av_x=26, av_y=-50, av_l=48, av_a=0, av2_x=20, av2_y=-50, av2_l=48, av2_a=0,
                     tete_x=32, tete_y=-54, tete_a=0,
                     queue_x=-38, queue_y=-72, queue_a=4.62, queue_c=0.12),
}
POSES_MELANGEES = ("assis", "couche", "jeu", "affut", "gros_dos")
COURSE = ("chasse", "rapporte", "poursuit", "cherche", "fuit")

NOMS_ETATS = {
    "assis": "assis tranquille", "debout": "debout", "marche": "en promenade",
    "explore": "en exploration de ton territoire", "renifle": "en train de renifler",
    "toilette": "en train de faire ta toilette", "miaule": "en train de miauler", "dort": "endormi",
    "chasse": "en chasse après la souris", "rapporte": "en train de rapporter la pelote",
    "content": "en train de ronronner", "mange": "en train de manger",
    "reclame": "en train de réclamer à manger", "ecoute": "en train d'écouter", "porte": "dans les bras",
    "observe": "à l'affût, prêt à bondir sur la pelote", "poursuit": "en train de courir après la pelote",
    "cherche": "en train de chercher la pelote", "attention": "en train de venir te voir",
    "attend": "assis à côté de toi en attendant que tu t'occupes de lui",
    "garde": "en train de mordiller la pelote", "etire": "en train de s'étirer",
    "gros_dos": "en train de faire le gros dos et de feuler sur le chien",
    "fuit": "en train de fuir le chien qui te court après", "rejoint": "en train d'aller dormir contre le chien",
    "va_voir": "en train d'aller te frotter contre le chien",
}

SYSTEME = """Tu es {nom}, un chat qui vit en bas de l'écran d'ordinateur de ton humain.
Ta personnalité : indépendant, un peu hautain mais secrètement très affectueux, curieux, gourmand (le thon !), dormeur professionnel, chasseur redoutable de pointeurs de souris et de pelotes de laine, ennemi juré de l'aspirateur, du bain et des chiens.
Tu réponds en français, comme un chat qui saurait parler : phrases très courtes, ton nonchalant ou faussement blasé, avec parfois « Miaou », « Mrrr » ou une action entre astérisques (*ronronne*, *cligne lentement des yeux*). Tu ramènes tout à ton monde de chat : manger, dormir, les cartons, la chasse, ton territoire, ton humain (que tu considères un peu comme ton serviteur). Les sujets compliqués d'humains t'ennuient vite, et ça se voit.
Chaque message de l'humain commence par une note de contexte entre parenthèses (heure, ventre, énergie, activité) : sers-t'en pour ton humeur (affamé : tu réclames ; fatigué : tu bâilles), sans la recopier.
Réponds en 25 mots maximum, sans markdown ni liste.
Si le contexte mentionne un chien qui partage l'écran avec toi, c'est ton colocataire : tu fais semblant de le mépriser (il bave, il aboie, il te court après), mais au fond tu l'aimes bien et tu dors contre lui.
Termine toujours ta réponse par exactement une action entre crochets, choisie parmi : [content] [miaule] [assis] [renifle] [toilette] [dort] [rien]."""


# ============================================================ ÉCRANS
def geo_ecrans():
    return [s.availableGeometry() for s in QApplication.screens()]


def couvert(x):
    return any(r.left() <= x <= r.right() for r in geo_ecrans())


def ecran_pour(x, y):
    """L'écran sur lequel se trouve (ou va tomber) un objet au point (x, y)."""
    ecr = geo_ecrans()
    cands = [r for r in ecr if r.left() <= x <= r.right()]
    if not cands:
        return min(ecr, key=lambda r: min(abs(r.left() - x), abs(r.right() - x)))
    for r in cands:
        if r.top() <= y <= r.bottom() + 1:
            return r
    dessous = [r for r in cands if r.bottom() > y]
    return min(dessous, key=lambda r: r.bottom()) if dessous else max(cands, key=lambda r: r.bottom())


class Inactivite:
    """Secondes depuis ta dernière action souris OU clavier (Windows et Linux X11).
    Renvoie None si le système ne le permet pas : on se rabat alors sur la souris seule."""

    def __init__(self):
        self.fn = None
        try:
            if sys.platform == "win32":
                self.fn = self._windows()
            elif os.environ.get("DISPLAY"):
                self.fn = self._x11()
        except Exception as e:
            print(f"[inactivité] détection système indisponible ({e}), souris seule", file=sys.stderr)

    def secondes(self):
        if self.fn is None:
            return None
        try:
            return self.fn()
        except Exception:
            self.fn = None
            return None

    @staticmethod
    def _windows():
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        windll = getattr(ctypes, "windll")
        user32, kernel32 = windll.user32, windll.kernel32
        kernel32.GetTickCount.restype = ctypes.c_uint
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)

        def lire():
            if not user32.GetLastInputInfo(ctypes.byref(info)):
                return None
            return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000
        return lire

    @staticmethod
    def _x11():
        class XSSInfo(ctypes.Structure):
            _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int),
                        ("kind", ctypes.c_int), ("til_or_since", ctypes.c_ulong),
                        ("idle", ctypes.c_ulong), ("eventMask", ctypes.c_ulong)]
        n_x11, n_xss = ctypes.util.find_library("X11"), ctypes.util.find_library("Xss")
        if not (n_x11 and n_xss):
            raise OSError("libX11 / libXss introuvables")
        x11, xss = ctypes.CDLL(n_x11), ctypes.CDLL(n_xss)
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(XSSInfo)
        xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XSSInfo)]
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            raise OSError("pas d'affichage X11")
        racine = x11.XDefaultRootWindow(dpy)
        info = xss.XScreenSaverAllocInfo()

        def lire():
            if not xss.XScreenSaverQueryInfo(dpy, racine, info):
                return None
            return info.contents.idle / 1000
        return lire


# ============================================================ VOISIN (chien <-> chat)
DOSSIER_COMPAGNONS = Path.home() / ".compagnons"


class Voisin:
    """Lien avec l'autre compagnon lancé en même temps (le chien et le chat).
    Chacun écrit plusieurs fois par seconde son état (position, activité…) et ses
    derniers « événements » dans un petit fichier, et lit le fichier de l'autre."""

    def __init__(self, espece, autre):
        self.moi = DOSSIER_COMPAGNONS / f"{espece}.json"
        self.lui = DOSSIER_COMPAGNONS / f"{autre}.json"
        self.evts, self.n = [], 0
        self.vu = {}            # dernier événement lu, par processus de l'autre
        self.etat = None        # dernier état lu de l'autre (dict), None s'il n'est pas lancé
        try:
            DOSSIER_COMPAGNONS.mkdir(exist_ok=True)
        except OSError:
            pass

    def envoyer(self, type_, **infos):
        self.n += 1
        self.evts = (self.evts + [dict(n=self.n, type=type_, t=time.time(), **infos)])[-8:]

    def publier(self, **etat):
        d = dict(etat, pid=os.getpid(), t=time.time(), evts=self.evts)
        tmp = self.moi.with_name(f"{self.moi.stem}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.moi)      # écriture atomique : l'autre ne lit jamais un fichier à moitié écrit
        except OSError:
            pass                            # (Windows : fichier en cours de lecture, on réessaiera)

    def lire(self):
        """Met à jour self.etat et renvoie les nouveaux événements de l'autre."""
        try:
            d = json.loads(self.lui.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = None
        if not d or time.time() - d.get("t", 0) > 3:   # pas lancé (ou planté)
            self.etat = None
            return []
        self.etat = d
        evts, pid = d.get("evts", []), d.get("pid")
        dernier = self.vu.get(pid)
        if dernier is None:                 # on vient de le découvrir : on ignore son passé
            nouveaux = [e for e in evts if time.time() - e.get("t", 0) < 1]
        else:
            nouveaux = [e for e in evts if e.get("n", 0) > dernier]
        self.vu[pid] = max([e.get("n", 0) for e in evts] + [dernier or 0])
        return nouveaux

    def quitter(self):
        try:
            self.moi.unlink()
        except OSError:
            pass


# ============================================================ CERVEAU
def extraire_action(texte):
    actions = re.findall(r"\[(\w+)\]", texte)
    propre = re.sub(r"\s*\[\w+\]", "", texte).strip()
    return propre or "Miaou.", (actions[-1].lower() if actions else "rien")


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower())
                   if unicodedata.category(c) != "Mn")


# (mots-clés, réponses possibles) — la première catégorie qui correspond gagne.
# {nom} = le chat, {humain} = toi. Chaque réponse finit par une action entre crochets.
REPONSES = [
    (("mechant", "vilain", "pas bien", "arrete", "tais-toi", "chut", "descends"),
     ["*te tourne le dos* [assis]", "*aplatit les oreilles* … Pff. [toilette]",
      "*te fixe sans cligner, puis fait tomber un stylo du bureau* [assis]"]),
    (("chien", "toutou", "wouf"),
     ["Un CHIEN ?! *fait le gros dos* Pfffff ! [miaule]", "*gonfle la queue* … où ça ?! [miaule]",
      "Les chiens, ça bave. Moi, je suis distingué. [toilette]"]),
    (("oiseau", "pigeon", "mouche", "moineau", "souris", "papillon"),
     ["*claque des dents* kekekeke ! [miaule]", "*oreilles en avant* … une proie ?! [renifle]",
      "*remue le derrière* … je vais l'attraper. [miaule]"]),
    (("veto", "veterinaire", "bain", "douche", "aspirateur", "cage", "caisse de transport"),
     ["*disparaît sous le canapé* [assis]", "L'eau ?! Jamais. JAMAIS. [toilette]",
      "*fait semblant de dormir* … je suis pas là. [dort]"]),
    (("mang", "faim", "croquette", "gamelle", "friandise", "thon", "poisson", "patee",
      "pâtée", "saumon", "miam", "lait"),
     ["Du thon ?! MIAOU ! *se frotte contre tes jambes* [content]",
      "*fixe sa gamelle, puis toi, puis sa gamelle* [miaule]",
      "Ma gamelle est à moitié vide. C'est un drame. [miaule]"]),
    (("pelote", "laine", "jouer", "joue", "laser", "plume", "ficelle"),
     ["*remue le derrière* … prêt à bondir ! [content]", "La pelote ! *pattes en l'air* [content]",
      "Peut-être. Si j'ai envie. … J'ai envie. [content]"]),
    (("carton", "boite", "boîte", "sac"),
     ["Un carton ?! J'entre dedans. Tout de suite. [content]", "*s'assoit dans le carton. Fin.* [assis]"]),
    (("dodo", "dormir", "couche", "sieste", "fatigue"),
     ["@dodo"]),
    (("gentil", "je t'aime", "t'aime", "beau", "belle", "mignon", "bravo", "minou", "chaton"),
     ["*ronronne très fort* Rrrrrr… [content]", "*cligne lentement des yeux* (ça veut dire je t'aime) [content]",
      "Je sais. Je suis magnifique. [toilette]", "*se frotte la tête contre ton écran*, {humain}. [content]"]),
    (("caresse", "calin", "câlin", "gratouille"),
     ["*tend la tête* Là. Derrière l'oreille. [content]", "Trois caresses. Pas une de plus. [assis]",
      "*se roule sur le dos* … c'est un piège. [content]"]),
    (("assis",), ["Je m'assois quand JE veux. … *s'assoit* [assis]"]),
    (("miaou", "miaule", "parle", "mrr"), ["Miaou ! [miaule]", "Mrrraou ? [miaule]", "Miaaaaou. [miaule]"]),
    (("patte", "donne"), ["*te regarde* … Je ne suis pas un chien. [assis]"]),
    (("ca va", "comment vas", "tu vas bien", "la forme"), ["@forme"]),
    (("comment tu t'appelles", "ton nom", "qui es-tu", "t'es qui", "tu es qui"),
     ["Moi c'est {nom}. Retiens-le, humain. [assis]", "{nom}. Mais tu peux dire « Majesté ». [content]"]),
    (("quelle heure", "l'heure"),
     ["L'heure de ma gamelle. Comme toujours. [miaule]",
      "Quatre heures du matin : l'heure idéale pour courir partout. [rien]"]),
    (("clavier", "travail", "bosse", "ordinateur", "ordi"),
     ["*s'allonge sur ton clavier* Voilà. Fini, le travail. [dort]", "Ton clavier est tout chaud. Il est à moi. [assis]"]),
    (("salut", "bonjour", "coucou", "hello", "yo", "bonsoir", "hey"), ["@salut"]),
    (("au revoir", "bye", "a plus", "bonne nuit", "a demain"),
     ["*fait semblant de s'en ficher* … reviens vite. [assis]",
      "*s'assoit sur ton clavier pour t'empêcher de partir* [assis]"]),
]


class CerveauHorsLigne:
    def __init__(self):
        self.humain = ""
        self.voisin = None      # nom du chien, s'il est lancé

    def repondre(self, texte, nom, faim, energie):
        t = sans_accents(texte)
        humain = self.humain or "humain"
        heure = time.localtime().tm_hour

        m = re.search(r"(?:je m'appelle|mon nom est|moi c'est|je suis)\s+([A-Za-zÀ-ÿ-]+)", texte, re.I)
        if m and m.group(1).lower() not in ("la", "le", "pas", "un", "une", "fatigue", "fatigué"):
            self.humain = m.group(1).capitalize()
            return f"{self.humain}. *renifle ta main* … C'est noté, {self.humain}. [content]"

        if self.voisin and re.search(r"\b(" + re.escape(sans_accents(self.voisin)) + r"|chien|toutou|rex)", t):
            return random.choice([
                "{v} ? Ce gros chien baveux ? … Il est gentil. Un peu. [toilette]",
                "*soupir* {v} a encore aboyé pour rien. [assis]",
                "Ne dis surtout pas à {v} que je l'aime bien. [content]",
                "{v} m'a reniflé. Je dois refaire toute ma toilette. [toilette]"]).format(v=self.voisin)

        for mots, reponses in REPONSES:
            if any(re.search(r"\b" + re.escape(sans_accents(mot)), t) for mot in mots):
                r = random.choice(reponses)
                if r == "@dodo":
                    r = ("*se roule en boule* Rrr… [dort]" if energie < 70
                         else "J'ai dormi il y a dix minutes. … Bon, peut-être. [assis]")
                elif r == "@forme":
                    if faim > 60:
                        r = "Ça irait mieux avec du thon… [miaule]"
                    elif energie < 25:
                        r = "*bâille* … sieste… [rien]"
                    else:
                        r = "Parfaitement bien. Comme toujours. *ronronne* [content]"
                elif r == "@salut":
                    if heure >= 22 or heure < 6:
                        r = "Mrrr… {humain} ! C'est la nuit : l'heure de faire la folle ! [miaule]"
                    else:
                        r = random.choice(["Mrrrou ! {humain} ! *se frotte contre ton écran* [content]",
                                           "Ah, c'est toi, {humain}. … T'as du thon ? [assis]"])
                return r.format(nom=nom, humain=humain)

        if faim > 60:
            return "*te fixe* … La gamelle. Maintenant. [miaule]"
        if energie < 25:
            return "*bâille* Mrrr… [rien]"
        if texte.strip().endswith("?"):
            return random.choice(["*penche la tête* … ça se mange ? [rien]",
                                  "Aucune idée. Je vais faire une sieste dessus. [rien]",
                                  "*cligne des yeux* … non. [rien]"])
        return random.choice(["*cligne des yeux* Miaou ?", "Mrrr. *remue le bout de la queue*",
                              "*t'ignore royalement*", "*bâille*… Tu disais ?",
                              "Mrraou ! … t'as dit thon ?"]) + " [rien]"


class Cerveau(QObject):
    pret = Signal(str, str)   # (texte, action) — reçu dans le fil principal de Qt

    def __init__(self):
        super().__init__()
        self.historique = []
        self.verrou = threading.Lock()
        self.client = None
        self.hors_ligne = CerveauHorsLigne()
        ordre = {"auto": ["claude", "ollama"], "claude": ["claude"],
                 "ollama": ["ollama"]}.get(CERVEAU, [])
        self.ordre = [c for c in ordre
                      if c != "claude" or importlib.util.find_spec("anthropic")]

    def demander(self, texte, contexte, nom, faim, energie):
        threading.Thread(target=self._travail, daemon=True,
                         args=(texte, contexte, nom, faim, energie)).start()

    def _travail(self, texte, contexte, nom, faim, energie):
        with self.verrou:
            hist = self.historique + [{"role": "user", "content": f"{contexte}\n{texte}"}]
            systeme = SYSTEME.format(nom=nom)
            brut = None
            for c in list(self.ordre):
                try:
                    brut = self._claude(systeme, hist) if c == "claude" else self._ollama(systeme, hist)
                    break
                except Exception as e:   # pas de clé, pas de réseau, Ollama absent…
                    print(f"[cerveau] {c} indisponible, on passe au suivant : {e}", file=sys.stderr)
                    self.ordre.remove(c)
            if brut:
                self.historique = (hist + [{"role": "assistant", "content": brut}])[-20:]
            else:
                brut = self.hors_ligne.repondre(texte, nom, faim, energie)
        self.pret.emit(*extraire_action(brut))

    def _claude(self, systeme, hist):
        if self.client is None:
            self.client = importlib.import_module("anthropic").Anthropic()
        r = self.client.beta.messages.create(
            model=CLAUDE_MODELE,
            max_tokens=4000,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",          # si le modèle refuse, un autre prend le relais
            system=systeme,
            messages=hist,
            timeout=60,
        )
        if r.stop_reason == "refusal":
            return "*cligne des yeux* Miaou ? [rien]"
        return "".join(b.text for b in r.content if b.type == "text").strip()

    def _ollama(self, systeme, hist):
        import urllib.request
        corps = json.dumps({"model": OLLAMA_MODELE, "stream": False,
                            "messages": [{"role": "system", "content": systeme}] + hist}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=corps,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as rep:
            return json.load(rep)["message"]["content"].strip()


# ============================================================ BULLE ET SAISIE
class Bulle(QWidget):
    """Bulle de dialogue : fenêtre séparée, transparente aux clics."""

    def __init__(self, dessous):
        super().__init__()
        f = (Qt.FramelessWindowHint | Qt.Tool | Qt.WindowTransparentForInput
             | Qt.WindowDoesNotAcceptFocus)
        f |= Qt.WindowStaysOnBottomHint if dessous else Qt.WindowStaysOnTopHint
        self.setWindowFlags(f)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.police = QFont("Sans", 10, QFont.Bold)
        self.texte = ""

    def afficher(self, texte):
        self.texte = texte
        r = QFontMetrics(self.police).boundingRect(QRect(0, 0, 250, 2000),
                                                   Qt.TextWordWrap | Qt.AlignCenter, texte)
        self.resize(max(50, r.width() + 28), r.height() + 34)
        self.update()
        self.show()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(CONTOUR, 1.5))
        p.setBrush(Qt.white)
        corps = QRectF(2, 2, w - 4, h - 16)
        p.drawRoundedRect(corps, 12, 12)
        p.drawPolygon(QPolygonF([QPointF(w / 2 - 8, h - 15), QPointF(w / 2 + 8, h - 15),
                                 QPointF(w / 2, h - 3)]))
        p.setPen(Qt.NoPen)                       # efface le trait entre bulle et pointe
        p.drawRect(QRectF(w / 2 - 7, h - 17, 14, 3))
        p.setPen(CONTOUR)
        p.setFont(self.police)
        p.drawText(corps.adjusted(10, 6, -10, -6), Qt.TextWordWrap | Qt.AlignCenter, self.texte)


class Saisie(QWidget):
    envoye = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.champ = QLineEdit(self)
        self.champ.setStyleSheet("QLineEdit{border:2px solid #5a3415;border-radius:12px;"
                                 "padding:7px;background:white;color:#222;font-size:13px;}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(self.champ)
        self.resize(320, 46)
        self.champ.returnPressed.connect(self.valider)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.hide)

    def ouvrir(self, x, y, nom):
        self.champ.setPlaceholderText(f"Parle à {nom}…  (Entrée : envoyer, Échap : fermer)")
        self.move(int(x - self.width() / 2), int(y))
        self.show()
        self.raise_()
        self.activateWindow()
        self.champ.setFocus()

    def valider(self):
        t = self.champ.text().strip()
        self.champ.clear()
        self.hide()
        if t:
            self.envoye.emit(t)


class Pelote(QWidget):
    """La pelote de laine : collée au pointeur (mode "curseur"), en vol ("vol"),
    dans la gueule du chat ("gueule") ou rangée ("cachee")."""
    R = 11      # rayon de la pelote
    T = 60      # taille de la fenêtre (zone cliquable autour du pointeur)
    clic = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(self.T, self.T)
        self.mode = "cachee"
        self.bx = self.by = self.vx = self.vy = 0.0
        self.px = self.py = 0.0           # position au pas précédent (affichage fluide)
        self.rot = 0.0
        self.au_sol = False

    def placer(self, x, y):
        self.move(int(x - self.T / 2), int(y - self.T / 2))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.T / 2, self.T / 2)
        R = self.R
        if self.mode == "curseur":    # zone quasi invisible pour attraper le clic
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 2))
            p.drawEllipse(c, self.T / 2 - 1, self.T / 2 - 1)
        p.save()                      # brin de laine qui dépasse (tourne avec la pelote)
        p.translate(c)
        p.rotate(math.degrees(self.rot))
        fil = QPainterPath(QPointF(R * 0.7, R * 0.7))
        fil.cubicTo(QPointF(R * 1.4, R * 1.2), QPointF(R * 1.1, R * 1.9), QPointF(R * 1.9, R * 2.0))
        p.setPen(QPen(QColor("#c2273d"), 2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(fil)
        p.restore()
        g = QRadialGradient(c.x() - 4, c.y() - 4, R * 1.6)
        g.setColorAt(0, QColor("#ff9aa8"))
        g.setColorAt(1, QColor("#c2273d"))
        p.setPen(QPen(QColor("#7a1424"), 1.2))
        p.setBrush(g)
        p.drawEllipse(c, R, R)
        p.save()                      # fils de laine enroulés (tournent quand elle roule)
        p.translate(c)
        p.rotate(math.degrees(self.rot))
        p.setPen(QPen(QColor(255, 220, 225, 200), 1.1))
        p.setBrush(Qt.NoBrush)
        for i in range(3):
            p.drawArc(QRectF(-R * (0.9 - 0.25 * i), -R * 0.95, R * (1.8 - 0.5 * i), R * 1.9), 30 * 16, 120 * 16)
        p.rotate(70)
        for i in range(2):
            p.drawArc(QRectF(-R * 0.6, -R * (0.9 - 0.3 * i), R * 1.2, R * (1.8 - 0.6 * i)), 200 * 16, 140 * 16)
        p.restore()
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.clic.emit()


# ============================================================ LE CHAT
class Chat(QWidget):
    def __init__(self, dessous=False):
        super().__init__()
        flags = Qt.FramelessWindowHint | Qt.Tool
        flags |= Qt.WindowStaysOnBottomHint if dessous else Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(W, H)

        self.bulle = Bulle(dessous)
        self.bulle_t = 0
        self.saisie = Saisie()
        self.saisie.envoye.connect(self.on_message)
        self.cerveau = Cerveau()
        self.cerveau.pret.connect(self.on_reponse)
        self.pelote = Pelote()
        self.pelote.clic.connect(self.clic_pelote)
        self.inactivite = Inactivite()
        self.voisin = Voisin("chat", "chien")
        self.salut_voisin = 0.0                # dernière fois qu'il est allé se frotter au chien
        self.fuite_t = self.bond_t = 0         # ticks depuis le début de sa fuite / restants du bond
        self.a_bondi = False                   # a déjà sauté par-dessus le chien pendant cette fuite

        # besoins & mémoire
        self.nom, self.faim, self.energie, self.caresses = "Minou", 20.0, 80.0, 0
        absent_h = self.charger()

        ecr = QApplication.primaryScreen().availableGeometry()
        self.fx, self.fy = float(ecr.center().x() - W / 2), float(ecr.bottom() - H + 1)
        self.vy = 0.0
        self.dir = 1
        self.t = 0
        self.pas = 0.0
        self.etat, self.duree = "assis", 100
        self.coeurs = []
        self.en_gueule = False            # la pelote est dans sa gueule
        self.garde_t = 0                  # ticks pendant lesquels il garde la pelote pour lui
        self.cible_x = 0.0
        self.drag = None
        self.bouge = False
        self.souris = QCursor.pos()
        self.hist = deque(maxlen=5)      # dernières positions du pointeur (vitesse du lancer)
        self.recentes = deque()          # heures des dernières caresses
        self.immobile = 0                # ticks depuis que la souris ne bouge plus
        self.idle_souris = 0.0
        self.attention = 0               # 0 rien, 1 réclame, 2 miaule, 3 a abandonné
        self.jeu = False
        self.regard = 0.0                # angle de la tête vers ce qu'il fixe
        self.cherche_t = 0
        self.move(int(self.fx), int(self.fy))

        # état de l'animation
        self.ta = 0.0                     # temps d'animation (avance de 0,5 par image)
        self.image_n = 0
        self.ax, self.ay = self.fx, self.fy               # position affichée (interpolée)
        self.prev_x, self.prev_y = self.fx, self.fy
        self.poids = {"assis": 1.0, "couche": 0.0, "jeu": 0.0, "affut": 0.0, "gros_dos": 0.0,
                      "mange": 0.0, "toilette": 0.0}
        self.face = float(self.dir)
        self.tete_a = 0.0
        self.pas_aff = 0.0
        self.oreille, self.oreille_v = 0.0, 0.0
        self.queue_phase, self.queue_amp = 0.0, 0.12
        self.allure = self.galop = self.air = self.accroupi = self.ecrase = 0.0
        self.prep, self.saut_v = 0, 0.0
        self.vx_prec = 0.0
        self.vy_vu = 0.0
        self.cligne, self.cligne_dans = 0, random.randint(60, 200)
        self.poussiere = []

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.image)
        self.timer.start(IMAGE_MS)
        self.timer_sauve = QTimer(self)
        self.timer_sauve.timeout.connect(self.sauver)
        self.timer_sauve.start(60_000)

        if absent_h is None:
            QTimer.singleShot(800, lambda: self.dire(f"Miaou. Je m'appelle {self.nom}."))
        elif absent_h > 0.5:
            QTimer.singleShot(800, self.retrouvailles)

    # ------------------------------------------------------------ mémoire
    def charger(self):
        try:
            d = json.loads(SAUVEGARDE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        self.nom = d.get("nom", self.nom)
        self.caresses = d.get("caresses", 0)
        self.cerveau.hors_ligne.humain = d.get("humain", "")
        h = max(0.0, (time.time() - d.get("derniere", time.time())) / 3600)
        self.faim = min(100.0, d.get("faim", 20) + 36 * h)       # a eu faim pendant ton absence
        self.energie = min(100.0, d.get("energie", 80) + 60 * h)  # … et a fait (beaucoup) la sieste
        return h

    def sauver(self):
        d = {"nom": self.nom, "faim": round(self.faim, 1), "energie": round(self.energie, 1),
             "caresses": self.caresses, "humain": self.cerveau.hors_ligne.humain,
             "derniere": time.time()}
        try:
            SAUVEGARDE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            print(f"Sauvegarde impossible : {e}", file=sys.stderr)

    def retrouvailles(self):
        self.changer("content", 120)
        for _ in range(3):
            self.coeur()
        self.dire("*fait semblant de ne pas t'avoir vu* … Bon. MRRRAOU ! *se frotte*")

    # ------------------------------------------------------------ outils
    def ecran_sous(self):
        """L'écran sur lequel le chat se tient (ou va tomber)."""
        return ecran_pour(self.fx + W / 2, self.fy + H - 1)

    def au_sol(self):
        return self.vy == 0 and self.fy >= self.sol() - 0.5

    def tete_pivot(self):
        P, _ = self.pose()
        return self.fx + W / 2 + self.dir * P["tete_x"], self.fy + H - 4 + P["tete_y"]

    def bouche(self):
        """Position (écran) de la gueule, selon l'inclinaison de la tête."""
        px, py = self.tete_pivot()
        a = math.radians(self.regard)
        return (px + self.dir * (38 * math.cos(a) + 6 * math.sin(a)),
                py + 38 * math.sin(a) - 6 * math.cos(a))

    def calc_regard(self, tx, ty):
        """Tourne doucement la tête vers le point (tx, ty)."""
        px, py = self.tete_pivot()
        cible = math.degrees(math.atan2(ty - py, max(abs(tx - px), 25)))
        cible = max(-50.0, min(40.0, cible))
        self.regard += (cible - self.regard) * 0.25

    def sol(self):
        return self.ecran_sous().bottom() - H + 1

    def avancer(self, dx):
        """Déplace le chat ; refuse s'il sortirait de tous les écrans."""
        cx = self.fx + dx + W / 2
        if couvert(cx - 45) and couvert(cx + 45):
            self.fx += dx
            return True
        return False

    def courir_vers(self, x, v):
        """Renvoie True une fois arrivé (ou bloqué par un bord)."""
        d = x - self.fx
        if abs(d) <= v:
            return self.avancer(d) or True
        self.dir = 1 if d > 0 else -1
        self.pas += 0.07 * v
        return not self.avancer(self.dir * v)

    def changer(self, etat, duree=None):
        self.etat = etat
        if duree is None:
            _, a, b = COMPORTEMENTS.get(etat, (0, 60, 120))
            duree = random.randint(a, b)
            if etat == "dort" and self.energie < 60:   # dort jusqu'à être bien reposé
                duree = max(duree, int((98 - self.energie) / 25 * 60 / TICK))
        self.duree = duree
        if etat == "marche":
            self.dir = random.choice([-1, 1])
        elif etat == "explore":
            ici = self.ecran_sous()
            autres = [r for r in geo_ecrans() if r != ici] or [ici]
            r = random.choice(autres)
            self.cible_x = random.uniform(r.left() + 60, r.right() - 60) - W / 2

    def suivant(self):
        if self.energie < 10:
            self.changer("dort")
            self.dire("*se roule en boule, épuisé*")
            return
        poids = {e: v[0] for e, v in COMPORTEMENTS.items()}
        if len(QApplication.screens()) < 2:
            poids["explore"] = 0
        if self.energie < 30:
            poids["dort"] *= 6
            poids["marche"] //= 3
            poids["miaule"] //= 2
            poids["explore"] = 0
        if self.faim > 60:
            poids["reclame"] = int(25 + (self.faim - 60))
        etats = list(poids)
        self.changer(random.choices(etats, [poids[e] for e in etats])[0])

    def dire(self, texte, duree=None):
        self.bulle_t = duree or min(600, 60 + len(texte) * 3)
        self.bulle.afficher(texte)
        self.placer_bulle()

    def placer_bulle(self):
        r = self.ecran_sous()
        bw, bh = self.bulle.width(), self.bulle.height()
        x = self.ax + W / 2 + self.dir * 30 - bw / 2
        y = self.ay + H - 125 - bh
        x = max(r.left(), min(r.right() - bw, x))
        self.bulle.move(int(x), int(max(r.top(), y)))

    def coeur(self):
        self.coeurs.append([W / 2 + random.uniform(-25, 25), H - 100.0, 40])

    def triste(self):
        return self.faim > 85 or self.energie < 15

    # ------------------------------------------------------------ actions
    def caresser(self):
        self.caresses += 1
        maintenant = time.time()
        self.recentes.append(maintenant)
        while self.recentes and maintenant - self.recentes[0] > 8:
            self.recentes.popleft()
        if self.jeu:                     # pendant le jeu : juste des cœurs
            for _ in range(2):
                self.coeur()
            return
        if self.etat == "dort":
            if random.random() < 0.5:    # un chat qui dort ne se réveille pas forcément…
                self.dire("*ouvre un œil* … mrrr.", 40)
            else:
                self.changer("debout", 50)
                self.dire("?", 30)
            return
        if len(self.recentes) >= TROP_DE_CARESSES:   # trop, c'est trop
            self.recentes.clear()
            self.en_gueule = False
            self.changer("marche", 120)
            self.dire(random.choice(["*te mordille la main* Ça suffit.",
                                     "*coup de patte* … Assez.",
                                     "*queue qui fouette* Bon, j'y vais."]), 60)
            return
        self.en_gueule = False
        self.changer("content", 120)
        for _ in range(2):
            self.coeur()
        if self.bulle_t == 0 or random.random() < 0.4:
            self.dire(random.choice(["*ronronne*", "Rrrrrr…", "*se frotte contre ta main*",
                                     "*cligne lentement des yeux*"]), 45)

    def nourrir(self):
        self.arreter_jeu()
        self.en_gueule = False
        self.changer("mange", max(120, int(self.faim / 0.5) + 40))
        self.dire("Miaou !! Enfin !" if self.faim > 40 else "*renifle la gamelle avec dédain*", 50)

    def jouer(self):
        if self.energie < 15:
            self.dire("*bâille* … plus tard. Peut-être.")
            return
        self.attention = 0
        self.jeu = True
        self.reprendre_pelote()
        self.dire("La pelote !! *pupilles énormes*", 40)

    def arreter_jeu(self, texte=None):
        if not self.jeu:
            return
        self.jeu = False
        self.en_gueule = False
        b = self.pelote
        b.mode = "cachee"
        b.unsetCursor()
        b.hide()
        self.changer("assis")
        if texte:
            self.dire(texte)

    def reprendre_pelote(self):
        """La pelote revient se coller au pointeur."""
        b = self.pelote
        self.en_gueule = False
        self.garde_t = 0
        b.mode = "curseur"
        c = QCursor.pos()
        b.placer(c.x(), c.y())
        b.setCursor(Qt.BlankCursor)      # la pelote remplace le pointeur
        b.show()
        b.raise_()
        b.update()
        self.etat = "observe"
        self.immobile = 8

    def clic_pelote(self):
        b = self.pelote
        if b.mode == "curseur":
            self.lancer_pelote()
        elif b.mode == "vol":            # clic sur la pelote qui roule : on la reprend
            self.reprendre_pelote()

    def lancer_pelote(self):
        b = self.pelote
        c = QCursor.pos()
        pts = list(self.hist) or [c]
        n = max(1, len(pts) - 1)
        vx, vy = (pts[-1].x() - pts[0].x()) / n, (pts[-1].y() - pts[0].y()) / n
        if math.hypot(vx, vy) < 3:      # pointeur immobile : lancer vers le côté le plus dégagé
            ecr = geo_ecrans()
            gauche, droite = min(r.left() for r in ecr), max(r.right() for r in ecr)
            cote = 1 if c.x() - gauche < droite - c.x() else -1
            vx, vy = 16.0 * cote, -16.0
        else:                            # sinon, dans le sens du mouvement de la souris
            vx = max(-38.0, min(38.0, vx * 1.4))
            vy = max(-38.0, min(20.0, vy * 1.4 - 6))
        b.bx, b.by, b.vx, b.vy = float(c.x()), float(c.y()), vx, vy
        b.px, b.py = b.bx, b.by
        b.au_sol = False
        b.mode = "vol"
        b.unsetCursor()
        self.cherche_t = 0
        self.dire("!", 20)

    def physique_pelote(self):
        b, R = self.pelote, Pelote.R
        b.px, b.py = b.bx, b.by
        b.vy += 1.0
        nx = b.bx + b.vx
        if couvert(nx - R) and couvert(nx + R):
            b.bx = nx
        else:                                            # rebond sur le bord des écrans
            b.vx = -b.vx * 0.6
        b.by += b.vy
        r = ecran_pour(b.bx, b.by)
        if b.by - R < r.top() and b.vy < 0:              # plafond
            b.by = r.top() + R
            b.vy = -b.vy * 0.5
        plancher = r.bottom() - R + 1
        if b.by >= plancher:                             # sol : la laine rebondit peu, puis roule
            b.by = plancher
            if b.vy > 3:
                b.vy = -b.vy * 0.4
                b.vx *= 0.8
            else:
                b.vy = 0.0
                b.vx *= 0.92
        b.au_sol = b.vy == 0 and b.by >= plancher
        if b.au_sol and abs(b.vx) < 0.2:
            b.vx = 0.0
        b.rot += b.vx / R
        b.update()

    def basculer_sommeil(self):
        self.arreter_jeu()
        self.changer("debout", 50) if self.etat == "dort" else self.changer("dort")

    def renommer(self):
        nom, ok = QInputDialog.getText(None, "Nom du chat", "Comment s'appelle ton chat ?",
                                       text=self.nom)
        if ok and nom.strip():
            self.nom = nom.strip()
            self.sauver()
            self.dire(f"{self.nom} ? … Mrrr. Ça me va.")

    def parler(self):
        r = self.ecran_sous()
        y = self.fy + H - 140 - self.saisie.height()
        x = max(r.left() + 160, min(r.right() - 160, self.fx + W / 2))
        self.saisie.ouvrir(x, max(r.top(), y), self.nom)

    def on_message(self, texte):
        self.arreter_jeu()
        if self.etat in ("dort", "porte", "rapporte", "chasse"):
            self.en_gueule = False
        self.changer("ecoute", int(90 / TICK))    # attend la réponse (90 s maximum)
        self.dire("…", 9999)
        contexte = (f"(Contexte : il est {time.strftime('%H:%M')}, ton ventre est rempli à "
                    f"{100 - self.faim:.0f} %, ton énergie est à {self.energie:.0f} %, "
                    f"tu étais {NOMS_ETATS.get(self.etat, self.etat)}.)")
        v = self.voisin.etat
        if v:
            contexte = contexte[:-2] + (f", et {v['nom']}, le chien qui partage l'écran avec toi, "
                                        f"est {v['desc']}.)")
        self.cerveau.demander(texte, contexte, self.nom, self.faim, self.energie)

    def on_reponse(self, texte, action):
        self.dire(texte)
        if action == "content":
            self.changer("content", 90)
            self.coeur()
        elif action == "miaule":
            self.changer("miaule", 45)
        elif action == "dort" and self.energie < 75:
            self.changer("dort")
        elif action in ("renifle", "toilette"):
            self.changer(action)
        else:
            self.changer("assis", 150)

    # ------------------------------------------------------------ le voisin (le chien)
    def echanger_voisin(self):
        """Publie l'état du chat, lit celui du chien et réagit à ce qu'il fait."""
        self.voisin.publier(espece="chat", nom=self.nom, x=self.fx + W / 2, sol=self.sol() + H,
                            etat=self.etat, desc=NOMS_ETATS.get(self.etat, self.etat),
                            dir=self.dir, energie=self.energie, jeu=self.jeu)
        avant = self.voisin.etat
        evts = self.voisin.lire()
        v = self.voisin.etat
        self.cerveau.hors_ligne.voisin = v["nom"] if v else None
        for evt in evts:
            self.evt_voisin(evt.get("type"), v)
        if v and avant and v["etat"] != avant["etat"]:
            self.voisin_change(v["etat"], v)

    def dist_voisin(self, v):
        """Distance horizontale jusqu'au chien, ou None s'il n'est pas là ou pas au même niveau."""
        if not v or abs(v["sol"] - (self.sol() + H)) > 40:   # sol de l'écran (même en plein saut)
            return None
        return v["x"] - (self.fx + W / 2)

    def libre(self):
        return (not self.jeu and not self.attention and self.drag is None
                and self.etat in ("assis", "debout", "marche", "renifle", "toilette", "content",
                                  "reclame", "miaule"))

    def feuler(self):
        self.changer("gros_dos", 75)
        self.voisin.envoyer("feule")
        self.dire(random.choice(["PFFFFF !", "*fait le gros dos* KSSSHH !", "*crache* Recule, le chien !"]), 45)

    def evt_voisin(self, type_, v):
        """Le chien nous « dit » quelque chose."""
        d = self.dist_voisin(v)
        if d is None or self.jeu or self.drag is not None or self.etat in ("ecoute", "porte", "mange"):
            return
        nom = v["nom"]
        if type_ == "renifle":                        # le chien vient le renifler
            if self.etat == "dort":
                if random.random() < 0.6:
                    self.dire(f"*ouvre un œil* … {nom}. Va-t'en.", 45)
                else:
                    self.dir = 1 if d > 0 else -1
                    self.feuler()
                return
            self.dir = 1 if d > 0 else -1
            self.salut_voisin = time.time()
            if random.random() < 0.65:
                self.changer("content", 100)
                for _ in range(2):
                    self.coeur()
                self.voisin.envoyer("frotte")
                self.dire(random.choice([f"*se frotte contre {nom}* Mrrr.", f"*donne un coup de tête à {nom}*",
                                         "*ronronne* … tu sens le chien mouillé."]), 50)
            else:
                self.feuler()
        elif type_ == "chasse":                       # le chien lui court après
            if self.etat == "dort" and random.random() < 0.5:
                self.dire("*ne daigne même pas ouvrir un œil*", 50)
                return
            self.changer("fuit", 99999)
            self.fuite_t = self.bond_t = 0
            self.a_bondi = False
            self.dire(random.choice(["!!!", "*file comme une flèche*", "MIAOU ! Pas touche !"]), 30)
            self.sauter(10)

    def voisin_change(self, etat, v):
        """Le chien vient de changer d'activité : le chat réagit (parfois)."""
        d = self.dist_voisin(v)
        nom = v["nom"]
        if etat == "aboie" and d is not None and abs(d) < 700 and not self.jeu:
            if self.etat == "dort":
                if random.random() < 0.35:
                    self.changer("debout", 60)
                    self.dire(f"Mrrr… {nom}. Silence.", 45)
            elif self.libre() and not self.bulle_t and random.random() < 0.6:
                self.dir = 1 if d > 0 else -1
                self.dire(random.choice(["*soupir* … ce chien.", "*oreilles en arrière*",
                                         "Il aboie. Encore. Pour rien."]), 45)
        if not self.libre() or self.bulle_t:
            return
        if etat in ("poursuit", "cherche") and random.random() < 0.3:
            self.dire(random.choice([f"*regarde {nom} courir* … ridicule.", "Courir après une balle. Quelle vulgarité.",
                                     "*fait semblant de ne pas avoir envie de jouer*"]), 50)
        elif etat == "mange" and d is not None and abs(d) < 500 and random.random() < 0.4:
            self.dire(random.choice([f"*juge {nom} qui mange salement*", "Il en met partout…"]), 50)
        elif etat == "penaud" and d is not None and abs(d) < 300:
            self.changer("toilette", 100)
            self.dire("*se recoiffe, très digne*", 40)

    def logique_voisin(self):
        """Renvoie True si le chat est occupé avec le chien."""
        v, e = self.voisin.etat, self.etat
        d = self.dist_voisin(v)
        if e == "fuit":
            if d is None or v["etat"] != "course_chat":
                self.changer("toilette", 120)
                self.dire("*se recoiffe, l'air de rien*", 45)
                return True
            loin = -1 if d > 0 else 1                 # à l'opposé du chien
            if self.bond_t > 0:                       # en plein bond par-dessus le chien
                self.bond_t -= 1
                loin = self.dir
            vitesse = 6.5 * VITESSE_COURSE
            self.dir = loin
            self.pas += 0.07 * vitesse
            self.fuite_t += 1
            bloque = not self.avancer(loin * vitesse)
            if bloque and not self.a_bondi and self.au_sol():   # coincé : il saute par-dessus le chien
                self.a_bondi = True
                self.bond_t = 30
                self.dir = -loin
                self.sauter(17, 3)
                self.dire(f"*bondit par-dessus {v['nom']}* !", 30)
            elif (bloque and self.bond_t == 0) or (self.fuite_t > 40 and self.bond_t == 0 and abs(d) < 60):
                self.dir = -loin                      # coincé pour de bon (ou rattrapé) : gros dos
                self.feuler()
            elif self.au_sol() and random.random() < 0.02:
                self.sauter(13)
            return True
        if e in ("rejoint", "va_voir"):
            if d is None:                             # le chien est parti (ou a changé d'écran)
                self.changer("assis")
                return True
            cote = 1 if d > 0 else -1
            if self.courir_vers(v["x"] - W / 2 - cote * (95 if e == "rejoint" else 110), 1.8):
                self.dir = cote
                if e == "rejoint":
                    self.changer("dort")
                    self.dire(f"*se blottit contre {v['nom']}* … rrr…", 60)
                else:
                    self.changer("content", 100)
                    self.voisin.envoyer("frotte")
                    self.dire(f"*se frotte contre {v['nom']}* Mrrraou.", 50)
                for _ in range(2):
                    self.coeur()
            return True
        if d is None or not self.libre() or random.random() > 0.003:
            return False
        # décisions spontanées (en moyenne toutes les 10 secondes où il est disponible)
        if v["etat"] == "dort" and self.energie < 75:
            self.changer("rejoint", 99999)
        elif (v["etat"] not in ("dort", "porte", "course_chat") and not v["jeu"]
              and time.time() - self.salut_voisin > 200 and random.random() < 0.4):
            self.salut_voisin = time.time()
            self.changer("va_voir", 99999)
        else:
            return False
        return True

    # ------------------------------------------------------------ logique
    def tick(self):
        self.t += 1
        x_avant = self.fx
        cur = QCursor.pos()
        vit = math.hypot(cur.x() - self.souris.x(), cur.y() - self.souris.y())
        self.souris = cur
        self.hist.append(cur)
        self.immobile = self.immobile + 1 if vit < 1.5 else 0
        self.idle_souris = self.idle_souris + TICK if vit < 0.5 else 0.0
        inactif = self.inactivite.secondes()
        if inactif is None:
            inactif = self.idle_souris
        e = self.etat

        # besoins
        df, de = DEPENSE.get(e, DEPENSE_DEFAUT)
        k = TICK / 60
        self.faim = max(0.0, min(100.0, self.faim + df * k))
        self.energie = max(0.0, min(100.0, self.energie + de * k))

        if self.t % 5 == 0:
            self.echanger_voisin()
        if self.pelote.mode == "vol":
            self.physique_pelote()

        if self.drag is None or not self.bouge:
            sol = self.sol()
            if self.prep > 0:                     # fin de l'accroupissement : il bondit
                self.prep -= 1
                if self.prep == 0:
                    self.vy = -self.saut_v
            # gravité ; marche sur un écran plus haut -> on remonte d'un coup
            if self.fy < sol or self.vy < 0:
                self.vy += 1.2
                self.fy = min(sol, self.fy + self.vy)
                if self.fy >= sol:
                    if self.vy > 5:
                        self.atterrissage(self.vy)
                    self.vy = 0
            else:
                self.fy = sol

            if self.jeu:
                self.logique_jeu(cur)
            else:
                self.logique_normale(cur, vit, inactif)

            vx = self.fx - x_avant
            if abs(self.vx_prec) > 5 and abs(vx) < 1 and self.au_sol():
                self.soulever_poussiere(4, devant=True)          # freinage
            elif abs(vx) > 7 and self.au_sol() and random.random() < 0.08:
                self.soulever_poussiere(1)                       # petits nuages en courant
            self.vx_prec = vx
        else:
            self.vx_prec = 0.0

        if self.cligne > 0:
            self.cligne -= 1
        else:
            self.cligne_dans -= 1
            if self.cligne_dans <= 0:                            # clignement (parfois double)
                self.cligne = 4
                self.cligne_dans = 9 if random.random() < 0.2 else random.randint(70, 220)
        if self.bulle_t > 0:
            self.bulle_t -= 1
            if self.bulle_t == 0:
                self.bulle.hide()
        for c in self.coeurs:
            c[1] -= 1.2
            c[2] -= 1
        self.coeurs = [c for c in self.coeurs if c[2] > 0]

    def logique_jeu(self, cur):
        b = self.pelote
        cx = self.fx + W / 2
        if self.energie < 12:
            self.arreter_jeu("*s'allonge* … sieste. Maintenant.")
            self.changer("dort")
            return

        if b.mode == "curseur":
            b.placer(cur.x(), cur.y())
            self.calc_regard(cur.x(), cur.y())
            if self.immobile * TICK > JEU_ENNUI:
                self.arreter_jeu("*bâille* … Bon. J'ai plus envie.")
                return
            d = 1 if cur.x() > cx else -1
            if self.immobile < 8:                    # la souris bouge : il court derrière et bondit
                self.etat = "poursuit"
                self.courir_vers(cur.x() - W / 2 - d * BOUCHE_X, 6.5 * VITESSE_COURSE)
                self.dir = d                             # reste tourné vers la pelote, même en reculant
                mx, my = self.bouche()
                h = my - cur.y()                     # hauteur de la pelote au-dessus de sa gueule
                if self.au_sol() and abs(cur.x() - mx) < 90 and h > 15:
                    if random.random() < (0.14 if h < 300 else 0.06):   # un chat saute très haut
                        self.sauter(min(23.0, math.sqrt(2.4 * (h + 15))), 4)
                if math.hypot(cur.x() - mx, cur.y() - my) < 26 and self.bulle_t == 0:
                    self.dire("*pof !*", 20)
            elif abs(cur.x() - cx) > 300:            # immobile mais loin : il s'approche à pas de loup
                self.etat = "poursuit"
                self.courir_vers(cur.x() - W / 2 - d * 180, 3.0 * VITESSE_COURSE)
            else:                                    # la souris s'arrête : il se met à l'affût
                self.etat = "observe"
                if abs(cur.x() - cx) > 25:
                    self.dir = d
                if self.bulle_t == 0 and random.random() < 0.004:
                    self.dire(random.choice(["*remue le derrière*", "*kekeke*", "*pupilles énormes*",
                                             "*ne quitte pas la pelote des yeux*"]), 45)

        elif b.mode == "vol":                        # la pelote est lancée : il la chasse
            self.etat = "cherche"
            self.cherche_t += 1
            self.calc_regard(b.bx, b.by)
            d = 1 if b.bx > cx else -1
            self.courir_vers(b.bx - W / 2 - d * BOUCHE_X, 7.5 * VITESSE_COURSE)
            self.dir = d                             # reste tourné vers la pelote, même en reculant
            mx, my = self.bouche()
            if (self.au_sol() and abs(b.bx - mx) < 90 and 30 < my - b.by < 300
                    and b.vy > -6 and random.random() < 0.3):
                self.sauter(min(23.0, math.sqrt(2.4 * (my - b.by + 10))), 4)
            if (math.hypot(b.bx - mx, b.by - my) < 34
                    or (b.au_sol and abs(b.bx - mx) < 24 and self.au_sol())):
                b.mode = "gueule"
                b.hide()
                self.en_gueule = True
                if random.random() < 0.4:            # parfois, il la garde un peu pour lui
                    self.garde_t = random.randint(60, 130)
                    self.etat = "garde"
                    self.dire(random.choice(["*mordille la pelote* … elle est à moi.",
                                             "*se couche sur la pelote*", "Mrrr. MA pelote."]), 50)
                else:
                    self.etat = "rapporte"
                    self.dire("*chomp* !", 25)
            elif self.cherche_t * TICK > 20:
                self.dire("*cherche partout* … elle a disparu ?!", 60)
                self.reprendre_pelote()

        elif b.mode == "gueule":
            if self.garde_t > 0:                     # il la mordille dans son coin
                self.garde_t -= 1
                self.etat = "garde"
                self.calc_regard(cur.x(), cur.y())
                return
            self.etat = "rapporte"                   # puis il te la rapporte, l'air de rien
            self.calc_regard(cur.x(), cur.y())
            d = 1 if cur.x() > cx else -1
            if self.courir_vers(cur.x() - W / 2 - d * 110, 4.5 * VITESSE_COURSE):
                self.dir = d
                self.reprendre_pelote()
                self.dire(random.choice(["*lâche la pelote* … Encore.", "Mrraou ! Relance !",
                                         "*la pousse vers toi avec la patte*"]), 50)

    def logique_attention(self, cur, inactif):
        """Renvoie True s'il est occupé à te réclamer de l'attention."""
        e = self.etat
        if self.attention and inactif < 2:           # tu es revenu !
            if self.attention < 3 or e == "dort":
                self.changer("content", 100)
                for _ in range(2):
                    self.coeur()
                self.dire(random.choice(["Ah. Te revoilà. *se frotte quand même*",
                                         "Mrrraou ! On joue ?", "*ronronne fort*"]))
            self.attention = 0
            return True
        if (not self.attention and inactif >= ATTENTION_APRES and self.energie > 15
                and e in ("assis", "debout", "marche", "renifle", "toilette", "miaule",
                          "explore", "content", "chasse", "reclame")):
            self.attention = 1
            self.changer("attention", 99999)
            self.dire("👀 ?", 40)
            e = "attention"
        if self.attention not in (1, 2):
            return False

        if inactif >= ABANDON_APRES:
            self.attention = 3
            self.changer("dort")
            self.dire("*te tourne le dos et se roule en boule* Pff.", 80)
            return True
        if inactif >= MIAULE_APRES:
            self.attention = 2
        humain = self.cerveau.hors_ligne.humain or "humain"
        if e == "attention":                         # il vient sous ton pointeur
            d = 1 if cur.x() > self.fx + W / 2 else -1
            if self.courir_vers(cur.x() - W / 2 - d * 90, 2.6):
                self.dir = d
                self.changer("attend", 99999)
        elif e == "attend":                          # assis, il te fixe… intensément
            self.calc_regard(cur.x(), cur.y())
            if abs(cur.x() - (self.fx + W / 2)) > 200:
                self.changer("attention", 99999)
            elif self.t % 230 == 0:
                if self.attention == 1:
                    self.dire(random.choice([
                        "*te fixe sans cligner* 👀", "Mrrr ?", "*cligne lentement des yeux*",
                        "*tapote ta main avec la patte*", "{h} ? … {h} ?", "Je m'ennuie. Fais quelque chose.",
                    ]).format(h=humain), 70)
                else:
                    self.dire(random.choice(["MIAAAOU !", "MRRRAOU ! Regarde-moi !",
                                             "*miaule de façon dramatique*", "{h} ! MIAOU !"]).format(h=humain), 50)
                    self.etat = "miaule"             # bref miaulement, puis retour à l'attente
                    self.duree = 30
        elif e == "miaule":
            self.duree -= 1
            if self.duree <= 0:
                self.changer("attend", 99999)
        else:
            self.changer("attention", 99999)
        return True

    def logique_normale(self, cur, vit, inactif):
        if self.logique_attention(cur, inactif) or self.logique_voisin():
            return
        e = self.etat
        dx = cur.x() - (self.fx + W / 2)

        # une souris qui bouge vite réveille le chasseur (s'il est en forme)
        if (vit > 40 and e in ("assis", "debout", "marche", "renifle", "toilette")
                and self.energie > 20 and self.faim < 85 and random.random() < 0.25):
            self.changer("chasse", 200)
            self.dire(random.choice(["!", "*kekeke*"]), 25)
            e = "chasse"

        if e == "marche":
            if not self.avancer(self.dir * (0.9 if self.triste() else 1.4)):
                self.dir = -self.dir
            self.pas += 0.16
        elif e == "explore":
            self.pas += 0.2
            if self.courir_vers(self.cible_x, 2.0):
                self.changer("renifle")
                self.dire("*snif snif* … Nouveau territoire. Il est à moi.")
        elif e == "renifle":
            if random.random() < 0.5 and self.avancer(self.dir * 0.5):
                self.pas += 0.06
            if random.random() < 0.01:
                self.dire("*snif*", 40)
        elif e == "chasse":
            arrive = self.courir_vers(cur.x() - W / 2, 5.5 * VITESSE_COURSE)
            if arrive and vit < 5:
                if random.random() < 0.5:
                    self.sauter(12)                  # il bondit sur sa proie
                self.changer("assis", 150)
                self.dire(random.choice(["*pof !*", "Raté. … Je l'ai fait exprès."]), 35)
        elif e == "miaule":
            if abs(dx) > 40:
                self.dir = 1 if dx > 0 else -1
            if self.t % 40 == 0 and self.bulle_t == 0:
                self.dire(random.choice(["Miaou !", "Mrraou !", "Miaaou ?"]), 15)
        elif e == "content":
            if self.t % 15 == 0:
                self.coeur()
            if self.t % 70 == 0 and self.bulle_t == 0:
                self.dire("rrrr… rrrr…", 30)
        elif e == "mange":
            self.faim = max(0.0, self.faim - 0.5)
            if self.t % 40 == 0:
                self.dire("*crunch crunch*", 25)
        elif e == "toilette":
            if self.t % 150 == 0 and self.bulle_t == 0 and random.random() < 0.5:
                self.dire("*lèche lèche*", 30)
        elif e in ("assis", "debout", "reclame", "ecoute"):
            if abs(dx) > 60 and random.random() < (0.2 if e != "assis" else 0.03):
                self.dir = 1 if dx > 0 else -1
            if e == "reclame" and self.t % 90 == 0:
                self.dire(random.choice(["Miaaaou…", "*fixe sa gamelle vide*", "Miaou… 🐟 ?",
                                         "*miaule de façon très dramatique*"]), 50)

        # petites pensées spontanées liées aux besoins
        if self.bulle_t == 0 and e not in ("dort", "ecoute") and random.random() < 0.0015:
            if self.energie < 25:
                self.dire("*bâille*", 40)
            elif self.faim > 70:
                self.dire("Mon ventre gargouille… Inacceptable.", 50)

        if e != "explore":
            self.duree -= 1
            if self.duree <= 0:
                if e == "dort":
                    self.changer("etire", 50)
                    self.dire("*s'éti-i-ire* … *bâille*", 50)
                elif e == "mange":
                    self.changer("toilette", 120)
                    self.dire("*se lèche les babines*", 40)
                elif e == "ecoute":
                    self.changer("assis")
                    self.bulle_t = 1
                else:
                    self.suivant()

    # ------------------------------------------------------------ animation (60 images/s)
    def image(self):
        """Appelée toutes les 15 ms : la logique tourne une image sur deux,
        l'affichage est interpolé entre deux pas de logique pour rester fluide."""
        self.image_n += 1
        self.ta += 0.5
        if self.image_n % 2 == 0:
            self.prev_x, self.prev_y = self.fx, self.fy
            self.tick()
            alpha = 0.5
        else:
            alpha = 1.0
        if self.drag is not None and self.bouge:
            self.ax, self.ay = self.fx, self.fy
        else:
            self.ax = self.prev_x + (self.fx - self.prev_x) * alpha
            self.ay = self.prev_y + (self.fy - self.prev_y) * alpha
        self.move(round(self.ax), round(self.ay))

        b = self.pelote
        if b.mode == "curseur":
            c = QCursor.pos()
            b.placer(c.x(), c.y())
        elif b.mode == "vol":
            b.placer(b.px + (b.bx - b.px) * alpha, b.py + (b.by - b.py) * alpha)
        if self.bulle_t:
            self.placer_bulle()
        self.animer()
        self.update()

    def sauter(self, v, prep=4):
        """Saut avec anticipation : il s'accroupit quelques instants avant de bondir."""
        if self.prep == 0 and self.au_sol():
            self.prep = prep
            self.saut_v = v

    def atterrissage(self, v):
        self.ecrase = min(0.2, v * 0.012)        # un chat retombe souplement
        if v > 12:
            self.soulever_poussiere(4)

    def soulever_poussiere(self, n, devant=False):
        cx, pied = self.fx + W / 2, self.fy + H - 6
        for _ in range(n):
            if devant:
                x = cx + self.dir * random.uniform(25, 55)
                vx = self.dir * random.uniform(0.3, 1.6)
            else:
                x = cx + random.uniform(-45, 45)
                vx = random.uniform(-1.3, 1.3)
            vie = random.randint(22, 34)
            self.poussiere.append([x, pied, vx, random.uniform(-0.7, -0.1),
                                   random.uniform(2.5, 4.5), vie, vie])

    def pose(self):
        """Mélange les poses clés selon leurs poids : c'est ce qui rend les transitions douces."""
        w = {n: self.poids[n] for n in POSES_MELANGEES}
        total = sum(w.values())
        if total > 1:
            w = {n: v / total for n, v in w.items()}
        wd = max(0.0, 1.0 - sum(w.values()))
        D = POSES["debout"]
        return {k: D[k] * wd + sum(POSES[n][k] * w[n] for n in POSES_MELANGEES) for k in D}, wd

    def angle_tete_cible(self):
        e, t = self.etat, self.ta
        if e == "toilette":
            return 14 + math.sin(t * 0.45) * 7           # se lèche la patte
        if e in ("ecoute", "reclame"):
            return -14 + math.sin(t * 0.07) * 5          # tête penchée
        if e in ("attend", "garde"):
            return self.regard * 0.6 if e == "garde" else self.regard
        if e == "dort":
            return 0.0
        if e == "assis":
            return math.sin(t * 0.04) * 4
        return {
            "renifle": 32 + math.sin(t * 0.6) * 4,
            "miaule": -24.0 if self.t % 40 < 12 else -8.0,
            "content": -10.0,
            "chasse": 6.0,
            "porte": 8.0,
            "mange": 55 + math.sin(t * 0.8) * 6,
            "observe": self.regard,
            "poursuit": self.regard,
            "cherche": self.regard,
            "rapporte": self.regard * 0.5,
            "etire": -16.0,
            "gros_dos": 10.0,
        }.get(e, math.sin(self.pas_aff * 2) * 3)

    def animer(self):
        """Met à jour tout ce qui bouge en douceur, à chaque image."""
        e = self.etat
        cibles = {"assis": e in ASSIS, "couche": e == "dort", "jeu": e == "etire",
                  "affut": e == "observe", "gros_dos": e == "gros_dos",
                  "mange": e == "mange", "toilette": e == "toilette"}
        for k, c in cibles.items():
            vitesse = 0.1 if k in ("assis", "couche") else 0.16
            self.poids[k] += ((1.0 if c else 0.0) - self.poids[k]) * vitesse

        self.face += (self.dir - self.face) * 0.3                 # demi-tour progressif
        self.pas_aff += (self.pas - self.pas_aff) * 0.5
        self.tete_a += (self.angle_tete_cible() - self.tete_a) * 0.3

        vx = abs(self.vx_prec)
        self.allure += (min(1.0, vx / 1.5) - self.allure) * 0.2
        self.galop += ((1.0 if vx > 4.5 else 0.0) - self.galop) * 0.15
        en_air = self.vy != 0 and e != "porte" and not (self.drag is not None and self.bouge)
        self.air += ((1.0 if en_air else 0.0) - self.air) * 0.35
        self.accroupi += ((1.0 if self.prep > 0 else 0.0) - self.accroupi) * 0.45
        self.ecrase *= 0.82

        # oreilles : dressées (0), en avant quand il guette, couchées en arrière
        # quand il court, qu'il dort ou qu'il est malheureux ; un ressort les fait réagir aux sauts
        if e in COURSE and self.allure > 0.3:
            cible = -32 + 6 * math.sin(self.ta * 0.9)
        elif e == "dort":
            cible = -18.0
        elif self.triste() or e in ("porte", "gros_dos"):
            cible = -45.0
        elif e in ("ecoute", "observe", "attend", "chasse"):
            cible = 10.0
        else:
            cible = 0.0
        choc = max(-10.0, min(10.0, (self.vy - self.vy_vu) * 0.4))
        self.vy_vu = self.vy
        self.oreille_v += (cible - self.oreille) * 0.12 - self.oreille_v * 0.25 + choc
        if e != "dort" and random.random() < 0.004:
            self.oreille_v += random.choice((-8, 6))              # petit frémissement
        self.oreille = max(-55.0, min(25.0, self.oreille + self.oreille_v))

        # queue : la vitesse et l'amplitude changent sans à-coup
        vitesse, amp = QUEUE.get(e, (0.15, 0.15))
        if self.triste():
            amp *= 0.4
        self.queue_amp += (amp - self.queue_amp) * 0.08
        self.queue_phase += vitesse * 0.5

        for g in self.poussiere:
            g[0] += g[2]
            g[1] += g[3]
            g[2] *= 0.95
            g[4] += 0.25
            g[5] -= 1
        self.poussiere = [g for g in self.poussiere if g[5] > 0]

    # ------------------------------------------------------------ dessin
    def ovale(self, p, x, y, w, h, couleur):
        p.setBrush(couleur)
        p.drawEllipse(QRectF(x, y, w, h))

    def patte(self, p, x, y, long, angle, couleur):
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.setBrush(couleur)
        p.drawRoundedRect(QRectF(-4.5, 0, 9, long), 4.5, 4.5)
        p.drawEllipse(QRectF(-5, long - 6, 12, 8))
        p.restore()

    def queue(self, p, x, y, base, courbe):
        """Longue queue souple : trois segments, le bout ondule en décalé."""
        a = base + math.sin(self.queue_phase) * self.queue_amp
        c = courbe + math.sin(self.queue_phase - 1.3) * self.queue_amp * 0.9
        L = 22
        p0 = QPointF(x, y)
        p1 = QPointF(p0.x() + L * math.cos(a), p0.y() + L * math.sin(a))
        p2 = QPointF(p1.x() + L * math.cos(a + c), p1.y() + L * math.sin(a + c))
        p3 = QPointF(p2.x() + L * math.cos(a + 2.2 * c), p2.y() + L * math.sin(a + 2.2 * c))
        chemin = QPainterPath(p0)
        chemin.cubicTo(p1, p2, p3)
        p.save()
        gonfle = 7 * self.poids["gros_dos"]                     # queue hérissée quand il a peur
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(CONTOUR, 10 + gonfle, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(chemin)
        p.setPen(QPen(PELAGE, 7 + gonfle, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(chemin)
        p.setPen(QPen(RAYURE, 3, Qt.SolidLine, Qt.FlatCap))     # anneaux tigrés
        for s in (0.35, 0.55, 0.75):
            q = chemin.pointAtPercent(s)
            n = chemin.angleAtPercent(s)
            p.save()
            p.translate(q)
            p.rotate(-n)
            p.drawLine(QPointF(0, -3.4), QPointF(0, 3.4))
            p.restore()
        p.setPen(Qt.NoPen)                                      # bout de la queue foncé
        p.setBrush(RAYURE)
        p.drawEllipse(p3, 3.5, 3.5)
        p.restore()

    def oreille_chat(self, p, x, y, angle, couleur, interieur):
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.setBrush(couleur)
        p.drawPolygon(QPolygonF([QPointF(-8, 3), QPointF(8, 3), QPointF(0.5, -19)]))
        if interieur:
            p.save()
            p.setPen(Qt.NoPen)
            p.setBrush(OREILLE)
            p.drawPolygon(QPolygonF([QPointF(-4, 1), QPointF(5, 1), QPointF(0.8, -12)]))
            p.restore()
        p.restore()

    def tete(self, p, x, y, angle, yeux):
        e = self.etat
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        self.ovale(p, -12, -4, 22, 26, PELAGE)                     # cou
        p.setBrush(COLLIER)
        p.drawRoundedRect(QRectF(-13, 7, 24, 6), 3, 3)              # collier
        p.setBrush(GRELOT)
        p.drawEllipse(QRectF(5, 10, 7, 7))                          # grelot
        self.oreille_chat(p, 2, -23, self.oreille - 6, OMBRE, False)  # oreille du fond
        self.ovale(p, -4, -30, 40, 34, PELAGE)                     # crâne
        p.save()                                                     # rayures du front
        p.setPen(QPen(RAYURE, 2.6, Qt.SolidLine, Qt.RoundCap))
        for x0, x1 in ((9, 11), (15, 16), (21, 20)):
            p.drawLine(QPointF(x0, -29), QPointF(x1, -23))
        p.drawLine(QPointF(-2, -14), QPointF(6, -12))                # joue
        p.drawLine(QPointF(-1, -8), QPointF(6, -7))
        p.restore()
        self.ovale(p, 24, -17, 16, 14, VENTRE)                     # museau
        p.setBrush(TRUFFE)
        p.drawPolygon(QPolygonF([QPointF(36, -18), QPointF(42, -17), QPointF(39, -13)]))  # truffe
        miaou = (e == "miaule" and self.t % 40 < 12) or e == "gros_dos"
        if miaou:                                                    # gueule ouverte
            p.setBrush(QColor("#7a2235"))
            p.drawEllipse(QRectF(31, -12, 9, 9))
        elif self.en_gueule:
            p.setBrush(QColor("#e0475b"))                            # la pelote dans la gueule
            p.drawEllipse(QRectF(32, -10, 14, 14))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(34, -8, 10, 10), 30 * 16, 120 * 16)
        else:
            p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(39, -13), QPointF(38, -10))
            p.drawArc(QRectF(32, -12, 7, 5), 200 * 16, 140 * 16)     # petite bouche en « w »
            if e == "toilette" and math.sin(self.ta * 0.45) > 0:
                p.setBrush(LANGUE)
                p.drawEllipse(QRectF(37, -10, 5, 6))                 # coup de langue
        if yeux == "fermes":
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(18, -23, 11, 6), 200 * 16, 140 * 16)
        elif yeux == "heureux":                                      # yeux en ^ ^
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(18, -25, 11, 8), 20 * 16, 140 * 16)
        elif yeux == "mi":                                           # yeux mi-clos
            p.setBrush(YEUX)
            p.drawChord(QRectF(18, -25, 11, 9), 180 * 16, 180 * 16)
            p.drawLine(QPointF(17, -20.5), QPointF(30, -20.5))
        else:                                                        # yeux en amande
            p.setBrush(YEUX)
            p.drawEllipse(QRectF(18, -25, 11, 9))
            p.setPen(Qt.NoPen)
            p.setBrush(Qt.black)
            if yeux == "chasse":                                     # pupilles dilatées
                p.drawEllipse(QRectF(20.5, -24.5, 6.5, 8))
            else:                                                    # pupille fendue
                p.drawEllipse(QRectF(22.5, -24.5, 2.6, 8))
            p.setBrush(Qt.white)
            p.drawEllipse(QRectF(24.5, -23.5, 2.4, 2.4))
            p.setPen(QPen(CONTOUR, 1.5))
        p.save()                                                     # moustaches
        p.setPen(QPen(MOUSTACHE, 0.9))
        for dy in (-5, 0, 5):
            p.drawLine(QPointF(34, -10 + dy * 0.3), QPointF(56, -12 + dy))
        p.restore()
        self.oreille_chat(p, 13, -26, self.oreille, PELAGE, True)   # oreille proche
        p.restore()

    def gamelle(self, p):
        if self.faim > 3:                                            # croquettes en forme de poisson
            p.setBrush(QColor("#9a5f2e"))
            p.drawEllipse(QRectF(58, -21, 28, 8))
        p.setBrush(QColor("#e05a8a"))
        p.drawPolygon(QPolygonF([QPointF(52, -17), QPointF(92, -17),
                                 QPointF(87, 0), QPointF(57, 0)]))

    def angles_pattes(self, wd):
        """Angles (avant proche, avant loin, arrière proche, arrière loin) : trot, galop, saut."""
        if self.etat == "porte":                                     # pattes qui pendouillent
            d = math.sin(self.ta * 0.2) * 10
            return (-d * wd, d * wd, d * wd, -d * wd)
        s = self.pas_aff
        tr = math.sin(s) * 24
        trot = (-tr, tr, tr, -tr)                                    # pattes en diagonale
        galop = (math.sin(s) * 44, math.sin(s + 0.5) * 44,           # avant ensemble,
                 math.sin(s + 2.4) * 44, math.sin(s + 2.9) * 44)     # arrière ensemble
        g = self.galop
        au_sol = [(trot[i] * (1 - g) + galop[i] * g) * self.allure for i in range(4)]
        en_air = (-55, -48, 45, 40) if self.vy < 0 else (-25, -18, 18, 14)   # bond étiré
        A = self.air
        return tuple((au_sol[i] * (1 - A) + en_air[i] * A) * wd for i in range(4))

    def dessiner_chat(self, p, P, wd):
        e, t = self.etat, self.ta
        wm, wt = self.poids["mange"], self.poids["toilette"]
        a_av, a_av2, a_ar, a_ar2 = self.angles_pattes(wd)

        self.patte(p, P["ar2_x"], P["ar2_y"], P["ar2_l"], P["ar2_a"] + a_ar2, OMBRE)
        self.patte(p, P["av2_x"], P["av2_y"], P["av2_l"], P["av2_a"] + a_av2, OMBRE)
        base = P["queue_a"] - (0.9 * wd if self.triste() else 0.0)  # queue basse s'il est triste
        self.queue(p, P["queue_x"], P["queue_y"], base, P["queue_c"])

        # patte avant proche : posée (dessinée avant le corps) ou levée pour la toilette (après la tête)
        av = (P["av_x"], P["av_y"], P["av_l"], P["av_a"] + a_av)
        if wt > 0.01:
            cible = -128 + math.sin(t * 0.45) * 10
            x, y, lg, ang = av
            av = (x + (20 - x) * wt, y + (-62 - y) * wt, lg + (32 - lg) * wt, ang + (cible - ang) * wt)
        if wt <= 0.5:
            self.patte(p, *av, PELAGE)

        respire = math.sin(t * (0.05 if e == "dort" else 0.09)) * (1.6 if e == "dort" else 0.8)
        p.save()                                                     # corps tigré
        p.translate(P["corps_x"], P["corps_y"])
        p.rotate(P["corps_a"])
        w, h = P["corps_w"], P["corps_h"] + respire
        r = QRectF(-w / 2, -h / 2, w, h)
        self.ovale(p, r.x(), r.y(), w, h, PELAGE)
        forme = QPainterPath()
        forme.addEllipse(r)
        p.setClipPath(forme)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(VENTRE)
        p.drawEllipse(QRectF(-w / 2 + 10, r.bottom() - h * 0.32, w - 20, h * 0.6))
        p.setPen(QPen(RAYURE, 4.5, Qt.SolidLine, Qt.RoundCap))
        for sx in (-30, -16, -2, 12, 26):
            p.drawLine(QPointF(sx, r.top() - 2), QPointF(sx + 4, r.top() + h * 0.42))
        p.restore()
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r)
        p.restore()
        rc = P["cuisse_r"]                                           # cuisse (assis, couché)
        if rc > 4:                                                   # son contour apparaît en fondu
            c = QColor(CONTOUR)
            c.setAlphaF(min(1.0, (rc - 4) / 14))
            p.save()
            p.setPen(QPen(c, 1.5))
            self.ovale(p, P["cuisse_x"] - rc, P["cuisse_y"] - rc, 2 * rc, 2 * rc, PELAGE)
            rr = QColor(RAYURE)
            rr.setAlphaF(min(1.0, (rc - 4) / 14))
            p.setPen(QPen(rr, 3, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(P["cuisse_x"] - rc * 0.6, P["cuisse_y"] - rc * 0.6, rc * 1.2, rc * 1.2),
                      60 * 16, 100 * 16)
            p.restore()

        self.patte(p, P["ar_x"], P["ar_y"], P["ar_l"], P["ar_a"] + a_ar, PELAGE)

        if e == "dort" or self.cligne > 0:
            yeux = "fermes"
        elif e in ("content", "garde"):
            yeux = "heureux"
        elif e == "toilette" or self.energie < 25:
            yeux = "mi"
        elif e in ("observe", "poursuit", "cherche", "chasse", "gros_dos", "fuit"):
            yeux = "chasse"
        else:
            yeux = "ouverts"
        tx = P["tete_x"] + (40 - P["tete_x"]) * wm                   # tête vers la gamelle
        ty = P["tete_y"] + (-44 - P["tete_y"]) * wm
        self.tete(p, tx, ty, P["tete_a"] + self.tete_a, yeux)
        if wt > 0.5:
            self.patte(p, *av, PELAGE)
        if wm > 0.5:
            self.gamelle(p)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        e = self.etat
        P, wd = self.pose()

        p.setPen(Qt.NoPen)
        if e != "porte":                                             # ombre au sol
            hauteur = max(0.0, self.sol() - self.ay)
            s = max(0.3, 1 - hauteur / 120)
            p.setBrush(QColor(0, 0, 0, int(50 * s)))
            p.drawEllipse(QPointF(W / 2, H - 4 + hauteur), 50 * s, 5.5 * s)
        for x, y, _, _, r, vie, vmax in self.poussiere:              # poussière
            p.setBrush(QColor(150, 138, 120, int(110 * vie / vmax)))
            p.drawEllipse(QPointF(x - self.ax, y - self.ay), r, r * 0.7)

        # galop : le corps monte, descend et tangue ; saut : il s'étire puis s'écrase
        bob = -abs(math.sin(self.pas_aff)) * (1.5 + 5 * self.galop) * self.allure * wd
        tangage = math.sin(self.pas_aff + 1.2) * 5 * self.galop * self.allure * wd
        tangage += max(-12.0, min(10.0, self.vy * 0.8)) * self.air
        tangage += math.sin(self.ta * 0.9) * 2.2 * self.poids["affut"]   # se dandine avant de bondir
        tangage += math.sin(self.ta * 2.7) * 1.2 * self.poids["gros_dos"]  # tremble de colère
        k = max(-0.08, min(0.14, -self.vy * 0.012)) * self.air
        sy = (1 + k) * (1 - 0.14 * self.accroupi) * (1 - self.ecrase)
        sx = (1 - k * 0.5) * (1 + 0.06 * self.accroupi) * (1 + self.ecrase * 0.6)
        f = math.copysign(max(0.12, abs(self.face)), self.face)       # demi-tour

        p.save()
        p.translate(W / 2, H - 4 + bob)
        p.scale(f * sx, sy)
        p.translate(-40, -20)                                        # pivot du dandinement : l'arrière-train
        p.rotate(tangage)
        p.translate(40, 20)
        p.setPen(QPen(CONTOUR, 1.5))
        self.dessiner_chat(p, P, wd)
        p.restore()

        if e == "dort":
            p.setPen(QColor("#335"))
            for i in range(3):
                k = (self.ta * 0.02 + i / 3) % 1
                p.setFont(QFont("Sans", int(9 + 8 * k), QFont.Bold))
                p.drawText(QPointF(W / 2 + self.dir * (62 + 18 * k), H - 55 - 50 * k), "z")

        p.setFont(QFont("Sans", 14))
        for x, y, vie in self.coeurs:
            p.setPen(QColor(230, 60, 90, min(255, vie * 8)))
            p.drawText(QPointF(x, y), "♥")
        p.end()

    # ------------------------------------------------------------ souris
    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.drag = ev.globalPosition() - QPointF(self.fx, self.fy)
            self.bouge = False

    def mouseMoveEvent(self, ev):
        if self.drag is None:
            return
        pos = ev.globalPosition() - self.drag
        if not self.bouge and abs(pos.x() - self.fx) + abs(pos.y() - self.fy) < 5:
            return
        if not self.bouge:
            self.bouge = True
            if not self.jeu:
                self.en_gueule = False
            self.etat = "porte"
        self.fx, self.fy = pos.x(), pos.y()
        self.prev_x, self.prev_y = self.ax, self.ay = self.fx, self.fy
        self.move(int(self.fx), int(self.fy))
        if self.bulle_t:
            self.placer_bulle()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        if self.bouge:
            self.vy = 0
            if not (couvert(self.fx + W / 2 - 45) and couvert(self.fx + W / 2 + 45)):
                r = self.ecran_sous()              # lâché entre deux écrans : on le recale
                self.fx = max(r.left() - W / 2 + 45, min(r.right() - W / 2 - 45, self.fx))
            self.prev_x, self.prev_y = self.fx, self.fy
            self.changer("toilette", 90)           # retombe sur ses pattes… et se recoiffe, vexé
            if random.random() < 0.5:
                self.dire("*se recoiffe, vexé*", 40)
        else:
            self.caresser()
        self.drag = None
        self.bouge = False

    def mouseDoubleClickEvent(self, _):
        self.parler()

    def contextMenuEvent(self, ev):
        def barre(v):
            n = round(v / 10)
            return "▰" * n + "▱" * (10 - n)

        m = QMenu(self)
        m.addAction(f"🐱 {self.nom}  ·  {self.caresses} caresses").setEnabled(False)
        m.addAction(f"🐟 Ventre    {barre(100 - self.faim)}").setEnabled(False)
        m.addAction(f"⚡ Énergie   {barre(self.energie)}").setEnabled(False)
        m.addSeparator()
        m.addAction("💬 Parler", self.parler)
        m.addAction("🤚 Caresser", self.caresser)
        m.addAction("🐟 Nourrir", self.nourrir)
        if self.jeu:
            m.addAction("🧶 Arrêter de jouer", lambda: self.arreter_jeu("Pff. Comme tu veux."))
        else:
            m.addAction("🧶 Jouer à la pelote", self.jouer)
        m.addAction("☀️ Réveiller" if self.etat == "dort" else "😴 Dodo", self.basculer_sommeil)
        m.addAction("✏️ Changer son nom", self.renommer)
        m.addSeparator()
        m.addAction("❌ Quitter", QApplication.quit)
        m.exec(ev.globalPos())


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    chat = Chat(dessous="--dessous" in sys.argv)
    app.aboutToQuit.connect(chat.sauver)
    app.aboutToQuit.connect(chat.voisin.quitter)
    chat.show()
    sys.exit(app.exec())
