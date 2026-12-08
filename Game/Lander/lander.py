import math
import random
import pygame

# -----------------------------
# Lunar Lander (Pygame)
# -----------------------------

WIDTH, HEIGHT = 1000, 650
FPS = 60

# Physics (tweakable)
GRAVITY = 60.0            # px/s^2
THRUST = 120.0            # px/s^2 (main engine)
ROT_SPEED = 140.0         # deg/s
MAX_LAND_SPEED = 65.0     # px/s (total speed)
MAX_LAND_ANGLE = 12.0     # degrees from upright

FUEL_MAX = 100.0
FUEL_BURN = 18.0          # fuel per second when thrusting

# Terrain
TERRAIN_POINTS = 16
PAD_COUNT = 3
PAD_WIDTH = 90
PAD_FLATNESS = 8          # how flat pad area should be
TERRAIN_MARGIN = 35

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Lunar Lander (Python/Pygame)")
clock = pygame.time.Clock()

font = pygame.font.SysFont("consolas", 18)
bigfont = pygame.font.SysFont("consolas", 42, bold=True)


def clamp(x, a, b):
    return max(a, min(b, x))


def vec_length(x, y):
    return math.hypot(x, y)


def generate_terrain():
    """Returns terrain polyline points and landing pads (rects with y)."""
    pts = []
    step = (WIDTH - 2 * TERRAIN_MARGIN) / (TERRAIN_POINTS - 1)

    # Random heights
    base_y_min = int(HEIGHT * 0.62)
    base_y_max = int(HEIGHT * 0.90)
    ys = [random.randint(base_y_min, base_y_max) for _ in range(TERRAIN_POINTS)]

    # Build x,y points
    for i in range(TERRAIN_POINTS):
        x = TERRAIN_MARGIN + i * step
        pts.append([x, ys[i]])

    # Create pads at random indices (not too close to edges)
    pad_indices = sorted(random.sample(range(2, TERRAIN_POINTS - 3), PAD_COUNT))
    pads = []

    for idx in pad_indices:
        # Make a flat segment around idx
        pad_y = ys[idx]
        for k in range(-1, 2):
            ys[idx + k] = pad_y + random.randint(-PAD_FLATNESS, PAD_FLATNESS)

        # Rebuild points in that region
        for k in range(-1, 2):
            pts[idx + k][1] = ys[idx + k]

        # Define pad rectangle centered at point idx
        pad_x = pts[idx][0]
        pad_rect = pygame.Rect(
            int(pad_x - PAD_WIDTH / 2),
            int(min(ys[idx-1], ys[idx], ys[idx+1]) - 2),
            PAD_WIDTH,
            10
        )
        pads.append({"rect": pad_rect, "y": ys[idx]})

    return pts, pads


def terrain_segments(points):
    for i in range(len(points) - 1):
        yield points[i], points[i + 1]


def line_intersect(p1, p2, p3, p4):
    """Check segment intersection; returns (bool, point)."""
    x1, y1 = p1; x2, y2 = p2
    x3, y3 = p3; x4, y4 = p4

    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-9:
        return False, None

    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den

    if 0 <= t <= 1 and 0 <= u <= 1:
        ix = x1 + t * (x2 - x1)
        iy = y1 + t * (y2 - y1)
        return True, (ix, iy)
    return False, None


class Lander:
    def __init__(self):
        self.reset()

    def reset(self):
        self.x = WIDTH * 0.5
        self.y = HEIGHT * 0.18
        self.vx = random.uniform(-20, 20)
        self.vy = random.uniform(0, 15)
        self.angle = random.uniform(-15, 15)  # degrees (0 = upright)
        self.fuel = FUEL_MAX
        self.alive = True
        self.landed = False
        self.crashed = False
        self.message = ""

    def update(self, dt, keys):
        if not self.alive:
            return

        # Rotation (inversée)
        if keys[pygame.K_LEFT]:
            self.angle -= ROT_SPEED * dt
        if keys[pygame.K_RIGHT]:
            self.angle += ROT_SPEED * dt
        self.angle = (self.angle + 180) % 360 - 180  # keep in [-180,180]

        # Thrust
        thrusting = keys[pygame.K_UP] and self.fuel > 0
        ax = 0.0
        ay = GRAVITY

        if thrusting:
            # Engine thrust points "up" relative to lander orientation
            rad = math.radians(self.angle)
            # Upright means engine pushes upward (negative y)
            ax += -math.sin(rad) * THRUST
            ay += -math.cos(rad) * THRUST
            self.fuel = max(0.0, self.fuel - FUEL_BURN * dt)

        # Integrate
        self.vx += ax * dt
        self.vy += ay * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        # Soft wrap / bounds
        if self.x < 0:
            self.x = 0
            self.vx *= -0.3
        elif self.x > WIDTH:
            self.x = WIDTH
            self.vx *= -0.3

        # Keep above top a bit
        if self.y < 0:
            self.y = 0
            self.vy *= -0.2

    def shape_points(self):
        """Triangle-ish lander in local space, then rotated and translated."""
        # Local points (px)
        body = [(0, -18), (-14, 14), (14, 14)]
        leg_l = [(-14, 14), (-22, 22)]
        leg_r = [(14, 14), (22, 22)]

        rad = math.radians(self.angle)
        cosr = math.cos(rad)
        sinr = math.sin(rad)

        def rot(p):
            px, py = p
            rx = px * cosr - py * sinr
            ry = px * sinr + py * cosr
            return (rx + self.x, ry + self.y)

        pts = [rot(p) for p in body]
        l1 = rot(leg_l[0]); l2 = rot(leg_l[1])
        r1 = rot(leg_r[0]); r2 = rot(leg_r[1])
        return pts, (l1, l2), (r1, r2)

    def collision_segments(self):
        pts, leg_l, leg_r = self.shape_points()
        # Edges of triangle + legs
        segs = [
            (pts[0], pts[1]),
            (pts[1], pts[2]),
            (pts[2], pts[0]),
            leg_l,
            leg_r
        ]
        return segs

    def check_collision(self, terrain_pts, pads):
        if not self.alive:
            return

        # If any segment intersects terrain => collision.
        segs = self.collision_segments()
        hit = False

        for s in segs:
            for a, b in terrain_segments(terrain_pts):
                ok, _p = line_intersect(s[0], s[1], a, b)
                if ok:
                    hit = True
                    break
            if hit:
                break

        if not hit:
            return

        speed = vec_length(self.vx, self.vy)
        ang = abs((self.angle + 180) % 360 - 180)

        # Determine if on a pad (x within pad rect, and near its y)
        on_pad = False
        for pad in pads:
            pr = pad["rect"]
            if pr.left <= self.x <= pr.right and abs(self.y - pad["y"]) < 26:
                on_pad = True
                break

        if on_pad and speed <= MAX_LAND_SPEED and ang <= MAX_LAND_ANGLE:
            self.alive = False
            self.landed = True
            self.message = f"LANDED! speed={speed:.1f} angle={ang:.1f}°"
        else:
            self.alive = False
            self.crashed = True
            self.message = f"CRASH! speed={speed:.1f} angle={ang:.1f}°"


