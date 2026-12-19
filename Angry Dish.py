# Install once:
# python -m pip install pygame-ce "pymunk>=7,<8"

from pathlib import Path
import math
import random

import pygame
import pymunk


WIDTH, HEIGHT = 1200, 760
GROUND = 610
LEFT_BORDER, RIGHT_BORDER = 20, 1180
SLING = pygame.Vector2(225, 435)

INK = (24, 49, 43)
CREAM = (245, 249, 226)
LIME = (207, 244, 89)

LEVEL_NAMES = [
    "FIRST SPROUT",
    "DOUBLE TROUBLE",
    "LEAF IT TO ME",
    "SHORT FUSE",
    "CHAIN REACTION",
    "HILLSIDE GUARD",
    "SKY STEPS",
    "BREAKABLE BRIDGE",
    "STONE STAIRCASE",
    "ROCK CITADEL",
    "SPLIT BUNKERS",
    "HIGH SECURITY",
    "FORTRESS VALLEY",
    "FINAL ASCENT",
    "BOSS PIKACHU",
]


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(
            (WIDTH, HEIGHT), pygame.RESIZABLE
        )
        pygame.display.set_caption("Angry Oddish")
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = {
            size: pygame.font.SysFont("Arial", size, bold=True)
            for size in (15, 18, 22, 28, 44)
        }

        base = Path(__file__).resolve().parent
        candidates = [
            base / "background_hd.png",
            base / "assets" / "background_hd.png",
            Path(
                r"C:\Users\victo\Documents\Codex\2026-10-03"
                r"\ma\outputs\AngryOddish\assets\background_hd.png"
            ),
            base / "background.png",
            base / "assets" / "background.png",
            Path(
                r"C:\Users\victo\AppData\Local\Temp"
                r"\codex-clipboard-4ac4c052-154f-4937-927f-6b06014a90da.png"
            ),
        ]
        background_path = next(
            (path for path in candidates if path.is_file()), None
        )
        if background_path is None:
            raise FileNotFoundError(
                "Put background_hd.png or background.png beside this script."
            )

        background = pygame.image.load(str(background_path)).convert()
        self.background = pygame.transform.smoothscale(
            background, (1160, 530)
        )

        self.oddish((-100, -100))
        pygame.display.set_icon(
            pygame.transform.smoothscale(self._oddish_sprite, (48, 48))
        )

        self.best = [0] * len(LEVEL_NAMES)
        self.angle = 35
        self.power = 80
        self.buttons = {}
        self.offset = (0, 0)
        self.display_scale = 1
        self.load_level(0)

    def text(self, value, position, size=18, color=INK, centered=False):
        image = self.fonts[size].render(str(value), True, color)
        rect = (
            image.get_rect(center=position)
            if centered else image.get_rect(topleft=position)
        )
        self.canvas.blit(image, rect)

    def button(self, name, label, rect, active=False):
        rect = pygame.Rect(rect)
        self.buttons[name] = rect
        pygame.draw.rect(
            self.canvas,
            LIME if active else (48, 76, 63),
            rect,
            border_radius=12,
        )
        self.text(
            label, rect.center, 18,
            INK if active else CREAM, centered=True
        )

    def add_box(self, x, y, width, height, stone=False):
        mass = width * height / 1600 * (2 if stone else 1)
        body = pymunk.Body(
            mass, pymunk.moment_for_box(mass, (width, height))
        )
        body.position = x, y
        shape = pymunk.Poly.create_box(body, (width, height), radius=2)
        shape.friction = 0.85
        shape.elasticity = 0.06
        shape.collision_type = 2
        self.space.add(body, shape)
        self.blocks.append({
            "body": body,
            "shape": shape,
            "stone": stone,
            "hp": 2600 if stone else 1450,
        })

    def add_tnt(self, x, y):
        self.add_box(x, y, 36, 40)
        block = self.blocks[-1]
        block["tnt"] = True
        block["shape"].collision_type = 4

    def add_target(self, x, y, boss=False):
        radius, mass = (40, 5) if boss else (22, 1.2)
        body = pymunk.Body(
            mass, pymunk.moment_for_circle(mass, 0, radius)
        )
        body.position = x, y
        shape = pymunk.Circle(body, radius)
        shape.friction = 0.8
        shape.elasticity = 0.1
        shape.collision_type = 3
        self.space.add(body, shape)
        self.targets.append({
            "body": body,
            "shape": shape,
            "boss": boss,
            "radius": radius,
            "hp": 2600 if boss else 115,
            "max_hp": 2600 if boss else 115,
        })

    def plateau(self, left, right, top):
        vertices = [
            (left, top), (right, top),
            (right, GROUND), (left, GROUND),
        ]
        shape = pymunk.Poly(self.space.static_body, vertices)
        shape.friction = 1.1
        self.space.add(shape)
        self.terrain.append((left, right, top))

    def tower(self, x, floors=1, base=GROUND):
        for floor in range(floors):
            y = base - floor * 110
            self.add_box(x - 53, y - 46, 18, 92)
            self.add_box(x + 53, y - 46, 18, 92)
            self.add_box(x, y - 101, 140, 18)
            self.add_target(x, y - 23)

    def stone_wall(self, x, rows, base=GROUND):
        for row in range(rows):
            self.add_box(
                x, base - 17 - row * 30, 30, 26, stone=True
            )

    def stone_keep(
        self, x, rows=3, rooftop=True, boss=False, base=GROUND
    ):
        self.stone_wall(x - 64, rows, base)
        self.stone_wall(x + 64, rows, base)
        roof_y = base - rows * 30 - 14
        self.add_box(x, roof_y, 160, 20, stone=True)
        self.add_target(x, base - (43 if boss else 25), boss=boss)
        if rooftop:
            self.add_target(x, roof_y - 34)
        return roof_y

    def load_level(self, level):
        self.level = level
        self.space = pymunk.Space()
        self.space.gravity = (0, 760)
        self.space.iterations = 25

        floor = pymunk.Segment(
            self.space.static_body,
            (-300, GROUND), (1800, GROUND), 3
        )
        floor.friction = 0.9
        self.space.add(floor)

        self.terrain = []
        self.blocks = []
        self.targets = []
        self.projectiles = []
        self.fuses = {}
        self.particles = []
        self.explosions = []
        self.pending = set()

        self.score = 0
        self.has_launched = False

        if level < 4:
            self.shots = 4
        elif level < 7:
            self.shots = 5
        elif level < 11:
            self.shots = 6
        elif level < 14:
            self.shots = 7
        else:
            self.shots = 8

        self.status = "ready"
        self.drag = None
        self.active = None
        self.flight = 0
        self.elapsed = 0
        self.win_delay = 0
        self.cooldown = 0

        if level == 0:
            self.tower(855)
            self.add_target(1015, 585)
            self.add_box(1015, 547, 86, 24)

        elif level == 1:
            self.tower(850, floors=2)
            self.add_target(1035, 585)

        elif level == 2:
            self.tower(775, floors=2)
            self.tower(1020)
            self.add_box(940, 587, 30, 40, stone=True)

        elif level == 3:
            self.tower(865, floors=2)
            self.add_tnt(755, 587)
            self.add_target(1045, 585)
            self.add_box(1045, 547, 88, 24)

        elif level == 4:
            self.tower(740, floors=2)
            self.tower(1050, floors=2)
            self.add_tnt(830, 587)
            self.add_tnt(935, 587)

        elif level == 5:
            self.plateau(930, 1170, 535)
            self.stone_keep(755, rows=3)
            self.tower(1050, floors=2, base=535)
            self.add_tnt(650, 587)
            self.add_tnt(870, 587)
            self.add_tnt(965, 512)

        elif level == 6:
            self.plateau(650, 850, 550)
            self.plateau(950, 1170, 495)
            self.tower(750, floors=3, base=550)
            self.tower(1060, floors=2, base=495)
            self.add_tnt(870, 587)
            self.add_tnt(970, 472)
            self.add_tnt(750, 197)

        elif level == 7:
            self.plateau(640, 825, 535)
            self.plateau(990, 1170, 535)
            self.tower(730, floors=2, base=535)
            self.tower(1080, floors=2, base=535)
            self.add_box(907, 526, 200, 18)
            self.add_target(907, 495)
            self.add_tnt(857, 494)
            self.add_tnt(957, 494)
            self.stone_keep(907, rows=2, rooftop=False)

        elif level == 8:
            for x, base in ((710, 580), (915, 525), (1110, 470)):
                self.plateau(x - 90, x + 65, base)
                self.stone_keep(x - 10, rows=3, base=base)
                self.add_tnt(x + 40, base - 136)

        elif level == 9:
            self.plateau(720, 930, 535)
            self.stone_keep(
                825, rows=4, rooftop=False, base=535
            )
            self.tower(1080, floors=3)
            self.stone_wall(645, 3)
            self.add_tnt(685, 587)
            self.add_tnt(945, 587)
            self.add_tnt(825, 369)
            self.add_tnt(1080, 257)

        elif level == 10:
            self.plateau(640, 845, 560)
            self.plateau(970, 1170, 510)
            self.stone_keep(745, rows=4, base=560)
            self.stone_keep(1070, rows=4, base=510)
            self.tower(907)
            self.add_tnt(650, 537)
            self.add_tnt(975, 487)
            self.add_tnt(907, 477)

        elif level == 11:
            self.plateau(950, 1170, 515)
            self.stone_keep(740, rows=5, rooftop=False)
            self.tower(1060, floors=3, base=515)
            self.tower(870, floors=2)
            self.add_tnt(635, 587)
            self.add_tnt(740, 414)
            self.add_tnt(965, 492)
            self.add_tnt(1060, 162)

        elif level == 12:
            for x, base in ((700, 550), (910, 490), (1110, 550)):
                self.plateau(x - 90, x + 70, base)
                roof = self.stone_keep(
                    x - 10, rows=4, rooftop=False, base=base
                )
                self.tower(x - 10, base=roof - 12)
                self.add_tnt(x - 10, roof - 145)
            self.add_tnt(800, 587)
            self.add_tnt(1010, 587)

        elif level == 13:
            self.plateau(625, 820, 545)
            self.plateau(970, 1175, 485)
            self.stone_keep(
                725, rows=5, rooftop=False, base=545
            )
            self.stone_keep(
                1075, rows=5, rooftop=False, base=485
            )
            self.tower(900, floors=3)
            self.add_tnt(725, 349)
            self.add_tnt(1075, 289)
            self.add_tnt(900, 257)
            self.add_tnt(825, 587)
            self.add_tnt(970, 462)

        else:
            for x, base in ((760, 565), (1060, 495)):
                self.plateau(x - 105, x + 105, base)
                roof_y = self.stone_keep(
                    x, rows=4, rooftop=False, boss=True, base=base
                )
                self.stone_wall(x - 45, 2, base=roof_y - 12)
                self.stone_wall(x + 45, 2, base=roof_y - 12)
                self.add_box(
                    x, roof_y - 80, 140, 18, stone=True
                )
                self.add_tnt(x, roof_y - 32)
                self.add_tnt(x - 96, base - 23)
                self.add_tnt(x + 96, base - 23)
            self.stone_wall(910, 4)
            self.add_tnt(910, 467)

        self.space.on_collision(
            None, None, post_solve=self.collision
        )
        for _ in range(90):
            self.space.step(1 / 120)

    def damage_target(self, target, damage):
        target["hp"] -= damage
        if target["hp"] <= 0:
            self.pending.add(target["shape"])

    def collision(self, arbiter, space, data):
        if not self.has_launched:
            return

        shapes = arbiter.shapes
        impulse = arbiter.total_impulse.length

        # Any first contact arms Oddish, except the slingshot.
        # The current slingshot is visual only.
        for index, shape in enumerate(shapes):
            other = shapes[1 - index]
            if shape.collision_type == 1 and other.collision_type != 5:
                self.fuses.setdefault(shape.body, self.elapsed + 5.0)

        for shape in shapes:
            if shape.collision_type == 4 and impulse > 95:
                self.pending.add(shape)

            elif shape.collision_type == 3 and impulse > 115:
                target = next(
                    (t for t in self.targets if t["shape"] == shape),
                    None,
                )
                if target:
                    damage = (
                        max(0, impulse - 100) * 0.7
                        if target["boss"] else 115
                    )
                    self.damage_target(target, damage)

            elif shape.collision_type == 2 and impulse > 180:
                block = next(
                    (b for b in self.blocks if b["shape"] == shape),
                    None,
                )
                if block:
                    block["hp"] -= impulse
                    if block["hp"] <= 0:
                        self.pending.add(shape)

    def burst(self, position, color, count=18):
        for _ in range(count):
            self.particles.append([
                pygame.Vector2(position),
                pygame.Vector2(
                    random.uniform(-150, 150),
                    random.uniform(-230, -50),
                ),
                random.uniform(0.4, 0.9),
                color,
            ])

    def explode(
        self, position, radius=150, power=1.0,
        bonus=250, color=(255, 202, 57)
    ):
        # TNT radius is now 150 pixels: previously 170.
        origin = pymunk.Vec2d(*position)
        self.explosions.append([
            pygame.Vector2(position), 0.55, radius, color
        ])
        self.burst(position, color, 40)
        self.score += bonus

        for item in self.blocks + self.targets:
            body = item["body"]
            offset = body.position - origin
            distance = offset.length
            if distance > radius:
                continue

            strength = max(
                0, 1 - distance / (radius + 20)
            ) * power
            direction = (
                offset.normalized()
                if distance > 1 else pymunk.Vec2d(0, -1)
            )
            impulse = (
                direction + pymunk.Vec2d(0, -0.45)
            ) * (650 * strength * body.mass)
            body.apply_impulse_at_world_point(impulse, body.position)

            if item["shape"].collision_type == 3:
                if item["boss"]:
                    self.damage_target(item, 1500 * strength)
                else:
                    self.pending.add(item["shape"])
            elif item.get("tnt"):
                self.pending.add(item["shape"])
            else:
                item["hp"] -= 3800 * strength
                if item["hp"] <= 0:
                    self.pending.add(item["shape"])

    def keyboard_pull(self):
        angle = math.radians(self.angle)
        return pygame.Vector2(
            math.cos(angle), -math.sin(angle)
        ) * self.power

    def launch(self, pull):
        if self.status != "ready" or self.shots <= 0:
            return False

        pull = pygame.Vector2(pull)
        if pull.length() < 8:
            return False
        if pull.length() > 100:
            pull.scale_to_length(100)

        body = pymunk.Body(
            4, pymunk.moment_for_circle(4, 0, 25)
        )
        body.position = tuple(SLING - pull)
        body.velocity = tuple(pull * 10.5)

        shape = pymunk.Circle(body, 25)
        shape.friction = 1.2
        shape.elasticity = 0.25
        shape.collision_type = 1
        self.space.add(body, shape)
        self.projectiles.append(body)

        self.active = body
        self.has_launched = True
        self.shots -= 1
        self.status = "flying"
        self.flight = 0
        self.cooldown = 0
        self.drag = None
        return True

    def detonate_oddish(self, body, border=False):
        self.fuses.pop(body, None)
        if body not in self.projectiles:
            return

        x, y = body.position
        if border:
            x = max(LEFT_BORDER + 25, min(RIGHT_BORDER - 25, x))
            y = max(129, min(GROUND - 25, y))

        self.space.remove(*list(body.shapes), body)
        self.projectiles.remove(body)
        self.explode(
            (x, y), radius=185, power=1.1,
            bonus=0, color=(156, 235, 89)
        )

    def update(self, dt):
        self.elapsed += dt
        for _ in range(3):
            self.space.step(dt / 3)

        for body in list(self.projectiles):
            if (
                body.position.x - 25 <= LEFT_BORDER
                or body.position.x + 25 >= RIGHT_BORDER
            ):
                self.detonate_oddish(body, border=True)

        for body, deadline in list(self.fuses.items()):
            if self.elapsed >= deadline:
                self.detonate_oddish(body)

        while self.pending:
            shape = self.pending.pop()
            collection = (
                self.targets
                if shape.collision_type == 3 else self.blocks
            )
            item = next(
                (item for item in collection if item["shape"] == shape),
                None,
            )
            if item is None:
                continue

            position = tuple(item["body"].position)
            is_target = shape.collision_type == 3
            self.burst(
                position,
                (255, 213, 60) if is_target else (182, 120, 59),
            )

            if is_target:
                self.score += 5000 if item["boss"] else 1000
            else:
                self.score += 150

            self.space.remove(shape, item["body"])
            collection.remove(item)

            if item.get("tnt"):
                self.explode(position)
            elif is_target:
                self.explode(
                    position,
                    radius=135 if item["boss"] else 90,
                    power=0.7 if item["boss"] else 0.4,
                    bonus=0,
                    color=(255, 223, 62),
                )

        for target in self.targets:
            position = target["body"].position
            if (
                position.x > 1250
                or position.x < -50
                or position.y > 800
            ):
                self.pending.add(target["shape"])

        if (
            not self.targets
            and not self.fuses
            and not self.explosions
            and self.status not in ("won", "lost")
        ):
            self.win_delay += dt
            if self.win_delay > 0.7:
                self.score += self.shots * 500
                self.best[self.level] = max(
                    self.best[self.level], self.score
                )
                self.status = "won"

        if self.status == "flying":
            self.flight += dt
            settled = (
                self.active not in self.projectiles
                or self.active.velocity.length < 30
                or self.active.position.x > 1300
                or self.active.position.y > 850
            )
            self.cooldown = self.cooldown + dt if settled else 0

            if self.active not in self.fuses and (
                self.flight > 8
                or (self.flight > 1.4 and self.cooldown > 0.8)
            ):
                self.status = "ready" if self.shots else "settling"
                self.flight = 0

        elif self.status == "settling":
            self.flight += dt
            if (
                self.flight > 3
                and self.targets
                and not self.fuses
                and not self.explosions
            ):
                self.status = "lost"

        for particle in self.particles:
            particle[0] += particle[1] * dt
            particle[1].y += 350 * dt
            particle[2] -= dt
        self.particles = [
            particle for particle in self.particles if particle[2] > 0
        ]

        for explosion in self.explosions:
            explosion[1] -= dt
        self.explosions = [
            explosion for explosion in self.explosions if explosion[1] > 0
        ]

        for body in self.projectiles:
            if (
                abs(body.position.y - (GROUND - 28)) < 5
                and abs(body.velocity.y) < 25
            ):
                resistance = math.exp(-0.45 * dt)
                body.velocity *= resistance
                body.angular_velocity *= resistance

    @staticmethod
    def curve(start, control, end, steps=24):
        points = []
        for index in range(steps + 1):
            t = index / steps
            points.append(tuple(
                round(
                    (1 - t) ** 2 * start[k]
                    + 2 * (1 - t) * t * control[k]
                    + t * t * end[k]
                )
                for k in (0, 1)
            ))
        return points

    @staticmethod
    def gradient_shape(surface, points, top, bottom):
        mask = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), points)
        paint = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        y0 = min(point[1] for point in points)
        y1 = max(point[1] for point in points)

        for y in range(y0, y1 + 1):
            t = (y - y0) / max(1, y1 - y0)
            color = tuple(
                round(top[k] + (bottom[k] - top[k]) * t)
                for k in range(3)
            )
            pygame.draw.line(
                paint, color, (0, y), (surface.get_width(), y)
            )

        paint.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(paint, (0, 0))

    def draw_sprite(self, source, position, angle, scale):
        rotated = pygame.transform.rotate(source, -math.degrees(angle))
        image = pygame.transform.smoothscale(
            rotated,
            (
                max(1, round(rotated.get_width() * scale)),
                max(1, round(rotated.get_height() * scale)),
            ),
        )
        self.canvas.blit(
            image,
            image.get_rect(
                center=(round(position[0]), round(position[1]))
            ),
        )

    def oddish(self, position, scale=1, angle=0):
        if not hasattr(self, "_oddish_sprite"):
            sprite = pygame.Surface((400, 400), pygame.SRCALPHA)
            circle = [
                (
                    round(200 + 100 * math.cos(i * math.tau / 180)),
                    round(200 + 100 * math.sin(i * math.tau / 180)),
                )
                for i in range(180)
            ]
            self.gradient_shape(
                sprite, circle, (201, 215, 222), (96, 137, 160)
            )
            pygame.draw.circle(
                sprite, (82, 129, 151), (200, 200), 100, 3
            )

            def leaf(start, segments):
                points = []
                for control, end in segments:
                    points.extend(self.curve(start, control, end))
                    start = end
                self.gradient_shape(
                    sprite, points, (196, 225, 177), (94, 177, 72)
                )
                pygame.draw.lines(
                    sprite, (79, 160, 52), True, points, 2
                )

            leaf((200, 197), [
                ((131, 205), (135, 135)),
                ((191, 129), (205, 174)),
                ((207, 190), (200, 197)),
            ])
            leaf((200, 197), [
                ((269, 205), (265, 135)),
                ((209, 129), (195, 174)),
                ((193, 190), (200, 197)),
            ])
            leaf((200, 197), [
                ((153, 158), (200, 107)),
                ((246, 158), (200, 197)),
            ])

            for x in (164, 236):
                pygame.draw.ellipse(
                    sprite, (244, 153, 164), (x - 6, 232, 12, 16)
                )
                pygame.draw.ellipse(
                    sprite, (255, 244, 239), (x - 3, 234, 6, 8)
                )

            pygame.draw.polygon(
                sprite,
                (251, 151, 159),
                self.curve((189, 253), (200, 281), (211, 253)),
            )
            self._oddish_sprite = sprite

        self.draw_sprite(
            self._oddish_sprite, position, angle, 0.25 * scale
        )

    def pikachu(self, position, angle=0, scale=1):
        if not hasattr(self, "_pikachu_sprite"):
            sprite = pygame.Surface((400, 400), pygame.SRCALPHA)
            start = (147, 130)
            outline = []
            segments = [
                ((108, 70), (72, 25)),
                ((55, 4), (63, 54)),
                ((72, 119), (125, 151)),
                ((116, 164), (115, 204)),
                ((103, 265), (160, 282)),
                ((181, 288), (200, 288)),
                ((219, 288), (240, 282)),
                ((297, 265), (285, 204)),
                ((284, 164), (275, 151)),
                ((328, 119), (337, 54)),
                ((345, 4), (328, 25)),
                ((292, 70), (253, 130)),
                ((200, 111), (147, 130)),
            ]
            for control, end in segments:
                outline.extend(self.curve(start, control, end))
                start = end

            pygame.draw.polygon(sprite, (250, 227, 67), outline)
            details = pygame.Surface((400, 400), pygame.SRCALPHA)
            pygame.draw.polygon(
                details, (10, 12, 9),
                [(56, 5), (91, 42), (73, 86), (56, 50)],
            )
            pygame.draw.polygon(
                details, (10, 12, 9),
                [(344, 5), (309, 42), (327, 86), (344, 50)],
            )

            for x in (144, 256):
                pygame.draw.ellipse(
                    details, (5, 8, 6), (x - 17, 181, 34, 39)
                )
                pygame.draw.circle(
                    details, (255, 255, 248), (x + 4, 193), 7
                )

            for x in (113, 263):
                pygame.draw.ellipse(
                    details, (224, 6, 5), (x, 223, 27, 50)
                )
                pygame.draw.ellipse(
                    details, (29, 29, 16), (x, 223, 27, 50), 2
                )

            pygame.draw.polygon(
                details, (18, 22, 11),
                [(195, 223), (205, 223), (200, 227)],
            )
            smile = self.curve((163, 238), (178, 253), (200, 240))
            smile += self.curve((200, 240), (222, 253), (237, 238))
            pygame.draw.lines(
                details, (39, 37, 15), False, smile, 2
            )

            mask = pygame.Surface((400, 400), pygame.SRCALPHA)
            pygame.draw.polygon(mask, (255, 255, 255, 255), outline)
            details.blit(
                mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT
            )
            sprite.blit(details, (0, 0))
            pygame.draw.lines(
                sprite, (41, 39, 22), True, outline, 2
            )
            self._pikachu_sprite = sprite

        self.draw_sprite(
            self._pikachu_sprite, position, angle, 0.25 * scale
        )

    def band(self, start, end, tension):
        start = pygame.Vector2(start)
        end = pygame.Vector2(end)
        control = (
            (start + end) / 2
            + pygame.Vector2(0, 12 * (1 - tension))
        )
        points = []
        for index in range(25):
            t = index / 24
            point = (
                (1 - t) ** 2 * start
                + 2 * (1 - t) * t * control
                + t * t * end
            )
            points.append((round(point.x), round(point.y)))

        width = max(3, round(7 - tension * 3))
        pygame.draw.lines(
            self.canvas, (49, 29, 23), False, points, width + 2
        )
        pygame.draw.lines(
            self.canvas, (140, 90, 54), False, points, width
        )

    def draw_sling(self):
        canvas = self.canvas
        pygame.draw.ellipse(
            canvas, (45, 83, 43), (201, GROUND - 4, 50, 10)
        )
        pygame.draw.line(
            canvas, (91, 59, 42),
            (226, GROUND + 1), (226, 475), 19
        )
        pygame.draw.line(
            canvas, (153, 105, 57),
            (222, GROUND - 2), (222, 482), 4
        )
        pygame.draw.line(
            canvas, (91, 59, 42), (226, 482), (200, 433), 15
        )
        pygame.draw.line(
            canvas, (91, 59, 42), (226, 482), (249, 429), 15
        )

        if self.status != "ready":
            self.band((200, 433), (249, 429), 0)
            return

        position = self.drag if self.drag is not None else SLING
        pull = SLING - position

        if self.drag is not None:
            for index in range(1, 28):
                time = index * 0.055
                point = (
                    position + pull * 10.5 * time
                    + pygame.Vector2(0, 0.5 * 760 * time * time)
                )
                if point.y > GROUND or point.x > 1170:
                    break
                pygame.draw.circle(
                    canvas, (250, 255, 230),
                    point, max(2, 5 - index // 7),
                )

        tension = min(1, pull.length() / 100)
        self.band(
            (200, 433), position + pygame.Vector2(-21, 6), tension
        )
        self.band(
            (249, 429), position + pygame.Vector2(21, 6), tension
        )
        pygame.draw.ellipse(
            canvas, (72, 42, 29),
            (position.x - 25, position.y - 5, 50, 32),
        )
        self.oddish(position)

    def draw_blocks(self):
        for block in self.blocks:
            body = block["body"]
            local = block["shape"].get_vertices()
            world = [body.local_to_world(vertex) for vertex in local]
            points = [(vertex.x, vertex.y) for vertex in world]
            tnt = block.get("tnt", False)

            if tnt:
                fill, outline = (211, 59, 46), (104, 36, 26)
            elif block["stone"]:
                fill, outline = (153, 171, 171), (75, 89, 89)
            else:
                fill, outline = (201, 143, 76), (119, 75, 40)

            pygame.draw.polygon(self.canvas, fill, points)
            pygame.draw.polygon(self.canvas, outline, points, 3)

            if tnt:
                label = self.fonts[15].render(
                    "TNT", True, (255, 247, 209)
                )
                label = pygame.transform.rotate(
                    label, -math.degrees(body.angle)
                )
                self.canvas.blit(
                    label, label.get_rect(center=body.position)
                )
            elif block["hp"] < 850:
                half_width = max(abs(vertex.x) for vertex in local)
                half_height = max(abs(vertex.y) for vertex in local)
                path = [
                    (-0.8, -0.22), (-0.2, -0.08),
                    (0.3, -0.12), (0.05, 0.10), (0.75, 0.24),
                ]
                if half_width > half_height:
                    path = [(y, x) for x, y in path]

                crack = [
                    body.local_to_world(
                        (x * half_width, y * half_height)
                    )
                    for x, y in path
                ]
                pygame.draw.lines(
                    self.canvas, (103, 65, 36), False,
                    [(point.x, point.y) for point in crack], 2,
                )

    def draw_boss_health(self):
        if self.level != 14:
            return

        pygame.draw.rect(
            self.canvas, INK, (398, 117, 427, 71), border_radius=12
        )
        self.text("BOSS BATTLE", (410, 126), 18, LIME)

        for index, target in enumerate(self.targets):
            x = 410 + index * 205
            pygame.draw.rect(
                self.canvas, (67, 76, 62),
                (x, 155, 180, 22), border_radius=7,
            )
            fraction = max(
                0, min(1, target["hp"] / target["max_hp"])
            )
            if fraction > 0:
                pygame.draw.rect(
                    self.canvas, (245, 164, 53),
                    (x + 3, 158, max(1, int(174 * fraction)), 16),
                    border_radius=5,
                )

    def draw_result(self):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((15, 35, 26, 145))
        self.canvas.blit(shade, (0, 0))
        pygame.draw.rect(
            self.canvas, CREAM,
            (350, 225, 500, 315), border_radius=28,
        )

        won = self.status == "won"
        final_level = self.level == len(LEVEL_NAMES) - 1
        if won and final_level:
            title = "YOU DID IT!"
            message = "Bosses defeated. All 15 levels complete!"
        elif won:
            title = "BLOOM!"
            message = "Every Pikachu down."
        else:
            title = "ONE MORE SHOT?"
            message = "Some Pikachu are still standing."

        self.text(title, (600, 277), 44, INK, centered=True)
        self.text(message, (600, 336), 22, INK, centered=True)
        self.text(
            f"Score {self.score:,}  ·  Best {self.best[self.level]:,}",
            (600, 378), 22, (79, 124, 74), centered=True,
        )
        self.buttons = {}

        if won:
            self.button("retry", "Try again  R", (393, 439, 185, 55))
            self.button(
                "next",
                "Play again" if final_level else "Next level  N",
                (592, 439, 215, 55), active=True,
            )
        else:
            self.button(
                "retry", "Try again  R",
                (475, 439, 250, 55), active=True,
            )

    def draw(self):
        canvas = self.canvas
        canvas.fill(INK)
        self.buttons = {}

        self.text("ANGRY", (32, 18), 22, LIME)
        self.text("ODDISH", (30, 39), 44, CREAM)
        self.text(
            "A LITTLE GRASS.", (256, 33), 15, (177, 205, 175)
        )
        self.text(
            "A LOT OF ATTITUDE.", (256, 56), 15, (177, 205, 175)
        )

        for index in range(len(LEVEL_NAMES)):
            self.button(
                f"level{index}", str(index + 1),
                (
                    467 + (index % 8) * 58,
                    14 + (index // 8) * 42,
                    48, 34,
                ),
                active=index == self.level,
            )

        self.button("restart", "Restart  R", (950, 30, 133, 48))
        self.button("quit", "Quit", (1095, 30, 75, 48))

        canvas.blit(self.background, (20, 104))

        for x in (LEFT_BORDER, RIGHT_BORDER):
            pygame.draw.line(
                canvas, (255, 217, 109),
                (x, 104), (x, GROUND), 4
            )
            for y in range(110, GROUND, 28):
                pygame.draw.line(
                    canvas, INK, (x, y), (x, y + 12), 4
                )

        pygame.draw.rect(
            canvas, (79, 124, 74), (20, GROUND, 1160, 24),
            border_bottom_left_radius=22,
            border_bottom_right_radius=22,
        )
        pygame.draw.line(
            canvas, (225, 245, 147),
            (22, GROUND), (1178, GROUND), 5,
        )

        for left, right, top in self.terrain:
            pygame.draw.rect(
                canvas, (92, 104, 79),
                (left, top, right - left, GROUND - top),
            )
            for y in range(top + 18, GROUND, 28):
                pygame.draw.line(
                    canvas, (69, 82, 65),
                    (left, y), (right, y), 2,
                )
                for x in range(
                    left + 15 + (14 if y % 56 else 0), right, 42
                ):
                    pygame.draw.line(
                        canvas, (69, 82, 65),
                        (x, y), (x, min(y + 28, GROUND)), 2,
                    )
            pygame.draw.rect(
                canvas, (88, 145, 66),
                (left, top, right - left, 9),
            )
            pygame.draw.line(
                canvas, (214, 239, 132),
                (left, top), (right, top), 3,
            )

        pygame.draw.rect(
            canvas, INK, (34, 117, 270, 67), border_radius=12
        )
        pygame.draw.rect(
            canvas, INK, (1020, 117, 145, 80), border_radius=12
        )
        self.text(
            f"{self.level + 1:02d} / {LEVEL_NAMES[self.level]}",
            (45, 128), 18, CREAM,
        )
        self.text(
            f"{len(self.targets)} PIKACHU LEFT",
            (45, 155), 15, LIME,
        )
        self.text(f"{self.score:05d}", (1040, 130), 28, CREAM)
        self.text("SCORE", (1070, 165), 15, LIME)

        self.draw_sling()

        waiting = self.shots - (1 if self.status == "ready" else 0)
        for index in range(max(0, waiting)):
            x = 38 + index * 24
            pygame.draw.ellipse(
                canvas, (45, 83, 43),
                (x - 11, GROUND - 3, 22, 5),
            )
            self.oddish((x, GROUND - 25 * 0.45), scale=0.45)

        self.draw_blocks()

        for target in self.targets:
            self.pikachu(
                target["body"].position,
                angle=target["body"].angle,
                scale=target["radius"] / 22,
            )

        for body in self.projectiles:
            self.oddish(body.position, angle=body.angle)

        for position, velocity, life, color in self.particles:
            pygame.draw.circle(
                canvas, color, position, max(1, int(life * 6))
            )

        for position, life, blast_radius, color in self.explosions:
            effect = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            radius = max(
                2, int(blast_radius * (1 - life / 0.55))
            )
            ring_width = min(
                radius, max(2, int(15 * life / 0.55))
            )
            pygame.draw.circle(
                effect, (*color, int(180 * life / 0.55)),
                position, radius, ring_width,
            )
            pygame.draw.circle(
                effect, (255, 239, 160, int(120 * life / 0.55)),
                position, max(2, int(radius * 0.62)),
            )
            canvas.blit(effect, (0, 0))

        self.draw_boss_health()

        self.text(
            "Pull back,and release to shoot",
            (32, 672), 22, LIME,
        )
        if self.level == 14:
            self.text(
                "Bosses take several hits. Use TNT and falling stone!",
                (32, 706), 15, CREAM,
            )
        else:
            self.text(
                "Ground or object hit: delayed blast. Side borders: instant blast.",
                (32, 706), 15, CREAM,
            )

        self.text(
            f"ANGLE {self.angle:02d}°   /   POWER {self.power:02d}%",
            (730, 659), 18, CREAM,
        )
        self.text(
            "Arrow keys to aim · Space to launch",
            (730, 691), 15, (177, 205, 175),
        )
        self.text(
            f"{self.shots} ODDISH LEFT",
            (1010, 730), 15, LIME,
        )

        if self.status in ("flying", "settling"):
            self.text("Let it tumble…", (430, 198), 18, CREAM)
        if self.status in ("won", "lost"):
            self.draw_result()

        screen_width, screen_height = self.screen.get_size()
        self.display_scale = max(
            0.001, min(screen_width / WIDTH, screen_height / HEIGHT)
        )
        size = (
            max(1, int(WIDTH * self.display_scale)),
            max(1, int(HEIGHT * self.display_scale)),
        )
        self.offset = (
            (screen_width - size[0]) // 2,
            (screen_height - size[1]) // 2,
        )
        self.screen.fill(INK)
        frame = (
            canvas if size == (WIDTH, HEIGHT)
            else pygame.transform.scale(canvas, size)
        )
        self.screen.blit(frame, self.offset)
        pygame.display.flip()

    def mouse_position(self, position):
        return pygame.Vector2(
            (position[0] - self.offset[0]) / self.display_scale,
            (position[1] - self.offset[1]) / self.display_scale,
        )

    def next_level(self):
        self.load_level((self.level + 1) % len(LEVEL_NAMES))

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.KEYDOWN:
                key = event.key
                if key == pygame.K_ESCAPE:
                    return False
                elif key == pygame.K_r:
                    self.load_level(self.level)
                elif key in (pygame.K_n, pygame.K_RETURN):
                    if self.status == "won":
                        self.next_level()
                elif key == pygame.K_LEFT:
                    self.angle = min(80, self.angle + 3)
                elif key == pygame.K_RIGHT:
                    self.angle = max(0, self.angle - 3)
                elif key == pygame.K_UP:
                    self.power = min(100, self.power + 5)
                elif key == pygame.K_DOWN:
                    self.power = max(15, self.power - 5)
                elif key == pygame.K_SPACE:
                    self.launch(self.keyboard_pull())

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = self.mouse_position(event.pos)
                clicked = next(
                    (
                        name for name, rect in self.buttons.items()
                        if rect.collidepoint(position)
                    ),
                    None,
                )
                if clicked == "quit":
                    return False
                elif clicked and clicked.startswith("level"):
                    self.load_level(int(clicked[5:]))
                elif clicked in ("restart", "retry"):
                    self.load_level(self.level)
                elif clicked == "next":
                    self.next_level()
                elif (
                    self.status == "ready"
                    and position.distance_to(SLING) < 85
                ):
                    self.drag = SLING.copy()

            if event.type == pygame.MOUSEMOTION and self.drag is not None:
                pull = SLING - self.mouse_position(event.pos)
                if pull.length() > 100:
                    pull.scale_to_length(100)
                self.drag = SLING - pull

            if (
                event.type == pygame.MOUSEBUTTONUP
                and event.button == 1
                and self.drag is not None
            ):
                pull = SLING - self.drag
                self.drag = None
                self.launch(pull)

            if event.type == pygame.WINDOWFOCUSLOST:
                self.drag = None

        return True

    def run(self):
        self.draw()
        while self.events():
            dt = min(self.clock.tick(60) / 1000, 1 / 30)
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    try:
        Game().run()
    finally:
        pygame.quit()