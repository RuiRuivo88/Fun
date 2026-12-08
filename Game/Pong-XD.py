import pygame
import sys
import random
import math

pygame.init()

# ---------------- CONFIG ----------------
WIDTH, HEIGHT = 800, 500
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Pong Classique")

WHITE = (255, 255, 255)
GREY = (120, 120, 120)
BLACK = (0, 0, 0)

FPS = 60

# Raquettes
PADDLE_W, PADDLE_H = 10, 70
PADDLE_SPEED = 6

# Balle
BALL_SIZE = 10
BALL_SPEED = 5          # vitesse de départ
BALL_SPEED_UP = 0.4     # accélération à chaque touche de raquette
BALL_MAX_SPEED = 12
MAX_BOUNCE_ANGLE = math.radians(55)

# IA (un peu plus lente que le joueur pour qu'elle soit battable)
AI_SPEED = 4.5
AI_DEAD_ZONE = 12

# Score
MAX_SCORE = 10
SERVE_DELAY = 1000      # ms d'attente avant chaque service

# ---------------- TOUCHES ----------------
# On utilise les SCANCODES (position physique de la touche) et non les
# keycodes : les contrôles marchent donc pareil en QWERTZ suisse,
# AZERTY français ou QWERTY.
#   Clavier suisse romand (QWERTZ) : W = haut, S = bas  (main gauche)
#   Flèches haut / bas pour le joueur de droite
KEY_LEFT_UP = pygame.KSCAN_W      # touche "W" en QWERTZ (= "Z" en AZERTY)
KEY_LEFT_DOWN = pygame.KSCAN_S
KEY_RIGHT_UP = pygame.KSCAN_UP
KEY_RIGHT_DOWN = pygame.KSCAN_DOWN