def draw_terrain(surface, pts, pads):
    # Ground polygon
    poly = pts[:] + [[WIDTH, HEIGHT], [0, HEIGHT]]
    pygame.draw.polygon(surface, (30, 30, 30), poly)
    pygame.draw.lines(surface, (210, 210, 210), False, pts, 2)

    # Pads
    for i, pad in enumerate(pads):
        r = pad["rect"]
        pygame.draw.rect(surface, (230, 230, 80), r)
        label = font.render(f"PAD {i+1}", True, (0, 0, 0))
        surface.blit(label, (r.centerx - label.get_width() // 2, r.y - 22))


def draw_lander(surface, lander, keys):
    pts, leg_l, leg_r = lander.shape_points()
    pygame.draw.polygon(surface, (220, 220, 255), pts, 0)
    pygame.draw.polygon(surface, (40, 40, 70), pts, 2)
    pygame.draw.line(surface, (40, 40, 70), leg_l[0], leg_l[1], 3)
    pygame.draw.line(surface, (40, 40, 70), leg_r[0], leg_r[1], 3)

    # Flame
    if lander.alive and keys[pygame.K_UP] and lander.fuel > 0:
        rad = math.radians(lander.angle)
        flame_dir = (math.sin(rad), math.cos(rad))  # points downward in screen coords
        fx = lander.x + flame_dir[0] * 10
        fy = lander.y + flame_dir[1] * 10

        flame_len = 18 + random.randint(-3, 6)
        flame = [
            (lander.x + (-math.cos(rad) * 6), lander.y + (math.sin(rad) * 6)),
            (lander.x + (math.cos(rad) * 6), lander.y + (-math.sin(rad) * 6)),
            (fx + flame_dir[0] * flame_len, fy + flame_dir[1] * flame_len),
        ]
        pygame.draw.polygon(surface, (255, 140, 80), flame)


def hud(surface, lander):
    speed = vec_length(lander.vx, lander.vy)
    lines = [
        f"vx: {lander.vx:7.1f} px/s",
        f"vy: {lander.vy:7.1f} px/s",
        f"speed: {speed:5.1f} px/s",
        f"angle: {lander.angle:6.1f} deg",
        f"fuel: {lander.fuel:6.1f} %",
        "controls: LEFT/RIGHT rotate, UP thrust, R restart, ESC quit"
    ]
    y = 10
    for t in lines:
        s = font.render(t, True, (240, 240, 240))
        surface.blit(s, (10, y))
        y += 20

    s2 = font.render(f"Landing: speed <= {MAX_LAND_SPEED:.0f}, angle <= {MAX_LAND_ANGLE:.0f}°", True, (240, 240, 240))
    surface.blit(s2, (10, y + 6))


def center_message(surface, text):
    if not text:
        return
    s = bigfont.render(text, True, (240, 240, 240))
    surface.blit(s, (WIDTH // 2 - s.get_width() // 2, HEIGHT // 2 - s.get_height() // 2))


def main():
    terrain_pts, pads = generate_terrain()
    lander = Lander()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        keys = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_r:
                    terrain_pts, pads = generate_terrain()
                    lander.reset()

        if lander.alive:
            lander.update(dt, keys)
            lander.check_collision(terrain_pts, pads)

        screen.fill((12, 12, 20))
        draw_terrain(screen, terrain_pts, pads)
        draw_lander(screen, lander, keys)
        hud(screen, lander)

        if lander.landed or lander.crashed:
            center_message(screen, lander.message)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
