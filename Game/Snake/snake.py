import pygame
import random
import sys

# --- Constantes ---
COLS, ROWS = 20, 20
CELL = 30
WIDTH = COLS * CELL
HEIGHT = ROWS * CELL
FPS = 60

# Couleurs
BG       = (10, 10, 10)
GRID_DOT = (24, 24, 24)
APPLE    = (255, 48, 48)
APPLE_SH = (255, 180, 180)
HEAD     = (0, 255, 20)
TEXT     = (57, 255, 20)
DIM_TEXT = (80, 80, 80)
OVERLAY  = (0, 0, 0, 200)

SPEEDS = [200, 170, 140, 110, 85, 65]  # ms par tick selon niveau


def get_speed(score):
    idx = min(score // 5, len(SPEEDS) - 1)
    return SPEEDS[idx]


def get_level(score):
    return min(score // 5 + 1, len(SPEEDS))


def random_apple(snake):
    while True:
        pos = (random.randint(0, COLS - 1), random.randint(0, ROWS - 1))
        if pos not in snake:
            return pos


def draw_grid(surface):
    for x in range(COLS):
        for y in range(ROWS):
            pygame.draw.rect(surface, GRID_DOT,
                             (x * CELL + CELL // 2 - 1,
                              y * CELL + CELL // 2 - 1, 2, 2))


def draw_apple(surface, pos):
    cx = pos[0] * CELL + CELL // 2
    cy = pos[1] * CELL + CELL // 2
    pygame.draw.circle(surface, APPLE, (cx, cy), CELL // 2 - 3)
    pygame.draw.circle(surface, APPLE_SH, (cx - 4, cy - 4), 4)


def draw_snake(surface, snake, direction):
    n = len(snake)
    for i, seg in enumerate(snake):
        t = i / max(n - 1, 1)
        g = int(255 * (0.35 + 0.65 * (1 - t)))
        color = (0, g, 0)
        pad = 2 if i > 0 else 1
        rect = pygame.Rect(
            seg[0] * CELL + pad,
            seg[1] * CELL + pad,
            CELL - pad * 2,
            CELL - pad * 2
        )
        pygame.draw.rect(surface, color, rect, border_radius=3)

    # Yeux de la tête
    hx, hy = snake[0]
    dx, dy = direction
    eye_color = (0, 0, 0)
    eye_size = 4
    if dx == 1:
        eyes = [(hx * CELL + CELL - 8, hy * CELL + 6),
                (hx * CELL + CELL - 8, hy * CELL + CELL - 10)]
    elif dx == -1:
        eyes = [(hx * CELL + 4, hy * CELL + 6),
                (hx * CELL + 4, hy * CELL + CELL - 10)]
    elif dy == -1:
        eyes = [(hx * CELL + 6, hy * CELL + 4),
                (hx * CELL + CELL - 10, hy * CELL + 4)]
    else:
        eyes = [(hx * CELL + 6, hy * CELL + CELL - 8),
                (hx * CELL + CELL - 10, hy * CELL + CELL - 8)]
    for ex, ey in eyes:
        pygame.draw.rect(surface, eye_color, (ex, ey, eye_size, eye_size))


def draw_hud(surface, font, score, best, level):
    score_surf = font.render(f"SCORE: {score}", True, TEXT)
    best_surf  = font.render(f"MEILLEUR: {best}", True, TEXT)
    level_surf = font.render(f"NIV: {level}", True, TEXT)
    surface.blit(score_surf, (10, 10))
    bw = best_surf.get_width()
    surface.blit(best_surf, (WIDTH // 2 - bw // 2, 10))
    lw = level_surf.get_width()
    surface.blit(level_surf, (WIDTH - lw - 10, 10))


def draw_overlay(surface, font, big_font, title, lines, button_text):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 210))
    surface.blit(overlay, (0, 0))

    title_surf = big_font.render(title, True, TEXT)
    tw = title_surf.get_width()
    surface.blit(title_surf, (WIDTH // 2 - tw // 2, HEIGHT // 2 - 80))

    for i, line in enumerate(lines):
        s = font.render(line, True, DIM_TEXT)
        sw = s.get_width()
        surface.blit(s, (WIDTH // 2 - sw // 2, HEIGHT // 2 - 20 + i * 28))

    btn_text = font.render(f"[ {button_text} ]", True, TEXT)
    bw = btn_text.get_width()
    surface.blit(btn_text, (WIDTH // 2 - bw // 2, HEIGHT // 2 + 70))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT + 40))
    pygame.display.set_caption("🐍 SNAKE")
    clock = pygame.time.Clock()

    try:
        font     = pygame.font.Font(None, 20)
        big_font = pygame.font.Font(None, 48)
    except Exception:
        font     = pygame.font.SysFont("monospace", 16)
        big_font = pygame.font.SysFont("monospace", 36)

    # --- État ---
    snake     = [(10, 10), (9, 10), (8, 10)]
    direction = (1, 0)
    next_dir  = (1, 0)
    apple     = random_apple(snake)
    score     = 0
    best      = 0
    state     = "menu"   # "menu" | "playing" | "paused" | "gameover"
    last_tick = pygame.time.get_ticks()

    while True:
        now = pygame.time.get_ticks()

        # --- Événements ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if state == "menu" or state == "gameover":
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        snake     = [(10, 10), (9, 10), (8, 10)]
                        direction = (1, 0)
                        next_dir  = (1, 0)
                        apple     = random_apple(snake)
                        score     = 0
                        state     = "playing"
                        last_tick = pygame.time.get_ticks()

                elif state == "playing":
                    if event.key == pygame.K_SPACE:
                        state = "paused"
                    elif event.key in (pygame.K_UP, pygame.K_z, pygame.K_w) and direction[1] == 0:
                        next_dir = (0, -1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s) and direction[1] == 0:
                        next_dir = (0, 1)
                    elif event.key in (pygame.K_LEFT, pygame.K_q, pygame.K_a) and direction[0] == 0:
                        next_dir = (-1, 0)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d) and direction[0] == 0:
                        next_dir = (1, 0)

                elif state == "paused":
                    if event.key == pygame.K_SPACE:
                        state     = "playing"
                        last_tick = pygame.time.get_ticks()

        # --- Logique du jeu ---
        if state == "playing" and now - last_tick >= get_speed(score):
            last_tick = now
            direction = next_dir
            head = (snake[0][0] + direction[0], snake[0][1] + direction[1])

            # Collision murs ou corps
            if (head[0] < 0 or head[0] >= COLS or
                    head[1] < 0 or head[1] >= ROWS or
                    head in snake):
                if score > best:
                    best = score
                state = "gameover"
            else:
                snake.insert(0, head)
                if head == apple:
                    score += 1
                    apple = random_apple(snake)
                else:
                    snake.pop()

        # --- Dessin ---
        game_surface = pygame.Surface((WIDTH, HEIGHT))
        game_surface.fill(BG)

        draw_grid(game_surface)
        draw_apple(game_surface, apple)
        draw_snake(game_surface, snake, direction)

        screen.fill((5, 5, 5))
        screen.blit(game_surface, (0, 40))

        # HUD en haut
        hud_surf = pygame.Surface((WIDTH, 40))
        hud_surf.fill((5, 5, 5))
        screen.blit(hud_surf, (0, 0))
        draw_hud(screen, font, score, best, get_level(score))

        # Overlays
        if state == "menu":
            draw_overlay(screen, font, big_font,
                         "SNAKE",
                         ["FLECHES ou ZQSD pour diriger",
                          "ESPACE pour pause"],
                         "ENTREE pour jouer")

        elif state == "paused":
            draw_overlay(screen, font, big_font,
                         "PAUSE",
                         [""],
                         "ESPACE pour reprendre")

        elif state == "gameover":
            draw_overlay(screen, font, big_font,
                         "GAME OVER",
                         [f"SCORE: {score}",
                          f"MEILLEUR: {best}"],
                         "ENTREE pour rejouer")

        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
