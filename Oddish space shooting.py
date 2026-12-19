import pygame
import random
import math
import sys

# ============================================================
# INITIALIZE PYGAME
# ============================================================

pygame.init()

# ============================================================
# GAME SETTINGS
# ============================================================

WIDTH = 1100
HEIGHT = 700
FPS = 60

SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Neon Alien Defender")

CLOCK = pygame.time.Clock()

# ============================================================
# COLORS
# ============================================================

BLACK = (5, 7, 20)
DARK_BLUE = (10, 15, 40)

WHITE = (245, 248, 255)

CYAN = (0, 240, 255)
BLUE = (60, 110, 255)

PURPLE = (180, 70, 255)
PINK = (255, 60, 170)

GREEN = (70, 255, 130)
RED = (255, 70, 80)

YELLOW = (255, 230, 70)
ORANGE = (255, 140, 50)


# ============================================================
# FONTS
# ============================================================

FONT_SMALL = pygame.font.SysFont("consolas", 20)
FONT_MEDIUM = pygame.font.SysFont("consolas", 30, bold=True)
FONT_BIG = pygame.font.SysFont("consolas", 64, bold=True)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def clamp(value, minimum, maximum):
    return max(minimum, min(value, maximum))


# ============================================================
# STAR CLASS
# ============================================================

class Star:
    def __init__(self):
        self.reset(random_y=True)

    def reset(self, random_y=False):
        self.x = random.randrange(WIDTH)

        if random_y:
            self.y = random.randrange(HEIGHT)
        else:
            self.y = random.uniform(-20, 0)

        self.speed = random.uniform(30, 220)
        self.size = random.choice([1, 1, 1, 2, 2, 3])

    def update(self, dt):
        self.y += self.speed * dt

        if self.y > HEIGHT:
            self.reset()

    def draw(self):
        brightness = int(
            clamp(
                100 + self.speed * 0.7,
                100,
                255
            )
        )

        pygame.draw.circle(
            SCREEN,
            (brightness, brightness, brightness),
            (int(self.x), int(self.y)),
            self.size
        )


# ============================================================
# PARTICLE CLASS
# ============================================================

class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y

        self.color = color

        angle = random.uniform(0, math.tau)
        speed = random.uniform(100, 420)

        self.dx = math.cos(angle) * speed
        self.dy = math.sin(angle) * speed

        self.life = random.uniform(0.35, 0.75)
        self.max_life = self.life

        self.size = random.uniform(2, 6)

    def update(self, dt):
        self.x += self.dx * dt
        self.y += self.dy * dt

        drag = pow(0.08, dt)

        self.dx *= drag
        self.dy *= drag

        self.life -= dt

    def draw(self):
        if self.life <= 0:
            return

        life_ratio = self.life / self.max_life

        radius = max(
            1,
            int(self.size * life_ratio)
        )

        pygame.draw.circle(
            SCREEN,
            self.color,
            (int(self.x), int(self.y)),
            radius
        )


# ============================================================
# BULLET CLASS
# ============================================================

class Bullet:
    def __init__(
        self,
        x,
        y,
        speed,
        color,
        width=6,
        height=20
    ):
        self.x = float(x)
        self.y = float(y)

        self.previous_y = self.y

        self.speed = speed
        self.color = color

        self.width = width
        self.height = height

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x - self.width / 2),
            int(self.y - self.height / 2),
            self.width,
            self.height
        )

    @property
    def swept_rect(self):
        top = min(
            self.previous_y,
            self.y
        ) - self.height / 2

        bottom = max(
            self.previous_y,
            self.y
        ) + self.height / 2

        return pygame.Rect(
            int(self.x - self.width / 2),
            int(top),
            self.width,
            max(
                self.height,
                int(bottom - top)
            )
        )

    def update(self, dt):
        self.previous_y = self.y
        self.y += self.speed * dt

    def draw(self):
        pygame.draw.circle(
            SCREEN,
            self.color,
            (int(self.x), int(self.y)),
            8
        )

        pygame.draw.rect(
            SCREEN,
            WHITE,
            self.rect
        )


# ============================================================
# RAPID FIRE POWER-UP
# ============================================================

