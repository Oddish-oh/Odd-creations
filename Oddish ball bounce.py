from __future__ import annotations

import math
import random
import time
import tkinter as tk


WIDTH, HEIGHT = 900, 600
FRAME_DELAY_MS = 16
PADDLE_HEIGHT = 18
PADDLE_SPEED = 620.0
BALL_RADIUS = 11
BRICK_ROWS = 6
BRICK_COLUMNS = 10
BRICK_WIDTH = 76
BRICK_HEIGHT = 22
BRICK_GAP = 5
BRICK_TOP = 92
GALAXY_PALETTES = (
    ("#241052", "#8d63ff", "#eadfff"),
    ("#37134f", "#ff5ca5", "#ffe1f0"),
    ("#102d59", "#3fe0ff", "#dffbff"),
    ("#123c45", "#55df9b", "#e0fff0"),
    ("#4b2b16", "#ffc857", "#fff2c8"),
    ("#251b65", "#7b8cff", "#e3e7ff"),
)
FORMATION_NAMES = ("NEBULA", "STAR GRID", "DIAMOND NOVA", "TWIN COMETS", "COSMIC RING")

BACKGROUND_TOP = (13, 18, 38)
BACKGROUND_BOTTOM = (25, 42, 75)
WHITE = "#f5f8ff"
MUTED = "#aebeda"
CYAN = "#3fe0ff"
BLUE = "#4c81ff"
PINK = "#ff5ca5"
RED = "#ff5867"
GREEN = "#55df9b"
YELLOW = "#ffc857"

# Ball speed, maximum speed, lives, paddle width, power-up chance,
# monster count, projectile speed, and seconds between shots.
DIFFICULTIES = {
    "Beginner": {
        "ball_speed": 300.0,
        "max_speed": 610.0,
        "lives": 300,
        "paddle_width": 165.0,
        "powerup_chance": 0.28,
        "monsters": 5,
        "shot_speed": 65.0,
        "fire_delay": 5.5,
    },
    "Intermediate": {
        "ball_speed": 365.0,
        "max_speed": 770.0,
        "lives": 300,
        "paddle_width": 130.0,
        "powerup_chance": 0.18,
        "monsters": 5,
        "shot_speed": 85.0,
        "fire_delay": 4.5,
    },
    "Expert": {
        "ball_speed": 450.0,
        "max_speed": 900.0,
        "lives": 300,
        "paddle_width": 105.0,
        "powerup_chance": 0.11,
        "monsters": 5,
        "shot_speed": 110.0,
        "fire_delay": 3.6,
    },
}