# ---------------- OBJETS ----------------
left = pygame.Rect(20, HEIGHT // 2 - PADDLE_H // 2, PADDLE_W, PADDLE_H)
right = pygame.Rect(WIDTH - 30, HEIGHT // 2 - PADDLE_H // 2, PADDLE_W, PADDLE_H)
ball = pygame.Rect(0, 0, BALL_SIZE, BALL_SIZE)

# Position / vitesse de la balle en flottants (plus précis que le Rect)
ball_x = ball_y = 0.0
vel_x = vel_y = 0.0
ball_speed = BALL_SPEED
serve_time = 0

left_score = 0
right_score = 0
mode = "AI"
paused = False

pressed = set()   # scancodes actuellement enfoncés

font = pygame.font.SysFont("Arial", 30)
small_font = pygame.font.SysFont("Arial", 20)
big_font = pygame.font.SysFont("Arial", 60)

clock = pygame.time.Clock()


# ---------------- OUTILS ----------------
def quit_game():
    pygame.quit()
    sys.exit()


def blit_center(surface, y):
    WIN.blit(surface, (WIDTH // 2 - surface.get_width() // 2, y))


def is_key(e, *chars, keys=()):
    """Teste une touche par son caractère (indépendant du clavier) ou son keycode."""
    return e.unicode.lower() in chars or e.key in keys


# ---------------- MENU ----------------
def menu():
    global mode
    while True:
        clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            if e.type == pygame.KEYDOWN:
                if is_key(e, "1", keys=(pygame.K_1, pygame.K_KP1)):
                    mode = "AI"
                    return
                if is_key(e, "2", keys=(pygame.K_2, pygame.K_KP2)):
                    mode = "PVP"
                    return
                if e.key == pygame.K_ESCAPE:
                    quit_game()

        WIN.fill(BLACK)
        blit_center(big_font.render("PONG", True, WHITE), 100)
        blit_center(font.render("1 : Solo (contre l'IA)", True, WHITE), 220)
        blit_center(font.render("2 : 2 Joueurs", True, WHITE), 270)
        blit_center(small_font.render("Gauche : W / S    Droite : flèches haut / bas", True, GREY), 360)
        blit_center(small_font.render("P : pause    Échap : menu / quitter", True, GREY), 390)
        blit_center(small_font.render(f"Premier à {MAX_SCORE} points", True, GREY), 420)
        pygame.display.update()


# ---------------- RESET ----------------
def reset_paddles():
    left.centery = HEIGHT // 2
    right.centery = HEIGHT // 2


def reset_ball(direction=None):
    """Replace la balle au centre et prépare le service."""
    global ball_x, ball_y, vel_x, vel_y, ball_speed, serve_time
    ball_speed = BALL_SPEED
    ball_x = WIDTH / 2 - BALL_SIZE / 2
    ball_y = HEIGHT / 2 - BALL_SIZE / 2
    ball.topleft = (round(ball_x), round(ball_y))

    if direction is None:
        direction = random.choice((1, -1))
    angle = random.uniform(-math.radians(35), math.radians(35))
    vel_x = direction * ball_speed * math.cos(angle)
    vel_y = ball_speed * math.sin(angle)
    serve_time = pygame.time.get_ticks() + SERVE_DELAY


def new_game():
    global left_score, right_score, paused
    left_score = right_score = 0
    paused = False
    pressed.clear()
    reset_paddles()
    reset_ball()


# ---------------- IA ----------------
def ai_move():
    # Si la balle s'éloigne, l'IA revient doucement au centre
    target = ball.centery if vel_x > 0 else HEIGHT // 2
    diff = target - right.centery
    if abs(diff) > AI_DEAD_ZONE:
        right.y += round(max(-AI_SPEED, min(AI_SPEED, diff)))
    right.clamp_ip(WIN.get_rect())


# ---------------- INPUT ----------------
def move_players():
    dy = (KEY_LEFT_DOWN in pressed) - (KEY_LEFT_UP in pressed)
    left.y += dy * PADDLE_SPEED
    left.clamp_ip(WIN.get_rect())

    if mode == "PVP":
        dy = (KEY_RIGHT_DOWN in pressed) - (KEY_RIGHT_UP in pressed)
        right.y += dy * PADDLE_SPEED
        right.clamp_ip(WIN.get_rect())


# ---------------- PHYSIQUE ----------------
def bounce_on_paddle(paddle, direction):
    """Rebond dont l'angle dépend de l'endroit où la balle touche la raquette."""
    global vel_x, vel_y, ball_speed, ball_x
    ball_speed = min(BALL_MAX_SPEED, ball_speed + BALL_SPEED_UP)
    offset = (ball.centery - paddle.centery) / (PADDLE_H / 2)   # -1 .. 1
    offset = max(-1, min(1, offset))
    angle = offset * MAX_BOUNCE_ANGLE
    vel_x = direction * ball_speed * math.cos(angle)
    vel_y = ball_speed * math.sin(angle)
    # Sort la balle de la raquette pour éviter qu'elle reste collée
    ball_x = paddle.right if direction > 0 else paddle.left - BALL_SIZE


def move_ball():
    global vel_y, ball_x, ball_y, left_score, right_score

    if pygame.time.get_ticks() < serve_time:
        return

    ball_x += vel_x
    ball_y += vel_y

    # rebond haut / bas (on recale la balle pour ne pas rester coincé)
    if ball_y <= 0:
        ball_y = 0
        vel_y = abs(vel_y)
    elif ball_y + BALL_SIZE >= HEIGHT:
        ball_y = HEIGHT - BALL_SIZE
        vel_y = -abs(vel_y)

    ball.topleft = (round(ball_x), round(ball_y))

    # collisions raquettes (seulement si la balle va vers la raquette)
    if vel_x < 0 and ball.colliderect(left):
        bounce_on_paddle(left, 1)
    elif vel_x > 0 and ball.colliderect(right):
        bounce_on_paddle(right, -1)

    ball.topleft = (round(ball_x), round(ball_y))

    # points : le perdant du point reçoit le service
    if ball.right < 0:
        right_score += 1
        reset_ball(direction=-1)
    elif ball.left > WIDTH:
        left_score += 1
        reset_ball(direction=1)


# ---------------- DRAW ----------------
def draw():
    WIN.fill(BLACK)

    # ligne centrale en pointillés
    for y in range(0, HEIGHT, 30):
        pygame.draw.rect(WIN, GREY, (WIDTH // 2 - 1, y + 5, 2, 15))

    pygame.draw.rect(WIN, WHITE, left)
    pygame.draw.rect(WIN, WHITE, right)
    pygame.draw.ellipse(WIN, WHITE, ball)

    WIN.blit(font.render(str(left_score), True, WHITE), (WIDTH // 4, 20))
    rs = font.render(str(right_score), True, WHITE)
    WIN.blit(rs, (3 * WIDTH // 4 - rs.get_width(), 20))

    label = "Solo" if mode == "AI" else "2 Joueurs"
    WIN.blit(small_font.render(label, True, GREY), (10, HEIGHT - 28))

    if paused:
        blit_center(big_font.render("PAUSE", True, WHITE), HEIGHT // 2 - 40)
        blit_center(small_font.render("P pour reprendre - Échap pour le menu", True, GREY), HEIGHT // 2 + 30)

    pygame.display.update()


# ---------------- WIN SCREEN ----------------
def winner():
    """Retourne True pour rejouer, False pour revenir au menu."""
    if mode == "AI":
        msg = "Vous gagnez !" if left_score > right_score else "L'IA gagne !"
    else:
        msg = "Gauche gagne !" if left_score > right_score else "Droite gagne !"

    while True:
        clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                    return True
                if e.key == pygame.K_ESCAPE:
                    return False

        WIN.fill(BLACK)
        blit_center(big_font.render(msg, True, WHITE), HEIGHT // 2 - 80)
        blit_center(font.render(f"{left_score} - {right_score}", True, WHITE), HEIGHT // 2)
        blit_center(small_font.render("Espace : rejouer    Échap : menu", True, GREY), HEIGHT // 2 + 60)
        pygame.display.update()


# ---------------- MAIN ----------------
def main():
    global paused
    menu()
    new_game()

    while True:
        clock.tick(FPS)

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                pressed.add(e.scancode)
                if e.key == pygame.K_ESCAPE:
                    menu()
                    new_game()
                elif is_key(e, "p", keys=(pygame.K_PAUSE,)):
                    paused = not paused
            elif e.type == pygame.KEYUP:
                pressed.discard(e.scancode)
            elif e.type == pygame.WINDOWFOCUSLOST:
                pressed.clear()   # évite une touche "collée" en changeant de fenêtre

        if not paused:
            move_players()
            if mode == "AI":
                ai_move()
            move_ball()

        draw()

        if left_score >= MAX_SCORE or right_score >= MAX_SCORE:
            if not winner():
                menu()
            new_game()


if __name__ == "__main__":
    main()
