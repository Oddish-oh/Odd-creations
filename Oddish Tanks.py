import pygame
import random
import math
import sys

pygame.init()

WIDTH, HEIGHT = 900, 600
FPS = 60

SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Oddish Tanks")

CLOCK = pygame.time.Clock()

FONT = pygame.font.SysFont("arial", 17)
SMALL = pygame.font.SysFont("arial", 13)
TINY = pygame.font.SysFont("arial", 11)
BIG = pygame.font.SysFont("arial", 30, bold=True)

WHITE = (245, 245, 245)
BLACK = (15, 17, 20)
DARK = (24, 28, 34)
PANEL = (35, 40, 48)

RED = (220, 55, 55)
GREEN = (65, 190, 75)
BLUE = (55, 115, 225)
PURPLE = (160, 70, 220)
ORANGE = (240, 130, 40)
YELLOW = (250, 220, 65)
CYAN = (55, 115, 225)

GREY = (110, 115, 120)
LIGHT_GREY = (195, 200, 205)
DARK_BROWN = (65, 42, 25)

GRAVITY = 175.0

MIN_POWER = 100
MAX_POWER = 3000

MAX_HEALTH = 100
MAX_FUEL = 100
MAX_SHIELD = 100

MOVE_SPEED = 50


# ============================================================
# WEAPONS
# ============================================================

WEAPONS = {

    "Small Shell": {
        "cost": 0,
        "damage": 32,
        "radius": 36,
        "crater": 28,
        "color": YELLOW
    },

    "Medium Shell": {
        "cost": 50,
        "damage": 48,
        "radius": 48,
        "crater": 38,
        "color": ORANGE
    },

    "Large Shell": {
        "cost": 200,
        "damage": 72,
        "radius": 65,
        "crater": 52,
        "color": RED
    },

    "Cannon Ball": {
        "cost": 300,
        "damage": 88,
        "radius": 52,
        "crater": 44,
        "color": (40, 40, 40)
    },

    "Sniper Shell": {
        "cost": 500,
        "damage": 1200,
        "radius": 14,
        "crater": 4,
        "color": WHITE
    },

    "EMP": {
        "cost": 500,
        "damage": 18,
        "radius": 90,
        "crater": 12,
        "color": CYAN
    },

    "Atomic Shell": {
        "cost": 750,
        "damage": 400,
        "radius": 125,
        "crater": 100,
        "color": RED
    },

    "Air Strike": {
        "cost": 1000,
        "damage": 200,
        "radius": 42,
        "crater": 6,
        "color": LIGHT_GREY
    },

    "Napalm": {
        "cost": 1000,
        "damage": 18,
        "radius": 32,
        "crater": 20,
        "color": ORANGE
    },

    "Flak Cannon": {
        "cost": 500,
        "damage": 24,
        "radius": 28,
        "crater": 18,
        "color": YELLOW
    }
}

WEAPON_ORDER = list(WEAPONS.keys())

SUPPLY_PRICES = {
    "Fuel": 50,
    "Repair": 75,
    "Shield": 150,
    "Targeting": 200
}


# ============================================================
# SNIPER COLLISION HELPER
# ============================================================

def distance_to_line_segment(
    px,
    py,
    x1,
    y1,
    x2,
    y2
):

    dx = x2 - x1
    dy = y2 - y1

    length_squared = (
        dx * dx
        + dy * dy
    )

    if length_squared == 0:

        return math.hypot(
            px - x1,
            py - y1
        )

    t = (
        (
            (px - x1) * dx
            + (py - y1) * dy
        )
        / length_squared
    )

    t = max(
        0.0,
        min(
            1.0,
            t
        )
    )

    closest_x = (
        x1 + t * dx
    )

    closest_y = (
        y1 + t * dy
    )

    return math.hypot(
        px - closest_x,
        py - closest_y
    )


# ============================================================
# TERRAIN
# ============================================================

class Terrain:

    def __init__(self):

        self.heights = [0] * WIDTH

        self.generate()


    def generate(self):

        base = HEIGHT * 0.68

        amplitude1 = random.randint(
            40,
            75
        )

        amplitude2 = random.randint(
            20,
            38
        )

        amplitude3 = random.randint(
            8,
            18
        )

        phase1 = random.uniform(
            0,
            math.tau
        )

        phase2 = random.uniform(
            0,
            math.tau
        )

        phase3 = random.uniform(
            0,
            math.tau
        )

        for x in range(WIDTH):

            y = base

            y += (
                math.sin(
                    x / 125
                    + phase1
                )
                * amplitude1
            )

            y += (
                math.sin(
                    x / 65
                    + phase2
                )
                * amplitude2
            )

            y += (
                math.sin(
                    x / 30
                    + phase3
                )
                * amplitude3
            )

            self.heights[x] = int(
                max(
                    305,
                    min(
                        HEIGHT - 50,
                        y
                    )
                )
            )

        for _ in range(8):

            new_heights = self.heights[:]

            for x in range(
                2,
                WIDTH - 2
            ):

                new_heights[x] = int(
                    sum(
                        self.heights[
                            x - 2:
                            x + 3
                        ]
                    )
                    / 5
                )

            self.heights = (
                new_heights
            )


    def get_height(
        self,
        x
    ):

        x = int(
            max(
                0,
                min(
                    WIDTH - 1,
                    x
                )
            )
        )

        return self.heights[x]


    def destroy_circle(
        self,
        center_x,
        center_y,
        radius
    ):

        if radius <= 0:
            return

        start = max(
            0,
            int(
                center_x
                - radius
            )
        )

        end = min(
            WIDTH - 1,
            int(
                center_x
                + radius
            )
        )

        for x in range(
            start,
            end + 1
        ):

            dx = (
                x
                - center_x
            )

            inside = (
                radius * radius
                - dx * dx
            )

            if inside >= 0:

                bottom = (
                    center_y
                    + math.sqrt(
                        inside
                    )
                )

                if (
                    bottom
                    > self.heights[x]
                ):

                    self.heights[x] = min(
                        HEIGHT,
                        int(bottom)
                    )


    def draw(self):

        ground_points = [
            (
                0,
                HEIGHT
            )
        ]

        ground_points += [
            (
                x,
                self.heights[x]
            )
            for x
            in range(WIDTH)
        ]

        ground_points.append(
            (
                WIDTH,
                HEIGHT
            )
        )

        pygame.draw.polygon(
            SCREEN,
            DARK_BROWN,
            ground_points
        )

        grass = [
            (
                x,
                self.heights[x]
            )
            for x
            in range(WIDTH)
        ]

        grass += [
            (
                x,
                min(
                    HEIGHT,
                    self.heights[x]
                    + 24
                )
            )
            for x
            in reversed(
                range(WIDTH)
            )
        ]

        pygame.draw.polygon(
            SCREEN,
            (
                68,
                148,
                62
            ),
            grass
        )

        for x in range(
            0,
            WIDTH,
            4
        ):

            y = (
                self.heights[x]
            )

            pygame.draw.line(
                SCREEN,
                GREEN,
                (
                    x,
                    y
                ),
                (
                    x,
                    y - 3
                ),
                2
            )


# ============================================================
# TANK
# ============================================================