POWERUP_INFO = {
    "wide": ("W", CYAN, "WIDE PADDLE"),
    "slow": ("S", GREEN, "SLOW BALL"),
    "life": ("+", PINK, "EXTRA LIFE"),
}


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def rgb_hex(color: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


class BrickDefender:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Brick Defender")
        root.resizable(False, False)
        root.configure(bg=rgb_hex(BACKGROUND_TOP))

        self.canvas = tk.Canvas(
            root,
            width=WIDTH,
            height=HEIGHT,
            highlightthickness=0,
            bg=rgb_hex(BACKGROUND_TOP),
        )
        self.canvas.pack()
        self.keys_down: set[str] = set()
        self.running = True
        self.selecting_difficulty = True
        self.last_time = time.perf_counter()
        self.bricks = []
        self.powerups = []
        self.monsters = []
        self.projectiles = []
        self.explosions = []

        self._draw_background()
        self._create_game_objects()
        self._bind_controls()
        self._show_difficulty_menu()
        root.protocol("WM_DELETE_WINDOW", self.quit_game)
        root.after(FRAME_DELAY_MS, self.game_loop)

    def _draw_background(self) -> None:
        bands = 75
        for band in range(bands):
            mix = band / (bands - 1)
            color = tuple(
                round(BACKGROUND_TOP[i] * (1 - mix) + BACKGROUND_BOTTOM[i] * mix)
                for i in range(3)
            )
            y1 = round(band * HEIGHT / bands)
            y2 = round((band + 1) * HEIGHT / bands) + 1
            self.canvas.create_rectangle(0, y1, WIDTH, y2, fill=rgb_hex(color), outline="")

        rng = random.Random(7)
        for _ in range(70):
            x = rng.randrange(20, WIDTH - 20)
            y = rng.randrange(70, HEIGHT - 45)
            radius = rng.choice((1, 1, 1, 2))
            self.canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill="#5f77a5", outline=""
            )
        self.canvas.create_line(20, 61, WIDTH - 20, 61, fill="#3f5784")

    def _create_game_objects(self) -> None:
        self.score_text = self.canvas.create_text(
            24, 31, fill=WHITE, font=("Segoe UI", 18, "bold"), anchor="w"
        )
        self.lives_text = self.canvas.create_text(
            WIDTH - 24, 31, fill=WHITE, font=("Segoe UI", 18, "bold"), anchor="e"
        )
        self.status_text = self.canvas.create_text(
            WIDTH / 2, 32, fill=CYAN, font=("Segoe UI", 11, "bold")
        )
        self.effect_text = self.canvas.create_text(
            18, HEIGHT - 14, fill=MUTED, font=("Segoe UI", 10), anchor="sw"
        )
        self.controls_text = self.canvas.create_text(
            WIDTH - 18,
            HEIGHT - 12,
            text="R: restart   M: menu   Esc: quit",
            fill=MUTED,
            font=("Segoe UI", 10),
            anchor="se",
        )

        self.paddle_glow = self.canvas.create_rectangle(0, 0, 0, 0, fill="#275a77", outline="")
        self.paddle_body = self.canvas.create_rectangle(0, 0, 0, 0, fill=CYAN, outline="")
        self.paddle_inner = self.canvas.create_rectangle(0, 0, 0, 0, fill=BLUE, outline="")
        self.ball_glow = self.canvas.create_oval(0, 0, 0, 0, fill="#63385f", outline="")
        self.ball_body = self.canvas.create_oval(0, 0, 0, 0, fill=PINK, outline="")
        self.ball_highlight = self.canvas.create_oval(0, 0, 0, 0, fill=WHITE, outline="")

        self.message_text = self.canvas.create_text(
            WIDTH / 2, 390, fill=WHITE, font=("Segoe UI", 22, "bold"), state="hidden"
        )
        self.submessage_text = self.canvas.create_text(
            WIDTH / 2, 425, fill=MUTED, font=("Segoe UI", 12), state="hidden"
        )
        self.game_over_panel = self.canvas.create_rectangle(
            205, 185, WIDTH - 205, 415,
            fill="#090f24", outline="#3f5784", width=2, state="hidden"
        )
        self.game_over_title = self.canvas.create_text(
            WIDTH / 2, 240, text="GAME OVER", fill=RED,
            font=("Segoe UI", 42, "bold"), state="hidden"
        )
        self.final_score_text = self.canvas.create_text(
            WIDTH / 2, 310, fill=WHITE, font=("Segoe UI", 20, "bold"), state="hidden"
        )
        self.restart_text = self.canvas.create_text(
            WIDTH / 2, 360, fill=MUTED, font=("Segoe UI", 12), state="hidden"
        )

    def _bind_controls(self) -> None:
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.canvas.bind("<Button-1>", self.on_mouse_click)
        self.canvas.focus_set()

    def on_key_press(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.keys_down.add(key)
        if self.selecting_difficulty and key in ("1", "2", "3"):
            self.select_difficulty(("Beginner", "Intermediate", "Expert")[int(key) - 1])
        elif key == "space":
            self.launch_ball()
        elif key == "r" and not self.selecting_difficulty:
            self.reset_game()
        elif key == "m":
            self._show_difficulty_menu()
        elif key == "escape":
            self.quit_game()

    def on_key_release(self, event: tk.Event) -> None:
        self.keys_down.discard(event.keysym.lower())

    def on_mouse_click(self, event: tk.Event) -> None:
        if not self.selecting_difficulty:
            return
        if 275 <= event.x <= 625:
            if 270 <= event.y <= 320:
                self.select_difficulty("Beginner")
            elif 335 <= event.y <= 385:
                self.select_difficulty("Intermediate")
            elif 400 <= event.y <= 450:
                self.select_difficulty("Expert")

    def _show_difficulty_menu(self) -> None:
        self.selecting_difficulty = True
        self.keys_down.clear()
        for tag in ("brick", "monster", "projectile", "powerup", "explosion", "menu"):
            self.canvas.delete(tag)
        self.bricks.clear()
        self.monsters.clear()
        self.projectiles.clear()
        self.powerups.clear()
        self.explosions.clear()
        self._hide_game_over()
        self.canvas.itemconfigure(self.message_text, state="hidden")
        self.canvas.itemconfigure(self.submessage_text, state="hidden")
        for item in (
            self.paddle_glow, self.paddle_body, self.paddle_inner,
            self.ball_glow, self.ball_body, self.ball_highlight,
        ):
            self.canvas.coords(item, -100, -100, -80, -80)
        for item in (self.score_text, self.lives_text, self.status_text, self.effect_text):
            self.canvas.itemconfigure(item, text="")

        self.canvas.create_rectangle(
            205, 115, WIDTH - 205, 505, fill="#090f24", outline="#3f5784",
            width=2, tags="menu"
        )
        self.canvas.create_text(
            WIDTH / 2, 165, text="BRICK DEFENDER", fill=WHITE,
            font=("Segoe UI", 34, "bold"), tags="menu"
        )
        self.canvas.create_text(
            WIDTH / 2, 213, text="Choose your difficulty", fill=MUTED,
            font=("Segoe UI", 14), tags="menu"
        )
        choices = (
            ("1  BEGINNER", "300 lives • wide paddle • 5 slow monsters", 270, GREEN),
            ("2  INTERMEDIATE", "300 lives • balanced • 5 monsters", 335, CYAN),
            ("3  EXPERT", "300 lives • fast ball • 5 monsters", 400, RED),
        )
        for title, detail, y, color in choices:
            self.canvas.create_rectangle(
                275, y, 625, y + 50, fill="#152447", outline=color,
                width=2, tags="menu"
            )
            self.canvas.create_text(
                300, y + 16, text=title, fill=color,
                font=("Segoe UI", 13, "bold"), anchor="w", tags="menu"
            )
            self.canvas.create_text(
                300, y + 36, text=detail, fill=MUTED,
                font=("Segoe UI", 9), anchor="w", tags="menu"
            )
        self.canvas.create_text(
            WIDTH / 2, 476, text="Press 1, 2, or 3 — or click a choice",
            fill=WHITE, font=("Segoe UI", 11), tags="menu"
        )
        self.canvas.tag_raise("menu")

    def select_difficulty(self, name: str) -> None:
        self.difficulty = name
        self.settings = DIFFICULTIES[name]
        self.canvas.delete("menu")
        self.selecting_difficulty = False
        self.reset_game()

    def reset_game(self) -> None:
        for tag in ("brick", "monster", "projectile", "powerup", "explosion"):
            self.canvas.delete(tag)
        self.bricks.clear()
        self.monsters.clear()
        self.projectiles.clear()
        self.powerups.clear()
        self.explosions.clear()

        self.base_paddle_width = self.settings["paddle_width"]
        self.paddle_width = self.base_paddle_width
        self.paddle_x = (WIDTH - self.paddle_width) / 2
        self.paddle_y = HEIGHT - 62
        self.score = 0
        self.combo = 0
        self.best_combo = 0
        self.level = 1
        self.lives = int(self.settings["lives"])
        self.wide_timer = 0.0
        self.effect_notice = ""
        self.effect_notice_timer = 0.0
        self.game_over = False
        self.waiting_to_launch = True
        self.respawn_timer = 0.0
        self.flash_timer = 0.0
        self.ball_x = self.paddle_x + self.paddle_width / 2
        self.ball_y = self.paddle_y - BALL_RADIUS - 2
        self.ball_vx = 0.0
        self.ball_vy = 0.0
        self._build_bricks()
        self._spawn_monsters()
        self._show_launch_message()
        self._hide_game_over()
        self.draw()

    def _build_bricks(self) -> None:
        self.canvas.delete("brick")
        self.bricks.clear()
        pattern = (self.level - 1) % len(FORMATION_NAMES)
        cycle = (self.level - 1) // len(FORMATION_NAMES)
        self.formation_name = FORMATION_NAMES[pattern]
        variation = random.Random(7300 + self.level * 97)
        total_width = BRICK_COLUMNS * BRICK_WIDTH + (BRICK_COLUMNS - 1) * BRICK_GAP
        start_x = (WIDTH - total_width) / 2
        for row in range(BRICK_ROWS):
            for column in range(BRICK_COLUMNS):
                if not self._brick_slot_active(row, column, pattern, cycle, variation):
                    continue
                left = start_x + column * (BRICK_WIDTH + BRICK_GAP)
                top = BRICK_TOP + row * (BRICK_HEIGHT + BRICK_GAP)
                right = left + BRICK_WIDTH
                bottom = top + BRICK_HEIGHT
                is_bomb = (row * BRICK_COLUMNS + column + self.level * 3) % 11 == 0
                dark, glow, shine_color = GALAXY_PALETTES[(row + self.level - 1) % len(GALAXY_PALETTES)]
                if is_bomb:
                    dark, glow, shine_color = "#4d1325", "#ff5867", "#fff0a8"
                tag = f"brick_{self.level}_{row}_{column}"
                shadow = self.canvas.create_rectangle(
                    left + 4, top + 5, right + 4, bottom + 5,
                    fill="#080d20", outline="", tags=("brick", tag)
                )
                glow_box = self.canvas.create_rectangle(
                    left, top, right, bottom, fill=dark,
                    outline=glow, width=3, tags=("brick", tag)
                )
                core = self.canvas.create_rectangle(
                    left + 4, top + 4, right - 4, bottom - 4,
                    fill=dark, outline=glow, width=1, tags=("brick", tag)
                )
                shine = self.canvas.create_line(
                    left + 7, top + 5, right - 7, top + 5,
                    fill=shine_color, width=2, tags=("brick", tag)
                )
                star_x = left + 13 + ((column * 17 + row * 11 + self.level * 7) % 48)
                star_y = top + 11
                star = self.canvas.create_oval(
                    star_x - 2, star_y - 2, star_x + 2, star_y + 2,
                    fill=shine_color, outline="", tags=("brick", tag)
                )
                items = [shadow, glow_box, core, shine, star]
                if is_bomb:
                    bomb_symbol = self.canvas.create_text(
                        (left + right) / 2,
                        (top + bottom) / 2 + 1,
                        text="💣",
                        font=("Segoe UI Emoji", 13),
                        tags=("brick", tag),
                    )
                    items.append(bomb_symbol)
                self.bricks.append([items, left, top, right, bottom, is_bomb])

    def _brick_slot_active(
        self,
        row: int,
        column: int,
        pattern: int,
        cycle: int,
        variation: random.Random,
    ) -> bool:
        """Return whether a grid position belongs to this level's formation."""
        if pattern == 0:  # Nebula: a dense cloud with scattered star gaps.
            active = not (row in (0, BRICK_ROWS - 1) and column in (0, BRICK_COLUMNS - 1))
        elif pattern == 1:  # Star grid: alternating points held together by edge bands.
            active = row in (0, BRICK_ROWS - 1) or (row + column + cycle) % 2 == 0
        elif pattern == 2:  # Diamond nova.
            dx = abs(column - (BRICK_COLUMNS - 1) / 2) / 4.5
            dy = abs(row - (BRICK_ROWS - 1) / 2) / 2.5
            active = dx + dy <= 1.35
        elif pattern == 3:  # Two crossing comet trails.
            diagonal = (column + cycle) * (BRICK_ROWS - 1) / (BRICK_COLUMNS - 1)
            active = abs(row - diagonal) <= 1.05 or abs(row - (BRICK_ROWS - 1 - diagonal)) <= 1.05
        else:  # Cosmic ring with a bright central core.
            border = row in (0, BRICK_ROWS - 1) or column in (0, BRICK_COLUMNS - 1)
            core = 3 <= column <= 6 and 2 <= row <= 3
            active = border or core

        # Deterministic level-specific gaps make every repeated formation a fresh constellation.
        if active and variation.random() < 0.07:
            active = False
        return active

    def _spawn_monsters(self) -> None:
        self.canvas.delete("monster")
        self.monsters.clear()
        count = int(self.settings["monsters"])
        spacing = WIDTH / (count + 1)
        for index in range(count):
            x = spacing * (index + 1)
            y = 292 + (index % 2) * 30
            direction = -1.0 if index % 2 else 1.0
            tag = f"monster_{self.level}_{index}_{random.randrange(1_000_000)}"
            self.canvas.create_text(
                x, y, text="👾", font=("Segoe UI Emoji", 29), tags=("monster", tag)
            )
            fire_timer = float(self.settings["fire_delay"]) * random.uniform(0.65, 1.15)
            self.monsters.append([tag, x, y, direction * (35 + self.level * 2), fire_timer])

    def launch_ball(self) -> None:
        if (
            self.selecting_difficulty
            or self.game_over
            or not self.waiting_to_launch
            or self.respawn_timer > 0
        ):
            return
        angle = random.uniform(math.radians(42), math.radians(65))
        direction = random.choice((-1, 1))
        speed = float(self.settings["ball_speed"]) * min(1.0 + (self.level - 1) * 0.04, 1.28)
        self.ball_vx = math.cos(angle) * speed * direction
        self.ball_vy = -math.sin(angle) * speed
        self.waiting_to_launch = False
        self.canvas.itemconfigure(self.message_text, state="hidden")
        self.canvas.itemconfigure(self.submessage_text, state="hidden")

    def game_loop(self) -> None:
        if not self.running:
            return
        now = time.perf_counter()
        dt = min(now - self.last_time, 1 / 30)
        self.last_time = now
        self.update(dt)
        self.draw()
        self.root.after(FRAME_DELAY_MS, self.game_loop)

    def update(self, dt: float) -> None:
        if self.selecting_difficulty:
            return

        self._update_explosions(dt)

        moving_right = "right" in self.keys_down or "d" in self.keys_down
        moving_left = "left" in self.keys_down or "a" in self.keys_down
        direction = float(moving_right) - float(moving_left)
        self.paddle_x += direction * PADDLE_SPEED * dt
        self.paddle_x = clamp(self.paddle_x, 18, WIDTH - 18 - self.paddle_width)

        self.flash_timer = max(0.0, self.flash_timer - dt)
        self.effect_notice_timer = max(0.0, self.effect_notice_timer - dt)
        if self.wide_timer > 0:
            self.wide_timer -= dt
            if self.wide_timer <= 0:
                old_center = self.paddle_x + self.paddle_width / 2
                self.paddle_width = self.base_paddle_width
                self.paddle_x = clamp(old_center - self.paddle_width / 2, 18, WIDTH - 18 - self.paddle_width)

        if self.game_over:
            return
        if self.respawn_timer > 0:
            self.respawn_timer -= dt
            self.ball_x = self.paddle_x + self.paddle_width / 2
            self.ball_y = self.paddle_y - BALL_RADIUS - 2
            if self.respawn_timer <= 0:
                self.respawn_timer = 0.0
                self.launch_ball()
            return
        if self.waiting_to_launch:
            self.ball_x = self.paddle_x + self.paddle_width / 2
            self.ball_y = self.paddle_y - BALL_RADIUS - 2
            return

        self._update_monsters(dt)
        self._update_projectiles(dt)
        if self.game_over or self.waiting_to_launch:
            return
        self._update_powerups(dt)

        previous_x = self.ball_x
        previous_y = self.ball_y
        self.ball_x += self.ball_vx * dt
        self.ball_y += self.ball_vy * dt

        if self.ball_x - BALL_RADIUS <= 0:
            self.ball_x = BALL_RADIUS
            self.ball_vx = abs(self.ball_vx)
        elif self.ball_x + BALL_RADIUS >= WIDTH:
            self.ball_x = WIDTH - BALL_RADIUS
            self.ball_vx = -abs(self.ball_vx)
        if self.ball_y - BALL_RADIUS <= 62:
            self.ball_y = 62 + BALL_RADIUS
            self.ball_vy = abs(self.ball_vy)

        self._check_brick_collision(previous_x, previous_y)
        self._check_monster_collision(previous_y)

        paddle_right = self.paddle_x + self.paddle_width
        crossed_paddle = (
            self.ball_vy > 0
            and previous_y + BALL_RADIUS <= self.paddle_y
            and self.ball_y + BALL_RADIUS >= self.paddle_y
            and self.ball_x + BALL_RADIUS >= self.paddle_x
            and self.ball_x - BALL_RADIUS <= paddle_right
        )
        if crossed_paddle:
            self.ball_y = self.paddle_y - BALL_RADIUS
            hit_offset = (self.ball_x - (self.paddle_x + self.paddle_width / 2)) / (
                self.paddle_width / 2
            )
            hit_offset = clamp(hit_offset, -1.0, 1.0)
            speed = min(
                math.hypot(self.ball_vx, self.ball_vy) * 1.045,
                float(self.settings["max_speed"]),
            )
            angle_from_up = hit_offset * math.radians(63)
            self.ball_vx = math.sin(angle_from_up) * speed
            self.ball_vy = -math.cos(angle_from_up) * speed
            self.combo += 1
            self.best_combo = max(self.best_combo, self.combo)
            self.score += 10 * self.combo
            self.flash_timer = 0.12

        if self.ball_y - BALL_RADIUS > HEIGHT:
            self.lose_life()

    def _check_brick_collision(self, previous_x: float, previous_y: float) -> None:
        for brick in self.bricks[:]:
            _items, left, top, right, bottom, is_bomb = brick
            if not (
                self.ball_x + BALL_RADIUS >= left
                and self.ball_x - BALL_RADIUS <= right
                and self.ball_y + BALL_RADIUS >= top
                and self.ball_y - BALL_RADIUS <= bottom
            ):
                continue

            if is_bomb:
                self._detonate_bomb(brick)
            else:
                self._remove_brick(brick)
                if random.random() < float(self.settings["powerup_chance"]):
                    self._spawn_powerup((left + right) / 2, (top + bottom) / 2)

            if previous_y + BALL_RADIUS <= top:
                self.ball_y = top - BALL_RADIUS
                self.ball_vy = -abs(self.ball_vy)
            elif previous_y - BALL_RADIUS >= bottom:
                self.ball_y = bottom + BALL_RADIUS
                self.ball_vy = abs(self.ball_vy)
            elif previous_x + BALL_RADIUS <= left:
                self.ball_x = left - BALL_RADIUS
                self.ball_vx = -abs(self.ball_vx)
            else:
                self.ball_x = right + BALL_RADIUS
                self.ball_vx = abs(self.ball_vx)

            if not self.bricks:
                self._complete_level()
            break

    def _remove_brick(self, brick: list) -> None:
        if brick not in self.bricks:
            return
        for item in brick[0]:
            self.canvas.delete(item)
        self.bricks.remove(brick)
        self.score += 100

    def _detonate_bomb(self, first_bomb: list) -> None:
        """Destroy neighboring bricks, including chained bomb explosions."""
        queue = [first_bomb]
        processed = set()
        victims = []
        first_x = (first_bomb[1] + first_bomb[3]) / 2
        first_y = (first_bomb[2] + first_bomb[4]) / 2

        while queue:
            bomb = queue.pop()
            identity = id(bomb)
            if identity in processed:
                continue
            processed.add(identity)
            center_x = (bomb[1] + bomb[3]) / 2
            center_y = (bomb[2] + bomb[4]) / 2
            self._start_explosion(center_x, center_y)

            for candidate in self.bricks:
                target_x = (candidate[1] + candidate[3]) / 2
                target_y = (candidate[2] + candidate[4]) / 2
                if math.hypot(target_x - center_x, target_y - center_y) <= 105:
                    if candidate not in victims:
                        victims.append(candidate)
                    if candidate[5] and id(candidate) not in processed:
                        queue.append(candidate)

        for victim in victims:
            self._remove_brick(victim)
        if random.random() < float(self.settings["powerup_chance"]):
            self._spawn_powerup(first_x, first_y)

    def _start_explosion(self, x: float, y: float) -> None:
        outer = self.canvas.create_oval(
            x - 8, y - 8, x + 8, y + 8,
            fill="", outline=RED, width=4, tags="explosion"
        )
        inner = self.canvas.create_oval(
            x - 4, y - 4, x + 4, y + 4,
            fill=YELLOW, outline=WHITE, width=2, tags="explosion"
        )
        flash = self.canvas.create_text(
            x, y, text="💥", font=("Segoe UI Emoji", 24), tags="explosion"
        )
        fragments = []
        for index in range(10):
            angle = math.tau * index / 10 + random.uniform(-0.12, 0.12)
            speed = random.uniform(75, 145)
            item = self.canvas.create_rectangle(
                x - 2, y - 2, x + 2, y + 2,
                fill=random.choice((RED, YELLOW, PINK, WHITE)),
                outline="", tags="explosion"
            )
            fragments.append([item, math.cos(angle) * speed, math.sin(angle) * speed])
        self.explosions.append([outer, inner, flash, fragments, x, y, 0.0])
        self.canvas.tag_raise("explosion")

    def _update_explosions(self, dt: float) -> None:
        for explosion in self.explosions[:]:
            outer, inner, flash, fragments, x, y, age = explosion
            age += dt
            explosion[6] = age
            outer_radius = 8 + age * 180
            inner_radius = 4 + age * 105
            self.canvas.coords(
                outer, x - outer_radius, y - outer_radius,
                x + outer_radius, y + outer_radius
            )
            self.canvas.coords(
                inner, x - inner_radius, y - inner_radius,
                x + inner_radius, y + inner_radius
            )
            if age > 0.18:
                self.canvas.itemconfigure(inner, fill="", outline=YELLOW)
                self.canvas.itemconfigure(flash, state="hidden")
            if age > 0.38:
                self.canvas.itemconfigure(outer, outline="#7b2f55")
            for fragment in fragments:
                self.canvas.move(fragment[0], fragment[1] * dt, fragment[2] * dt)
                fragment[2] += 155 * dt
            if age >= 0.62:
                for item in (outer, inner, flash):
                    self.canvas.delete(item)
                for fragment in fragments:
                    self.canvas.delete(fragment[0])
                self.explosions.remove(explosion)

    def _spawn_powerup(self, x: float, y: float, forced_kind: str = "") -> None:
        kind = forced_kind or random.choice(tuple(POWERUP_INFO))
        symbol, color, _ = POWERUP_INFO[kind]
        oval = self.canvas.create_oval(
            x - 13, y - 13, x + 13, y + 13,
            fill=color, outline=WHITE, width=2, tags="powerup"
        )
        label = self.canvas.create_text(
            x, y, text=symbol, fill="#081024",
            font=("Segoe UI", 11, "bold"), tags="powerup"
        )
        self.powerups.append([oval, label, x, y, kind])

    def _update_powerups(self, dt: float) -> None:
        fall_speed = 105.0
        for powerup in self.powerups[:]:
            oval, label, x, y, kind = powerup
            y += fall_speed * dt
            powerup[3] = y
            self.canvas.coords(oval, x - 13, y - 13, x + 13, y + 13)
            self.canvas.coords(label, x, y)
            caught = (
                y + 13 >= self.paddle_y
                and y - 13 <= self.paddle_y + PADDLE_HEIGHT
                and x + 13 >= self.paddle_x
                and x - 13 <= self.paddle_x + self.paddle_width
            )
            if caught:
                self._apply_powerup(kind)
                self._delete_powerup(powerup)
            elif y - 13 > HEIGHT:
                self._delete_powerup(powerup)

    def _delete_powerup(self, powerup: list) -> None:
        self.canvas.delete(powerup[0])
        self.canvas.delete(powerup[1])
        if powerup in self.powerups:
            self.powerups.remove(powerup)

    def _apply_powerup(self, kind: str) -> None:
        if kind == "wide":
            center = self.paddle_x + self.paddle_width / 2
            self.paddle_width = min(self.base_paddle_width + 65, 220)
            self.paddle_x = clamp(center - self.paddle_width / 2, 18, WIDTH - 18 - self.paddle_width)
            self.wide_timer = 12.0
        elif kind == "slow":
            speed = math.hypot(self.ball_vx, self.ball_vy)
            if speed > 0:
                factor = max(float(self.settings["ball_speed"]) * 0.72 / speed, 0.68)
                self.ball_vx *= factor
                self.ball_vy *= factor
        elif kind == "life":
            self.lives = min(self.lives + 1, 999)
        self.effect_notice = POWERUP_INFO[kind][2]
        self.effect_notice_timer = 2.5

    def _update_monsters(self, dt: float) -> None:
        for monster in self.monsters:
            tag, x, y, speed, fire_timer = monster
            x += speed * dt
            if x - 20 <= 18:
                x = 38
                speed = abs(speed)
            elif x + 20 >= WIDTH - 18:
                x = WIDTH - 38
                speed = -abs(speed)
            fire_timer -= dt
            if fire_timer <= 0:
                self._spawn_projectile(x, y + 15)
                fire_timer = float(self.settings["fire_delay"]) * random.uniform(0.82, 1.18)
            old_x = monster[1]
            monster[1], monster[3], monster[4] = x, speed, fire_timer
            self.canvas.move(tag, x - old_x, 0)

    def _spawn_projectile(self, x: float, y: float) -> None:
        item = self.canvas.create_oval(
            x - 4, y - 7, x + 4, y + 7,
            fill=RED, outline=YELLOW, width=1, tags="projectile"
        )
        self.projectiles.append([item, x, y])

    def _update_projectiles(self, dt: float) -> None:
        shot_speed = float(self.settings["shot_speed"])
        for shot in self.projectiles[:]:
            item, x, y = shot
            y += shot_speed * dt
            shot[2] = y
            self.canvas.coords(item, x - 4, y - 7, x + 4, y + 7)
            hit_paddle = (
                y + 7 >= self.paddle_y
                and y - 7 <= self.paddle_y + PADDLE_HEIGHT
                and x + 4 >= self.paddle_x
                and x - 4 <= self.paddle_x + self.paddle_width
            )
            if hit_paddle:
                self._delete_projectile(shot)
                self.lose_life()
                return
            elif y - 7 > HEIGHT:
                self._delete_projectile(shot)

    def _delete_projectile(self, shot: list) -> None:
        self.canvas.delete(shot[0])
        if shot in self.projectiles:
            self.projectiles.remove(shot)

    def _check_monster_collision(self, previous_y: float) -> None:
        for monster in self.monsters[:]:
            tag, x, y, _speed, _timer = monster
            if (
                self.ball_x + BALL_RADIUS >= x - 20
                and self.ball_x - BALL_RADIUS <= x + 20
                and self.ball_y + BALL_RADIUS >= y - 13
                and self.ball_y - BALL_RADIUS <= y + 13
            ):
                self.canvas.delete(tag)
                self.monsters.remove(monster)
                self.score += 250
                self.ball_vy = -abs(self.ball_vy) if previous_y < y else abs(self.ball_vy)
                break

    def _clear_falling_objects(self) -> None:
        self.canvas.delete("powerup")
        self.canvas.delete("projectile")
        self.powerups.clear()
        self.projectiles.clear()

    def _complete_level(self) -> None:
        self.level += 1
        self.combo = 0
        self.respawn_timer = 0.0
        self.waiting_to_launch = True
        self.ball_vx = self.ball_vy = 0.0
        self.ball_x = self.paddle_x + self.paddle_width / 2
        self.ball_y = self.paddle_y - BALL_RADIUS - 2
        self._clear_falling_objects()
        self._build_bricks()
        self._spawn_monsters()
        self.canvas.itemconfigure(self.message_text, text=f"LEVEL {self.level}", state="normal")
        self.canvas.itemconfigure(
            self.submessage_text,
            text="Field cleared! Press Space to continue",
            state="normal",
        )

    def lose_life(self) -> None:
        self.lives -= 1
        self.combo = 0
        self.ball_vx = self.ball_vy = 0.0
        self._clear_falling_objects()
        if self.lives <= 0:
            self.game_over = True
            self.waiting_to_launch = False
            self.ball_x = WIDTH / 2
            self.ball_y = HEIGHT / 2 + 115
            self._show_game_over()
        else:
            self.waiting_to_launch = True
            self.respawn_timer = 0.0
            self.ball_x = self.paddle_x + self.paddle_width / 2
            self.ball_y = self.paddle_y - BALL_RADIUS - 2
            self._show_launch_message()

    def _show_launch_message(self) -> None:
        self.canvas.itemconfigure(
            self.message_text, text="PRESS SPACE TO LAUNCH", state="normal"
        )
        self.canvas.itemconfigure(
            self.submessage_text,
            text="Move with A/D or the arrow keys • Catch falling power-ups",
            state="normal",
        )

    def _show_game_over(self) -> None:
        for item in (
            self.game_over_panel, self.game_over_title,
            self.final_score_text, self.restart_text,
        ):
            self.canvas.itemconfigure(item, state="normal")
            self.canvas.tag_raise(item)
        self.canvas.itemconfigure(
            self.final_score_text, text=f"Score: {self.score}   •   Level: {self.level}"
        )
        self.canvas.itemconfigure(
            self.restart_text,
            text=f"{self.difficulty} • Best combo x{self.best_combo} • R: restart • M: menu",
        )

    def _hide_game_over(self) -> None:
        for item in (
            self.game_over_panel, self.game_over_title,
            self.final_score_text, self.restart_text,
        ):
            self.canvas.itemconfigure(item, state="hidden")

    def draw(self) -> None:
        if self.selecting_difficulty:
            return
        self.canvas.itemconfigure(self.score_text, text=f"SCORE  {self.score:05d}")
        self.canvas.itemconfigure(self.lives_text, text=f"LIVES  {self.lives}")
        self.canvas.itemconfigure(
            self.status_text,
            text=(
                f"{self.difficulty.upper()}   •   LEVEL {self.level}: "
                f"{self.formation_name}   •   COMBO x{self.combo}"
            ),
        )
        effect = self.effect_notice if self.effect_notice_timer > 0 else ""
        if self.wide_timer > 0:
            effect = f"WIDE {self.wide_timer:.0f}s" + (f"   •   {effect}" if effect else "")
        self.canvas.itemconfigure(self.effect_text, text=effect)

        px, py = self.paddle_x, self.paddle_y
        self.canvas.coords(
            self.paddle_glow, px - 10, py - 9,
            px + self.paddle_width + 10, py + PADDLE_HEIGHT + 9
        )
        self.canvas.coords(
            self.paddle_body, px, py, px + self.paddle_width, py + PADDLE_HEIGHT
        )
        self.canvas.coords(
            self.paddle_inner, px + 7, py + 4,
            px + self.paddle_width - 7, py + PADDLE_HEIGHT - 4
        )
        paddle_color = WHITE if self.flash_timer > 0 else CYAN
        self.canvas.itemconfigure(self.paddle_body, fill=paddle_color)

        bx, by = self.ball_x, self.ball_y
        self.canvas.coords(
            self.ball_glow,
            bx - BALL_RADIUS * 2.1, by - BALL_RADIUS * 2.1,
            bx + BALL_RADIUS * 2.1, by + BALL_RADIUS * 2.1,
        )
        self.canvas.coords(
            self.ball_body,
            bx - BALL_RADIUS, by - BALL_RADIUS,
            bx + BALL_RADIUS, by + BALL_RADIUS,
        )
        highlight_radius = max(2, BALL_RADIUS / 3)
        self.canvas.coords(
            self.ball_highlight,
            bx - 4 - highlight_radius, by - 4 - highlight_radius,
            bx - 4 + highlight_radius, by - 4 + highlight_radius,
        )

    def quit_game(self) -> None:
        self.running = False
        self.root.destroy()


# Keep the original class name available for anyone importing the earlier file.
BouncingBallGame = BrickDefender


def main() -> None:
    try:
        root = tk.Tk()
    except tk.TclError as error:
        print("Tkinter could not open a window:", error)
        print("Use a standard Python installation that includes Tkinter.")
        return
    BrickDefender(root)
    root.mainloop()


if __name__ == "__main__":
    main()
