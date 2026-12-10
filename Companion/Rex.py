#!/usr/bin/env python3
"""
Chien de bureau animé — Windows & Linux (PySide6)

  python Rex.py             -> toujours au-dessus des fenêtres
  python Rex.py  --dessous  -> reste en dessous (sur le bureau)

Interactions :
  clic gauche   : caresser (le réveille s'il dort)
  double-clic   : lui parler
  glisser       : le porter / le déplacer (il retombe au sol)
  clic droit    : menu (état, parler, nourrir, jouer à la balle, dodo, nom, quitter)
  souris rapide : il la poursuit (s'il a de l'énergie)

Jeu de balle (clic droit -> Jouer à la balle) :
  la balle se colle à ton pointeur ; souris immobile = il la fixe,
  souris qui bouge = il court derrière et saute, clic = tu la lances et il la rapporte.
  Clic sur une balle qui roule = tu la reprends. Clic droit sur le chien pour arrêter.

Si tu ne touches plus à rien (souris et clavier), il vient sous ton pointeur
réclamer de l'attention, puis aboie, puis finit par aller se coucher.

Il se promène sur tous tes écrans, a faim, se fatigue, et se souvient
de son nom, de sa faim et de son énergie entre deux lancements.

Lance minou.py en même temps : le chien et le chat se voient et vivent ensemble
(ils se reniflent, se courent après, font la sieste l'un contre l'autre…).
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
CERVEAU = os.environ.get("CHIEN_CERVEAU", "hors_ligne")
CLAUDE_MODELE = "claude-opus-5-5"     # "claude-haiku-5-5" coûte environ 40× moins cher
OLLAMA_MODELE = "llama3.2"
OLLAMA_URL = "http://localhost:11434/api/chat"
SAUVEGARDE = Path.home() / ".chien_compagnon.json"

# Attention : secondes sans toucher souris/clavier avant qu'il réagisse
ATTENTION_APRES = 90      # il vient s'asseoir sous ta souris et te réclame
ABOIE_APRES = 180         # il aboie pour te faire réagir
ABANDON_APRES = 420       # il abandonne et va se coucher
JEU_ENNUI = 45            # jeu de balle : souris immobile trop longtemps -> fin du jeu

W, H = 240, 180
BOUCHE_X = 80             # distance entre le centre du chien et sa gueule
VITESSE_COURSE = 1.4      # multiplie la vitesse quand il court (1 = vitesse d'origine)
TICK = 0.03   # secondes par pas de logique (le comportement du chien)
IMAGE_MS = 15  # millisecondes par image affichée (~60 images/s, deux images par pas de logique)

PELAGE  = QColor("#c8894a")
OMBRE   = QColor("#9c6430")
OREILLE = QColor("#6b3f1d")
MUSEAU  = QColor("#f2dcb8")
COLLIER = QColor("#d63031")
CONTOUR = QColor("#4a2c12")
LANGUE  = QColor("#ff7b9c")

# comportements spontanés : (poids, durée min, durée max) en ticks de 30 ms
COMPORTEMENTS = {
    "assis":   (30, 100, 300),
    "debout":  (15,  60, 150),
    "marche":  (25,  80, 250),
    "renifle": (12,  60, 140),
    "gratte":  (6,   40,  70),
    "aboie":   (5,   30,  60),
    "dort":    (6,  400, 900),
    "explore": (8, 9999, 9999),   # part visiter un autre écran
    "reclame": (0,  120, 250),    # réclame à manger (poids calculé selon la faim)
}

# dépense par minute : (faim, énergie)  — faim 0 = repu, 100 = affamé
DEPENSE = {
    "dort": (0.3, +25), "marche": (0.8, -1.0), "explore": (0.8, -1.0),
    "chasse": (2.0, -5.0), "rapporte": (2.0, -5.0), "content": (1.0, -2.0),
    "aboie": (0.8, -1.5), "mange": (0.0, -0.2), "porte": (0.0, 0.0),
    "poursuit": (2.0, -5.0), "cherche": (2.0, -5.0), "observe": (0.6, -0.8),
    "attention": (0.8, -1.0), "course_chat": (2.0, -5.0), "va_voir": (0.8, -1.0),
}
DEPENSE_DEFAUT = (0.6, -0.4)

# queue : (vitesse, amplitude)
QUEUE = {
    "content": (0.9, 0.6), "chasse": (0.6, 0.4), "rapporte": (0.6, 0.4),
    "mange": (0.7, 0.5), "aboie": (0.5, 0.3), "ecoute": (0.4, 0.3),
    "reclame": (0.3, 0.2), "assis": (0.25, 0.25), "debout": (0.25, 0.25),
    "marche": (0.3, 0.25), "explore": (0.3, 0.25), "renifle": (0.35, 0.2),
    "gratte": (0.2, 0.1),
    "dort": (0.03, 0.05), "porte": (0.1, 0.1),
    "observe": (0.8, 0.5), "poursuit": (0.6, 0.4), "cherche": (0.6, 0.4),
    "attention": (0.5, 0.35), "attend": (0.35, 0.3), "etire": (0.3, 0.3),
    "va_voir": (0.6, 0.45), "course_chat": (0.9, 0.6), "rejoint": (0.3, 0.25), "penaud": (0.1, 0.08),
}
ASSIS = ("assis", "gratte", "ecoute", "reclame", "attend", "penaud")

# Poses clés (coordonnées depuis le sol, sous le centre du chien, regard vers la droite).
# Le dessin mélange ces poses selon des poids qui évoluent doucement : transitions fluides.
#   corps_* : ellipse du corps (centre, taille, rotation) ; cuisse_* : cuisse (assis/couché)
#   av/av2 : pattes avant proche/éloignée ; ar/ar2 : pattes arrière (x, y = épaule/hanche, l = longueur, a = angle ; -90 = vers l'avant)
#   tete_* : point d'attache du cou et inclinaison ; queue_* : base, angle (radians), courbure
POSES = {
    "debout": dict(corps_x=-1, corps_y=-51, corps_w=98, corps_h=42, corps_a=0,
                   cuisse_x=-28, cuisse_y=-50, cuisse_r=0,
                   ar_x=-22, ar_y=-42, ar_l=40, ar_a=0, ar2_x=-30, ar2_y=-42, ar2_l=40, ar2_a=0,
                   av_x=34, av_y=-42, av_l=40, av_a=0, av2_x=26, av2_y=-42, av2_l=40, av2_a=0,
                   tete_x=38, tete_y=-70, tete_a=0,
                   queue_x=-44, queue_y=-58, queue_a=3.98, queue_c=-0.5),
    "assis": dict(corps_x=-8, corps_y=-43, corps_w=82, corps_h=40, corps_a=-42,
                  cuisse_x=-28, cuisse_y=-24, cuisse_r=22,
                  ar_x=-22, ar_y=-5, ar_l=24, ar_a=-90, ar2_x=-16, ar2_y=-7, ar2_l=22, ar2_a=-90,
                  av_x=27, av_y=-68, av_l=66, av_a=0, av2_x=18, av2_y=-68, av2_l=66, av2_a=0,
                  tete_x=26, tete_y=-88, tete_a=0,
                  queue_x=-36, queue_y=-8, queue_a=2.94, queue_c=0.5),
    "couche": dict(corps_x=-2, corps_y=-17, corps_w=96, corps_h=34, corps_a=0,
                   cuisse_x=-33, cuisse_y=-19, cuisse_r=19,
                   ar_x=-30, ar_y=-6, ar_l=20, ar_a=-90, ar2_x=-24, ar2_y=-8, ar2_l=18, ar2_a=-90,
                   av_x=24, av_y=-6, av_l=34, av_a=-90, av2_x=20, av2_y=-9, av2_l=34, av2_a=-90,
                   tete_x=36, tete_y=-30, tete_a=18,
                   queue_x=-46, queue_y=-8, queue_a=3.04, queue_c=0.5),
    "jeu": dict(corps_x=-2, corps_y=-40, corps_w=98, corps_h=40, corps_a=24,   # « on joue ? »
                cuisse_x=-30, cuisse_y=-56, cuisse_r=0,
                ar_x=-26, ar_y=-56, ar_l=54, ar_a=0, ar2_x=-34, ar2_y=-56, ar2_l=54, ar2_a=0,
                av_x=28, av_y=-14, av_l=34, av_a=-84, av2_x=22, av2_y=-15, av2_l=34, av2_a=-84,
                tete_x=40, tete_y=-30, tete_a=0,
                queue_x=-46, queue_y=-64, queue_a=3.9, queue_c=-0.5),
}
COURSE = ("chasse", "rapporte", "poursuit", "cherche", "course_chat")

NOMS_ETATS = {
    "assis": "assis tranquille", "debout": "debout", "marche": "en promenade",
    "explore": "en exploration", "renifle": "en train de renifler", "gratte": "en train de te gratter",
    "aboie": "en train d'aboyer", "dort": "endormi", "chasse": "à la poursuite de la souris",
    "rapporte": "en train de rapporter la balle", "content": "tout content", "mange": "en train de manger",
    "reclame": "en train de réclamer à manger", "ecoute": "en train d'écouter", "porte": "dans les bras",
    "observe": "en train de fixer la balle", "poursuit": "en train de courir après la balle",
    "cherche": "en train de chercher la balle", "attention": "en train de venir te voir",
    "attend": "assis à côté de toi en attendant que tu t'occupes de lui",
    "va_voir": "en train d'aller renifler le chat", "course_chat": "en train de courir après le chat",
    "rejoint": "en train d'aller faire la sieste contre le chat", "penaud": "tout penaud (le chat t'a feulé dessus)",
}

SYSTEME = """Tu es {nom}, un chien qui vit en bas de l'écran d'ordinateur de ton humain.
Ta personnalité : joyeux, loyal, curieux, très gourmand, vite distrait (écureuils !), fou de la balle et des caresses, un peu peureux de l'aspirateur.
Tu réponds en français, comme un chien qui saurait parler : phrases très courtes et simples, plein d'enthousiasme, avec parfois « Wouf ! » ou une action entre astérisques (*remue la queue*). Tu ramènes tout à ton monde de chien : manger, jouer, dormir, les odeurs, ton humain. Les sujets compliqués d'humains, tu ne les comprends qu'à moitié, et ça se voit.
Chaque message de l'humain commence par une note de contexte entre parenthèses (heure, ventre, énergie, activité) : sers-t'en pour ton humeur (affamé : tu réclames ; fatigué : tu bâilles), sans la recopier.
Réponds en 25 mots maximum, sans markdown ni liste.
Si le contexte mentionne un chat qui partage l'écran avec toi, c'est ton colocataire : ton copain, même s'il te feule dessus et dort tout le temps.
Termine toujours ta réponse par exactement une action entre crochets, choisie parmi : [content] [aboie] [assis] [renifle] [gratte] [dort] [rien]."""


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
    return propre or "Wouf !", (actions[-1].lower() if actions else "rien")


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower())
                   if unicodedata.category(c) != "Mn")


# (mots-clés, réponses possibles) — la première catégorie qui correspond gagne.
# {nom} = le chien, {humain} = toi. Chaque réponse finit par une action entre crochets.
REPONSES = [
    (("mechant", "vilain", "pas bien", "arrete", "tais-toi", "chut"),
     ["*oreilles basses* … pardon… [assis]", "*se fait tout petit* [assis]",
      "*te regarde avec des yeux tristes* [assis]"]),
    (("chat", "ecureuil", "facteur", "pigeon"),
     ["OÙ ÇA ?! WOUF WOUF WOUF ! [aboie]", "*oreilles dressées* … UN INTRUS ?! [aboie]",
      "Je vais le chasser ! Wouf ! [aboie]"]),
    (("veto", "veterinaire", "bain", "douche", "aspirateur"),
     ["*se cache* … je suis pas là. [assis]", "*fait semblant de dormir* [dort]",
      "Non non non… *recule doucement* [assis]"]),
    (("mang", "faim", "croquette", "gamelle", "friandise", "nonosse", "os ", "viande", "miam"),
     ["Manger ?! OUI ! Wouf wouf ! [content]", "*bave* … t'as dit manger ? [content]",
      "Ma gamelle ! Ma gamelle ! *tourne en rond* [content]"]),
    (("balle", "jouer", "joue", "baton", "lance"),
     ["La balle ?! Lance-la, lance-la ! [aboie]", "*se met en position* Prêt ! Wouf ! [aboie]",
      "Jouer ! Jouer ! JOUER ! [content]"]),
    (("promenade", "sortir", "dehors", "balade", "parc"),
     ["PROMENADE ?! Wouf ! Wouf ! [content]", "*court chercher sa laisse* [content]",
      "Dehors ! Les odeurs ! Les arbres ! [content]"]),
    (("dodo", "dormir", "couche", "sieste", "fatigue"),
     ["@dodo"]),
    (("bon chien", "gentil", "je t'aime", "t'aime", "beau", "mignon", "bravo", "brave"),
     ["*remue la queue très fort* [content]", "C'est moi le bon chien ? C'EST MOI ?! [content]",
      "*te lèche la main* Moi aussi je t'aime, {humain} ! [content]"]),
    (("assis",), ["*s'assoit sagement* … friandise ? [assis]"]),
    (("aboie", "parle", "wouf", "ouaf"), ["WOUF ! [aboie]", "Wouf wouf ! [aboie]"]),
    (("patte",), ["*te donne la patte* [assis]"]),
    (("ca va", "comment vas", "tu vas bien", "la forme"), ["@forme"]),
    (("comment tu t'appelles", "ton nom", "qui es-tu", "t'es qui", "tu es qui"),
     ["Moi c'est {nom} ! Wouf ! [content]", "{nom} ! Le meilleur chien du monde ! [content]"]),
    (("quelle heure", "l'heure"),
     ["L'heure ? C'est l'heure de manger, non ? [rien]", "*regarde le ciel* … l'heure de la balle ! [aboie]"]),
    (("salut", "bonjour", "coucou", "hello", "yo", "bonsoir", "hey"), ["@salut"]),
    (("au revoir", "bye", "a plus", "bonne nuit", "a demain"),
     ["*oreilles basses* Tu reviens vite, hein ? [assis]", "*te suit jusqu'à la porte* [assis]"]),
]


class CerveauHorsLigne:
    def __init__(self):
        self.humain = ""
        self.voisin = None      # nom du chat, s'il est lancé

    def repondre(self, texte, nom, faim, energie):
        t = sans_accents(texte)
        humain = self.humain or "mon humain"
        heure = time.localtime().tm_hour

        m = re.search(r"(?:je m'appelle|mon nom est|moi c'est|je suis)\s+([A-Za-zÀ-ÿ-]+)", texte, re.I)
        if m and m.group(1).lower() not in ("la", "le", "pas", "un", "une", "fatigue", "fatigué"):
            self.humain = m.group(1).capitalize()
            return f"{self.humain} ! *renifle* Je retiens ton odeur, {self.humain} ! [content]"

        if self.voisin and re.search(r"\b(" + re.escape(sans_accents(self.voisin)) + r"|chat|minou)", t):
            return random.choice([
                "{v} ? C'est mon copain ! … Il me griffe un peu, des fois. [content]",
                "*cherche {v} partout* Wouf ! Il est où ? [aboie]",
                "{v} dort tout le temps. Moi je veux jouer ! [aboie]",
                "{v} sent le poisson. J'adore. [content]"]).format(v=self.voisin)

        for mots, reponses in REPONSES:
            if any(re.search(r"\b" + re.escape(sans_accents(mot)), t) for mot in mots):
                r = random.choice(reponses)
                if r == "@dodo":
                    r = ("*bâille* Oui… dodo… [dort]" if energie < 50
                         else "Dodo ? Pas fatigué, moi ! Balle ? [aboie]")
                elif r == "@forme":
                    if faim > 60:
                        r = "Ça irait mieux avec des croquettes… [rien]"
                    elif energie < 25:
                        r = "*bâille* … un peu fatigué… [rien]"
                    else:
                        r = "Super bien ! Tout est génial ! *remue la queue* [content]"
                elif r == "@salut":
                    if heure >= 22 or heure < 6:
                        r = "*bâille* {humain}… c'est la nuit, tu sais… [rien]"
                    else:
                        r = random.choice(["Wouf ! {humain} ! *saute partout* [content]",
                                           "Coucou {humain} ! T'as une friandise ? [content]"])
                return r.format(nom=nom, humain=humain)

        if faim > 60:
            return "*penche la tête* … J'ai faim, tu sais. [rien]"
        if energie < 25:
            return "*bâille* Wouf… [rien]"
        if texte.strip().endswith("?"):
            return random.choice(["*penche la tête* … Je sais pas. Mais j'ai une balle ! [rien]",
                                  "Hmm… ça se mange ? [rien]",
                                  "*réfléchit très fort* … Wouf ? [rien]"])
        return random.choice(["*penche la tête* Wouf ?", "Wouf ! *remue la queue*",
                              "*renifle ta main*", "*t'écoute avec une oreille relevée*",
                              "Ouaf ! … t'as dit balle ?"]) + " [rien]"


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
            return "*penche la tête* Wouf ? [rien]"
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
        self.champ.setStyleSheet("QLineEdit{border:2px solid #4a2c12;border-radius:12px;"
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


class Balle(QWidget):
    """La balle : collée au pointeur (mode "curseur"), en vol ("vol"),
    dans la gueule du chien ("gueule") ou rangée ("cachee")."""
    R = 11      # rayon de la balle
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
        g = QRadialGradient(c.x() - 4, c.y() - 4, R * 1.6)
        g.setColorAt(0, QColor("#f4ff9a"))
        g.setColorAt(1, QColor("#9fc21d"))
        p.setPen(QPen(QColor("#5d7a0c"), 1.2))
        p.setBrush(g)
        p.drawEllipse(c, R, R)
        p.save()                      # coutures de balle de tennis (tournent quand elle roule)
        p.translate(c)
        p.rotate(math.degrees(self.rot))
        p.setPen(QPen(Qt.white, 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-R * 1.6, -R * 0.9, R * 1.6, R * 1.8), -60 * 16, 120 * 16)
        p.drawArc(QRectF(0, -R * 0.9, R * 1.6, R * 1.8), 120 * 16, 120 * 16)
        p.restore()
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.clic.emit()


# ============================================================ LE CHIEN
class Chien(QWidget):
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
        self.balle_jeu = Balle()
        self.balle_jeu.clic.connect(self.clic_balle)
        self.inactivite = Inactivite()
        self.voisin = Voisin("chien", "chat")
        self.salut_voisin = 0.0                # dernière fois qu'il est allé renifler le chat

        # besoins & mémoire
        self.nom, self.faim, self.energie, self.caresses = "Rex", 20.0, 80.0, 0
        absent_h = self.charger()

        ecr = QApplication.primaryScreen().availableGeometry()
        self.fx, self.fy = float(ecr.center().x() - W / 2), float(ecr.bottom() - H + 1)
        self.vy = 0.0
        self.dir = 1
        self.t = 0
        self.pas = 0.0
        self.etat, self.duree = "assis", 100
        self.coeurs = []
        self.halete = 0
        self.balle = False
        self.cible_x = self.retour_x = 0.0
        self.drag = None
        self.bouge = False
        self.souris = QCursor.pos()
        self.hist = deque(maxlen=5)      # dernières positions du pointeur (vitesse du lancer)
        self.immobile = 0                # ticks depuis que la souris ne bouge plus
        self.idle_souris = 0.0
        self.attention = 0               # 0 rien, 1 réclame, 2 aboie, 3 a abandonné
        self.jeu = False
        self.regard = 0.0                # angle de la tête vers ce qu'il fixe
        self.cherche_t = 0
        self.move(int(self.fx), int(self.fy))

        # état de l'animation
        self.ta = 0.0                     # temps d'animation (avance de 0,5 par image)
        self.image_n = 0
        self.ax, self.ay = self.fx, self.fy               # position affichée (interpolée)
        self.prev_x, self.prev_y = self.fx, self.fy
        self.poids = {"assis": 1.0, "couche": 0.0, "jeu": 0.0, "mange": 0.0, "gratte": 0.0}
        self.face = float(self.dir)
        self.tete_a = 0.0
        self.pas_aff = 0.0
        self.oreille, self.oreille_v = 15.0, 0.0
        self.queue_phase, self.queue_amp = 0.0, 0.25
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
            QTimer.singleShot(800, lambda: self.dire(f"Wouf ! Je m'appelle {self.nom} !"))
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
        self.energie = min(100.0, d.get("energie", 80) + 60 * h)  # … et a fait la sieste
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
        for _ in range(4):
            self.coeur()
        self.dire("WOUF ! Tu es revenu !! *tourne en rond*")

    # ------------------------------------------------------------ outils
    def ecran_sous(self):
        """L'écran sur lequel le chien se tient (ou va tomber)."""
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
        return (px + self.dir * (44 * math.cos(a) - 4 * math.sin(a)),
                py + 44 * math.sin(a) + 4 * math.cos(a))

    def calc_regard(self, tx, ty):
        """Tourne doucement la tête vers le point (tx, ty)."""
        px, py = self.tete_pivot()
        cible = math.degrees(math.atan2(ty - py, max(abs(tx - px), 25)))
        cible = max(-50.0, min(40.0, cible))
        self.regard += (cible - self.regard) * 0.25

    def sol(self):
        return self.ecran_sous().bottom() - H + 1

    def avancer(self, dx):
        """Déplace le chien ; refuse s'il sortirait de tous les écrans."""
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
            if etat == "dort" and self.energie < 50:   # dort jusqu'à être reposé
                duree = max(duree, int((95 - self.energie) / 25 * 60 / TICK))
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
            self.dire("*s'effondre de fatigue*")
            return
        poids = {e: v[0] for e, v in COMPORTEMENTS.items()}
        if len(QApplication.screens()) < 2:
            poids["explore"] = 0
        if self.energie < 30:
            poids["dort"] *= 6
            poids["marche"] //= 3
            poids["aboie"] //= 2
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
        x = self.ax + W / 2 + self.dir * 35 - bw / 2
        y = self.ay + H - 115 - bh
        x = max(r.left(), min(r.right() - bw, x))
        self.bulle.move(int(x), int(max(r.top(), y)))

    def coeur(self):
        self.coeurs.append([W / 2 + random.uniform(-25, 25), H - 100.0, 40])

    def triste(self):
        return self.faim > 85 or self.energie < 15

    # ------------------------------------------------------------ actions
    def caresser(self):
        self.caresses += 1
        if self.jeu:                     # pendant le jeu : juste des cœurs
            for _ in range(2):
                self.coeur()
            return
        if self.etat == "dort":
            self.changer("debout", 50)
            self.dire("?", 30)
            return
        self.balle = False
        self.changer("content", 90)
        for _ in range(3):
            self.coeur()
        self.sauter(9)

    def nourrir(self):
        self.arreter_jeu()
        self.balle = False
        self.changer("mange", max(120, int(self.faim / 0.5) + 40))
        self.dire("Miam ?! MIAM !" if self.faim > 40 else "*renifle la gamelle*", 50)

    def jouer(self):
        if self.energie < 15:
            self.dire("*soupir* … trop fatigué pour jouer…")
            return
        self.attention = 0
        self.jeu = True
        self.reprendre_balle()
        self.dire("LA BALLE !! Wouf wouf !", 40)

    def arreter_jeu(self, texte=None):
        if not self.jeu:
            return
        self.jeu = False
        self.balle = False
        b = self.balle_jeu
        b.mode = "cachee"
        b.unsetCursor()
        b.hide()
        self.changer("assis")
        if texte:
            self.dire(texte)

    def reprendre_balle(self):
        """La balle revient se coller au pointeur."""
        b = self.balle_jeu
        self.balle = False
        b.mode = "curseur"
        c = QCursor.pos()
        b.placer(c.x(), c.y())
        b.setCursor(Qt.BlankCursor)      # la balle remplace le pointeur
        b.show()
        b.raise_()
        b.update()
        self.etat = "observe"
        self.immobile = 8

    def clic_balle(self):
        b = self.balle_jeu
        if b.mode == "curseur":
            self.lancer_balle()
        elif b.mode == "vol":            # clic sur la balle qui roule : on la reprend
            self.reprendre_balle()

    def lancer_balle(self):
        b = self.balle_jeu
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

    def physique_balle(self):
        b, R = self.balle_jeu, Balle.R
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
        if b.by >= plancher:                             # sol : rebonds puis roule
            b.by = plancher
            if b.vy > 3:
                b.vy = -b.vy * 0.55
                b.vx *= 0.85
            else:
                b.vy = 0.0
                b.vx *= 0.94
        b.au_sol = b.vy == 0 and b.by >= plancher
        if b.au_sol and abs(b.vx) < 0.2:
            b.vx = 0.0
        b.rot += b.vx / R
        b.update()

    def basculer_sommeil(self):
        self.arreter_jeu()
        self.changer("debout", 50) if self.etat == "dort" else self.changer("dort")

    def renommer(self):
        nom, ok = QInputDialog.getText(None, "Nom du chien", "Comment s'appelle ton chien ?",
                                       text=self.nom)
        if ok and nom.strip():
            self.nom = nom.strip()
            self.sauver()
            self.dire(f"{self.nom} ? Wouf ! J'aime bien !")

    def parler(self):
        r = self.ecran_sous()
        y = self.fy + H - 130 - self.saisie.height()
        x = max(r.left() + 160, min(r.right() - 160, self.fx + W / 2))
        self.saisie.ouvrir(x, max(r.top(), y), self.nom)

    def on_message(self, texte):
        self.arreter_jeu()
        if self.etat in ("dort", "porte", "rapporte", "chasse"):
            self.balle = False
        self.changer("ecoute", int(90 / TICK))    # attend la réponse (90 s maximum)
        self.dire("…", 9999)
        contexte = (f"(Contexte : il est {time.strftime('%H:%M')}, ton ventre est rempli à "
                    f"{100 - self.faim:.0f} %, ton énergie est à {self.energie:.0f} %, "
                    f"tu étais {NOMS_ETATS.get(self.etat, self.etat)}.)")
        v = self.voisin.etat
        if v:
            contexte = contexte[:-2] + (f", et {v['nom']}, le chat qui partage l'écran avec toi, "
                                        f"est {v['desc']}.)")
        self.cerveau.demander(texte, contexte, self.nom, self.faim, self.energie)

    def on_reponse(self, texte, action):
        self.dire(texte)
        if action == "content":
            self.changer("content", 90)
            self.coeur()
        elif action == "aboie":
            self.changer("aboie", 50)
        elif action == "dort" and self.energie < 60:
            self.changer("dort")
        elif action in ("renifle", "gratte"):
            self.changer(action)
        else:
            self.changer("assis", 150)

    # ------------------------------------------------------------ le voisin (le chat)
    def echanger_voisin(self):
        """Publie l'état du chien, lit celui du chat et réagit à ce qu'il fait."""
        self.voisin.publier(espece="chien", nom=self.nom, x=self.fx + W / 2, sol=self.sol() + H,
                            etat=self.etat, desc=NOMS_ETATS.get(self.etat, self.etat),
                            dir=self.dir, energie=self.energie, jeu=self.jeu)
        avant = self.voisin.etat
        evts = self.voisin.lire()
        v = self.voisin.etat
        self.cerveau.hors_ligne.voisin = v["nom"] if v else None
        if v and not avant:
            self.salut_voisin = 0.0               # il vient d'arriver : on ira le renifler bientôt
        for evt in evts:
            self.evt_voisin(evt.get("type"), v)
        if v and avant and v["etat"] != avant["etat"]:
            self.voisin_change(v["etat"], v)

    def dist_voisin(self, v):
        """Distance horizontale jusqu'au chat, ou None s'il n'est pas là ou pas au même niveau."""
        if not v or abs(v["sol"] - (self.sol() + H)) > 40:   # sol de l'écran (même en plein saut)
            return None
        return v["x"] - (self.fx + W / 2)

    def libre(self):
        return (not self.jeu and not self.attention and self.drag is None
                and self.etat in ("assis", "debout", "marche", "renifle", "gratte", "content", "reclame"))

    def evt_voisin(self, type_, v):
        """Le chat nous « dit » quelque chose."""
        nom = v["nom"] if v else "le chat"
        if type_ == "feule" and self.etat in ("course_chat", "va_voir", "renifle"):
            self.changer("penaud", 110)
            self.dire(random.choice([f"*oreilles basses* … pardon {nom}…", "*recule tout penaud*",
                                     f"Ouïe ! {nom} fait peur…"]), 60)
        elif type_ == "frotte" and not self.jeu and self.etat not in ("dort", "porte"):
            self.salut_voisin = time.time()
            self.changer("content", 90)
            for _ in range(3):
                self.coeur()
            self.dire(random.choice([f"Wouf ! {nom} m'aime bien !", "*remue la queue à fond*",
                                     f"*lèche {nom}* … il a pas trop aimé."]), 50)

    def voisin_change(self, etat, v):
        """Le chat vient de changer d'activité : le chien réagit (parfois)."""
        d = self.dist_voisin(v)
        if not self.libre() or self.bulle_t:
            return
        nom = v["nom"]
        if etat == "miaule" and d is not None and abs(d) < 600 and random.random() < 0.6:
            self.dir = 1 if d > 0 else -1
            self.changer("ecoute", 50)
            self.dire(random.choice(["Wouf ? *penche la tête*", f"{nom} a dit quelque chose !"]), 40)
        elif etat in ("poursuit", "cherche") and random.random() < 0.3:
            self.dire(random.choice(["Moi aussi je veux jouer ! Wouf !", f"Hé ! C'est MA balle, ça, {nom} !",
                                     "*regarde la pelote passer en frétillant*"]), 50)
        elif etat == "mange" and d is not None and abs(d) < 500 and random.random() < 0.5:
            self.dire(random.choice([f"*lorgne la gamelle de {nom}*", "Ça sent bon… je peux goûter ?"]), 50)
        elif etat == "gros_dos" and d is not None and abs(d) < 300:
            self.dire("Wouf ?! *recule*", 30)

    def logique_voisin(self):
        """Renvoie True si le chien est occupé avec le chat."""
        v, e = self.voisin.etat, self.etat
        d = self.dist_voisin(v)
        if e in ("va_voir", "course_chat", "rejoint"):
            if d is None:                             # le chat est parti (ou a changé d'écran)
                self.changer("assis")
                return True
            cote = 1 if d > 0 else -1
            if e == "course_chat":
                self.halete = 200
                self.duree -= 1
                self.courir_vers(v["x"] - W / 2 - cote * 70, 5.5 * VITESSE_COURSE)
                if self.duree < 190 and v["etat"] not in ("fuit", "gros_dos"):
                    self.changer("assis", 150)        # le chat n'a pas voulu jouer
                    self.dire(f"{v['nom']} veut pas jouer…", 40)
                elif self.duree <= 0:
                    self.changer("assis", 150)
                    self.dire(random.choice(["*halète* … trop rapide, ce chat !",
                                             "*halète* Wouf ! C'était drôle !"]), 50)
            elif self.courir_vers(v["x"] - W / 2 - cote * (100 if e == "rejoint" else 120), 2.2):
                self.dir = cote
                if e == "va_voir":
                    self.changer("renifle", 80)
                    self.voisin.envoyer("renifle")
                    self.dire(f"*snif snif* … {v['nom']} !", 40)
                else:
                    self.changer("dort")
                    self.dire(f"*se couche contre {v['nom']}* …", 60)
                    self.coeur()
            return True
        if d is None or not self.libre() or random.random() > 0.004:
            return False
        # décisions spontanées (en moyenne toutes les 7 à 8 secondes où il est disponible)
        reveille = v["etat"] not in ("dort", "porte") and not v["jeu"]
        if v["etat"] == "dort" and self.energie < 50:
            self.changer("rejoint", 99999)
        elif reveille and time.time() - self.salut_voisin > 150:
            self.salut_voisin = time.time()
            self.changer("va_voir", 99999)
        elif reveille and self.energie > 50 and random.random() < 0.35:
            self.changer("course_chat", 220)
            self.voisin.envoyer("chasse")
            self.dire(random.choice([f"WOUF ! Je t'attrape, {v['nom']} !", "On joue à chat ! WOUF !"]), 40)
            self.sauter(8)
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
        if self.balle_jeu.mode == "vol":
            self.physique_balle()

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
                self.soulever_poussiere(5, devant=True)          # freinage
            elif abs(vx) > 7 and self.au_sol() and random.random() < 0.12:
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
        if self.halete > 0:
            self.halete -= 1
        if self.bulle_t > 0:
            self.bulle_t -= 1
            if self.bulle_t == 0:
                self.bulle.hide()
        for c in self.coeurs:
            c[1] -= 1.2
            c[2] -= 1
        self.coeurs = [c for c in self.coeurs if c[2] > 0]

    def logique_jeu(self, cur):
        b = self.balle_jeu
        cx = self.fx + W / 2
        if self.energie < 12:
            self.arreter_jeu("*s'allonge* … trop fatigué pour jouer…")
            self.changer("dort")
            return

        if b.mode == "curseur":
            b.placer(cur.x(), cur.y())
            self.calc_regard(cur.x(), cur.y())
            if self.immobile * TICK > JEU_ENNUI:
                self.arreter_jeu("*s'ennuie* … on joue plus ?")
                return
            d = 1 if cur.x() > cx else -1
            if self.immobile < 8:                    # la souris bouge : il court derrière et saute
                self.etat = "poursuit"
                self.courir_vers(cur.x() - W / 2 - d * BOUCHE_X, 6.0 * VITESSE_COURSE)
                self.dir = d                             # reste tourné vers la balle, même en reculant
                mx, my = self.bouche()
                h = my - cur.y()                     # hauteur de la balle au-dessus de sa gueule
                if self.au_sol() and abs(cur.x() - mx) < 90 and h > 15:
                    if random.random() < (0.12 if h < 260 else 0.05):   # trop haut : il bondit quand même
                        self.sauter(min(20.0, math.sqrt(2.4 * (h + 15))), 3)
                if math.hypot(cur.x() - mx, cur.y() - my) < 26 and self.bulle_t == 0:
                    self.dire("*clac !*", 20)
            elif abs(cur.x() - cx) > 300:            # immobile mais loin : il se rapproche
                self.etat = "poursuit"
                self.courir_vers(cur.x() - W / 2 - d * 180, 3.5 * VITESSE_COURSE)
            else:                                    # la souris s'arrête : il observe
                self.etat = "observe"
                if abs(cur.x() - cx) > 25:
                    self.dir = d
                if self.bulle_t == 0 and random.random() < 0.004:
                    self.dire(random.choice(["*fixe la balle*", "*frétille*", "Lance ! Lance !",
                                             "*ne quitte pas la balle des yeux*"]), 45)

        elif b.mode == "vol":                        # la balle est lancée : il la cherche
            self.etat = "cherche"
            self.cherche_t += 1
            self.calc_regard(b.bx, b.by)
            d = 1 if b.bx > cx else -1
            self.courir_vers(b.bx - W / 2 - d * BOUCHE_X, 7.0 * VITESSE_COURSE)
            self.dir = d                             # reste tourné vers la balle, même en reculant
            mx, my = self.bouche()
            if (self.au_sol() and abs(b.bx - mx) < 90 and 30 < my - b.by < 250
                    and b.vy > -6 and random.random() < 0.25):
                self.sauter(min(20.0, math.sqrt(2.4 * (my - b.by + 10))), 3)
            if (math.hypot(b.bx - mx, b.by - my) < 34
                    or (b.au_sol and abs(b.bx - mx) < 24 and self.au_sol())):
                b.mode = "gueule"
                b.hide()
                self.balle = True
                self.etat = "rapporte"
                self.dire("*chomp* !", 25)
            elif self.cherche_t * TICK > 20:
                self.dire("*cherche partout* … elle est où ?", 60)
                self.reprendre_balle()

        elif b.mode == "gueule":                     # il te la rapporte
            self.etat = "rapporte"
            self.calc_regard(cur.x(), cur.y())
            d = 1 if cur.x() > cx else -1
            if self.courir_vers(cur.x() - W / 2 - d * 110, 5.0 * VITESSE_COURSE):
                self.dir = d
                self.halete = 200
                self.reprendre_balle()
                self.dire(random.choice(["Encore ! Encore !", "*lâche la balle* Wouf !",
                                         "Re-lance ! Re-lance !"]), 50)

    def logique_attention(self, cur, inactif):
        """Renvoie True s'il est occupé à te réclamer de l'attention."""
        e = self.etat
        if self.attention and inactif < 2:           # tu es revenu !
            if self.attention < 3 or e == "dort":
                self.changer("content", 100)
                for _ in range(3):
                    self.coeur()
                self.dire(random.choice(["Tu es là !! Wouf !", "Enfin ! On joue ?",
                                         "*te fait la fête*"]))
            self.attention = 0
            return True
        if (not self.attention and inactif >= ATTENTION_APRES and self.energie > 15
                and e in ("assis", "debout", "marche", "renifle", "gratte", "aboie",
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
            self.dire("*soupire et se couche* …", 80)
            return True
        if inactif >= ABOIE_APRES:
            self.attention = 2
        humain = self.cerveau.hors_ligne.humain or "toi"
        if e == "attention":                         # il vient sous ton pointeur
            d = 1 if cur.x() > self.fx + W / 2 else -1
            if self.courir_vers(cur.x() - W / 2 - d * 90, 3.0):
                self.dir = d
                self.changer("attend", 99999)
        elif e == "attend":                          # assis, il te fixe et réclame
            self.calc_regard(cur.x(), cur.y())
            if abs(cur.x() - (self.fx + W / 2)) > 200:
                self.changer("attention", 99999)
            elif self.t % 230 == 0:
                if self.attention == 1:
                    self.dire(random.choice([
                        "*te regarde fixement* 👀", "Hé… tu joues avec moi ?", "*gémit doucement*",
                        "*pousse ta main avec son museau*", "{h} ? … {h} ?", "Je m'ennuie…",
                    ]).format(h=humain), 70)
                else:
                    self.dire(random.choice(["WOUF ! Hé ho !", "WOUF WOUF ! Regarde-moi !",
                                             "*aboie et tourne en rond*", "{h} ! WOUF !"]).format(h=humain), 50)
                    self.sauter(8)
        else:
            self.changer("attention", 99999)
        return True

    def logique_normale(self, cur, vit, inactif):
        if self.logique_attention(cur, inactif) or self.logique_voisin():
            return
        e = self.etat
        dx = cur.x() - (self.fx + W / 2)

        # une souris qui bouge vite attire son attention (s'il est en forme)
        if (vit > 40 and e in ("assis", "debout", "marche", "renifle")
                and self.energie > 20 and self.faim < 85 and random.random() < 0.25):
            self.changer("chasse", 200)
            self.dire("!", 25)
            e = "chasse"

        if e == "marche":
            if not self.avancer(self.dir * (1.0 if self.triste() else 1.6)):
                self.dir = -self.dir
            self.pas += 0.18
        elif e == "explore":
            self.pas += 0.2
            if self.courir_vers(self.cible_x, 2.2):
                self.changer("renifle")
                self.dire("*snif snif* Ça sent le nouveau ici !")
        elif e == "renifle":
            if random.random() < 0.5 and self.avancer(self.dir * 0.5):
                self.pas += 0.06
            if random.random() < 0.01:
                self.dire("snif snif", 40)
        elif e == "chasse":
            arrive = self.courir_vers(cur.x() - W / 2, 5.5 * VITESSE_COURSE)
            self.halete = 200
            if arrive and vit < 5:
                self.changer("assis", 150)
                self.dire("Wouf !", 35)
        elif e == "aboie":
            if abs(dx) > 40:
                self.dir = 1 if dx > 0 else -1
            if self.t % 20 == 0 and self.bulle_t == 0:
                self.dire("Wouf !", 12)
        elif e == "content":
            if self.t % 12 == 0:
                self.coeur()
            if self.au_sol() and random.random() < 0.04:
                self.sauter(7)
        elif e == "mange":
            self.faim = max(0.0, self.faim - 0.5)
            if self.t % 40 == 0:
                self.dire("*crunch crunch*", 25)
        elif e in ("assis", "debout", "reclame", "ecoute"):
            if abs(dx) > 60 and random.random() < (0.2 if e != "assis" else 0.03):
                self.dir = 1 if dx > 0 else -1
            if e == "reclame" and self.t % 90 == 0:
                self.dire(random.choice(["*gémit*", "J'ai faim…", "Ouiiin… 🍖 ?",
                                         "*regarde sa gamelle vide*"]), 50)

        # petites pensées spontanées liées aux besoins
        if self.bulle_t == 0 and e not in ("dort", "ecoute") and random.random() < 0.0015:
            if self.energie < 25:
                self.dire("*bâille*", 40)
            elif self.faim > 70:
                self.dire("Mon ventre fait grrr…", 50)

        if e != "explore":
            self.duree -= 1
            if self.duree <= 0:
                if e == "dort":
                    self.changer("etire", 45)
                    self.dire("*s'étire* … *bâille*", 45)
                elif e == "mange":
                    self.changer("content", 60)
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

        b = self.balle_jeu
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
        self.ecrase = min(0.25, v * 0.017)
        if v > 9:
            self.soulever_poussiere(6)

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
        w = self.poids
        wa, wc, wj = w["assis"], w["couche"], w["jeu"]
        total = wa + wc + wj
        if total > 1:
            wa, wc, wj = wa / total, wc / total, wj / total
        wd = max(0.0, 1.0 - wa - wc - wj)
        D, A, C, J = POSES["debout"], POSES["assis"], POSES["couche"], POSES["jeu"]
        return {k: D[k] * wd + A[k] * wa + C[k] * wc + J[k] * wj for k in D}, wd

    def angle_tete_cible(self):
        e, t = self.etat, self.ta
        if e == "gratte":
            return -18.0
        if e in ("ecoute", "reclame"):
            return -16 + math.sin(t * 0.07) * 5           # tête penchée
        if e == "attend":
            return self.regard
        if e == "dort":
            return 0.0
        if e == "assis":
            return math.sin(t * 0.05) * 4
        return {
            "renifle": 35 + math.sin(t * 0.6) * 4,
            "aboie": -25.0 if self.t % 20 < 5 else -10.0,
            "content": -8.0,
            "chasse": 5.0,
            "porte": 10.0,
            "mange": 55 + math.sin(t * 0.8) * 6,
            "observe": self.regard,
            "poursuit": self.regard,
            "cherche": self.regard,
            "rapporte": self.regard * 0.5,
            "etire": -12.0,
            "penaud": 16.0,
        }.get(e, math.sin(self.pas_aff * 2) * 3)

    def animer(self):
        """Met à jour tout ce qui bouge en douceur, à chaque image."""
        e = self.etat
        cibles = {"assis": e in ASSIS, "couche": e == "dort", "jeu": e in ("observe", "etire"),
                  "mange": e == "mange", "gratte": e == "gratte"}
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

        # oreilles : un ressort qui réagit aux sauts et aux atterrissages
        if e in COURSE and self.allure > 0.3:
            cible = 50 + 14 * math.sin(self.ta * 0.9)
        elif e in ("dort", "penaud") or self.triste():
            cible = 40.0
        elif e in ("ecoute", "observe", "attend"):
            cible = 0.0
        else:
            cible = 15.0
        choc = max(-15.0, min(15.0, -(self.vy - self.vy_vu) * 0.5))
        self.vy_vu = self.vy
        self.oreille_v += (cible - self.oreille) * 0.1 - self.oreille_v * 0.2 + choc
        if e != "dort" and random.random() < 0.003:
            self.oreille_v += random.choice((-7, 7))              # petit frémissement
        self.oreille = max(-30.0, min(95.0, self.oreille + self.oreille_v))

        # queue : la vitesse et l'amplitude changent sans à-coup
        vitesse, amp = QUEUE.get(e, (0.25, 0.25))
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
        p.drawRoundedRect(QRectF(-5, 0, 11, long), 5, 5)
        p.drawEllipse(QRectF(-6, long - 7, 15, 9))
        p.restore()

    def queue(self, p, x, y, base, courbe):
        a = base + math.sin(self.queue_phase) * self.queue_amp
        b = a + courbe
        mid = QPointF(x + 16 * math.cos(a), y + 16 * math.sin(a))
        bout = QPointF(mid.x() + 16 * math.cos(b), mid.y() + 16 * math.sin(b))
        chemin = QPainterPath(QPointF(x, y))
        chemin.quadTo(mid, bout)
        p.save()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(CONTOUR, 10, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(chemin)
        p.setPen(QPen(PELAGE, 7, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(chemin)
        p.restore()

    def tete(self, p, x, y, angle, yeux):
        e = self.etat
        langue = ((e in ("chasse", "content", "aboie", "poursuit", "cherche", "course_chat")
                   or self.halete > 0)
                  and not self.balle and e != "mange")
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        self.ovale(p, -14, -6, 26, 30, PELAGE)                     # cou
        p.setBrush(COLLIER)
        p.drawRoundedRect(QRectF(-15, 8, 28, 7), 3, 3)              # collier
        self.ovale(p, -6, -30, 38, 36, PELAGE)                     # crâne
        if langue:
            self.ovale(p, 30, -2, 11, 16 + math.sin(self.ta * 0.5) * 2, LANGUE)
        self.ovale(p, 18, -16, 32, 20, MUSEAU)                     # museau
        truffe = math.sin(self.ta * 1.7) * 0.9 if e == "renifle" else 0.0
        p.setBrush(Qt.black)
        p.drawEllipse(QRectF(44, -17 + truffe, 10, 8))              # truffe
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(30, -10, 14, 10), 200 * 16, 120 * 16)      # bouche
        if yeux == "fermes":
            p.drawArc(QRectF(9, -24, 10, 7), 200 * 16, 140 * 16)
        elif yeux == "heureux":                                      # yeux en ^ ^
            p.drawArc(QRectF(9, -26, 10, 9), 20 * 16, 140 * 16)
        elif yeux == "mi":                                           # yeux mi-clos
            p.setBrush(Qt.black)
            p.drawEllipse(QRectF(10, -21, 8, 5))
            p.drawLine(QPointF(9, -21), QPointF(19, -21.5))
        else:
            p.setBrush(Qt.black)
            p.drawEllipse(QRectF(10, -25, 8, 9))
            p.setBrush(Qt.white)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(14, -23, 3, 3))
            p.setPen(QPen(CONTOUR, 1.5))
        if self.balle:
            p.setBrush(QColor("#c6e83a"))
            p.drawEllipse(QRectF(36, -4, 17, 17))
        p.save()                                                     # oreille
        p.translate(6, -26)
        p.rotate(self.oreille)
        self.ovale(p, -7, 0, 16, 32, OREILLE)
        p.restore()
        p.restore()

    def gamelle(self, p):
        if self.faim > 3:                                            # croquettes
            p.setBrush(QColor("#8a5a2b"))
            p.drawEllipse(QRectF(58, -23, 32, 9))
        p.setBrush(QColor("#2d7dd2"))
        p.drawPolygon(QPolygonF([QPointF(52, -19), QPointF(96, -19),
                                 QPointF(90, 0), QPointF(58, 0)]))

    def angles_pattes(self, wd):
        """Angles (avant proche, avant loin, arrière proche, arrière loin) : trot, galop, saut."""
        if self.etat == "porte":                                     # pattes qui pendouillent
            d = math.sin(self.ta * 0.2) * 12
            return (-d * wd, d * wd, d * wd, -d * wd)
        s = self.pas_aff
        tr = math.sin(s) * 25
        trot = (-tr, tr, tr, -tr)                                    # pattes en diagonale
        galop = (math.sin(s) * 42, math.sin(s + 0.5) * 42,           # avant ensemble,
                 math.sin(s + 2.4) * 42, math.sin(s + 2.9) * 42)     # arrière ensemble
        g = self.galop
        au_sol = [(trot[i] * (1 - g) + galop[i] * g) * self.allure for i in range(4)]
        en_air = (-45, -38, 35, 30) if self.vy < 0 else (-20, -15, 15, 12)
        A = self.air
        return tuple((au_sol[i] * (1 - A) + en_air[i] * A) * wd for i in range(4))

    def dessiner_chien(self, p, P, wd):
        e, t = self.etat, self.ta
        wm, wg = self.poids["mange"], self.poids["gratte"]
        a_av, a_av2, a_ar, a_ar2 = self.angles_pattes(wd)

        self.patte(p, P["ar2_x"], P["ar2_y"], P["ar2_l"], P["ar2_a"] + a_ar2, OMBRE)
        self.patte(p, P["av2_x"], P["av2_y"], P["av2_l"], P["av2_a"] + a_av2, OMBRE)
        base = P["queue_a"] + (0.5 * wd if self.triste() or e == "penaud" else 0.0)
        self.queue(p, P["queue_x"], P["queue_y"], base, P["queue_c"])
        # patte avant proche dessinée avant le corps : son attache reste cachée dans le poitrail
        self.patte(p, P["av_x"], P["av_y"], P["av_l"], P["av_a"] + a_av, PELAGE)

        respire = math.sin(t * (0.05 if e == "dort" else 0.09)) * (1.6 if e == "dort" else 0.8)
        p.save()                                                     # corps
        p.translate(P["corps_x"], P["corps_y"])
        p.rotate(P["corps_a"])
        self.ovale(p, -P["corps_w"] / 2, -(P["corps_h"] + respire) / 2,
                   P["corps_w"], P["corps_h"] + respire, PELAGE)
        p.restore()
        r = P["cuisse_r"]                                            # cuisse (assis, couché)
        if r > 4:                                                    # son contour apparaît en fondu
            c = QColor(CONTOUR)
            c.setAlphaF(min(1.0, (r - 4) / 14))
            p.save()
            p.setPen(QPen(c, 1.5))
            self.ovale(p, P["cuisse_x"] - r, P["cuisse_y"] - r, 2 * r, 2 * r, PELAGE)
            p.restore()

        x, y, lg, ang = P["ar_x"], P["ar_y"], P["ar_l"], P["ar_a"] + a_ar
        if wg > 0.01:                                                # la patte qui gratte
            cible = -110 + math.sin(t * 1.4) * 18
            x, y, lg, ang = (x + (-18 - x) * wg, y + (-34 - y) * wg,
                             lg + (30 - lg) * wg, ang + (cible - ang) * wg)
        self.patte(p, x, y, lg, ang, PELAGE)

        if e in ("dort", "gratte") or self.cligne > 0:
            yeux = "fermes"
        elif e == "content":
            yeux = "heureux"
        elif self.energie < 25:
            yeux = "mi"
        else:
            yeux = "ouverts"
        tx = P["tete_x"] + (40 - P["tete_x"]) * wm                   # tête vers la gamelle
        ty = P["tete_y"] + (-56 - P["tete_y"]) * wm
        self.tete(p, tx, ty, P["tete_a"] + self.tete_a, yeux)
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
            p.drawEllipse(QPointF(W / 2, H - 4 + hauteur), 55 * s, 6 * s)
        for x, y, _, _, r, vie, vmax in self.poussiere:              # poussière
            p.setBrush(QColor(150, 138, 120, int(110 * vie / vmax)))
            p.drawEllipse(QPointF(x - self.ax, y - self.ay), r, r * 0.7)

        # galop : le corps monte, descend et tangue ; saut : il s'étire puis s'écrase
        bob = -abs(math.sin(self.pas_aff)) * (1.5 + 5 * self.galop) * self.allure * wd
        tangage = math.sin(self.pas_aff + 1.2) * 5 * self.galop * self.allure * wd
        tangage += max(-12.0, min(10.0, self.vy * 0.8)) * self.air
        k = max(-0.06, min(0.12, -self.vy * 0.01)) * self.air
        sy = (1 + k) * (1 - 0.12 * self.accroupi) * (1 - self.ecrase)
        sx = (1 - k * 0.5) * (1 + 0.06 * self.accroupi) * (1 + self.ecrase * 0.6)
        f = math.copysign(max(0.12, abs(self.face)), self.face)       # demi-tour

        p.save()
        p.translate(W / 2, H - 4 + bob)
        p.scale(f * sx, sy)
        p.translate(0, -45)
        p.rotate(tangage)
        p.translate(0, 45)
        p.setPen(QPen(CONTOUR, 1.5))
        self.dessiner_chien(p, P, wd)
        p.restore()

        if e == "dort":
            p.setPen(QColor("#335"))
            for i in range(3):
                k = (self.ta * 0.02 + i / 3) % 1
                p.setFont(QFont("Sans", int(9 + 8 * k), QFont.Bold))
                p.drawText(QPointF(W / 2 + self.dir * (40 + 20 * k), H - 50 - 50 * k), "z")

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
                self.balle = False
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
            self.changer("debout", 60)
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
        m.addAction(f"🐶 {self.nom}  ·  {self.caresses} caresses").setEnabled(False)
        m.addAction(f"🍖 Ventre    {barre(100 - self.faim)}").setEnabled(False)
        m.addAction(f"⚡ Énergie   {barre(self.energie)}").setEnabled(False)
        m.addSeparator()
        m.addAction("💬 Parler", self.parler)
        m.addAction("🤚 Caresser", self.caresser)
        m.addAction("🍖 Nourrir", self.nourrir)
        if self.jeu:
            m.addAction("🎾 Arrêter de jouer", lambda: self.arreter_jeu("Ooooh… déjà ?"))
        else:
            m.addAction("🎾 Jouer à la balle", self.jouer)
        m.addAction("☀️ Réveiller" if self.etat == "dort" else "😴 Dodo", self.basculer_sommeil)
        m.addAction("✏️ Changer son nom", self.renommer)
        m.addSeparator()
        m.addAction("❌ Quitter", QApplication.quit)
        m.exec(ev.globalPos())


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    chien = Chien(dessous="--dessous" in sys.argv)
    app.aboutToQuit.connect(chien.sauver)
    app.aboutToQuit.connect(chien.voisin.quitter)
    chien.show()
    sys.exit(app.exec())