class Tank:

    def __init__(
        self,
        x,
        color,
        name,
        is_player=False
    ):

        self.x = float(x)

        self.y = 0

        self.color = color

        self.name = name

        self.is_player = (
            is_player
        )

        self.alive = True

        self.health = 100

        self.fuel = 100

        self.shield = 0

        self.targeting = False

        self.credits = (
            1000
            if is_player
            else 500
        )

        self.angle = (
            45
            if is_player
            else 135
        )

        self.power = 390

        self.weapons = {

            weapon: 0

            for weapon
            in WEAPON_ORDER
        }

        self.weapons[
            "Small Shell"
        ] = 999

        self.weapons[
            "Medium Shell"
        ] = 2

        self.weapons[
            "Large Shell"
        ] = 1

        if not is_player:

            self.weapons[
                "Cannon Ball"
            ] = 1

            self.weapons[
                "EMP"
            ] = 1

            self.weapons[
                "Napalm"
            ] = 1

            self.weapons[
                "Air Strike"
            ] = 1

            self.weapons[
                "Flak Cannon"
            ] = 1

        self.selected_weapon = (
            "Small Shell"
        )


    def update_ground(
        self,
        terrain
    ):

        self.x = max(
            18,
            min(
                WIDTH - 18,
                self.x
            )
        )

        self.y = (
            terrain.get_height(
                self.x
            )
            - 14
        )


    def turret_tip(self):

        radians = math.radians(
            self.angle % 360
        )

        barrel_length = 32

        tip_x = (
            self.x
            + math.cos(
                radians
            )
            * barrel_length
        )

        tip_y = (
            self.y
            - 9
            - math.sin(
                radians
            )
            * barrel_length
        )

        return (
            tip_x,
            tip_y
        )


    def move(
        self,
        direction,
        dt,
        terrain
    ):

        if not self.alive:
            return

        if self.fuel <= 0:
            return

        movement = (
            direction
            * MOVE_SPEED
            * dt
        )

        new_x = max(
            20,
            min(
                WIDTH - 20,
                self.x
                + movement
            )
        )

        height_difference = abs(
            terrain.get_height(
                new_x
            )
            - terrain.get_height(
                self.x
            )
        )

        if (
            height_difference
            > 10
        ):

            return

        fuel_needed = (
            abs(movement)
            * 0.20
        )

        if (
            fuel_needed
            > self.fuel
        ):

            return

        self.x = new_x

        self.fuel -= (
            fuel_needed
        )

        self.update_ground(
            terrain
        )


    def take_damage(
        self,
        damage
    ):

        if not self.alive:
            return False

        damage = float(
            damage
        )

        if self.shield > 0:

            absorbed = min(
                self.shield,
                damage
            )

            self.shield -= (
                absorbed
            )

            damage -= (
                absorbed
            )

        if damage > 0:

            self.health -= int(
                round(
                    damage
                )
            )

        if self.health <= 0:

            self.health = 0

            self.alive = False

            return True

        return False


    def draw(
        self,
        terrain
    ):

        if not self.alive:
            return

        self.update_ground(
            terrain
        )

        if self.shield > 0:

            pygame.draw.circle(
                SCREEN,
                CYAN,
                (
                    int(self.x),
                    int(
                        self.y
                        - 6
                    )
                ),
                25,
                2
            )

        pygame.draw.ellipse(
            SCREEN,
            BLACK,
            (
                int(
                    self.x
                    - 22
                ),
                int(
                    self.y
                    - 1
                ),
                44,
                14
            )
        )

        pygame.draw.ellipse(
            SCREEN,
            GREY,
            (
                int(
                    self.x
                    - 18
                ),
                int(
                    self.y
                    + 2
                ),
                36,
                9
            )
        )

        for offset in (
            -12,
            -4,
            4,
            12
        ):

            pygame.draw.circle(
                SCREEN,
                BLACK,
                (
                    int(
                        self.x
                        + offset
                    ),
                    int(
                        self.y
                        + 7
                    )
                ),
                3
            )

        pygame.draw.rect(
            SCREEN,
            self.color,
            (
                int(
                    self.x
                    - 18
                ),
                int(
                    self.y
                    - 11
                ),
                36,
                15
            ),
            border_radius=4
        )

        pygame.draw.circle(
            SCREEN,
            self.color,
            (
                int(self.x),
                int(
                    self.y
                    - 11
                )
            ),
            9
        )

        tip_x, tip_y = (
            self.turret_tip()
        )

        pygame.draw.line(
            SCREEN,
            BLACK,
            (
                int(self.x),
                int(
                    self.y
                    - 11
                )
            ),
            (
                int(tip_x),
                int(tip_y)
            ),
            7
        )

        pygame.draw.line(
            SCREEN,
            self.color,
            (
                int(self.x),
                int(
                    self.y
                    - 11
                )
            ),
            (
                int(tip_x),
                int(tip_y)
            ),
            3
        )

        pygame.draw.rect(
            SCREEN,
            BLACK,
            (
                int(
                    self.x
                    - 22
                ),
                int(
                    self.y
                    + 18
                ),
                44,
                6
            )
        )

        pygame.draw.rect(
            SCREEN,
            GREEN,
            (
                int(
                    self.x
                    - 21
                ),
                int(
                    self.y
                    + 19
                ),
                int(
                    42
                    * self.health
                    / MAX_HEALTH
                ),
                4
            )
        )

        label = TINY.render(
            self.name,
            True,
            WHITE
        )

        SCREEN.blit(
            label,
            (
                int(
                    self.x
                    - label.get_width()
                    / 2
                ),
                int(
                    self.y
                    + 27
                )
            )
        )


# ============================================================
# EXPLOSION
# ============================================================

class Explosion:

    def __init__(
        self,
        x,
        y,
        radius,
        color
    ):

        self.x = x

        self.y = y

        self.radius = radius

        self.color = color

        self.life = 0.55

        self.max_life = 0.55


    @property
    def alive(self):

        return (
            self.life > 0
        )


    def update(
        self,
        dt
    ):

        self.life -= dt


    def draw(self):

        progress = (
            1
            - self.life
            / self.max_life
        )

        if progress < 0.5:

            size = (
                self.radius
                * progress
                * 2
            )

        else:

            size = (
                self.radius
                * (
                    1
                    - (
                        progress
                        - 0.5
                    )
                    * 0.8
                )
            )

        size = max(
            2,
            int(size)
        )

        pygame.draw.circle(
            SCREEN,
            self.color,
            (
                int(self.x),
                int(self.y)
            ),
            size
        )

        pygame.draw.circle(
            SCREEN,
            YELLOW,
            (
                int(self.x),
                int(self.y)
            ),
            max(
                2,
                int(
                    size
                    * 0.45
                )
            )
        )


# ============================================================
# NORMAL PARTICLES
# ============================================================

class Particle:

    def __init__(
        self,
        x,
        y
    ):

        self.x = x

        self.y = y

        angle = random.uniform(
            0,
            math.tau
        )

        speed = random.uniform(
            40,
            200
        )

        self.vx = (
            math.cos(
                angle
            )
            * speed
        )

        self.vy = (
            math.sin(
                angle
            )
            * speed
        )

        self.life = random.uniform(
            0.35,
            0.9
        )

        self.color = random.choice(
            (
                YELLOW,
                ORANGE,
                RED,
                GREY
            )
        )


    @property
    def alive(self):

        return (
            self.life > 0
        )


    def update(
        self,
        dt
    ):

        self.life -= dt

        self.vy += (
            GRAVITY
            * 0.4
            * dt
        )

        self.x += (
            self.vx
            * dt
        )

        self.y += (
            self.vy
            * dt
        )


    def draw(self):

        pygame.draw.circle(
            SCREEN,
            self.color,
            (
                int(self.x),
                int(self.y)
            ),
            3
        )


# ============================================================
# NAPALM PARTICLES
# ============================================================

