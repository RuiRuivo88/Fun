import random
import pygame

# ----------------------------
# Config
# ----------------------------
CELL = 30
COLS = 10
ROWS = 20
W = COLS * CELL
H = ROWS * CELL
FPS = 60

SIDE = 220  # panneau à droite
WIN_W = W + SIDE
WIN_H = H

BG = (18, 18, 24)
GRID_LINE = (35, 35, 48)
TEXT = (230, 230, 240)

# Couleurs par pièce
COLORS = {
    "I": (0, 240, 240),
    "O": (240, 240, 0),
    "T": (160, 0, 240),
    "S": (0, 240, 0),
    "Z": (240, 0, 0),
    "J": (0, 120, 240),
    "L": (240, 160, 0),
}

# Définition des pièces (matrices 4x4)
SHAPES = {
    "I": [
        "....",
        "IIII",
        "....",
        "....",
    ],
    "O": [
        ".OO.",
        ".OO.",
        "....",
        "....",
    ],
    "T": [
        ".T..",
        "TTT.",
        "....",
        "....",
    ],
    "S": [
        ".SS.",
        "SS..",
        "....",
        "....",
    ],
    "Z": [
        "ZZ..",
        ".ZZ.",
        "....",
        "....",
    ],
    "J": [
        "J...",
        "JJJ.",
        "....",
        "....",
    ],
    "L": [
        "..L.",
        "LLL.",
        "....",
        "....",
    ],
}

# ----------------------------
# Helpers
# ----------------------------
def rotate(mat):
    # mat: list[str] 4 lignes de 4 chars
    # rotation 90° horaire
    return ["".join(mat[3 - r][c] for r in range(4)) for c in range(4)]

def shape_cells(shape_mat, x, y, kind):
    # renvoie la liste des cellules occupées dans la grille
    out = []
    for r in range(4):
        for c in range(4):
            ch = shape_mat[r][c]
            if ch != ".":
                out.append((x + c, y + r, kind))
    return out

def fits(board, cells):
    for x, y, _ in cells:
        if x < 0 or x >= COLS or y < 0 or y >= ROWS:
            return False
        if board[y][x] is not None:
            return False
    return True

def new_bag():
    bag = list(SHAPES.keys())
    random.shuffle(bag)
    return bag

def clear_lines(board):
    new_rows = [row for row in board if any(cell is None for cell in row)]
    cleared = ROWS - len(new_rows)
    for _ in range(cleared):
        new_rows.insert(0, [None] * COLS)
    return new_rows, cleared

# Scoring classique-ish
def score_for(cleared, level):
    if cleared == 1: base = 100
    elif cleared == 2: base = 300
    elif cleared == 3: base = 500
    elif cleared == 4: base = 800
    else: base = 0
    return base * level

# ----------------------------
# Game
# ----------------------------
class Piece:
    def __init__(self, kind):
        self.kind = kind
        self.mat = SHAPES[kind][:]
        self.x = COLS // 2 - 2
        self.y = 0

    def cells(self):
        return shape_cells(self.mat, self.x, self.y, self.kind)

    def rotated_cells(self):
        rm = rotate(self.mat)
        return shape_cells(rm, self.x, self.y, self.kind), rm

def draw_cell(screen, x, y, color):
    px = x * CELL
    py = y * CELL
    rect = pygame.Rect(px, py, CELL, CELL)
    pygame.draw.rect(screen, color, rect, border_radius=6)
    pygame.draw.rect(screen, (0, 0, 0), rect, width=2, border_radius=6)

def draw_grid(screen):
    for x in range(COLS + 1):
        pygame.draw.line(screen, GRID_LINE, (x * CELL, 0), (x * CELL, H), 1)
    for y in range(ROWS + 1):
        pygame.draw.line(screen, GRID_LINE, (0, y * CELL), (W, y * CELL), 1)