class RapidFirePowerUp:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)

        self.width = 34
        self.height = 34

        self.speed = 170

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x - self.width / 2),
            int(self.y - self.height / 2),
            self.width,
            self.height
        )

    def update(self, dt):
        self.y += self.speed * dt

    def draw(self):
        x = int(self.x)
        y = int(self.y)

        pulse = (
            math.sin(
                pygame.time.get_ticks() * 0.008
            ) + 1
        ) / 2

        glow_radius = int(
            22 + pulse * 6
        )

        pygame.draw.circle(
            SCREEN,
            ORANGE,
            (x, y),
            glow_radius,
            3
        )

        pygame.draw.circle(
            SCREEN,
            YELLOW,
            (x, y),
            16
        )

        pygame.draw.circle(
            SCREEN,
            DARK_BLUE,
            (x, y),
            11
        )

        text = FONT_SMALL.render(
            "R",
            True,
            YELLOW
        )

        SCREEN.blit(
            text,
            text.get_rect(
                center=(x, y)
            )
        )


# ============================================================
# PLAYER CLASS
# ============================================================

class Player:
    def __init__(self):
        self.width = 62
        self.height = 48

        self.x = WIDTH / 2
        self.y = HEIGHT - 70

        self.speed = 430

        self.lives = 3

        # Normal weapon speed
        self.normal_shoot_delay = 0.20

        # Rapid fire weapon speed
        self.rapid_shoot_delay = 0.05

        self.shoot_delay = self.normal_shoot_delay
        self.shoot_timer = 0

        # Rapid fire lasts while this is above zero
        self.rapid_fire_timer = 0

        self.invincible_timer = 0

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x - 24),
            int(self.y - 25),
            48,
            47
        )

    def update(self, keys, dt):
        direction = 0

        if (
            keys[pygame.K_LEFT]
            or keys[pygame.K_a]
        ):
            direction -= 1

        if (
            keys[pygame.K_RIGHT]
            or keys[pygame.K_d]
        ):
            direction += 1

        self.x += (
            direction
            * self.speed
            * dt
        )

        self.x = clamp(
            self.x,
            45,
            WIDTH - 45
        )

        self.shoot_timer = max(
            0,
            self.shoot_timer - dt
        )

        self.invincible_timer = max(
            0,
            self.invincible_timer - dt
        )

        # --------------------------------------------
        # RAPID FIRE TIMER
        # --------------------------------------------

        if self.rapid_fire_timer > 0:

            self.rapid_fire_timer = max(
                0,
                self.rapid_fire_timer - dt
            )

            self.shoot_delay = (
                self.rapid_shoot_delay
            )

        else:

            self.shoot_delay = (
                self.normal_shoot_delay
            )

    def activate_rapid_fire(self):
        self.rapid_fire_timer = 6.0

        self.shoot_delay = (
            self.rapid_shoot_delay
        )

        self.shoot_timer = min(
            self.shoot_timer,
            self.rapid_shoot_delay
        )

    def can_shoot(self):
        return self.shoot_timer <= 0

    def shoot(self):
        if not self.can_shoot():
            return []

        self.shoot_timer = self.shoot_delay

        left_bullet = Bullet(
            self.x - 27,
            self.y - 6,
            -720,
            CYAN
        )

        right_bullet = Bullet(
            self.x + 27,
            self.y - 6,
            -720,
            CYAN
        )

        return [
            left_bullet,
            right_bullet
        ]

    def take_damage(self):
        if self.invincible_timer > 0:
            return False

        self.lives -= 1

        self.invincible_timer = 2.0

        return True

    def draw(self):
        if self.invincible_timer > 0:

            flash = int(
                self.invincible_timer * 12
            )

            if flash % 2 == 0:
                return

        x = int(self.x)
        y = int(self.y)

        # ----------------------------------------------------
        # ENGINE
        # ----------------------------------------------------

        flame_length = random.randint(
            18,
            32
        )

        pygame.draw.polygon(
            SCREEN,
            ORANGE,
            [
                (x - 9, y + 22),
                (x, y + flame_length + 25),
                (x + 9, y + 22)
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            YELLOW,
            [
                (x - 4, y + 22),
                (x, y + flame_length + 15),
                (x + 4, y + 22)
            ]
        )

        # ----------------------------------------------------
        # WINGS
        # ----------------------------------------------------

        pygame.draw.polygon(
            SCREEN,
            BLUE,
            [
                (x - 8, y),
                (x - 38, y + 25),
                (x - 13, y + 20)
            ]
        )

        pygame.draw.polygon(
            SCREEN,
            BLUE,
            [
                (x + 8, y),
                (x + 38, y + 25),
                (x + 13, y + 20)
            ]
        )

        # ----------------------------------------------------
        # BODY
        # ----------------------------------------------------

        pygame.draw.polygon(
            SCREEN,
            WHITE,
            [
                (x, y - 34),
                (x - 17, y + 24),
                (x, y + 15),
                (x + 17, y + 24)
            ]
        )

        # ----------------------------------------------------
        # COCKPIT
        # ----------------------------------------------------

        cockpit_color = CYAN

        if self.rapid_fire_timer > 0:
            cockpit_color = YELLOW

        pygame.draw.ellipse(
            SCREEN,
            cockpit_color,
            (
                x - 8,
                y - 12,
                16,
                22
            )
        )

        # ----------------------------------------------------
        # CANNONS
        # ----------------------------------------------------

        cannon_color = CYAN

        if self.rapid_fire_timer > 0:
            cannon_color = YELLOW

        pygame.draw.rect(
            SCREEN,
            cannon_color,
            (
                x - 30,
                y + 5,
                5,
                20
            )
        )

        pygame.draw.rect(
            SCREEN,
            cannon_color,
            (
                x + 25,
                y + 5,
                5,
                20
            )
        )


# ============================================================
# ALIEN CLASS
# ============================================================

class Alien:
    def __init__(
        self,
        x,
        y,
        row,
        column
    ):
        self.x = float(x)
        self.y = float(y)

        self.width = 48
        self.height = 40

        self.row = row
        self.column = column

        if row == 0:
            self.color = PINK
            self.points = 50
            self.alien_type = 0

        elif row == 1:
            self.color = PURPLE
            self.points = 30
            self.alien_type = 1

        else:
            self.color = GREEN
            self.points = 20
            self.alien_type = 2

        self.float_offset = random.uniform(
            0,
            math.tau
        )

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x - 23),
            int(self.y - 19),
            46,
            38
        )

    def draw(self):
        floating = math.sin(
            pygame.time.get_ticks()
            * 0.004
            + self.float_offset
        ) * 3

        x = int(self.x)
        y = int(self.y + floating)

        pygame.draw.ellipse(
            SCREEN,
            self.color,
            (
                x - 29,
                y - 22,
                58,
                44
            ),
            5
        )

        pygame.draw.ellipse(
            SCREEN,
            DARK_BLUE,
            (
                x - 24,
                y - 18,
                48,
                36
            )
        )

        pygame.draw.ellipse(
            SCREEN,
            self.color,
            (
                x - 17,
                y - 15,
                34,
                25
            )
        )

        pygame.draw.ellipse(
            SCREEN,
            BLACK,
            (
                x - 12,
                y - 8,
                8,
                12
            )
        )

        pygame.draw.ellipse(
            SCREEN,
            BLACK,
            (
                x + 4,
                y - 8,
                8,
                12
            )
        )

        pygame.draw.line(
            SCREEN,
            self.color,
            (x - 15, y + 9),
            (x - 22, y + 19),
            4
        )

        pygame.draw.line(
            SCREEN,
            self.color,
            (x - 6, y + 11),
            (x - 8, y + 22),
            4
        )

        pygame.draw.line(
            SCREEN,
            self.color,
            (x + 6, y + 11),
            (x + 8, y + 22),
            4
        )

        pygame.draw.line(
            SCREEN,
            self.color,
            (x + 15, y + 9),
            (x + 22, y + 19),
            4
        )