class CorrosiveParticle:

    def __init__(
        self,
        x,
        y,
        owner
    ):

        self.x = float(x)

        self.y = float(y)

        self.owner = owner

        angle = random.uniform(
            math.radians(
                195
            ),
            math.radians(
                345
            )
        )

        speed = random.uniform(
            65,
            220
        )

        self.vx = (
            math.cos(
                angle
            )
            * speed
        )

        self.vy = (
            math.sin(
                angle
            )
            * speed
        )

        self.life = random.uniform(
            2.5,
            4.2
        )

        self.damage_timer = 0

        self.stuck = False


    @property
    def alive(self):

        return (
            self.life > 0
        )


    def update(
        self,
        dt,
        game
    ):

        self.life -= dt

        if self.life <= 0:
            return

        if not self.stuck:

            self.vy += (
                GRAVITY
                * 0.7
                * dt
            )

            self.x += (
                self.vx
                * dt
            )

            self.y += (
                self.vy
                * dt
            )

            if (
                0
                <= self.x
                < WIDTH
            ):

                ground = (
                    game.terrain.get_height(
                        self.x
                    )
                )

                if (
                    self.y
                    >= ground
                ):

                    self.y = (
                        ground
                        - 2
                    )

                    self.vy *= (
                        -0.1
                    )

                    self.vx *= (
                        0.6
                    )

                    if (
                        abs(
                            self.vx
                        )
                        < 12
                    ):

                        self.stuck = (
                            True
                        )

        elif (
            0
            <= self.x
            < WIDTH
        ):

            self.y = (
                game.terrain.get_height(
                    self.x
                )
                - 2
            )

        self.damage_timer -= dt

        if (
            self.damage_timer
            <= 0
        ):

            self.damage_timer = (
                0.2
            )

            for tank in game.tanks:

                if not tank.alive:
                    continue

                distance = math.hypot(
                    tank.x
                    - self.x,
                    (
                        tank.y
                        - 7
                    )
                    - self.y
                )

                if (
                    distance
                    <= 24
                ):

                    killed = (
                        tank.take_damage(
                            4
                        )
                    )

                    if killed:

                        game.reward_kill(
                            self.owner,
                            tank
                        )


    def draw(self):

        pygame.draw.circle(
            SCREEN,
            RED,
            (
                int(self.x),
                int(self.y)
            ),
            6
        )

        pygame.draw.circle(
            SCREEN,
            ORANGE,
            (
                int(self.x),
                int(self.y)
            ),
            3
        )


# ============================================================
# AIR STRIKE PLANE
# ============================================================