def draw_panel(screen, font, small, score, level, lines, next_kind, hold_kind, can_hold):
    panel_x = W
    pygame.draw.rect(screen, (22, 22, 30), pygame.Rect(panel_x, 0, SIDE, H))

    def blit_label(txt, y):
        s = font.render(txt, True, TEXT)
        screen.blit(s, (panel_x + 16, y))
        return y + s.get_height() + 8

    y = 16
    y = blit_label("TETRIS", y)
    y += 6

    for label, val in [("Score", score), ("Level", level), ("Lines", lines)]:
        s = small.render(f"{label}: {val}", True, TEXT)
        screen.blit(s, (panel_x + 16, y))
        y += s.get_height() + 10

    y += 10
    s = small.render("Next:", True, TEXT)
    screen.blit(s, (panel_x + 16, y))
    y += s.get_height() + 8
    draw_mini(screen, panel_x + 16, y, next_kind)

    y += 140
    s = small.render("Hold:", True, TEXT)
    screen.blit(s, (panel_x + 16, y))
    y += s.get_height() + 8
    if hold_kind:
        draw_mini(screen, panel_x + 16, y, hold_kind)
    else:
        s2 = small.render("(empty)", True, (160, 160, 170))
        screen.blit(s2, (panel_x + 16, y + 12))

    y = H - 110
    tips = [
        "Controls:",
        "←/→ move",
        "↓ soft drop",
        "Space hard drop",
        "↑ rotate",
        "C hold",
        "P pause",
    ]
    for t in tips:
        s = small.render(t, True, (190, 190, 200))
        screen.blit(s, (panel_x + 16, y))
        y += s.get_height() + 4

    if not can_hold:
        s = small.render("Hold locked (place piece)", True, (240, 120, 120))
        screen.blit(s, (panel_x + 16, H - 24))

def draw_mini(screen, x0, y0, kind):
    # Dessin d'une pièce en miniature (4x4) dans le panneau
    mat = SHAPES[kind]
    color = COLORS[kind]
    mini = 18
    for r in range(4):
        for c in range(4):
            if mat[r][c] != ".":
                rect = pygame.Rect(x0 + c * mini, y0 + r * mini, mini, mini)
                pygame.draw.rect(screen, color, rect, border_radius=5)
                pygame.draw.rect(screen, (0, 0, 0), rect, width=2, border_radius=5)