# ============================================================
# GAME CLASS
# ============================================================

class Game:
    def __init__(self):
        self.score = 0
        self.level = 1

        self.game_over = False
        self.paused = False

        self.player = Player()

        self.player_bullets = []
        self.enemy_bullets = []

        self.aliens = []
        self.particles = []

        # Power-up list
        self.powerups = []

        self.stars = [
            Star()
            for _ in range(140)
        ]

        self.alien_direction = 1
        self.alien_speed = 80

        self.enemy_shoot_timer = 0
        self.enemy_shoot_delay = 1.0

        self.max_enemy_bullets = 10

        self.level_transition_timer = 0

        self.create_level()

    # ========================================================
    # EXPLOSIONS
    # ========================================================

    def create_explosion(
        self,
        x,
        y,
        color,
        amount=30
    ):
        for _ in range(amount):

            self.particles.append(
                Particle(
                    x,
                    y,
                    color
                )
            )

    # ========================================================
    # CREATE LEVEL
    # ========================================================

    def create_level(self):
        self.aliens.clear()

        rows = min(
            3 + self.level // 2,
            5
        )

        columns = min(
            8 + self.level // 2,
            11
        )

        spacing_x = 72
        spacing_y = 60

        total_width = (
            columns - 1
        ) * spacing_x

        start_x = (
            WIDTH / 2
            - total_width / 2
        )

        start_y = 115

        for row in range(rows):

            for column in range(columns):

                self.aliens.append(
                    Alien(
                        start_x
                        + column
                        * spacing_x,

                        start_y
                        + row
                        * spacing_y,

                        row,
                        column
                    )
                )

        self.alien_direction = 1

        self.alien_speed = min(
            75 + self.level * 12,
            220
        )

        self.enemy_shoot_delay = max(
            0.32,
            1.15 - self.level * 0.07
        )

        self.max_enemy_bullets = min(
            7 + self.level,
            18
        )

        self.enemy_shoot_timer = 0

    # ========================================================
    # RESET
    # ========================================================

    def reset(self):
        self.score = 0
        self.level = 1

        self.game_over = False
        self.paused = False

        self.player = Player()

        self.player_bullets.clear()
        self.enemy_bullets.clear()

        self.aliens.clear()
        self.particles.clear()
        self.powerups.clear()

        self.enemy_shoot_timer = 0
        self.level_transition_timer = 0

        self.create_level()

    # ========================================================
    # FIND SHOOTING ALIENS
    # ========================================================

    def get_bottom_aliens(self):
        bottom_aliens = {}

        for alien in self.aliens:

            column = alien.column

            if (
                column not in bottom_aliens
                or alien.y > bottom_aliens[column].y
            ):
                bottom_aliens[column] = alien

        return list(
            bottom_aliens.values()
        )

    # ========================================================
    # PLAYER BULLETS
    # ========================================================

    def update_player_bullets(self, dt):

        for bullet in self.player_bullets[:]:

            bullet.update(dt)

            if bullet.y < -50:

                self.player_bullets.remove(
                    bullet
                )

                continue

            hit_alien = None

            for alien in self.aliens:

                if bullet.swept_rect.colliderect(
                    alien.rect
                ):
                    hit_alien = alien
                    break

            if hit_alien is not None:

                self.score += hit_alien.points

                self.create_explosion(
                    hit_alien.x,
                    hit_alien.y,
                    hit_alien.color,
                    35
                )

                # --------------------------------------------
                # RAPID FIRE DROP
                # 12% chance when an alien dies
                # --------------------------------------------

                if random.random() < 0.12:

                    self.powerups.append(
                        RapidFirePowerUp(
                            hit_alien.x,
                            hit_alien.y
                        )
                    )

                if hit_alien in self.aliens:

                    self.aliens.remove(
                        hit_alien
                    )

                if bullet in self.player_bullets:

                    self.player_bullets.remove(
                        bullet
                    )

    # ========================================================
    # POWER-UPS
    # ========================================================

    def update_powerups(self, dt):

        for powerup in self.powerups[:]:

            powerup.update(dt)

            # Remove power-up if it leaves screen
            if powerup.y > HEIGHT + 50:

                self.powerups.remove(
                    powerup
                )

                continue

            # Player collects power-up
            if powerup.rect.colliderect(
                self.player.rect
            ):

                self.player.activate_rapid_fire()

                self.create_explosion(
                    powerup.x,
                    powerup.y,
                    YELLOW,
                    30
                )

                self.powerups.remove(
                    powerup
                )

    # ========================================================
    # ALIEN MOVEMENT
    # ========================================================

    def update_aliens(self, dt):

        if not self.aliens:
            return

        movement = (
            self.alien_speed
            * self.alien_direction
            * dt
        )

        left_edge = min(
            alien.rect.left
            for alien in self.aliens
        )

        right_edge = max(
            alien.rect.right
            for alien in self.aliens
        )

        if (
            right_edge + movement >= WIDTH - 20
            or left_edge + movement <= 20
        ):

            self.alien_direction *= -1

            for alien in self.aliens:
                alien.y += 25

        else:

            for alien in self.aliens:
                alien.x += movement

        for alien in self.aliens:

            if alien.rect.bottom >= self.player.rect.top:

                self.player.lives = 0
                self.game_over = True

                return

    # ========================================================
    # ENEMY SHOOTING
    # ========================================================

    def update_enemy_shooting(self, dt):

        if not self.aliens:
            return

        self.enemy_shoot_timer += dt

        if (
            self.enemy_shoot_timer
            >= self.enemy_shoot_delay
        ):

            self.enemy_shoot_timer -= (
                self.enemy_shoot_delay
            )

            if (
                len(self.enemy_bullets)
                >= self.max_enemy_bullets
            ):
                return

            valid_shooters = (
                self.get_bottom_aliens()
            )

            if not valid_shooters:
                return

            shooter = random.choice(
                valid_shooters
            )

            enemy_speed = min(
                360 + self.level * 18,
                600
            )

            self.enemy_bullets.append(
                Bullet(
                    shooter.x,
                    shooter.y + 25,
                    enemy_speed,
                    RED
                )
            )

    # ========================================================
    # ENEMY BULLETS
    # ========================================================

    def update_enemy_bullets(self, dt):

        for bullet in self.enemy_bullets[:]:

            bullet.update(dt)

            if bullet.y > HEIGHT + 50:

                self.enemy_bullets.remove(
                    bullet
                )

                continue

            if bullet.swept_rect.colliderect(
                self.player.rect
            ):

                damaged = (
                    self.player.take_damage()
                )

                if damaged:

                    self.create_explosion(
                        self.player.x,
                        self.player.y,
                        CYAN,
                        45
                    )

                    if bullet in self.enemy_bullets:

                        self.enemy_bullets.remove(
                            bullet
                        )

                    if self.player.lives <= 0:

                        self.game_over = True

    # ========================================================
    # PARTICLES
    # ========================================================

    def update_particles(self, dt):

        for particle in self.particles[:]:

            particle.update(dt)

            if particle.life <= 0:

                self.particles.remove(
                    particle
                )

    # ========================================================
    # NEXT LEVEL
    # ========================================================

    def update_level(self, dt):

        if self.aliens:
            return

        if self.level_transition_timer <= 0:

            self.level_transition_timer = 1.0

            self.player_bullets.clear()
            self.enemy_bullets.clear()

        self.level_transition_timer -= dt

        if self.level_transition_timer <= 0:

            completed_level = self.level

            self.level += 1

            if (
                completed_level % 3 == 0
                and self.player.lives < 5
            ):

                self.player.lives += 1

            self.create_level()

    # ========================================================
    # UPDATE GAME
    # ========================================================

    def update(self, keys, dt):

        for star in self.stars:
            star.update(dt)

        self.update_particles(dt)

        if self.game_over:
            return

        if self.paused:
            return

        self.player.update(
            keys,
            dt
        )

        self.update_powerups(dt)

        if keys[pygame.K_SPACE]:

            new_bullets = (
                self.player.shoot()
            )

            self.player_bullets.extend(
                new_bullets
            )

        self.update_player_bullets(dt)

        self.update_aliens(dt)

        if self.game_over:
            return

        self.update_enemy_shooting(dt)

        self.update_enemy_bullets(dt)

        self.update_level(dt)

    # ========================================================
    # BACKGROUND
    # ========================================================

    def draw_background(self):

        SCREEN.fill(BLACK)

        for star in self.stars:
            star.draw()

    # ========================================================
    # HUD
    # ========================================================

    def draw_hud(self):

        score_surface = FONT_MEDIUM.render(
            f"SCORE {self.score:06}",
            True,
            CYAN
        )

        level_surface = FONT_MEDIUM.render(
            f"LEVEL {self.level}",
            True,
            PURPLE
        )

        lives_surface = FONT_MEDIUM.render(
            f"LIVES {self.player.lives}",
            True,
            GREEN
        )

        SCREEN.blit(
            score_surface,
            (25, 20)
        )

        SCREEN.blit(
            level_surface,
            (
                int(
                    WIDTH / 2
                    - level_surface.get_width() / 2
                ),
                20
            )
        )

        SCREEN.blit(
            lives_surface,
            (
                WIDTH
                - lives_surface.get_width()
                - 25,
                20
            )
        )

        pygame.draw.line(
            SCREEN,
            CYAN,
            (20, 65),
            (WIDTH - 20, 65),
            2
        )

        # --------------------------------------------
        # RAPID FIRE HUD
        # --------------------------------------------

        if self.player.rapid_fire_timer > 0:

            rapid_surface = FONT_SMALL.render(
                f"SUPER RAPID FIRE: "
                f"{self.player.rapid_fire_timer:.1f}s",
                True,
                YELLOW
            )

            SCREEN.blit(
                rapid_surface,
                (
                    WIDTH // 2
                    - rapid_surface.get_width() // 2,
                    75
                )
            )

        controls = FONT_SMALL.render(
            "A/D or ARROWS: Move    SPACE: Fire    P: Pause",
            True,
            WHITE
        )

        SCREEN.blit(
            controls,
            (
                int(
                    WIDTH / 2
                    - controls.get_width() / 2
                ),
                HEIGHT - 28
            )
        )

    # ========================================================
    # PAUSE SCREEN
    # ========================================================

    def draw_pause(self):

        overlay = pygame.Surface(
            (WIDTH, HEIGHT),
            pygame.SRCALPHA
        )

        overlay.fill(
            (0, 0, 0, 150)
        )

        SCREEN.blit(
            overlay,
            (0, 0)
        )

        title = FONT_BIG.render(
            "PAUSED",
            True,
            CYAN
        )

        instruction = FONT_SMALL.render(
            "Press P to continue",
            True,
            WHITE
        )

        SCREEN.blit(
            title,
            title.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2 - 30
                )
            )
        )

        SCREEN.blit(
            instruction,
            instruction.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2 + 45
                )
            )
        )

    # ========================================================
    # GAME OVER
    # ========================================================

    def draw_game_over(self):

        overlay = pygame.Surface(
            (WIDTH, HEIGHT),
            pygame.SRCALPHA
        )

        overlay.fill(
            (0, 0, 0, 190)
        )

        SCREEN.blit(
            overlay,
            (0, 0)
        )

        title = FONT_BIG.render(
            "GAME OVER",
            True,
            RED
        )

        final_score = FONT_MEDIUM.render(
            f"FINAL SCORE: {self.score}",
            True,
            WHITE
        )

        restart = FONT_SMALL.render(
            "Press R to restart",
            True,
            CYAN
        )

        quit_text = FONT_SMALL.render(
            "Press ESC to quit",
            True,
            WHITE
        )

        SCREEN.blit(
            title,
            title.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2 - 90
                )
            )
        )

        SCREEN.blit(
            final_score,
            final_score.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2
                )
            )
        )

        SCREEN.blit(
            restart,
            restart.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2 + 60
                )
            )
        )

        SCREEN.blit(
            quit_text,
            quit_text.get_rect(
                center=(
                    WIDTH // 2,
                    HEIGHT // 2 + 95
                )
            )
        )

    # ========================================================
    # DRAW
    # ========================================================

    def draw(self):

        self.draw_background()

        for alien in self.aliens:
            alien.draw()

        for powerup in self.powerups:
            powerup.draw()

        for bullet in self.player_bullets:
            bullet.draw()

        for bullet in self.enemy_bullets:
            bullet.draw()

        for particle in self.particles:
            particle.draw()

        if not self.game_over:
            self.player.draw()

        self.draw_hud()

        if self.paused:
            self.draw_pause()

        if self.game_over:
            self.draw_game_over()


# ============================================================
# CREATE GAME
# ============================================================

game = Game()


# ============================================================
# MAIN LOOP
# ============================================================

running = True

while running:

    # Time since previous frame in seconds
    dt = CLOCK.tick(FPS) / 1000.0

    # Prevent giant movement jumps
    dt = min(
        dt,
        0.05
    )

    # ========================================================
    # EVENTS
    # ========================================================

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                running = False

            elif event.key == pygame.K_p:

                if not game.game_over:
                    game.paused = not game.paused

            elif event.key == pygame.K_r:

                if game.game_over:
                    game.reset()

    # ========================================================
    # INPUT
    # ========================================================

    keys = pygame.key.get_pressed()

    # ========================================================
    # UPDATE
    # ========================================================

    game.update(
        keys,
        dt
    )

    # ========================================================
    # DRAW
    # ========================================================

    game.draw()

    pygame.display.flip()


# ============================================================
# EXIT
# ============================================================

pygame.quit()
sys.exit()