class AirStrikePlane:

    def __init__(
        self,
        owner,
        number,
        bomb_targets
    ):

        self.owner = owner

        self.number = number

        self.direction = (
            1
            if number % 2 == 0
            else -1
        )

        self.x = (
            -110
            if self.direction == 1
            else WIDTH + 110
        )

        row = (
            number % 5
        )

        self.y = (
            82
            + row * 23
            + random.randint(
                -4,
                4
            )
        )

        self.speed = (
            245
            + random.uniform(
                -20,
                25
            )
        )

        self.delay = (
            number
            * 0.13
        )

        self.bomb_targets = list(
            bomb_targets
        )

        if self.direction == 1:

            self.bomb_targets.sort()

        else:

            self.bomb_targets.sort(
                reverse=True
            )

        self.drop_index = 0

        self.finished = False

        self.contrail_points = []


    @property
    def alive(self):

        return (
            not self.finished
        )


    def update(
        self,
        dt,
        game
    ):

        if self.delay > 0:

            self.delay -= dt

            return

        self.x += (
            self.direction
            * self.speed
            * dt
        )

        trail_x = (
            self.x
            - self.direction
            * 35
        )

        self.contrail_points.append(
            (
                trail_x,
                self.y + 4
            )
        )

        if (
            len(
                self.contrail_points
            )
            > 20
        ):

            self.contrail_points.pop(
                0
            )

        if (
            self.drop_index
            < len(
                self.bomb_targets
            )
        ):

            target_x = (
                self.bomb_targets[
                    self.drop_index
                ]
            )

            crossed = (
                self.x >= target_x
                if self.direction == 1
                else self.x <= target_x
            )

            if crossed:

                game.air_bombs.append(
                    AirBomb(
                        self.x,
                        self.y + 14,
                        self.owner
                    )
                )

                self.drop_index += 1

        if (
            self.x
            > WIDTH + 130
            or self.x < -130
        ):

            self.finished = True


    def draw(self):

        if self.delay > 0:
            return

        x = int(
            self.x
        )

        y = int(
            self.y
        )

        direction = (
            self.direction
        )

        def px(dx):

            return (
                x
                + dx
                * direction
            )

        if (
            len(
                self.contrail_points
            )
            >= 2
        ):

            pygame.draw.lines(
                SCREEN,
                (
                    220,
                    230,
                    235
                ),
                False,
                [
                    (
                        int(tx),
                        int(ty)
                    )
                    for tx, ty
                    in self.contrail_points
                ],
                3
            )

        # ENGINE FLAME

        pygame.draw.polygon(
            SCREEN,
            ORANGE,
            [
                (
                    px(-32),
                    y - 3
                ),
                (
                    px(-49),
                    y
                ),
                (
                    px(-32),
                    y + 4
                )
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            YELLOW,
            [
                (
                    px(-33),
                    y - 2
                ),
                (
                    px(-43),
                    y
                ),
                (
                    px(-33),
                    y + 2
                )
            ]
        )

        # WINGS

        pygame.draw.polygon(
            SCREEN,
            (
                92,
                100,
                112
            ),
            [
                (
                    px(-3),
                    y
                ),
                (
                    px(-28),
                    y + 25
                ),
                (
                    px(10),
                    y + 7
                ),
                (
                    px(24),
                    y + 2
                )
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            (
                125,
                132,
                142
            ),
            [
                (
                    px(-3),
                    y
                ),
                (
                    px(-24),
                    y - 21
                ),
                (
                    px(12),
                    y - 7
                ),
                (
                    px(24),
                    y - 2
                )
            ]
        )

        # FUSELAGE

        pygame.draw.polygon(
            SCREEN,
            (
                75,
                82,
                92
            ),
            [
                (
                    px(-32),
                    y - 7
                ),
                (
                    px(18),
                    y - 7
                ),
                (
                    px(42),
                    y
                ),
                (
                    px(18),
                    y + 7
                ),
                (
                    px(-32),
                    y + 7
                )
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            LIGHT_GREY,
            [
                (
                    px(-22),
                    y - 5
                ),
                (
                    px(18),
                    y - 5
                ),
                (
                    px(34),
                    y
                ),
                (
                    px(18),
                    y + 2
                ),
                (
                    px(-22),
                    y + 2
                )
            ]
        )

        # TAIL

        pygame.draw.polygon(
            SCREEN,
            (
                90,
                98,
                108
            ),
            [
                (
                    px(-25),
                    y - 4
                ),
                (
                    px(-39),
                    y - 19
                ),
                (
                    px(-15),
                    y - 6
                )
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            (
                90,
                98,
                108
            ),
            [
                (
                    px(-25),
                    y + 4
                ),
                (
                    px(-39),
                    y + 17
                ),
                (
                    px(-15),
                    y + 6
                )
            ]
        )

        # COCKPIT

        cockpit = pygame.Rect(
            0,
            0,
            16,
            8
        )

        cockpit.center = (
            px(15),
            y - 3
        )

        pygame.draw.ellipse(
            SCREEN,
            (
                55,
                160,
                205
            ),
            cockpit
        )

        pygame.draw.circle(
            SCREEN,
            RED,
            (
                px(-3),
                y
            ),
            3
        )


# ============================================================
# AIR BOMB
# ============================================================

class AirBomb:

    def __init__(
        self,
        x,
        y,
        owner
    ):

        self.x = float(x)

        self.y = float(y)

        self.owner = owner

        self.vx = random.uniform(
            -9,
            9
        )

        self.vy = random.uniform(
            65,
            105
        )

        self.alive = True


    def update(
        self,
        dt,
        game
    ):

        self.vy += (
            GRAVITY
            * 1.15
            * dt
        )

        self.x += (
            self.vx
            * dt
        )

        self.y += (
            self.vy
            * dt
        )

        if (
            0
            <= self.x
            < WIDTH
        ):

            ground = (
                game.terrain.get_height(
                    self.x
                )
            )

            if (
                self.y
                >= ground
            ):

                self.alive = False

                game.create_explosion(
                    self.owner,
                    self.x,
                    ground,
                    30,
                    42,

                    # VERY SMALL AIRSTRIKE CRATER
                    6,

                    ORANGE,

                    immune_tank=(
                        self.owner
                    )
                )

        elif (
            self.y
            > HEIGHT
        ):

            self.alive = False


    def draw(self):

        x = int(
            self.x
        )

        y = int(
            self.y
        )

        pygame.draw.polygon(
            SCREEN,
            GREY,
            [
                (
                    x,
                    y - 9
                ),
                (
                    x - 5,
                    y - 15
                ),
                (
                    x,
                    y - 12
                ),
                (
                    x + 5,
                    y - 15
                )
            ]
        )

        pygame.draw.ellipse(
            SCREEN,
            BLACK,
            (
                x - 5,
                y - 10,
                10,
                19
            )
        )

        pygame.draw.ellipse(
            SCREEN,
            GREY,
            (
                x - 3,
                y - 8,
                6,
                13
            )
        )


# ============================================================
# PROJECTILE
# ============================================================

class Projectile:

    def __init__(
        self,
        owner,
        angle,
        power,
        weapon,
        wind
    ):

        self.owner = owner

        self.weapon = weapon

        self.wind = wind

        self.x, self.y = (
            owner.turret_tip()
        )

        self.previous_x = (
            self.x
        )

        self.previous_y = (
            self.y
        )

        radians = math.radians(
            angle % 360
        )

        self.vx = (
            math.cos(
                radians
            )
            * power
        )

        self.vy = (
            -math.sin(
                radians
            )
            * power
        )

        self.alive = True

        self.life = 0

        self.trail = []


    # ========================================================
    # SNIPER DIRECT HIT
    # ========================================================

    def sniper_hit(
        self,
        game,
        tank
    ):

        if not self.alive:
            return

        self.alive = False

        damage = (
            WEAPONS[
                "Sniper Shell"
            ][
                "damage"
            ]
        )

        killed = (
            tank.take_damage(
                damage
            )
        )

        game.terrain.destroy_circle(
            self.x,
            self.y,
            WEAPONS[
                "Sniper Shell"
            ][
                "crater"
            ]
        )

        game.explosions.append(
            Explosion(
                self.x,
                self.y,
                18,
                WHITE
            )
        )

        for _ in range(18):

            game.particles.append(
                Particle(
                    self.x,
                    self.y
                )
            )

        if killed:

            game.reward_kill(
                self.owner,
                tank
            )

        else:

            game.set_message(
                f"SNIPER HIT "
                f"{tank.name}! "
                f"{damage} DAMAGE!"
            )


    def update(
        self,
        dt,
        game
    ):

        if not self.alive:
            return

        self.life += dt

        # Remember previous position
        # so sniper checks the entire path.

        self.previous_x = (
            self.x
        )

        self.previous_y = (
            self.y
        )

        self.vx += (
            self.wind
            * dt
        )

        self.vy += (
            GRAVITY
            * dt
        )

        self.x += (
            self.vx
            * dt
        )

        self.y += (
            self.vy
            * dt
        )

        self.trail.append(
            (
                int(self.x),
                int(self.y)
            )
        )

        if (
            len(
                self.trail
            )
            > 25
        ):

            self.trail.pop(
                0
            )

        # ====================================================
        # TANK COLLISION
        # ====================================================

        if self.life > 0.08:

            for tank in game.tanks:

                if not tank.alive:
                    continue

                if (
                    tank is self.owner
                    and self.life < 0.30
                ):

                    continue

                tank_center_x = (
                    tank.x
                )

                tank_center_y = (
                    tank.y
                    - 7
                )

                # ============================================
                # SNIPER SWEPT COLLISION
                # ============================================

                if (
                    self.weapon
                    == "Sniper Shell"
                ):

                    distance = (
                        distance_to_line_segment(
                            tank_center_x,
                            tank_center_y,

                            self.previous_x,
                            self.previous_y,

                            self.x,
                            self.y
                        )
                    )

                    # Bigger direct-hit detection
                    # so fast sniper rounds cannot skip tanks.

                    if distance <= 23:

                        self.sniper_hit(
                            game,
                            tank
                        )

                        return

                # ============================================
                # NORMAL SHELL
                # ============================================

                else:

                    distance = math.hypot(
                        tank_center_x
                        - self.x,

                        tank_center_y
                        - self.y
                    )

                    if distance <= 15:

                        self.explode(
                            game
                        )

                        return

        # ====================================================
        # OUT OF MAP
        # ====================================================

        if (
            self.x < -120
            or self.x
            > WIDTH + 120
            or self.y
            > HEIGHT + 120
        ):

            self.alive = False

            return

        # ====================================================
        # TERRAIN COLLISION
        # ====================================================

        if (
            0
            <= self.x
            < WIDTH
        ):

            if (
                self.y
                >= game.terrain.get_height(
                    self.x
                )
            ):

                self.explode(
                    game
                )


    def explode(
        self,
        game
    ):

        if not self.alive:
            return

        self.alive = False

        data = (
            WEAPONS[
                self.weapon
            ]
        )

        # ====================================================
        # AIR STRIKE NEVER USES PROJECTILE.
        # SAFETY ONLY.
        # ====================================================

        if (
            self.weapon
            == "Air Strike"
        ):

            return

        # ====================================================
        # NAPALM
        # ====================================================

        if (
            self.weapon
            == "Napalm"
        ):

            game.create_explosion(
                self.owner,
                self.x,
                self.y,
                data["damage"],
                data["radius"],
                data["crater"],
                ORANGE
            )

            for _ in range(65):

                game.corrosive_particles.append(
                    CorrosiveParticle(
                        self.x,
                        self.y,
                        self.owner
                    )
                )

            return

        # ====================================================
        # EMP
        # ====================================================

        if (
            self.weapon
            == "EMP"
        ):

            game.create_explosion(
                self.owner,
                self.x,
                self.y,
                data["damage"],
                data["radius"],
                data["crater"],
                CYAN,
                emp=True
            )

            return

        # ====================================================
        # NORMAL SHELL
        # ====================================================

        game.create_explosion(
            self.owner,
            self.x,
            self.y,
            data["damage"],
            data["radius"],
            data["crater"],
            data["color"]
        )


    def draw(self):

        for point in self.trail:

            pygame.draw.circle(
                SCREEN,
                LIGHT_GREY,
                point,
                2
            )

        # Sniper tracer

        if (
            self.weapon
            == "Sniper Shell"
        ):

            if (
                len(
                    self.trail
                )
                >= 2
            ):

                pygame.draw.line(
                    SCREEN,
                    WHITE,
                    self.trail[-2],
                    self.trail[-1],
                    3
                )

            pygame.draw.circle(
                SCREEN,
                WHITE,
                (
                    int(self.x),
                    int(self.y)
                ),
                5
            )

            pygame.draw.circle(
                SCREEN,
                CYAN,
                (
                    int(self.x),
                    int(self.y)
                ),
                2
            )

            return

        projectile_size = (
            6
            if self.weapon
            == "Cannon Ball"
            else 4
        )

        pygame.draw.circle(
            SCREEN,
            WEAPONS[
                self.weapon
            ][
                "color"
            ],
            (
                int(self.x),
                int(self.y)
            ),
            projectile_size
        )


# ============================================================
# GAME
# ============================================================

class Game:

    def __init__(self):

        self.terrain = (
            Terrain()
        )

        self.player = Tank(
            90,
            BLUE,
            "BLUE",
            True
        )

        self.enemies = [

            Tank(
                330,
                RED,
                "RED"
            ),

            Tank(
                570,
                PURPLE,
                "PURPLE"
            ),

            Tank(
                805,
                ORANGE,
                "ORANGE"
            )
        ]

        self.tanks = [
            self.player
        ] + self.enemies

        for tank in self.tanks:

            tank.update_ground(
                self.terrain
            )

        self.projectiles = []

        self.explosions = []

        self.particles = []

        self.corrosive_particles = []

        self.air_planes = []

        self.air_bombs = []

        self.current_turn = 0

        self.wind = random.uniform(
            -22,
            22
        )

        self.shop_open = False

        self.shot_active = False

        self.turn_delay = 0

        self.ai_timer = 0

        self.game_over = False

        self.message = (
            "Your turn"
        )

        self.build_shop_rects()


    # ========================================================
    # SHOP
    # ========================================================

    def build_shop_rects(self):

        self.shop_rects = {}

        y = 180

        for item in (
            "Fuel",
            "Repair",
            "Shield",
            "Targeting"
        ):

            self.shop_rects[
                item
            ] = pygame.Rect(
                55,
                y,
                340,
                44
            )

            y += 54

        y = 145

        for weapon in WEAPON_ORDER[1:]:

            self.shop_rects[
                weapon
            ] = pygame.Rect(
                495,
                y,
                350,
                36
            )

            y += 41


    def set_message(
        self,
        text
    ):

        self.message = text


    # ========================================================
    # KILL REWARD
    # ========================================================

    def reward_kill(
        self,
        killer,
        victim
    ):

        if killer is victim:
            return

        killer.credits += 500

        killer.health = min(
            MAX_HEALTH,
            killer.health
            + 50
        )

        self.set_message(
            f"{killer.name} destroyed "
            f"{victim.name}! "
            f"+500 credits +50 HP"
        )


    # ========================================================
    # BUY SUPPLY
    # ========================================================

    def buy_supply(
        self,
        item
    ):

        cost = (
            SUPPLY_PRICES[
                item
            ]
        )

        if (
            self.player.credits
            < cost
        ):

            self.set_message(
                "Not enough credits!"
            )

            return

        if item == "Fuel":

            if (
                self.player.fuel
                >= MAX_FUEL
            ):

                self.set_message(
                    "Fuel already full!"
                )

                return

            self.player.fuel = min(
                MAX_FUEL,
                self.player.fuel
                + 50
            )

        elif item == "Repair":

            if (
                self.player.health
                >= MAX_HEALTH
            ):

                self.set_message(
                    "Health already full!"
                )

                return

            self.player.health = min(
                MAX_HEALTH,
                self.player.health
                + 50
            )

        elif item == "Shield":

            if (
                self.player.shield
                >= MAX_SHIELD
            ):

                self.set_message(
                    "Shield already full!"
                )

                return

            self.player.shield = min(
                MAX_SHIELD,
                self.player.shield
                + 50
            )

        elif item == "Targeting":

            if self.player.targeting:

                self.set_message(
                    "Targeting already owned!"
                )

                return

            self.player.targeting = True

        self.player.credits -= cost

        self.set_message(
            f"PURCHASED {item}!"
        )


    # ========================================================
    # BUY WEAPON
    # ========================================================

    def buy_weapon(
        self,
        weapon
    ):

        cost = (
            WEAPONS[
                weapon
            ][
                "cost"
            ]
        )

        if (
            self.player.credits
            < cost
        ):

            self.set_message(
                "Not enough credits!"
            )

            return

        self.player.credits -= (
            cost
        )

        self.player.weapons[
            weapon
        ] += 1

        self.set_message(
            f"PURCHASED "
            f"{weapon}! "
            f"Ammo: "
            f"{self.player.weapons[weapon]}"
        )


    # ========================================================
    # MOUSE PURCHASE
    # ========================================================

    def direct_mouse_purchase(
        self,
        mouse_position
    ):

        for item in (
            "Fuel",
            "Repair",
            "Shield",
            "Targeting"
        ):

            rect = (
                self.shop_rects[
                    item
                ]
            )

            if rect.collidepoint(
                mouse_position
            ):

                self.buy_supply(
                    item
                )

                return True

        for weapon in WEAPON_ORDER[1:]:

            rect = (
                self.shop_rects[
                    weapon
                ]
            )

            if rect.collidepoint(
                mouse_position
            ):

                self.buy_weapon(
                    weapon
                )

                return True

        return False


    # ========================================================
    # EXPLOSION DAMAGE
    # ========================================================

    def create_explosion(
        self,
        owner,
        x,
        y,
        damage,
        radius,
        crater,
        color,
        emp=False,
        immune_tank=None
    ):

        self.terrain.destroy_circle(
            x,
            y,
            crater
        )

        self.explosions.append(
            Explosion(
                x,
                y,
                radius,
                color
            )
        )

        for _ in range(
            min(
                90,
                int(radius)
            )
        ):

            self.particles.append(
                Particle(
                    x,
                    y
                )
            )

        for tank in self.tanks:

            if not tank.alive:
                continue

            if (
                tank
                is immune_tank
            ):

                continue

            distance = math.hypot(
                tank.x
                - x,
                (
                    tank.y
                    - 8
                )
                - y
            )

            if (
                distance
                > radius
            ):

                continue

            damage_amount = max(
                1,
                damage
                * (
                    1
                    - distance
                    / radius
                )
            )

            killed = (
                tank.take_damage(
                    damage_amount
                )
            )

            if emp:

                tank.fuel = max(
                    0,
                    tank.fuel
                    - 40
                )

                tank.shield = max(
                    0,
                    tank.shield
                    - 35
                )

                tank.power = max(
                    MIN_POWER,
                    tank.power
                    - 80
                )

            if killed:

                self.reward_kill(
                    owner,
                    tank
                )


    # ========================================================
    # AIR STRIKE
    #
    # 10 PLANES
    # 15 BOMBS TOTAL
    # ========================================================

    def start_air_strike(
        self,
        owner
    ):

        self.set_message(
            f"{owner.name} "
            f"CALLED AIR STRIKE!"
        )

        number_of_planes = 10

        number_of_bombs = 15

        # Divide entire map into 15 sections
        # and put one bomb target inside each.

        zone_width = (
            WIDTH
            / number_of_bombs
        )

        bomb_targets = []

        for i in range(
            number_of_bombs
        ):

            zone_start = (
                i
                * zone_width
            )

            zone_end = (
                zone_start
                + zone_width
            )

            target_x = random.uniform(
                zone_start + 12,
                zone_end - 12
            )

            target_x = max(
                25,
                min(
                    WIDTH - 25,
                    target_x
                )
            )

            bomb_targets.append(
                target_x
            )

        plane_targets = [

            []

            for _ in range(
                number_of_planes
            )
        ]

        # 15 bombs shared by 10 planes.

        for (
            index,
            target_x
        ) in enumerate(
            bomb_targets
        ):

            plane_index = (
                index
                % number_of_planes
            )

            plane_targets[
                plane_index
            ].append(
                target_x
            )

        for i in range(
            number_of_planes
        ):

            self.air_planes.append(
                AirStrikePlane(
                    owner,
                    i,
                    plane_targets[i]
                )
            )


    # ========================================================
    # FIRE
    # ========================================================

    def fire(
        self,
        tank
    ):

        if self.shot_active:
            return

        weapon = (
            tank.selected_weapon
        )

        # ====================================================
        # AMMO CHECK
        # ====================================================

        if (
            tank.weapons.get(
                weapon,
                0
            )
            <= 0
        ):

            if tank.is_player:

                self.set_message(
                    f"No {weapon} ammo! "
                    f"Buy it in the shop."
                )

                return

            weapon = (
                "Small Shell"
            )

            tank.selected_weapon = (
                "Small Shell"
            )

        # ====================================================
        # REMOVE AMMO
        # ====================================================

        if (
            weapon
            != "Small Shell"
        ):

            tank.weapons[
                weapon
            ] -= 1

        # ====================================================
        # AIR STRIKE
        #
        # IMPORTANT:
        # NO Projectile() IS CREATED.
        #
        # SPACE -> PLANES DIRECTLY
        # ====================================================

        if (
            weapon
            == "Air Strike"
        ):

            self.shot_active = (
                True
            )

            self.start_air_strike(
                tank
            )

            return

        # ====================================================
        # FLAK CANNON
        # ====================================================

        if (
            weapon
            == "Flak Cannon"
        ):

            for offset in (
                -8,
                -4,
                0,
                4,
                8
            ):

                self.projectiles.append(
                    Projectile(
                        tank,
                        (
                            tank.angle
                            + offset
                        )
                        % 360,
                        tank.power,
                        weapon,
                        self.wind
                    )
                )

        # ====================================================
        # NORMAL PROJECTILE WEAPONS
        # ====================================================

        else:

            self.projectiles.append(
                Projectile(
                    tank,
                    tank.angle,
                    tank.power,
                    weapon,
                    self.wind
                )
            )

        self.shot_active = True

        self.set_message(
            f"{tank.name} "
            f"fired {weapon}"
        )


    # ========================================================
    # AI TARGETING
    # ========================================================

    def ai_choose_target(
        self,
        tank
    ):

        targets = [

            other

            for other
            in self.tanks

            if (
                other.alive
                and other
                is not tank
            )
        ]

        if not targets:
            return None

        return random.choice(
            targets
        )


    def ai_take_turn(
        self,
        tank
    ):

        if not tank.alive:

            self.next_turn()

            return

        target = (
            self.ai_choose_target(
                tank
            )
        )

        if target is None:
            return

        dx = (
            target.x
            - tank.x
        )

        distance = (
            abs(dx)
        )

        if dx >= 0:

            tank.angle = (
                random.uniform(
                    37,
                    54
                )
            )

        else:

            tank.angle = (
                random.uniform(
                    126,
                    143
                )
            )

        estimated_power = (
            math.sqrt(
                max(
                    1,
                    GRAVITY
                    * distance
                )
            )
            * 1.45
        )

        tank.power = max(
            MIN_POWER,
            min(
                MAX_POWER,
                estimated_power
                + random.uniform(
                    -45,
                    45
                )
            )
        )

        usable = [

            weapon

            for weapon
            in WEAPON_ORDER

            if (
                tank.weapons.get(
                    weapon,
                    0
                )
                > 0
            )
        ]

        if (
            random.random()
            < 0.68
            or not usable
        ):

            tank.selected_weapon = (
                "Small Shell"
            )

        else:

            tank.selected_weapon = (
                random.choice(
                    usable
                )
            )

        self.fire(
            tank
        )


    # ========================================================
    # NEXT TURN
    # ========================================================

    def next_turn(self):

        if self.check_game_over():
            return

        for _ in range(
            len(
                self.tanks
            )
        ):

            self.current_turn = (
                self.current_turn
                + 1
            ) % len(
                self.tanks
            )

            if (
                self.current_turn
                == 0
            ):

                self.wind = (
                    random.uniform(
                        -24,
                        24
                    )
                )

            tank = (
                self.tanks[
                    self.current_turn
                ]
            )

            if tank.alive:

                if tank.is_player:

                    self.set_message(
                        "Your turn"
                    )

                else:

                    self.set_message(
                        f"{tank.name}'s turn"
                    )

                    self.ai_timer = (
                        0.8
                    )

                return


    # ========================================================
    # GAME OVER
    # ========================================================

    def check_game_over(self):

        if not self.player.alive:

            self.game_over = True

            self.message = (
                "YOU LOST!"
            )

            return True

        if not any(
            enemy.alive
            for enemy
            in self.enemies
        ):

            self.game_over = True

            self.message = (
                "YOU WIN!"
            )

            return True

        return False


    # ========================================================
    # WEAPON SELECTION
    # ========================================================

    def select_weapon(
        self,
        index
    ):

        if (
            0
            <= index
            < len(
                WEAPON_ORDER
            )
        ):

            weapon = (
                WEAPON_ORDER[
                    index
                ]
            )

            self.player.selected_weapon = (
                weapon
            )

            if (
                weapon
                != "Small Shell"
                and self.player.weapons[
                    weapon
                ]
                <= 0
            ):

                self.set_message(
                    f"No {weapon} ammo. "
                    f"Open shop and click BUY."
                )


    # ========================================================
    # TARGETING PREVIEW
    # ========================================================

    def draw_targeting(self):

        if not self.player.targeting:
            return

        if self.current_turn != 0:
            return

        if self.shop_open:
            return

        # Air strike has no projectile,
        # therefore no trajectory line.

        if (
            self.player.selected_weapon
            == "Air Strike"
        ):

            return

        x, y = (
            self.player.turret_tip()
        )

        radians = math.radians(
            self.player.angle
            % 360
        )

        vx = (
            math.cos(
                radians
            )
            * self.player.power
        )

        vy = (
            -math.sin(
                radians
            )
            * self.player.power
        )

        simulation_step = (
            0.07
        )

        for i in range(90):

            vx += (
                self.wind
                * simulation_step
            )

            vy += (
                GRAVITY
                * simulation_step
            )

            x += (
                vx
                * simulation_step
            )

            y += (
                vy
                * simulation_step
            )

            if (
                x < 0
                or x >= WIDTH
                or y > HEIGHT
            ):

                break

            if (
                i % 2 == 0
            ):

                pygame.draw.circle(
                    SCREEN,
                    WHITE,
                    (
                        int(x),
                        int(y)
                    ),
                    2
                )

            if (
                y
                >= self.terrain.get_height(
                    x
                )
            ):

                break


    # ========================================================
    # UPDATE
    # ========================================================

    def update(
        self,
        dt
    ):

        # PROJECTILES

        for projectile in self.projectiles[:]:

            projectile.update(
                dt,
                self
            )

            if not projectile.alive:

                self.projectiles.remove(
                    projectile
                )

        # PLANES

        for plane in self.air_planes[:]:

            plane.update(
                dt,
                self
            )

            if not plane.alive:

                self.air_planes.remove(
                    plane
                )

        # BOMBS

        for bomb in self.air_bombs[:]:

            bomb.update(
                dt,
                self
            )

            if not bomb.alive:

                self.air_bombs.remove(
                    bomb
                )

        # EXPLOSIONS

        for explosion in self.explosions[:]:

            explosion.update(
                dt
            )

            if not explosion.alive:

                self.explosions.remove(
                    explosion
                )

        # PARTICLES

        for particle in self.particles[:]:

            particle.update(
                dt
            )

            if not particle.alive:

                self.particles.remove(
                    particle
                )

        # NAPALM

        for particle in self.corrosive_particles[:]:

            particle.update(
                dt,
                self
            )

            if not particle.alive:

                self.corrosive_particles.remove(
                    particle
                )

        # TANK GROUND POSITION

        for tank in self.tanks:

            if tank.alive:

                tank.update_ground(
                    self.terrain
                )

        # ====================================================
        # WAIT FOR SHOT / AIRSTRIKE TO FINISH
        # ====================================================

        if self.shot_active:

            finished = (

                not self.projectiles

                and not self.air_planes

                and not self.air_bombs
            )

            if finished:

                if (
                    self.turn_delay
                    <= 0
                ):

                    self.turn_delay = (
                        0.7
                    )

                else:

                    self.turn_delay -= dt

                    if (
                        self.turn_delay
                        <= 0
                    ):

                        self.turn_delay = 0

                        self.shot_active = False

                        if not self.check_game_over():

                            self.next_turn()

        # ====================================================
        # AI TURN
        # ====================================================

        if (
            not self.game_over
            and self.current_turn
            != 0
            and not self.shot_active
        ):

            current = (
                self.tanks[
                    self.current_turn
                ]
            )

            if not current.alive:

                self.next_turn()

            else:

                self.ai_timer -= dt

                if (
                    self.ai_timer
                    <= 0
                ):

                    self.ai_timer = (
                        999
                    )

                    self.ai_take_turn(
                        current
                    )

        self.check_game_over()


    # ========================================================
    # HUD BAR
    # ========================================================

    def draw_bar(
        self,
        x,
        y,
        width,
        value,
        maximum,
        color
    ):

        pygame.draw.rect(
            SCREEN,
            BLACK,
            (
                x,
                y,
                width,
                10
            )
        )

        fill = int(
            (
                width - 2
            )
            * max(
                0,
                min(
                    1,
                    value
                    / maximum
                )
            )
        )

        pygame.draw.rect(
            SCREEN,
            color,
            (
                x + 1,
                y + 1,
                fill,
                8
            )
        )


    # ========================================================
    # HUD
    # ========================================================

    def draw_hud(self):

        pygame.draw.rect(
            SCREEN,
            DARK,
            (
                0,
                0,
                WIDTH,
                88
            )
        )

        SCREEN.blit(
            SMALL.render(
                f"HEALTH "
                f"{self.player.health}",
                True,
                WHITE
            ),
            (
                10,
                8
            )
        )

        self.draw_bar(
            10,
            28,
            105,
            self.player.health,
            MAX_HEALTH,
            GREEN
        )

        SCREEN.blit(
            SMALL.render(
                f"FUEL "
                f"{int(self.player.fuel)}",
                True,
                WHITE
            ),
            (
                130,
                8
            )
        )

        self.draw_bar(
            130,
            28,
            95,
            self.player.fuel,
            MAX_FUEL,
            YELLOW
        )

        SCREEN.blit(
            SMALL.render(
                f"SHIELD "
                f"{int(self.player.shield)}",
                True,
                WHITE
            ),
            (
                240,
                8
            )
        )

        self.draw_bar(
            240,
            28,
            95,
            self.player.shield,
            MAX_SHIELD,
            CYAN
        )

        SCREEN.blit(
            FONT.render(
                f"${self.player.credits}",
                True,
                YELLOW
            ),
            (
                350,
                15
            )
        )

        SCREEN.blit(
            SMALL.render(
                f"ANGLE "
                f"{int(self.player.angle) % 360}°",
                True,
                WHITE
            ),
            (
                440,
                8
            )
        )

        SCREEN.blit(
            SMALL.render(
                f"POWER "
                f"{int(self.player.power)}",
                True,
                WHITE
            ),
            (
                440,
                28
            )
        )

        wind_symbol = (
            ">"
            if self.wind >= 0
            else "<"
        )

        SCREEN.blit(
            SMALL.render(
                f"WIND "
                f"{wind_symbol} "
                f"{abs(self.wind):.1f}",
                True,
                CYAN
            ),
            (
                540,
                8
            )
        )

        weapon = (
            self.player.selected_weapon
        )

        ammo = (
            "INF"
            if weapon == "Small Shell"
            else str(
                self.player.weapons[
                    weapon
                ]
            )
        )

        weapon_surface = (
            SMALL.render(
                f"{weapon} "
                f"[{ammo}]",
                True,
                WHITE
            )
        )

        SCREEN.blit(
            weapon_surface,
            (
                WIDTH
                - weapon_surface.get_width()
                - 10,
                28
            )
        )

        message_surface = (
            SMALL.render(
                self.message,
                True,
                YELLOW
            )
        )

        SCREEN.blit(
            message_surface,
            (
                WIDTH // 2
                - message_surface.get_width()
                // 2,
                67
            )
        )


    # ========================================================
    # SHOP BUTTON
    # ========================================================

    def draw_shop_button(
        self,
        name,
        label
    ):

        rect = (
            self.shop_rects[
                name
            ]
        )

        hovered = (
            rect.collidepoint(
                pygame.mouse.get_pos()
            )
        )

        if hovered:

            color = (
                95,
                125,
                165
            )

        else:

            color = (
                55,
                70,
                90
            )

        pygame.draw.rect(
            SCREEN,
            color,
            rect,
            border_radius=7
        )

        pygame.draw.rect(
            SCREEN,
            WHITE,
            rect,
            2,
            border_radius=7
        )

        text = SMALL.render(
            label,
            True,
            WHITE
        )

        SCREEN.blit(
            text,
            (
                rect.centerx
                - text.get_width()
                // 2,

                rect.centery
                - text.get_height()
                // 2
            )
        )


    # ========================================================
    # SHOP
    # ========================================================

    def draw_shop(self):

        overlay = pygame.Surface(
            (
                WIDTH,
                HEIGHT
            ),
            pygame.SRCALPHA
        )

        overlay.fill(
            (
                0,
                0,
                0,
                205
            )
        )

        SCREEN.blit(
            overlay,
            (
                0,
                0
            )
        )

        panel = pygame.Rect(
            30,
            88,
            WIDTH - 60,
            HEIGHT - 118
        )

        pygame.draw.rect(
            SCREEN,
            PANEL,
            panel,
            border_radius=10
        )

        pygame.draw.rect(
            SCREEN,
            WHITE,
            panel,
            2,
            border_radius=10
        )

        title = BIG.render(
            "CLICK TO PURCHASE",
            True,
            YELLOW
        )

        SCREEN.blit(
            title,
            (
                WIDTH // 2
                - title.get_width()
                // 2,
                98
            )
        )

        credits = FONT.render(
            f"Credits: "
            f"${self.player.credits}",
            True,
            GREEN
        )

        SCREEN.blit(
            credits,
            (
                WIDTH // 2
                - credits.get_width()
                // 2,
                133
            )
        )

        SCREEN.blit(
            FONT.render(
                "SUPPLIES",
                True,
                CYAN
            ),
            (
                185,
                150
            )
        )

        SCREEN.blit(
            FONT.render(
                "WEAPONS",
                True,
                ORANGE
            ),
            (
                625,
                118
            )
        )

        self.draw_shop_button(
            "Fuel",
            "BUY FUEL +50   $50"
        )

        self.draw_shop_button(
            "Repair",
            "BUY HEALTH +50   $75"
        )

        self.draw_shop_button(
            "Shield",
            "BUY SHIELD +50   $150"
        )

        self.draw_shop_button(
            "Targeting",
            "BUY TARGETING   $200"
        )

        for weapon in WEAPON_ORDER[1:]:

            self.draw_shop_button(
                weapon,
                f"BUY {weapon}   "
                f"${WEAPONS[weapon]['cost']}"
            )

        instruction = SMALL.render(
            "LEFT MOUSE BUTTON = BUY   |   "
            "B or ESC = CLOSE",
            True,
            LIGHT_GREY
        )

        SCREEN.blit(
            instruction,
            (
                WIDTH // 2
                - instruction.get_width()
                // 2,
                HEIGHT - 34
            )
        )


    # ========================================================
    # DRAW GAME
    # ========================================================

    def draw(self):

        SCREEN.fill(
            (
                105,
                180,
                235
            )
        )

        pygame.draw.circle(
            SCREEN,
            (
                255,
                235,
                160
            ),
            (
                WIDTH - 100,
                125
            ),
            38
        )

        self.terrain.draw()

        self.draw_targeting()

        for tank in self.tanks:

            tank.draw(
                self.terrain
            )

        for projectile in self.projectiles:

            projectile.draw()

        for plane in self.air_planes:

            plane.draw()

        for bomb in self.air_bombs:

            bomb.draw()

        for particle in self.corrosive_particles:

            particle.draw()

        for particle in self.particles:

            particle.draw()

        for explosion in self.explosions:

            explosion.draw()

        self.draw_hud()

        controls = TINY.render(
            "A/D MOVE | "
            "LEFT/RIGHT 360 AIM | "
            "UP/DOWN POWER | "
            "SPACE FIRE | "
            "0-9 WEAPONS | "
            "B SHOP",
            True,
            WHITE
        )

        SCREEN.blit(
            controls,
            (
                WIDTH // 2
                - controls.get_width()
                // 2,
                HEIGHT - 15
            )
        )

        if self.shop_open:

            self.draw_shop()

        if self.game_over:

            overlay = pygame.Surface(
                (
                    WIDTH,
                    HEIGHT
                ),
                pygame.SRCALPHA
            )

            overlay.fill(
                (
                    0,
                    0,
                    0,
                    190
                )
            )

            SCREEN.blit(
                overlay,
                (
                    0,
                    0
                )
            )

            color = (
                GREEN
                if self.player.alive
                else RED
            )

            result = BIG.render(
                self.message,
                True,
                color
            )

            SCREEN.blit(
                result,
                (
                    WIDTH // 2
                    - result.get_width()
                    // 2,
                    HEIGHT // 2
                    - 40
                )
            )

            restart = FONT.render(
                "Press R to restart",
                True,
                WHITE
            )

            SCREEN.blit(
                restart,
                (
                    WIDTH // 2
                    - restart.get_width()
                    // 2,
                    HEIGHT // 2
                    + 10
                )
            )

        pygame.display.flip()


# ============================================================
# MAIN
# ============================================================

def main():

    game = Game()

    while True:

        dt = (
            CLOCK.tick(
                FPS
            )
            / 1000.0
        )

        for event in pygame.event.get():

            if (
                event.type
                == pygame.QUIT
            ):

                pygame.quit()

                sys.exit()

            # =================================================
            # MOUSE PURCHASE
            # =================================================

            if (
                event.type
                == pygame.MOUSEBUTTONDOWN
                and event.button == 1
            ):

                if game.shop_open:

                    game.direct_mouse_purchase(
                        event.pos
                    )

                    continue

            if (
                event.type
                == pygame.KEYDOWN
            ):

                # =============================================
                # RESTART
                # =============================================

                if game.game_over:

                    if (
                        event.key
                        == pygame.K_r
                    ):

                        game = Game()

                    continue

                # =============================================
                # ESCAPE
                # =============================================

                if (
                    event.key
                    == pygame.K_ESCAPE
                ):

                    if game.shop_open:

                        game.shop_open = (
                            False
                        )

                    else:

                        pygame.quit()

                        sys.exit()

                # =============================================
                # PLAYER TURN
                # =============================================

                if (
                    game.current_turn
                    == 0
                    and not game.shot_active
                ):

                    if (
                        event.key
                        == pygame.K_b
                    ):

                        game.shop_open = (
                            not game.shop_open
                        )

                        continue

                    if not game.shop_open:

                        # FIRE

                        if (
                            event.key
                            == pygame.K_SPACE
                        ):

                            game.fire(
                                game.player
                            )

                        # WEAPONS

                        elif (
                            event.key
                            == pygame.K_0
                        ):

                            game.select_weapon(
                                0
                            )

                        elif (
                            event.key
                            == pygame.K_1
                        ):

                            game.select_weapon(
                                1
                            )

                        elif (
                            event.key
                            == pygame.K_2
                        ):

                            game.select_weapon(
                                2
                            )

                        elif (
                            event.key
                            == pygame.K_3
                        ):

                            game.select_weapon(
                                3
                            )

                        elif (
                            event.key
                            == pygame.K_4
                        ):

                            # SNIPER SHELL

                            game.select_weapon(
                                4
                            )

                        elif (
                            event.key
                            == pygame.K_5
                        ):

                            game.select_weapon(
                                5
                            )

                        elif (
                            event.key
                            == pygame.K_6
                        ):

                            game.select_weapon(
                                6
                            )

                        elif (
                            event.key
                            == pygame.K_7
                        ):

                            # AIR STRIKE

                            game.select_weapon(
                                7
                            )

                        elif (
                            event.key
                            == pygame.K_8
                        ):

                            game.select_weapon(
                                8
                            )

                        elif (
                            event.key
                            == pygame.K_9
                        ):

                            game.select_weapon(
                                9
                            )

        keys = (
            pygame.key.get_pressed()
        )

        if (
            not game.game_over
            and game.current_turn
            == 0
            and not game.shot_active
            and not game.shop_open
        ):

            player = (
                game.player
            )

            # =================================================
            # MOVEMENT
            # =================================================

            if (
                keys[
                    pygame.K_a
                ]
            ):

                player.move(
                    -1,
                    dt,
                    game.terrain
                )

            if (
                keys[
                    pygame.K_d
                ]
            ):

                player.move(
                    1,
                    dt,
                    game.terrain
                )

            # =================================================
            # 360 DEGREE AIM
            # =================================================

            if (
                keys[
                    pygame.K_LEFT
                ]
            ):

                player.angle = (
                    player.angle
                    + 110
                    * dt
                ) % 360

            if (
                keys[
                    pygame.K_RIGHT
                ]
            ):

                player.angle = (
                    player.angle
                    - 110
                    * dt
                ) % 360

            # =================================================
            # POWER
            # =================================================

            if (
                keys[
                    pygame.K_UP
                ]
            ):

                player.power = min(
                    MAX_POWER,
                    player.power
                    + 180
                    * dt
                )

            if (
                keys[
                    pygame.K_DOWN
                ]
            ):

                player.power = max(
                    MIN_POWER,
                    player.power
                    - 180
                    * dt
                )

        game.update(
            dt
        )

        game.draw()


if __name__ == "__main__":

    main()