def ghost_y(board, piece):
    y = piece.y
    while True:
        test_cells = shape_cells(piece.mat, piece.x, y + 1, piece.kind)
        if fits(board, test_cells):
            y += 1
        else:
            return y

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Tetris (Python + pygame)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 28, bold=True)
    small = pygame.font.SysFont("consolas", 18)

    board = [[None for _ in range(COLS)] for _ in range(ROWS)]

    bag = new_bag()
    current = Piece(bag.pop())
    next_bag = bag[:]  # pas strictement nécessaire

    hold_kind = None
    can_hold = True

    score = 0
    lines = 0
    level = 1

    paused = False
    game_over = False

    # Timing chute
    drop_timer = 0.0
    def drop_interval():
        # plus le niveau monte, plus ça tombe vite (plafonné)
        return max(0.08, 0.7 - (level - 1) * 0.05)

    def spawn():
        nonlocal bag, current, game_over, can_hold
        if not bag:
            bag = new_bag()
        current = Piece(bag.pop())
        can_hold = True
        if not fits(board, current.cells()):
            game_over = True

    def lock_piece():
        nonlocal board, score, lines, level
        for x, y, k in current.cells():
            board[y][x] = k
        board2, cleared = clear_lines(board)
        board[:] = board2
        if cleared:
            lines += cleared
            level = 1 + (lines // 10)
            score += score_for(cleared, level)
        spawn()

    def hard_drop():
        current.y = ghost_y(board, current)
        # bonus hard drop: +2 par case descendue
        # (optionnel) calcul distance:
        # score += 2 * distance
        lock_piece()

    while True:
        dt = clock.tick(FPS) / 1000.0

        # Input
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_p:
                    paused = not paused

                if game_over:
                    if event.key == pygame.K_r:
                        # reset
                        board = [[None for _ in range(COLS)] for _ in range(ROWS)]
                        bag = new_bag()
                        current = Piece(bag.pop())
                        hold_kind = None
                        can_hold = True
                        score = 0
                        lines = 0
                        level = 1
                        paused = False
                        game_over = False
                    continue

                if paused:
                    continue

                if event.key == pygame.K_LEFT:
                    test = shape_cells(current.mat, current.x - 1, current.y, current.kind)
                    if fits(board, test):
                        current.x -= 1

                elif event.key == pygame.K_RIGHT:
                    test = shape_cells(current.mat, current.x + 1, current.y, current.kind)
                    if fits(board, test):
                        current.x += 1

                elif event.key == pygame.K_DOWN:
                    test = shape_cells(current.mat, current.x, current.y + 1, current.kind)
                    if fits(board, test):
                        current.y += 1
                        score += 1  # petit bonus soft drop

                elif event.key == pygame.K_UP:
                    rcells, rmat = current.rotated_cells()
                    if fits(board, rcells):
                        current.mat = rmat
                    else:
                        # mini "wall kick" simplifié
                        for dx in (-1, 1, -2, 2):
                            rc = shape_cells(rmat, current.x + dx, current.y, current.kind)
                            if fits(board, rc):
                                current.x += dx
                                current.mat = rmat
                                break

                elif event.key == pygame.K_SPACE:
                    hard_drop()

                elif event.key == pygame.K_c:
                    if can_hold:
                        can_hold = False
                        if hold_kind is None:
                            hold_kind = current.kind
                            spawn()
                        else:
                            hold_kind, current = current.kind, Piece(hold_kind)
                            # garde la pièce au spawn
                            if not fits(board, current.cells()):
                                game_over = True

        if not paused and not game_over:
            # Gravité
            drop_timer += dt
            if drop_timer >= drop_interval():
                drop_timer = 0.0
                test = shape_cells(current.mat, current.x, current.y + 1, current.kind)
                if fits(board, test):
                    current.y += 1
                else:
                    lock_piece()

        # Draw
        screen.fill(BG)

        # plateau
        draw_grid(screen)

        # pièces posées
        for y in range(ROWS):
            for x in range(COLS):
                k = board[y][x]
                if k is not None:
                    draw_cell(screen, x, y, COLORS[k])

        # ghost
        if not game_over:
            gy = ghost_y(board, current)
            ghost_cells = shape_cells(current.mat, current.x, gy, current.kind)
            for x, y, k in ghost_cells:
                # couleur "fantôme" (mix simple)
                c = COLORS[k]
                ghost_col = (c[0] // 3, c[1] // 3, c[2] // 3)
                px = x * CELL
                py = y * CELL
                rect = pygame.Rect(px, py, CELL, CELL)
                pygame.draw.rect(screen, ghost_col, rect, width=3, border_radius=6)

        # pièce courante
        if not game_over:
            for x, y, k in current.cells():
                draw_cell(screen, x, y, COLORS[k])

        # panneau
        next_kind = bag[-1] if bag else random.choice(list(SHAPES.keys()))
        draw_panel(screen, font, small, score, level, lines, next_kind, hold_kind, can_hold)

        if paused and not game_over:
            s = font.render("PAUSE", True, (240, 240, 240))
            screen.blit(s, (W // 2 - s.get_width() // 2, H // 2 - 20))

        if game_over:
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            screen.blit(overlay, (0, 0))
            s1 = font.render("GAME OVER", True, (255, 200, 200))
            s2 = small.render("Press R to restart", True, (240, 240, 240))
            screen.blit(s1, (W // 2 - s1.get_width() // 2, H // 2 - 30))
            screen.blit(s2, (W // 2 - s2.get_width() // 2, H // 2 + 10))

        pygame.display.flip()

if __name__ == "__main__":
    main()
