from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import random
import math
from time import monotonic
from copy import deepcopy
from ursina.shaders.basic_lighting_shader import basic_lighting_shader

def rgb8(r, g, b):
    """Convert 0-255 color channels into Ursina's normalized color values."""
    return color.Color(r / 255, g / 255, b / 255, 1)

# ============================================================
# APP
# ============================================================

app = Ursina(development_mode=False)

# Soft directional shading and restrained highlights for the 3D models.
surface_shader = Shader(name='battlefield_surface', language=Shader.GLSL,
vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat3 p3d_NormalMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
out vec3 view_position;
out vec3 surface_normal;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    view_position = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    surface_normal = normalize(p3d_NormalMatrix * p3d_Normal);
}
''', fragment='''
#version 140
uniform vec4 p3d_ColorScale;
uniform float shine;
uniform float brightness;
in vec3 view_position;
in vec3 surface_normal;
out vec4 fragColor;
void main() {
    vec3 n = normalize(surface_normal);
    vec3 key = normalize(vec3(-.45, .8, .65));
    vec3 fill = normalize(vec3(.8, .25, .2));
    float diffuse = max(dot(n, key), 0.0);
    float fill_amount = max(dot(n, fill), 0.0);
    vec3 h = normalize(key + normalize(-view_position));
    float specular = pow(max(dot(n, h), 0.0), 42.0) * shine;
    vec3 lighting = vec3(.34, .38, .42) + diffuse * .66 + fill_amount * .13;
    fragColor = vec4((p3d_ColorScale.rgb * lighting + vec3(specular)) * brightness, p3d_ColorScale.a);
}
''', default_input={'shine': .10, 'brightness': 1.0}, continuous_input={'brightness': lambda: brightness_setting})

window.title = "ODDISH BATTLEFIELD"
window.borderless = False
window.fullscreen = False
window.exit_button.visible = False
window.fps_counter.enabled = True

window.color = rgb8(6, 9, 16)

mouse.locked = True

# ============================================================
# SETTINGS
# ============================================================

MAP_SIZE = 180
MAP_HALF = MAP_SIZE / 2

PLAYER_MAX_HEALTH = 100

WALK_SPEED = 6
SPRINT_SPEED = 11
AIM_WALK_SPEED = 3.5
NORMAL_FOV = 78
ZOOM_FOV = 24
CLIMB_SPEED = 4.5

MAG_SIZE = 30
MAX_RESERVE = 240

AMMO_PICKUP_AMOUNT = 60
AMMO_RESPAWN_SECONDS = 20
AMMO_PICKUP_POSITIONS = ((-8, 0, -30), (8, 0, -30),
                         (-10, 0, 0), (10, 0, 0),
                         (-8, 0, 30), (8, 0, 30))

SHOT_DELAY = .11
BULLET_SPEED_MULTIPLIER = 1.75
ENEMY_ATTACK_RANGE = 45
WEAPONS = {
    'rifle': dict(label='RIFLE', magazine=30, delay=.11, reload=1.3, damage=(30,42)),
    'sniper': dict(label='SNIPER', magazine=1, delay=1.1, reload=3.0, damage=(10000,10000)),
    'smg': dict(label='SMG', magazine=40, delay=.065, reload=1.6, damage=(18,25)),
}
current_weapon = 'rifle'
weapon_ammo = {key: spec['magazine'] for key,spec in WEAPONS.items()}

BOSS_EVERY = 5

# ============================================================
# GAME STATE
# ============================================================

player_health = 100

ammo = 30
reserve_ammo = 150

score = 0
kills = 0
headshots = 0
wave = 1

gravity_setting = 1.0
brightness_setting = 1.0
in_menu = True
selected_map = 'Neon Zone'
game_over = False
reloading = False
can_shoot = True
entry_shoot_unlock_at = 0.0
sprinting = False
aiming = False

wave_waiting = False
pending_spawns = 0
round_id = 0

enemies = []
allies = []
ALLY_FORMATION = ((-11, 0, 7), (11, 0, 7), (-8, 0, -10), (8, 0, -10))
ALLY_PATROL_CENTERS = ((-16, .17, -24), (16, .17, -24), (-16, .17, 24), (16, .17, 24))
pickups = []
spawn_obstacles = []
solid_bounds = []
solid_grid = {}

# ============================================================
# SIMPLE WORLD OBJECT
#
# NO CUSTOM SHADER
# ============================================================

def cube(
    position,
    scale,
    object_color,
    collider=None,
    parent=None
):

    return Entity(
        parent=scene if parent is None else parent,
        model="cube",
        position=position,
        scale=scale,
        color=object_color,
        collider=collider,
        shader=surface_shader
    )

def sphere(
    position,
    scale,
    object_color,
    collider=None,
    parent=None
):

    return Entity(
        parent=scene if parent is None else parent,
        model="sphere",
        position=position,
        scale=scale,
        color=object_color,
        collider=collider,
        shader=surface_shader
    )

# ============================================================
# BACKGROUND
#
# NO Sky()
# ============================================================

window.color = rgb8(
    5,
    8,
    15
)

# ============================================================
# FLOOR
# ============================================================

_world_before = set(scene.entities)
floor = cube(
    position=(0, -.4, 0),
    scale=(MAP_SIZE, .8, MAP_SIZE),
    object_color=rgb8(
        8,
        8,
        10
    ),
    collider="box"
)

# ============================================================
# BRIGHT BLUE GRID FLOOR
# ============================================================

for x in range(-90, 91, 6):

    cube(
        position=(x, .03, 0),
        scale=(.06, .035, MAP_SIZE),
        object_color=rgb8(
            20,
            110,
            230
        )
    )

for z in range(-90, 91, 6):

    cube(
        position=(0, .035, z),
        scale=(MAP_SIZE, .035, .06),
        object_color=rgb8(
            20,
            110,
            230
        )
    )

# ============================================================
# MAIN ROADS
# ============================================================

cube(
    position=(0, .05, 0),
    scale=(14, .05, MAP_SIZE),
    object_color=rgb8(
        8,
        8,
        10
    )
)

cube(
    position=(0, .055, 0),
    scale=(MAP_SIZE, .05, 14),
    object_color=rgb8(
        8,
        8,
        10
    )
)

# ============================================================
# YELLOW ROAD MARKERS
# ============================================================

for z in range(-84, 85, 8):

    cube(
        position=(0, .09, z),
        scale=(.15, .04, 3),
        object_color=color.yellow
    )

for x in range(-84, 85, 8):

    cube(
        position=(x, .095, 0),
        scale=(3, .04, .15),
        object_color=color.yellow
    )

# ============================================================
# OUTSIDE WALLS
# ============================================================

wall_color = rgb8(
    70,
    76,
    88
)

cube(
    (0, 4, 89),
    (178, 8, 2),
    wall_color,
    "box"
)

cube(
    (0, 4, -89),
    (178, 8, 2),
    wall_color,
    "box"
)

cube(
    (89, 4, 0),
    (2, 8, 178),
    wall_color,
    "box"
)

cube(
    (-89, 4, 0),
    (2, 8, 178),
    wall_color,
    "box"
)

# ============================================================
# NEON WALL LINES
# ============================================================

for x in range(-84, 85, 8):

    cube(
        (x, 5.8, 87.9),
        (4, .12, .08),
        color.azure
    )

    cube(
        (x, 5.8, -87.9),
        (4, .12, .08),
        color.azure
    )

for z in range(-84, 85, 8):

    cube(
        (87.9, 5.8, z),
        (.08, .12, 4),
        color.azure
    )

    cube(
        (-87.9, 5.8, z),
        (.08, .12, 4),
        color.azure
    )

# ============================================================
# TOWERS
# ============================================================

# Six accessible lookout towers and two elevated flank routes.
# The ladder controller uses world-space foot positions in these records.
ladders = []
tower_decks = []


def tower_railing(parent, x, z, length, deck_surface, axis='x'):
    """A low solid parapet plus open metal railing; all barriers collide."""
    steel = rgb8(85, 107, 124)
    panel = rgb8(48, 66, 81)
    horizontal = axis == 'x'
    def piece(y, height, thickness, tint):
        size = (length, height, thickness) if horizontal else (thickness, height, length)
        return cube((x, y, z), size, tint, 'box', parent)
    piece(deck_surface + .31, .62, .16, panel)
    piece(deck_surface + 1.12, .13, .17, steel)
    count = max(1, int(math.ceil(length / 1.8)))
    for i in range(count + 1):
        offset = -(length - .14) / 2 + (length - .14) * i / count
        px, pz = (x + offset, z) if horizontal else (x, z + offset)
        cube((px, deck_surface + .6, pz), (.14, 1.2, .14), steel, 'box', parent)


def make_tower(x, z, deck_surface=10, name='LOOKOUT', bridge_side=0):
    root = Entity(position=(x, 0, z))
    steel = rgb8(86, 104, 119)
    dark = rgb8(43, 58, 73)
    cyan = rgb8(62, 207, 244)
    yellow = rgb8(255, 195, 52)
    slab_thickness = .56
    leg_height = deck_surface - slab_thickness

    # Solid legs; the area beneath the platform remains a usable ground route.
    for lx in (-3.35, 3.35):
        for lz in (-3.35, 3.35):
            cube((lx, leg_height / 2, lz), (.5, leg_height, .5), steel, 'box', root)
            cube((lx, .17, lz), (.95, .34, .95), dark, 'box', root)
            spawn_obstacles.append((x + lx, z + lz, .475, .475))
    for y in (3.5, 6.5):
        for lx in (-3.35, 3.35):
            cube((lx, y, 0), (.23, .3, 6.7), steel, 'box', root)
        cube((0, y, 3.35), (6.7, .3, .23), steel, 'box', root)

    cube((0, deck_surface - slab_thickness / 2, 0),
         (8, slab_thickness, 8), rgb8(8, 8, 10), 'box', root)
    tower_decks.append((x, z, deck_surface))

    # Exactly two metres clear at the south edge for the ladder landing.
    for rx in (-2.5, 2.5):
        tower_railing(root, rx, -3.94, 3, deck_surface)
    tower_railing(root, 0, 3.94, 8, deck_surface)
    for side in (-1, 1):
        if side == bridge_side:
            for rz in (-2.6, 2.6):
                tower_railing(root, side * 3.94, rz, 2.8, deck_surface, 'z')
        else:
            tower_railing(root, side * 3.94, 0, 8, deck_surface, 'z')

    # The climb path is outside the slab, so no deck blocks the ascent.
    # Rails and rungs deliberately have no colliders; climbing is controlled.
    ladder_z = -4.65
    for lx in (-.68, .68):
        cube((lx, (deck_surface + 1.2) / 2, ladder_z),
             (.13, deck_surface + 1.2, .15), yellow, parent=root)
        cube((lx, deck_surface + .6, -4.1), (.13, .13, 1.1), yellow, parent=root)
    for i in range(int(deck_surface / .38) + 1):
        cube((0, .25 + i * .38, ladder_z), (1.4, .09, .14), cyan, parent=root)
    # Ground chevrons and a small lit sign make the approach easy to find.
    cube((0, .085, -5.8), (2, .06, 1.1), rgb8(127, 103, 45), parent=root)
    for gx in (-.65, .65):
        cube((gx, .125, -5.8), (.1, .025, .78), yellow, parent=root)
    cube((0, deck_surface - .48, -4.02), (2.3, .55, .08), dark, parent=root)
    Text(parent=root, text=name, position=(0, deck_surface - .46, -4.08),
         origin=(0, 0), scale=1.6, color=cyan, double_sided=True)
    for lx in (-3.75, 3.75):
        cube((lx, deck_surface + 1.3, 3.8), (.2, .2, .2), cyan, parent=root)
    ladders.append(dict(
        name=name,
        bottom=Vec3(x, .05, z - 4.65),
        top=Vec3(x, deck_surface, z - 4.65),
        exit_top=Vec3(x, deck_surface + .05, z - 2.5),
        exit_bottom=Vec3(x, .05, z - 5.8),
    ))
    return root


tower_locations = [
    (-20, -28, 10, 'WEST SOUTH', -1),
    (20, -28, 10, 'EAST SOUTH', 1),
    (-20, 28, 10, 'WEST NORTH', -1),
    (20, 28, 10, 'EAST NORTH', 1),
    (-65, 0, 14, 'WEST HIGH', 0),
    (65, 0, 14, 'EAST HIGH', 0),
]
for tx, tz, th, tower_name, bridge_side in tower_locations:
    make_tower(tx, tz, th, tower_name, bridge_side)


def make_flank_bridge(side):
    """Outboard catwalk with side entries, leaving both ladders unobstructed."""
    height = 10
    bx = side * 26
    root = Entity()
    steel = rgb8(85, 111, 129)
    # Walking surface spans z=-29.2..29.2. Nothing crosses the center lane.
    cube((bx, height - .18, 0), (2.4, .36, 58.4), rgb8(8,8,10), 'box', root)
    # Outer railing is continuous; inner rail stops at each tower connector.
    tower_railing(root, bx + side * 1.2, 0, 58.4, height, 'z')
    tower_railing(root, bx - side * 1.2, 0, 53.6, height, 'z')
    for z in (-29.2, 29.2):
        tower_railing(root, bx, z, 2.4, height)
    for z in (-28, 28):
        # Connector from tower edge x=24 to catwalk inner edge x=24.8.
        cube((side * 24.4, height - .18, z), (1.0, .36, 2.4), rgb8(8,8,10), 'box', root)
        for rz in (z - 1.2, z + 1.2):
            tower_railing(root, side * 24.4, rz, .8, height)
    for z in (-14, 0, 14):
        cube((bx, (height - .36) / 2, z), (.38, height - .36, .38), steel, 'box', root)
        cube((bx, .15, z), (.8, .3, .8), rgb8(46, 63, 77), 'box', root)
        spawn_obstacles.append((bx, z, .4, .4))
    # Deck stripes remain thin, non-colliding decorative paint.
    for z in range(-26, 27, 4):
        cube((bx, height + .015, z), (.12, .025, 1.2), rgb8(55, 188, 232), parent=root)


for side in (-1, 1):
    make_flank_bridge(side)


def add_flank_cover():
    """Call once after the original buildings/crates to add open combat alleys."""
    for side in (-1, 1):
        # Shipping-container rows sit in the gaps between the existing blocks.
        for z in (-68, -39, 39, 68):
            x = side * 47
            width, depth = 10, 3.4
            tint = rgb8(41, 106, 126) if z < 0 else rgb8(95, 112, 75)
            container = cube((x, 1.9, z), (width, 3.8, depth), tint, 'box')
            spawn_obstacles.append((x, z, width / 2, depth / 2))
            for rib in (-.4, -.3, -.2, -.1, 0, .1, .2, .3, .4):
                cube((rib, 0, -.508), (.014, .93, .02), rgb8(111, 146, 148), parent=container)
            cube((0, .51, 0), (1.02, .025, 1.03), rgb8(69, 88, 103), parent=container)
        # Low barricades leave several routes around the two tall lookouts.
        for x, z in ((74, -18), (74, 18), (48, -3), (48, 3)):
            x *= side
            barricade = cube((x, .7, z), (5, 1.4, .7), rgb8(118, 123, 128), 'box')
            spawn_obstacles.append((x, z, 2.5, .35))
            for stripe in (-.34, 0, .34):
                cube((stripe, .08, -.51), (.12, .65, .03), rgb8(244, 184, 59), parent=barricade)


# ============================================================
# BUILDINGS
# ============================================================

# Buildings form clear blocks around an open north-south playing field.
random.seed(20)
for x in (-58, -34, 34, 58):
    for z in (-52, -26, 26, 52):
        width = 7 if abs(x) == 34 else 9
        depth = 9
        height = 5 + ((abs(x) + abs(z)) % 4)
        building = cube((x, height / 2, z), (width, height, depth),
                        rgb8(78, 93, 105), 'box')
        spawn_obstacles.append((x, z, width / 2, depth / 2))
        cube((0, .20, -.506), (.84, .035, .02), rgb8(48, 171, 200), parent=building)
        cube((0, -.12, -.506), (.84, .035, .02), rgb8(48, 171, 200), parent=building)
        cube((0, .51, 0), (1.05, .055, 1.05), rgb8(47, 61, 73), parent=building)

# Cover sits along the sides; the center remains clear for the enemy formation.
for x, z in [(side * x, z) for side in (-1, 1) for x, z in
             ((23, -46), (23, -18), (23, 18), (23, 46), (46, -10), (46, 10))]:
    spawn_obstacles.append((x, z, 1.25, 1.25))
    crate = cube((x, 1.25, z), (2.5, 2.5, 2.5), rgb8(116, 94, 66), 'box')
    cube((0, 0, -.505), (.92, .10, .025), rgb8(171, 142, 87), parent=crate)
    cube((0, 0, -.512), (.10, .92, .025), rgb8(171, 142, 87), parent=crate)

add_flank_cover()

# Field edges, center line, and opposite starting zones.
for x in (-21, 21):
    cube((x, .085, 0), (.09, .025, 132), rgb8(120, 151, 155))
cube((0, .09, 0), (42, .025, .11), rgb8(120, 151, 155))
for z, tint in ((-38, rgb8(62, 173, 205)), (38, rgb8(111, 182, 112))):
    cube((0, .09, z), (38, .025, .18), tint)

# ============================================================
# PLAYER
# ============================================================

neon_entities = [e for e in scene.entities if e not in _world_before]
neon_root = Entity()
for e in neon_entities:
    if e.parent == scene:
        e.parent = neon_root
map_data = {'Neon Zone': (neon_root, neon_entities, list(ladders), list(spawn_obstacles))}

class BattlefieldController(FirstPersonController):
    """Keep normal walking physics separate from explicit ladder movement."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.active_ladder = None
        self.ladder_lockout = 0
        self.ladder_hint = ''
        self.base_mouse_sensitivity = Vec2(self.mouse_sensitivity)

    def reset_climbing(self):
        animator = getattr(self, 'y_animator', None)
        if animator is not None:
            animator.pause()
        self.active_ladder = None
        self.ladder_lockout = .35
        self.ladder_hint = ''
        self.gravity = gravity_setting
        self.jump_height = 1.8 / gravity_setting
        self.air_time = 0
        self.jumping = False
        self.grounded = False

    def mount_ladder(self, ladder, from_top=False):
        self.reset_climbing()
        self.active_ladder = ladder
        self.gravity = 0
        self.rotation_y = 0
        climb_y = ladder['top'].y if from_top else clamp(self.y, ladder['bottom'].y, ladder['top'].y)
        self.position = Vec3(ladder['bottom'].x, climb_y, ladder['bottom'].z)

    def leave_ladder(self, destination):
        self.reset_climbing()
        self.position = Vec3(destination)

    def jump(self):
        if game_over or self.active_ladder is not None or not self.grounded:
            return
        # Keep the animated jump below ceilings, including at low gravity.
        requested_height=self.jump_height
        ceiling=raycast(self.position+Vec3(0,self.height-.05,0),Vec3(0,1,0),
                        distance=requested_height+.15,traverse_target=map_data[selected_map][0])
        if ceiling.hit:
            self.jump_height=min(requested_height,max(0,ceiling.distance-.12))
        if self.jump_height>.05:
            super().jump()
        self.jump_height=requested_height

    def touching_ladder(self):
        for ladder in ladders:
            shaft = ladder['bottom']
            # Player half-width plus rung depth: actual contact, not the landing.
            if (abs(self.x - shaft.x) <= 1.0
                    and abs(self.z - shaft.z) <= .60
                    and shaft.y - .2 <= self.y <= ladder['top'].y + .2):
                return ladder
        return None

    def input(self, key):
        if self.active_ladder is not None:
            if key == 'space':
                ladder = self.active_ladder
                if self.y >= ladder['top'].y - .15:
                    destination = ladder['exit_top']
                elif self.y <= ladder['bottom'].y + .15:
                    destination = ladder['exit_bottom']
                else:
                    direction = (
                        ladder['exit_bottom'] - ladder['bottom']
                    )
                    direction.y = 0
                    direction = direction.normalized()
                    destination = self.position + direction * .85

                self.leave_ladder(destination)
            return

        if key == 'space' and self.ladder_lockout == 0:
            ladder = self.touching_ladder()
            if ladder is not None:
                self.mount_ladder(ladder)
                return

        super().input(key)

    def recover_floor_overlap(self):
        # Resolve a body intersecting a thin floor slab, without filling ladder holes.
        for low,high in nearby_solids(self.position):
            if (high.y-low.y<=.85 and high.x-low.x>1 and high.z-low.z>1
                    and low.x<self.x<high.x and low.z<self.z<high.z
                    and low.y+.06<self.y+self.height and self.y<high.y
                    and high.y-self.y<self.height):
                self.y=high.y+.015
                self.air_time=0
                self.grounded=True

    def update(self):
        if game_over:
            return
        dt = min(time.dt, .05)
        self.ladder_lockout = max(0, self.ladder_lockout - dt)
        if self.active_ladder is None:
            self.ladder_hint = ('LADDER: SPACE TO GRAB' if self.touching_ladder()
                                and self.ladder_lockout == 0 else '')

        if self.active_ladder is None:
            self.recover_floor_overlap()
            # Small physics steps prevent long/slow frames from skipping thin floors.
            frame_dt=time.dt
            steps=max(1,math.ceil(min(frame_dt,.15)/.02))
            frame_mouse_velocity=Vec3(mouse.velocity)
            try:
                mouse.velocity=frame_mouse_velocity/steps
                time.dt=min(frame_dt,.15)/steps
                for _ in range(steps):
                    old_y=self.y
                    super().update()
                    if self.y<old_y:
                        hit=raycast(Vec3(self.x,old_y+.05,self.z),Vec3(0,-1,0),
                                    distance=old_y-self.y+.05,traverse_target=self.traverse_target)
                        if hit.hit and hit.world_normal.y>.7:
                            self.y=hit.world_point.y
                            self.air_time=0
                            self.grounded=True
                    self.recover_floor_overlap()
            finally:
                time.dt=frame_dt
                mouse.velocity=frame_mouse_velocity
            return

        # Keep mouse look available while W/S only moves vertically.
        self.rotation_y += mouse.velocity[0] * self.mouse_sensitivity[1]
        self.camera_pivot.rotation_x = clamp(
            self.camera_pivot.rotation_x - mouse.velocity[1] * self.mouse_sensitivity[0], -90, 90)
        ladder = self.active_ladder
        self.ladder_hint = 'LADDER: W UP  /  S DOWN  /  SPACE STEP OFF'
        movement = held_keys['w'] - held_keys['s']
        next_y = self.y + movement * CLIMB_SPEED * dt
        # Transfer between adjacent sections of the same shaft without dismounting.
        for _ in range(len(ladders)):
            going_up = movement > 0 and next_y > ladder['top'].y
            going_down = movement < 0 and next_y < ladder['bottom'].y
            if not (going_up or going_down):
                break
            neighbor = next((other for other in ladders
                if other is not ladder
                and distance_xz(other['bottom'], ladder['bottom']) < .1
                and ((going_up and abs(other['bottom'].y - ladder['top'].y) < .25
                      and other['top'].y > ladder['top'].y)
                     or (going_down and abs(other['top'].y - ladder['bottom'].y) < .25
                         and other['bottom'].y < ladder['bottom'].y))), None)
            if neighbor is None:
                break
            ladder = neighbor
            self.active_ladder = ladder
        self.y = clamp(next_y, ladder['bottom'].y, ladder['top'].y)
        self.air_time = 0


player = BattlefieldController(
    position=(0, .05, -38),
    speed=WALK_SPEED,
    gravity=1,
    jump_height=1.8
)

player.cursor.enabled = False
player.collider = BoxCollider(player, center=Vec3(0, 1, 0), size=Vec3(1, 2, 1))

# ============================================================
# BIG CENTER CROSSHAIR
# ============================================================

hip_crosshair = Entity(parent=camera.ui)

# middle dot

Entity(
    parent=hip_crosshair,
    model="quad",
    position=(0, 0),
    scale=(.006, .006),
    color=color.white
)

# vertical top

Entity(
    parent=hip_crosshair,
    model="quad",
    position=(0, .022),
    scale=(.0035, .025),
    color=color.white
)

# vertical bottom

Entity(
    parent=hip_crosshair,
    model="quad",
    position=(0, -.022),
    scale=(.0035, .025),
    color=color.white
)

# horizontal left

Entity(
    parent=hip_crosshair,
    model="quad",
    position=(-.022, 0),
    scale=(.025, .0035),
    color=color.white
)

# horizontal right

Entity(
    parent=hip_crosshair,
    model="quad",
    position=(.022, 0),
    scale=(.025, .0035),
    color=color.white
)

# Camera-space 3D rifle. Every visible part is geometry; none intercept shots.
def barrel_mesh(segments=16):
    vertices, normals, triangles = [], [], []
    for z in (-.5, .5):
        for i in range(segments):
            a = i * math.tau / segments
            vertices.append((math.cos(a) * .5, math.sin(a) * .5, z))
            normals.append((math.cos(a), math.sin(a), 0))
    for i in range(segments):
        n = (i + 1) % segments
        triangles.extend(((i, segments + i, n), (n, segments + i, segments + n)))
    for z, normal in ((-.5, (0, 0, -1)), (.5, (0, 0, 1))):
        center = len(vertices)
        vertices.append((0, 0, z))
        normals.append(normal)
        for i in range(segments):
            a = i * math.tau / segments
            vertices.append((math.cos(a) * .5, math.sin(a) * .5, z))
            normals.append(normal)
        for i in range(segments):
            a, b = center + 1 + i, center + 1 + (i + 1) % segments
            triangles.append((center, a, b) if z < 0 else (center, b, a))
    return Mesh(vertices=vertices, triangles=triangles, normals=normals, static=True)

def rifle_bevel_mesh():
    section = ((-.5, -.35), (-.35, -.5), (.35, -.5), (.5, -.35),
               (.5, .35), (.35, .5), (-.35, .5), (-.5, .35))
    vertices, normals, triangles = [], [], []
    for i in range(8):
        a, b = section[i], section[(i + 1) % 8]
        normal = Vec3(b[1] - a[1], a[0] - b[0], 0).normalized()
        start = len(vertices)
        vertices.extend(((a[0], a[1], -.5), (a[0], a[1], .5),
                         (b[0], b[1], -.5), (b[0], b[1], .5)))
        normals.extend([normal] * 4)
        triangles.extend(((start, start + 1, start + 2), (start + 2, start + 1, start + 3)))
    for z in (-.5, .5):
        start = len(vertices)
        vertices.append((0, 0, z))
        vertices.extend((x, y, z) for x, y in section)
        normals.extend([(0, 0, -1 if z < 0 else 1)] * 9)
        for i in range(8):
            a, b = start + 1 + i, start + 1 + (i + 1) % 8
            triangles.append((start, a, b) if z < 0 else (start, b, a))
    return Mesh(vertices=vertices, normals=normals, triangles=triangles)

class RifleView(Entity):
    def __init__(self):
        super().__init__(parent=camera, position=(.38, -.25, 1.02))
        self.rest_position = Vec3(self.position)
        self.look_at(camera.world_position + camera.forward * 30)
        self.rest_rotation = Vec3(self.rotation)
        self.kick = 0
        self.reload_blend = 0
        self.bob_time = 0
        metal = rgb8(42, 135, 245)
        dark = rgb8(20, 69, 155)
        grip = rgb8(21, 43, 91)
        accent = rgb8(80, 210, 255)
        glove = rgb8(76, 80, 61)
        sleeve = rgb8(54, 66, 49)
        cylinder = barrel_mesh()
        bevel = rifle_bevel_mesh()

        def part(position, scale, tint, model='cube', rotation=(0, 0, 0)):
            if model == 'cube':
                model = bevel
            item = Entity(parent=self, model=deepcopy(model) if isinstance(model, Mesh) else model,
                          position=position, scale=scale, rotation=rotation, color=tint,
                          shader=surface_shader, double_sided=True)
            item.set_shader_input('shine', .32 if tint in (metal, dark) else .07)
            return item

        # Receiver and stock, with the barrel extending along local positive Z.
        part((0, .015, .07), (.155, .17, .38), metal)
        part((0, -.02, -.22), (.12, .15, .22), dark)
        part((0, -.035, -.345), (.15, .21, .045), grip)
        part((0, .045, .45), (.135, .135, .42), dark)
        part((0, .045, .78), (.046, .046, .27), metal, cylinder)
        part((0, .045, .955), (.065, .065, .085), dark, cylinder)
        part((0, .045, .999), (.037, .037, .003), rgb8(8, 12, 16), cylinder)

        # Handguard ribs and thin rails give the silhouette visible depth.
        for z in (.29, .35, .41, .47, .53, .59):
            part((0, .115, z), (.15, .021, .019), metal)
            part((.069, .035, z), (.012, .05, .033), metal)
            part((-.069, .035, z), (.012, .05, .033), metal)
        part((.079, .04, .10), (.008, .022, .14), accent)
        part((.081, .025, -.015), (.009, .048, .064), dark)
        part((.095, .04, .04), (.045, .025, .028), metal)

        # Magazine, grip, and open trigger guard.
        part((0, -.175, .17), (.105, .25, .13), dark, rotation=(-10, 0, 0))
        part((0, -.30, .19), (.12, .028, .15), metal)
        for z in (.125, .18, .235):
            part((.054, -.20, z), (.010, .16, .012), metal, rotation=(-10, 0, 0))
        part((0, -.17, -.085), (.078, .19, .08), grip, rotation=(-15, 0, 0))
        part((0, -.125, .028), (.06, .018, .13), dark)
        part((0, -.092, .094), (.06, .07, .018), dark)

        # Open rear sight and front post preserve the forward view.
        part((0, .116, -.015), (.13, .025, .06), dark)
        part((-.051, .154, -.015), (.024, .065, .038), metal)
        part((.051, .154, -.015), (.024, .065, .038), metal)
        part((0, .188, -.015), (.126, .02, .038), metal)
        part((0, .122, .72), (.018, .11, .02), dark)
        part((0, .18, .72), (.012, .012, .012), accent, 'sphere')

        # Two gloved hands wrap the pistol grip and support the fore-end.
        def arm(start, end, width, tint):
            start, end = Vec3(*start), Vec3(*end)
            limb = part((start + end) / 2, (width, width, (end - start).length()), tint, 'sphere')
            endpoint = Entity(parent=self, position=end)
            limb.look_at(endpoint.world_position)
            destroy(endpoint)
            return limb

        arm((.34, -.49, -.31), (.075, -.23, -.08), .16, sleeve)
        part((.080, -.16, -.055), (.13, .16, .14), glove, 'sphere', (-15, 0, 0))
        arm((-.34, -.50, -.14), (-.045, -.105, .43), .145, sleeve)
        part((-.018, -.07, .43), (.19, .12, .15), glove, 'sphere')
        for z in (.375, .414, .453, .492):
            part((.065, -.022, z), (.052, .067, .031), glove, 'sphere')
        for y in (-.16, -.196, -.232):
            part((-.013, y, -.033), (.10, .029, .045), glove, 'sphere')
        part((.069, -.103, .023), (.048, .035, .12), glove, 'sphere')

        self.muzzle = Entity(parent=self, position=(0, .045, 1.015))
        self.flash = Entity(parent=self.muzzle, model='sphere', scale=(.11, .11, .24),
                            position=(0, 0, .09), color=color.yellow, enabled=False)
        Entity(parent=self.flash, model='sphere', scale=(.48, .48, 1.2),
               color=color.white)

    def fire(self):
        self.kick = min(self.kick + 1, 1.6)
        self.flash.enabled = True
        invoke(setattr, self.flash, 'enabled', False, delay=.045)

    def reset_pose(self):
        self.kick = 0
        self.reload_blend = 0
        self.position = Vec3(self.rest_position)
        self.rotation = Vec3(self.rest_rotation)
        self.flash.enabled = False

    def tick(self, dt, moving, is_sprinting, is_reloading):
        dt = min(dt, .05)
        self.kick = lerp(self.kick, 0, min(1, dt * 15))
        self.reload_blend = lerp(self.reload_blend, 1 if is_reloading else 0, min(1, dt * 9))
        self.bob_time += dt * (12 if is_sprinting else 8)
        bob = Vec3(math.sin(self.bob_time) * .008, abs(math.cos(self.bob_time)) * .009, 0) * moving
        self.position = self.rest_position + bob + Vec3(.04 * self.reload_blend,
                            -.20 * self.reload_blend, -.06 * self.kick)
        self.rotation = self.rest_rotation + Vec3(-3.08 * self.kick,
                            -12 * self.reload_blend, -28 * self.reload_blend)

camera.clip_plane_near = .04
class AlternateWeaponView(RifleView):
    """Distinct full 3D silhouettes, sharing the rifle's recoil and reload motion."""
    def __init__(self, kind):
        Entity.__init__(self, parent=camera, position=(.36,-.28,.98))
        self.rest_position = Vec3(self.position)
        self.look_at(camera.world_position + camera.forward*30)
        self.rest_rotation = Vec3(self.rotation)
        self.kick = self.reload_blend = self.bob_time = 0
        blue, navy = rgb8(48,131,222), rgb8(23,57,102)
        steel, black = rgb8(91,112,133), rgb8(20,29,39)
        glove = rgb8(76,80,61)
        cylinder, bevel = barrel_mesh(), rifle_bevel_mesh()
        def part(pos, size, tint, round=False, rotation=(0,0,0)):
            return Entity(parent=self, model=deepcopy(cylinder if round else bevel),
                          position=pos, scale=size, color=tint, rotation=rotation,
                          shader=surface_shader, double_sided=True)
        if kind == 'sniper':
            # Long precision barrel, muzzle brake, broad cheek rest and scope.
            part((0,.01,.16),(.15,.16,.66),blue)
            part((0,-.03,-.34),(.13,.20,.36),navy)
            part((0,.065,-.36),(.15,.075,.24),black)
            part((0,-.05,-.54),(.16,.26,.045),black)
            part((0,.035,.78),(.045,.045,.65),steel,True)
            part((0,.035,1.19),(.07,.07,.18),navy,True)
            part((0,.035,1.285),(.039,.039,.004),black,True)
            for z in (1.13,1.18,1.23):
                part((.036,.035,z),(.006,.035,.019),black)
            part((0,-.13,.18),(.095,.17,.14),navy)
            part((0,-.15,-.12),(.082,.22,.095),black,rotation=(-18,0,0))
            for z in (-.02,.28):
                part((0,.16,z),(.07,.13,.045),steel)
            part((0,.235,.10),(.12,.12,.56),black,True)
            part((0,.235,-.23),(.17,.17,.15),navy,True)
            part((0,.235,.45),(.19,.19,.18),navy,True)
            part((0,.235,-.308),(.135,.135,.005),rgb8(66,177,198),True)
            part((0,.235,.545),(.155,.155,.005),rgb8(40,115,152),True)
            part((0,.32,.10),(.065,.08,.065),steel,True,rotation=(90,0,0))
            part((.105,.055,-.02),(.15,.027,.027),steel)
            part((.18,.025,-.02),(.047,.09,.045),black)
            for x,angle in ((-.09,-18),(.09,18)):
                part((x,-.14,.52),(.028,.25,.032),steel,rotation=(0,0,angle))
            muzzle_z=1.31
        else:
            # Short SMG: compact receiver, folding stock, extended magazine.
            part((0,.025,.10),(.16,.19,.34),blue)
            part((0,-.01,-.17),(.055,.055,.25),steel)
            part((0,-.045,-.31),(.12,.23,.04),navy)
            part((0,.035,.38),(.13,.13,.25),navy)
            part((0,.035,.56),(.052,.052,.13),steel,True)
            part((0,.035,.64),(.068,.068,.05),black,True)
            part((0,.035,.667),(.04,.04,.004),black,True)
            part((0,-.23,.12),(.09,.35,.11),navy,rotation=(-8,0,0))
            part((0,-.15,-.09),(.085,.2,.09),black,rotation=(-15,0,0))
            for z in (.28,.33,.38,.43):
                part((0,.11,z),(.15,.018,.022),blue)
            for x in (-.046,.046):
                part((x,.165,.02),(.018,.1,.04),navy)
            part((0,.215,.02),(.11,.018,.04),blue)
            part((0,.11,.51),(.014,.08,.02),steel)
            muzzle_z=.69
        # Two hands and forearms keep the weapon visibly held in first person.
        for pos,size in (((.065,-.17,-.09),(.14,.17,.16)),((-.04,-.09,.34),(.18,.13,.18))):
            Entity(parent=self,model='sphere',position=pos,scale=size,color=glove,shader=surface_shader)
        for pos,rotation in (((.20,-.35,-.20),(25,0,-25)),((-.20,-.33,.15),(-25,0,28))):
            part(pos,(.14,.39,.15),rgb8(54,66,49),rotation=rotation)
        self.muzzle=Entity(parent=self,position=(0,.035,muzzle_z))
        self.flash=Entity(parent=self.muzzle,model='sphere',scale=(.11,.11,.24),z=.09,
                          color=color.yellow,enabled=False)
        Entity(parent=self.flash,model='sphere',scale=(.48,.48,1.2),color=color.white)


weapon_views = {'rifle': RifleView(), 'sniper': AlternateWeaponView('sniper'), 'smg': AlternateWeaponView('smg')}
weapon_root = weapon_views[current_weapon]
for key, view in weapon_views.items():
    view.enabled = key == current_weapon
muzzle_flash = weapon_root.flash

def scope_ring(inner_radius, outer_radius, segments=96):
    vertices, triangles = [], []
    for i in range(segments):
        angle = math.tau * i / segments
        for radius in (inner_radius, outer_radius):
            vertices.append((math.cos(angle) * radius, math.sin(angle) * radius, 0))
    for i in range(segments):
        a, b = i * 2, ((i + 1) % segments) * 2
        triangles.extend(((a, a + 1, b), (b, a + 1, b + 1)))
    return Mesh(vertices=vertices, triangles=triangles)


# Scope graphics are behind the HUD so health and ammunition stay readable.
scope_overlay = Entity(parent=camera.ui, z=.10, enabled=False)
Entity(parent=scope_overlay, model=scope_ring(.43, 5), double_sided=True,
       color=color.Color(.015, .025, .035, .96))
Entity(parent=scope_overlay, model=scope_ring(.423, .430), double_sided=True,
       color=rgb8(100, 145, 180), z=-.002)
for side in (-1, 1):
    Entity(parent=scope_overlay, model='quad', position=(side * .19, 0, -.005),
           scale=(.34, .0018), color=color.white)
    Entity(parent=scope_overlay, model='quad', position=(0, side * .19, -.005),
           scale=(.0018, .34), color=color.white)
    for step in (.08, .16, .24):
        Entity(parent=scope_overlay, model='quad', position=(side * step, 0, -.005),
               scale=(.0018, .014), color=color.white)
        Entity(parent=scope_overlay, model='quad', position=(0, side * step, -.005),
               scale=(.014, .0018), color=color.white)
Entity(parent=scope_overlay, model='quad', scale=.0032, z=-.006, color=color.red)
Text(parent=scope_overlay, text='ZOOM  |  HOLD SHIFT', origin=(0, 0),
     position=(0, -.385, -.006), scale=.58, color=rgb8(164, 204, 233))


def reset_aim():
    global aiming, sprinting
    aiming = False
    sprinting = False
    camera.fov = NORMAL_FOV
    scope_overlay.enabled = False
    hip_crosshair.enabled = True
    weapon_root.enabled = True
    player.mouse_sensitivity = Vec2(player.base_mouse_sensitivity)


def update_aim():
    global aiming, sprinting
    aiming = bool(held_keys['shift']) and not reloading and not game_over
    sprinting = bool(held_keys['control']) and bool(held_keys['w']) and not aiming
    target_fov = ZOOM_FOV if aiming else (84 if sprinting else NORMAL_FOV)
    camera.fov = lerp(camera.fov, target_fov, min(1, time.dt * 12))
    player.mouse_sensitivity = player.base_mouse_sensitivity * (.32 if aiming else 1)
    player.speed = AIM_WALK_SPEED if aiming else (SPRINT_SPEED if sprinting else WALK_SPEED)
    scope_overlay.enabled = aiming
    hip_crosshair.enabled = not aiming
    weapon_root.enabled = not aiming


# ============================================================
# HUD
# ============================================================

# HUD anchors and text adapt to wide, square, or narrow windows.
score_text = Text(text='SCORE 0', origin=(-.5, .5), color=color.white)
wave_text = Text(text='WAVE 1', origin=(0, .5), color=color.white)
enemy_text = Text(text='ENEMIES LEFT: 0', origin=(0, .5), color=color.lime)
kills_text = Text(text='KILLS 0', origin=(.5, .5), color=color.white)
headshot_text = Text(text='HEADSHOTS 0', origin=(.5, .5), color=color.white)
ally_panel = Entity(parent=camera.ui, model='quad', color=rgb8(18, 44, 56), z=.02)
ally_text = Text(text='ALLIES LEFT: 4', origin=(.5, .5), color=rgb8(116, 232, 255))
ally_segments = [Entity(parent=camera.ui, model='quad', color=rgb8(66, 215, 239), z=-.01) for _ in range(4)]
health_text = Text(text='HP 100', origin=(-.5, -.5), color=color.white)
ammo_text = Text(text='30 / 150', origin=(.5, -.5), color=color.white)
status_text = Text(text='', origin=(0, 0), position=(0, -.31), color=color.yellow)
controls_text = Text(text='WASD MOVE  |  SHIFT ZOOM  |  CTRL SPRINT  |  MOUSE FIRE\nLADDER W / S  |  SPACE JUMP  |  R RELOAD  |  1 RIFLE / 2 SNIPER / 3 SMG', origin=(0, 0),
                     position=(0, -.455), color=rgb8(165, 186, 198))
ladder_hint_text = Text(text='', origin=(0, 0), position=(0, -.26), color=rgb8(120, 224, 255))

hp_background = Entity(parent=camera.ui, model='quad', color=rgb8(25, 37, 43))
hp_bar = Entity(parent=camera.ui, model='quad', origin=(-.5, 0), color=color.lime)
hit_marker = Text(text='X', origin=(0, 0), scale=1.2, color=color.white, enabled=False)

# An unscaled overlay root keeps the text independent of the panel's size.
game_over_text = Entity(parent=camera.ui, z=-.3, enabled=False)
game_over_backdrop = Entity(parent=game_over_text, model='quad',
                           color=color.Color(.01, .025, .04, .88))
game_over_panel = Entity(parent=game_over_text, model='quad', z=-.01,
                        color=rgb8(19, 33, 43))
game_over_accent = Entity(parent=game_over_text, model='quad', y=.185, z=-.02,
                         color=rgb8(98, 204, 182))
game_over_title = Text(parent=game_over_text, text='ODDISH DOWN', origin=(0, 0),
                      position=(0, .09, -.03), color=rgb8(255, 127, 135))
game_over_summary = Text(parent=game_over_text, text='', origin=(0, 0),
                        position=(0, -.015, -.03), color=color.white)
game_over_restart = Text(parent=game_over_text, text='PRESS ENTER TO RESTART',
                        origin=(0, 0), position=(0, -.115, -.03), color=rgb8(122, 229, 209))

def fit_ui_text(label, width, desired_scale):
    label.scale = min(desired_scale, width / max(label.width, .001))

def layout_hud():
    aspect = camera.aspect_ratio
    half = aspect / 2
    left, right = -half + .045, half - .045
    side_width = max(.12, aspect * .28)
    score_text.position = (left, .455)
    kills_text.position = (right, .455)
    headshot_text.position = (right, .405)
    ally_width = min(.28, side_width)
    ally_panel.position = (right-ally_width/2, .325, .02)
    ally_panel.scale = (ally_width+.024, .075, 1)
    ally_text.position = (right, .355)
    ally_count = sum(friend.health>0 for friend in allies)
    ally_text.text = f'ALLIES LEFT: {ally_count}'
    fit_ui_text(ally_text, ally_width, .82)
    for index, segment in enumerate(ally_segments):
        segment.position = (right-ally_width+(index+.5)*ally_width/4, .308, -.01)
        segment.scale = (ally_width/4-.008, .009, 1)
        segment.color = rgb8(66,215,239) if index<ally_count else rgb8(45,71,78)
    wave_text.position = (0, .455)
    enemy_text.position = (0, .407)
    health_text.position = (left, -.445)
    ammo_text.position = (right, -.445)
    bar_width = min(.28, aspect * .26)
    hp_background.position = (left + bar_width / 2, -.38)
    hp_background.scale = (bar_width, .025, 1)
    hp_bar.position = (left, -.38, -.01)
    hp_bar.scale = (max(.0001, bar_width * player_health / PLAYER_MAX_HEALTH), .017, 1)
    hp_bar.enabled = not in_menu and player_health > 0
    for label, wanted in ((score_text, 1.1), (kills_text, 1.0),
                          (headshot_text, .75), (health_text, 1.2), (ammo_text, 1.3)):
        fit_ui_text(label, side_width, wanted)
    fit_ui_text(wave_text, aspect * .27, 1.2)
    fit_ui_text(enemy_text, aspect * .32, .88)
    fit_ui_text(controls_text, aspect - .12, .58)
    fit_ui_text(status_text, aspect - .12, 1.0)
    fit_ui_text(ladder_hint_text, aspect - .12, .8)
    panel_width = min(.86, aspect - .10)
    game_over_backdrop.scale = (aspect, 1, 1)
    game_over_panel.scale = (panel_width, .40, 1)
    game_over_accent.scale = (panel_width * .86, .005, 1)
    fit_ui_text(game_over_title, panel_width * .86, 1.8)
    fit_ui_text(game_over_summary, panel_width * .84, .92)
    fit_ui_text(game_over_restart, panel_width * .84, 1.0)

layout_hud()

# ============================================================
# ODDISH ENEMY
# ============================================================

def _oddish_color(r, g, b):
    return color.Color(r / 255, g / 255, b / 255, 1)

def _oddish_leaf_mesh(length=1.18, width=.35, bend=.24):
    """Closed leaf with a tapered tip and a plump, curved cross section.

    The rings follow a bent center line. They are connected on every side,
    unlike a flat sprite/quad, so the leaf keeps its volume from any angle.
    Ursina uses clockwise front-face winding and negative-cross normals.
    """
    ring_steps = 8
    stations = (
        (0.00, .08), (.10, .40), (.26, .79), (.46, 1.00),
        (.66, .88), (.82, .57), (.94, .24),
    )
    vertices, uvs, triangles = [], [], []
    for t, profile in stations:
        center_z = bend * t * t
        half_width = width * profile
        half_depth = .065 * profile
        for j in range(ring_steps):
            angle = math.tau * j / ring_steps
            vertices.append((
                .16 * t * t + math.cos(angle) * half_width,
                t * length,
                center_z + math.sin(angle) * half_depth,
            ))
            uvs.append((j / ring_steps, t))

    for i in range(len(stations) - 1):
        for j in range(ring_steps):
            a = i * ring_steps + j
            b = i * ring_steps + (j + 1) % ring_steps
            c = a + ring_steps
            d = b + ring_steps
            triangles.extend(((a, b, c), (b, d, c)))

    bottom = len(vertices)
    vertices.append((0, 0, 0))
    uvs.append((.5, 0))
    tip = len(vertices)
    vertices.append((.16, length, bend))
    uvs.append((.5, 1))
    last_ring = (len(stations) - 1) * ring_steps
    for j in range(ring_steps):
        following = (j + 1) % ring_steps
        triangles.append((bottom, following, j))
        triangles.append((tip, last_ring + j, last_ring + following))

    # Calculate smooth normals once, without requiring numpy or relying on
    # differences in Mesh.generate_normals between engine versions.
    normals = [Vec3(0, 0, 0) for _ in vertices]
    for a, b, c in triangles:
        edge_a = Vec3(*vertices[b]) - Vec3(*vertices[a])
        edge_b = Vec3(*vertices[c]) - Vec3(*vertices[a])
        outward = -edge_a.cross(edge_b)
        for index in (a, b, c):
            normals[index] += outward
    normals = [n.normalized() for n in normals]
    return Mesh(vertices=vertices, triangles=triangles, uvs=uvs, normals=normals)

def _oddish_leaf_vein_mesh():
    """A narrow raised center vein follows the curve of the full leaf."""
    vertices, triangles, uvs = [], [], []
    for i in range(8):
        t = .08 + i * .12
        # Match the leaf's fuller center and tapered ends.
        profile = math.sin(math.pi * t) ** .8
        z = .24 * t * t + .065 * profile + .009
        half_width = .008 * math.sin(math.pi * t)
        for side in (-1, 1):
            vertices.append((.16 * t * t + side * half_width, 1.18 * t, z))
            uvs.append(((side + 1) / 2, t))
        if i:
            a = (i - 1) * 2
            triangles.extend(((a, a + 2, a + 1), (a + 1, a + 2, a + 3)))
    return Mesh(vertices=vertices, triangles=triangles, uvs=uvs,
                normals=[(0, 0, 1)] * len(vertices))

def _oddish_smooth_sphere_mesh(segments=32, rings=20):
    """Unit-diameter sphere with analytic normals for a smooth blue bulb."""
    vertices = [(0, .5, 0)]
    normals = [(0, 1, 0)]
    uvs = [(.5, 0)]
    triangles = []
    for ring in range(1, rings):
        phi = math.pi * ring / rings
        for segment in range(segments):
            theta = math.tau * segment / segments
            normal = (math.sin(phi) * math.cos(theta), math.cos(phi),
                      math.sin(phi) * math.sin(theta))
            vertices.append(tuple(.5 * value for value in normal))
            normals.append(normal)
            uvs.append((segment / segments, ring / rings))
    bottom = len(vertices)
    vertices.append((0, -.5, 0))
    normals.append((0, -1, 0))
    uvs.append((.5, 1))
    for segment in range(segments):
        a = 1 + segment
        b = 1 + (segment + 1) % segments
        triangles.append((0, a, b))
        last = 1 + (rings - 2) * segments
        triangles.append((bottom, last + (segment + 1) % segments, last + segment))
    for ring in range(rings - 2):
        for segment in range(segments):
            a = 1 + ring * segments + segment
            b = 1 + ring * segments + (segment + 1) % segments
            c = a + segments
            d = b + segments
            triangles.extend(((a, c, b), (b, c, d)))
    return Mesh(vertices=vertices, triangles=triangles, uvs=uvs, normals=normals)

def _oddish_mesh_copy(template):
    return Mesh(vertices=template.vertices, triangles=template.triangles,
                uvs=template.uvs, normals=template.normals)

_ODDISH_LEAF_MODEL = None
_ODDISH_SPHERE_MODEL = None

def build_oddish_visuals(enemy, body_color, leaf_color):
    """Build the model and colliders; enemy's +Z direction is its face."""
    global _ODDISH_LEAF_MODEL, _ODDISH_SPHERE_MODEL
    if _ODDISH_LEAF_MODEL is None:
        _ODDISH_LEAF_MODEL = _oddish_leaf_mesh()
    if _ODDISH_SPHERE_MODEL is None:
        _ODDISH_SPHERE_MODEL = _oddish_smooth_sphere_mesh()

    enemy.visual_root = Entity(parent=enemy, scale=enemy.size)
    enemy.visual_parts = []

    def part(position, scale, tint, parent=None, model='sphere', collider=None,
             rotation=(0, 0, 0)):
        if isinstance(model, str) and model == 'sphere':
            model = _oddish_mesh_copy(_ODDISH_SPHERE_MODEL)
        visual = Entity(
            parent=enemy.visual_root if parent is None else parent,
            model=model, texture='white_cube',
            position=position, scale=scale, color=tint,
            rotation=rotation, collider=collider,
            shader=surface_shader,
        )
        enemy.visual_parts.append(visual)
        return visual

    # Short oval feet, with the bulb sitting low enough to meet them.
    enemy.body = part((0, .96, 0), (1.40, 1.34, 1.30), body_color,
                      collider='sphere')
    enemy.left_foot = part((-.33, .15, .075), (.32, .30, .44), body_color)
    enemy.right_foot = part((.33, .15, .075), (.32, .30, .44), body_color)

    # Small ruby eyes and pinprick highlights match the friendly reference.
    # All face parts stay attached to the
    # front of the blue bulb when the complete enemy turns toward the player.
    eye_red = _oddish_color(132, 46, 61)
    mouth_dark = _oddish_color(97, 39, 62)
    enemy.left_eye = part((-.28, 1.075, .599), (.107, .128, .078), eye_red,
                         collider='sphere', rotation=(0, -18, 0))
    enemy.right_eye = part((.28, 1.075, .599), (.107, .128, .078), eye_red,
                          collider='sphere', rotation=(0, 18, 0))
    for x in (-.28, .28):
        part((x - .015, 1.094, .637), (.034, .037, .023), color.white)

    # A small open smile is real convex geometry, not a billboard.
    part((0, .870, .646), (.133, .151, .044), mouth_dark)
    part((0, .855, .672), (.089, .092, .022), _oddish_color(255, 157, 177))

    # Five pointed leaves form a fan, with staggered depth and pitch to make
    # the crown read as a three-dimensional plant from the sides as well.
    enemy.leaves = []
    leaf_settings = (
        ((-.20, 1.49, -.09), (-5, -8, 20), (.83, 1.03, 1.15)),
        ((-.09, 1.52, -.12), (-11, -3, -13), (.95, 1.11, 1.15)),
        ((.015, 1.51, -.045), (-10, 4, -40), (1.05, 1.12, 1.10)),
        ((.105, 1.50, .025), (3, 4, -65), (1.05, 1.09, 1.05)),
        ((.13, 1.47, .07), (6, 8, -86), (.94, .95, 1.05)),
    )
    for position, rotation, scale in leaf_settings:
        mount = Entity(parent=enemy.visual_root, position=position, rotation=rotation)
        # A Mesh is a Panda3D NodePath: sharing that same object across Entity
        # parents reparents it and makes every previous leaf disappear. Reuse
        # the immutable geometry arrays, but create a distinct Mesh per leaf.
        leaf_model = _oddish_mesh_copy(_ODDISH_LEAF_MODEL)
        leaf = part((0, 0, 0), scale, leaf_color, parent=mount,
                    model=leaf_model)
        vein_color = color.Color(leaf_color.r * .77, leaf_color.g * .87,
                                 leaf_color.b * .75, 1)
        part((0, 0, 0), (1, 1, 1), vein_color, parent=leaf,
             model=_oddish_leaf_vein_mesh())
        enemy.leaves.append(leaf)

    for child in enemy.visual_root.children:
        if child is not enemy.left_foot and child is not enemy.right_foot:
            child.y -= .14
    return enemy.visual_root

def update_oddish_visuals(enemy, moving, dt):
    """Call each enemy update in place of the old leaf-animation loop."""
    dt = max(0, min(float(dt), .1))
    enemy._plant_phase = getattr(enemy, '_plant_phase', enemy.x * .11) + dt * 3
    enemy._walk_phase = getattr(enemy, '_walk_phase', 0) + dt * (
        9 if enemy.enemy_type == 'runner' else 6
    )
    target_stride = .065 if moving else 0
    stride = getattr(enemy, '_stride', 0)
    enemy._stride = stride + (target_stride - stride) * min(1, dt * 12)
    step = math.sin(enemy._walk_phase)
    enemy.left_foot.y = .15 + max(0, step) * enemy._stride
    enemy.right_foot.y = .15 + max(0, -step) * enemy._stride
    enemy.visual_root.y = abs(step) * enemy._stride * .3 * enemy.size
    enemy.visual_root.rotation_z = step * enemy._stride * 14
    for index, leaf in enumerate(enemy.leaves):
        leaf.rotation_y = math.sin(enemy._plant_phase + index * .7) * 7

class CombatBullet(Entity):
    """A visible projectile with swept collision, so fast bullets cannot skip targets."""
    def __init__(self, origin, direction, owner, amount, ignore_entities=(), source_weapon=None, shooter=None):
        super().__init__(position=origin)
        self.direction = Vec3(direction).normalized()
        self.owner = owner
        self.amount = amount
        self.source_weapon = source_weapon
        self.shooter = player if owner == 'player' else shooter
        self.speed = (115 if owner == 'player' else 24) * BULLET_SPEED_MULTIPLIER
        self.remaining_distance = 180 if owner == 'player' else ENEMY_ATTACK_RANGE + 20
        self.round_token = round_id
        self.ignore_entities = list(ignore_entities) + [self]
        if owner in ('player', 'ally'):
            for friend in allies:
                self.ignore_entities.extend([friend, friend.body, friend.left_eye, friend.right_eye])
        if owner == 'ally':
            self.ignore_entities.append(player)
        self.look_at(self.position + self.direction)
        tint = rgb8(90, 235, 255) if owner == 'ally' else (rgb8(255, 216, 95) if owner == 'player' else rgb8(255, 103, 79))
        Entity(parent=self, model='sphere', scale=(.075, .075, .20), color=tint)
        Entity(parent=self, model='cube', position=(0, 0, -.48),
               scale=(.026, .026, .92), color=tint)

    def update(self):
        if game_over or self.round_token != round_id:
            destroy(self)
            return
        step = min(self.speed * time.dt, self.remaining_distance)
        if step <= 0:
            return
        hit = raycast(self.world_position, self.direction, distance=step,
                      ignore=self.ignore_entities)
        if hit.hit:
            current = hit.entity
            while current is not None and current is not scene and not isinstance(current, Oddish):
                current = getattr(current, 'parent', None)
            if self.owner in ('player', 'ally'):
                if isinstance(current, Oddish) and not getattr(current, 'friendly', False):
                    headshot = self.owner == 'player' and hit.world_point.y-current.world_y > 1.35*current.size
                    current.damage(self.amount, headshot, source_weapon=self.source_weapon, attacker=self.shooter)
                    if self.owner == 'player':
                        show_hitmarker(headshot)
            elif hit.entity is player:
                damage_player(self.amount)
            elif isinstance(current, Oddish) and getattr(current, 'friendly', False):
                current.damage(self.amount)
            spark = Entity(model='sphere', position=hit.world_point,
                           scale=.12, color=rgb8(255, 223, 132))
            spark.animate_scale(.24, duration=.10)
            destroy(spark, delay=.11)
            destroy(self)
            return
        self.position += self.direction * step
        self.remaining_distance -= step
        if self.remaining_distance <= 0:
            destroy(self)

class Oddish(Entity):

    def __init__(
        self,
        position,
        enemy_type="normal"
    ):

        self.enemy_type = (
            enemy_type
        )

        self.health = 100
        self.max_health = 100

        self.speed = 2.2
        self.attack_damage = 2
        self.attack_delay = 2.8

        self.size = 1.15

        body_color = rgb8(
            83,
            159,
            191
        )

        leaf_color = rgb8(
            102,
            204,
            66
        )

        # RUNNER

        if enemy_type == "runner":

            self.health = 70
            self.max_health = 70

            self.speed = 4.2
            self.attack_damage = 1
            self.attack_delay = 2.4


        # HEAVY

        elif enemy_type == "heavy":

            self.health = 230
            self.max_health = 230

            self.speed = 1.3
            self.attack_damage = 4
            self.attack_delay = 3.4

            self.size = 1.4


        # BOSS

        elif enemy_type == "boss":

            self.health = 1000
            self.max_health = 1000

            self.speed = 1.2
            self.attack_damage = 7
            self.attack_delay = .28

            self.size = 2.5



        super().__init__(
            position=position
        )

        self.attack_timer = random.uniform(
            2.0,
            self.attack_delay
        )

        s = self.size

        build_oddish_visuals(self, body_color, leaf_color)
        self.look_at_2d(player.position, "y")
        self.cautious = enemy_type != 'boss' and random.random() < .65
        self.stand_off = random.uniform(28, 38) if self.cautious else random.uniform(18, 26)
        self.combat_target = None
        self.target_timer = 0
        self.last_attacker = None
        self.threat_until = 0
        self.strafe_side = random.choice((-1, 1))
        self.strafe_timer = random.uniform(1.5, 3.5)
        self.cover_plan = None
        self.cover_state = None
        self.cover_timer = 0
        self.cover_search_timer = random.uniform(1, 4)

        # RED ENEMY TRIANGLE / MARKER

        self.marker = Entity(
            parent=self,
            model="quad",
            billboard=True,
            position=(
                0,
                3.30 * s,
                0
            ),
            scale=.20 * s,
            color=color.red,
            rotation_z=45
        )

        # HP BACKGROUND

        self.hp_background = Entity(
            parent=self,
            model="cube",
            billboard=True,
            position=(
                0,
                3.08 * s,
                0
            ),
            scale=(
                1.6 * s,
                .07,
                .03
            ),
            color=rgb8(
                25,
                25,
                25
            )
        )

        # HP

        self.hp = Entity(
            parent=self.hp_background,
            model="cube",
            origin=(-.5, 0),
            position=(-.5, 0, -.02),
            scale=(1, .7, 1),
            color=color.green
        )

    # ========================================================
    # ENEMY UPDATE
    # ========================================================

    def update(self):
        if game_over or in_menu or self.health <= 0:
            return
        dt = min(time.dt, .05)
        self.attack_timer -= dt
        self.target_timer -= dt
        if self.target_timer <= 0 or not enemy_target_alive(self.combat_target):
            enemy_combat_target(self)
            self.target_timer = random.uniform(.3, .5)
        target_actor = self.combat_target
        if target_actor is None:
            update_oddish_visuals(self, False, dt)
            return
        if enemy_climb_update(self):
            self.cover_plan = None
            return
        if enemy_cover_update(self):
            return

        before = Vec3(self.position)
        delta = Vec3(target_actor.x-self.x, 0, target_actor.z-self.z)
        gap = delta.length()
        forward = delta.normalized() if gap > .001 else Vec3(0, 0, 1)
        self.strafe_timer -= dt
        if self.strafe_timer <= 0:
            self.strafe_side *= -1
            self.strafe_timer = random.uniform(1.5, 3.5)
        side = Vec3(forward.z, 0, -forward.x) * self.strafe_side
        visible = enemy_has_sight(self, target_actor=target_actor)
        clear_shot = visible and enemy_has_firing_lane(self, target_actor)
        desired = min(38, self.stand_off + (7 if self.health < self.max_health*.35 else 0))
        if visible and gap < desired-4:
            # Back away from a close threat while keeping it in view.
            heading = -forward + side*.4
        elif not visible or gap > desired+3:
            # Close distance on the selected opponent, with a slight flank.
            heading = forward + side*.35
        else:
            # Move sideways to dodge and to clear a teammate blocking the shot.
            heading = side * (1 if not clear_shot else .55)
        if heading.length() > .001:
            moved = move_enemy_safely(self, heading.normalized()*self.speed*dt*
                                      (.6 if clear_shot and abs(gap-desired)<4 else 1))
            if not moved:
                self.strafe_side *= -1
                move_enemy_towards(self, self.position+heading.normalized()*3, dt)

        separation = Vec3(0, 0, 0)
        for other in enemies:
            if other is self or abs(other.y-self.y)>2:
                continue
            offset = Vec3(self.x-other.x, 0, self.z-other.z)
            spacing = offset.length()
            preferred = 1.35*(self.size+other.size)
            if .001 < spacing < preferred:
                separation += offset.normalized()*(preferred-spacing)
        if separation.length() > .01:
            move_enemy_safely(self, separation.normalized()*min(separation.length(), 2)*dt)
        self.look_at_2d(target_actor.position, 'y')
        update_oddish_visuals(self, (self.position-before).length()>.001, dt)
        enemy_try_attack(self)

    # ========================================================
    # ATTACK
    # ========================================================

    def attack(self):
        # AI uses unlimited ammunition; only range, sight and fire rate constrain it.
        target_actor = self.combat_target
        if (not enemy_target_alive(target_actor)
                or not enemy_has_sight(self, target_actor=target_actor)
                or not enemy_has_firing_lane(self, target_actor)):
            return False
        self.look_at_2d(target_actor.position, 'y')
        origin = self.world_position + Vec3(0, self.size, 0) + self.forward * .8 * self.size
        target = combat_aim_point(target_actor)
        # Long-range shots retain a little spread, giving moving players a chance.
        target += Vec3(random.uniform(-.7, .7), random.uniform(-.3, .3), 0)
        direction = (target - origin).normalized()
        for offset in ((-.075, 0, .075) if self.enemy_type == 'heavy' else (0,)):
            shot_direction = (direction + self.right * offset).normalized()
            CombatBullet(origin, shot_direction, "enemy", self.attack_damage,
                         ignore_entities=[self, self.body, self.left_eye, self.right_eye], shooter=self)
        return True

    # ========================================================
    # DAMAGE
    # ========================================================

    def damage(
        self,
        amount,
        headshot=False,
        source_weapon=None,
        attacker=None
    ):

        global score
        global kills
        global headshots

        if getattr(self, 'defeated', False):
            return

        if enemy_target_alive(attacker):
            self.last_attacker = attacker
            self.threat_until = monotonic() + 4
            self.target_timer = 0
            self.cover_search_timer = min(self.cover_search_timer, .4)

        armored_sniper_hit = source_weapon == 'sniper' and self.enemy_type in ('heavy', 'boss')
        if armored_sniper_hit:
            # Preserve ordinary weapon balance; boss armour absorbs sniper overkill.
            shot_capacity = 1.5 if self.enemy_type == 'heavy' else 3.0
            amount = self.max_health / shot_capacity

        if headshot:
            if not armored_sniper_hit:
                amount *= 2

            headshots += 1

            headshot_text.text = (
                f"HEADSHOTS {headshots}"
            )

        self.health -= (
            amount
        )

        ratio = max(
            0,
            self.health
            /
            self.max_health
        )

        self.hp.scale_x = (
            ratio
        )

        if self.health <= .000001:
            self.health = 0
            self.defeated = True
            GreenBurst(self.position + Vec3(0, self.size, 0), self.size)

            kills += 1

            points = 100

            if self.enemy_type == "runner":

                points = 130

            elif self.enemy_type == "heavy":

                points = 250

            elif self.enemy_type == "boss":

                points = 2000

            if headshot:

                points += 100

            score += (
                points
            )

            score_text.text = (
                f"SCORE {score}"
            )

            kills_text.text = (
                f"KILLS {kills}"
            )

            if self in enemies:

                enemies.remove(
                    self
                )

            destroy(
                self
            )

            update_enemy_counter()

# ============================================================
# DAMAGE PLAYER
# ============================================================

def damage_player(
    damage
):

    global player_health
    global game_over

    if game_over:
        return

    player_health -= (
        damage
    )

    player_health = max(
        0,
        player_health
    )

    health_text.text = (
        f"HP {int(player_health)}"
    )

    layout_hud()

    if player_health <= 0:

        game_over = True
        reset_aim()
        player.reset_climbing()
        ladder_hint_text.text = ''

        player.enabled = False

        mouse.locked = False

        game_over_summary.text = f"SCORE {score}   |   WAVE {wave}   |   KILLS {kills}"
        layout_hud()
        game_over_text.enabled = True
        weapon_root.flash.enabled = False

# ============================================================
# SHOOT
# ============================================================

def switch_weapon(name):
    global current_weapon, weapon_root, muzzle_flash, ammo
    if game_over or in_menu or reloading or not can_shoot or name == current_weapon:
        return
    weapon_ammo[current_weapon] = ammo
    weapon_root.enabled = False
    weapon_root.flash.enabled = False
    current_weapon = name
    weapon_root = weapon_views[name]
    muzzle_flash = weapon_root.flash
    ammo = weapon_ammo[name]
    weapon_root.reset_pose()
    weapon_root.enabled = not aiming
    update_ammo()


def shoot():

    global ammo
    global can_shoot

    if game_over:
        return

    if monotonic() < entry_shoot_unlock_at:
        return

    if reloading:
        return

    if ammo <= 0:
        if reserve_ammo > 0:
            reload()
            return
        status_text.text = (
            "OUT OF AMMO - FIND A BLUE AMMO BOX"
        )
        return

    if not can_shoot:
        return

    ammo -= 1

    update_ammo()

    can_shoot = False

    invoke(
        reset_shoot,
        delay=WEAPONS[current_weapon]['delay']
    )

    weapon_root.fire()
    player.camera_pivot.rotation_x = clamp(
        player.camera_pivot.rotation_x - (random.uniform(.025, .05) if aiming else random.uniform(.10, .20)), -90, 90
    )

    spread = .00015 if aiming else .0025

    if sprinting:

        spread = .007

    direction = (
        camera.forward
        +
        Vec3(
            random.uniform(
                -spread,
                spread
            ),
            random.uniform(
                -spread,
                spread
            ),
            0
        )
    ).normalized()

    hit = raycast(
        camera.world_position,
        direction,
        distance=180,
        ignore=[player] + [part for friend in allies
                           for part in (friend, friend.body, friend.left_eye, friend.right_eye)]
    )

    aim_point = hit.world_point if hit.hit else camera.world_position + direction * 180
    muzzle_origin = Vec3(weapon_root.muzzle.world_position)
    CombatBullet(muzzle_origin, (aim_point - muzzle_origin).normalized(), "player",
                 random.randint(*WEAPONS[current_weapon]['damage']), ignore_entities=[player],
                 source_weapon=current_weapon)

def reset_shoot():

    global can_shoot

    can_shoot = True

def hide_flash():

    muzzle_flash.enabled = (
        False
    )

# ============================================================
# HIT MARKER
# ============================================================

def show_hitmarker(
    headshot=False
):

    hit_marker.enabled = True

    if headshot:

        hit_marker.color = (
            color.yellow
        )

        hit_marker.scale = 1.8

    else:

        hit_marker.color = (
            color.white
        )

        hit_marker.scale = 1.3

    invoke(
        hide_hitmarker,
        delay=.1
    )

def hide_hitmarker():

    hit_marker.enabled = False

# ============================================================
# RELOAD
# ============================================================

def reload():

    global reloading

    if game_over or reloading:
        return

    if ammo >= WEAPONS[current_weapon]['magazine']:
        return

    if reserve_ammo <= 0:
        return

    reloading = True

    status_text.text = (
        "RELOADING..."
    )

    invoke(
        finish_reload,
        token=round_id,
        delay=WEAPONS[current_weapon]['reload']
    )

def finish_reload(token=None):

    global ammo
    global reserve_ammo
    global reloading

    if token is not None and token != round_id:
        return
    if game_over:
        reloading = False
        return

    required = (
        WEAPONS[current_weapon]['magazine']
        -
        ammo
    )

    load = min(
        required,
        reserve_ammo
    )

    ammo += load

    reserve_ammo -= load

    reloading = False

    status_text.text = ""

    update_ammo()

def update_ammo():

    ammo_text.text = (
        f"{WEAPONS[current_weapon]['label']}  {ammo} / {reserve_ammo}"
    )

# ============================================================
# SPAWN
# ============================================================

def spawn_position(enemy_type="normal", spawn_index=0):
    # Each wave starts across the field from the player, in spaced rows.
    side = 1 if player.z <= 0 else -1
    radius = {"normal": 1.05, "runner": 1.05, "heavy": 1.25, "boss": 2.2}[enemy_type]

    def is_clear(pos):
        if abs(pos.x) > 82 - radius or abs(pos.z) > 82 - radius:
            return False
        if distance_xz(pos, player.position) < 36:
            return False
        for x, z, half_width, half_depth in spawn_obstacles:
            if abs(pos.x - x) < half_width + radius and abs(pos.z - z) < half_depth + radius:
                return False
        return all(distance_xz(pos, enemy.position) > radius + enemy.size for enemy in enemies)

    columns = (0, -6, 6, -12, 12)
    row, col = divmod(spawn_index, len(columns))
    pos = Vec3(columns[col] + (3 if row % 2 else 0), 0, side * (34 + (row % 5) * 8))
    if enemy_type == "boss":
        pos = Vec3(0, 0, side * 62)
    if is_clear(pos):
        return pos

    # All fallback candidates stay on the far side as well.
    for z in range(34, 75, 4):
        for x in range(-18, 19, 4):
            candidate = Vec3(x, 0, side * z)
            if is_clear(candidate):
                return candidate
    return None

def spawn_enemy(
    enemy_type=None,
    spawn_index=0
):

    if game_over:
        return

    if enemy_type is None:

        roll = random.random()

        enemy_type = "normal"

        if (
            wave >= 2
            and
            roll < .25
        ):

            enemy_type = "runner"

        elif (
            wave >= 3
            and
            roll < .40
        ):

            enemy_type = "heavy"

    position = spawn_position(enemy_type, spawn_index)
    if position is None:
        return

    enemy = Oddish(
        position,
        enemy_type
    )

    enemies.append(
        enemy
    )

    update_enemy_counter()

# ============================================================
# WAVE
# ============================================================

def spawn_wave_enemy(token, index):
    global pending_spawns
    if token != round_id:
        return
    pending_spawns = max(0, pending_spawns - 1)
    if not game_over:
        spawn_enemy(spawn_index=index)

def spawn_wave():
    global wave_waiting, pending_spawns
    wave_waiting = False
    if game_over:
        return
    if wave % BOSS_EVERY == 0:
        spawn_enemy("boss")
        count = 5 + wave
    else:
        count = 5 + wave * 2
    pending_spawns = count
    for index in range(count):
        invoke(spawn_wave_enemy, round_id, index, delay=index * .18)
    update_enemy_counter()

def next_wave(token=None):
    global wave
    if game_over or (token is not None and token != round_id):
        return
    wave += 1
    wave_text.text = f"WAVE {wave}"
    status_text.text = f"WAVE {wave} - ENEMIES ACROSS THE FIELD"
    invoke(clear_status, delay=2)
    spawn_wave()

def clear_status():

    status_text.text = ""

def update_enemy_counter():

    enemy_text.text = (
        f"ENEMIES LEFT: {len(enemies) + pending_spawns}"
    )

# ============================================================
# RESTART
# ============================================================

def restart_game():

    global player_health
    global ammo
    global reserve_ammo

    global score
    global kills
    global headshots
    global wave

    global game_over
    global wave_waiting

    global round_id, pending_spawns, reloading, can_shoot, sprinting, entry_shoot_unlock_at
    global current_weapon, weapon_root, muzzle_flash
    current_weapon = 'rifle'
    weapon_ammo.update({key: spec['magazine'] for key,spec in WEAPONS.items()})
    for key, view in weapon_views.items():
        view.enabled = key == current_weapon
        view.reset_pose()
    weapon_root = weapon_views[current_weapon]
    muzzle_flash = weapon_root.flash
    round_id += 1
    entry_shoot_unlock_at = monotonic() + 1.0
    pending_spawns = 0
    reloading = False
    can_shoot = True
    sprinting = False
    status_text.text = ""
    weapon_root.reset_pose()
    reset_aim()
    player.reset_climbing()
    ladder_hint_text.text = ''
    for pickup in pickups:
        pickup.reset()

    for enemy in enemies[:]:

        destroy(
            enemy
        )

    enemies.clear()
    for friend in allies[:]:
        destroy(friend)
    allies.clear()

    player_health = 100

    ammo = 30
    reserve_ammo = 150

    score = 0
    kills = 0
    headshots = 0

    wave = 1

    game_over = False
    wave_waiting = False

    player.position = Vec3(0, .05, -38)

    player.rotation_y = 0
    player.camera_pivot.rotation_x = 0
    camera.rotation = Vec3(0, 0, 0)

    player.enabled = True
    player.cursor.enabled = False

    mouse.locked = True

    score_text.text = (
        "SCORE 0"
    )

    kills_text.text = (
        "KILLS 0"
    )

    headshot_text.text = (
        "HEADSHOTS 0"
    )

    wave_text.text = (
        "WAVE 1"
    )

    health_text.text = (
        "HP 100"
    )

    layout_hud()

    game_over_text.enabled = (
        False
    )

    update_ammo()

    spawn_wave()
    spawn_allies()

# ============================================================
# INPUT
# ============================================================

def input(key):
    if key in ("1", "2", "3"):
        switch_weapon({"1": "rifle", "2": "sniper", "3": "smg"}[key])
    elif key == "r":
        reload()
    elif key == "left mouse down" and ammo <= 0 and not in_menu:
        reload()
    elif key == "enter" and game_over and not in_menu:
        restart_game()
    elif key == "escape" and not in_menu:
        show_menu()

# ============================================================
# UPDATE
# ============================================================

def update():

    global wave_waiting

    if in_menu:
        layout_menu()
        return

    layout_hud()

    if game_over:
        return

    update_aim()
    ladder_hint_text.text = player.ladder_hint

    # ========================================================
    # FULL AUTO
    # ========================================================

    if held_keys[
        "left mouse"
    ]:

        shoot()

    # ========================================================
    # FIRST PERSON WEAPON MOVEMENT
    # ========================================================
    moving = min(sum(abs(held_keys[key]) for key in ("w", "a", "s", "d")), 1)
    weapon_root.tick(time.dt, moving, sprinting, reloading)

    # ========================================================
    # BOUNDS
    # ========================================================

    player.x = clamp(
        player.x,
        -86,
        86
    )

    player.z = clamp(
        player.z,
        -86,
        86
    )

    update_enemy_counter()

    # ========================================================
    # NEXT WAVE
    # ========================================================

    if (
        len(enemies) == 0
        and pending_spawns == 0
        and
        not wave_waiting
    ):

        wave_waiting = True

        invoke(
            next_wave,
            token=round_id,
            delay=2.5
        )

# ============================================================
# FLOOR AMMO SUPPLIES
# ============================================================

class AmmoPickup(Entity):
    def __init__(self, position):
        super().__init__(position=position)
        self.cooldown = 0
        self.float_phase = position[0] * .23 + position[2] * .11
        self.visual = Entity(parent=self)

        # Bright blue case and brass cartridges identify it from a distance.
        Entity(parent=self.visual, model='cube', position=(0, .38, 0),
               scale=(1, .62, .72), color=rgb8(35, 132, 245), shader=surface_shader)
        Entity(parent=self.visual, model='cube', position=(0, .71, 0),
               scale=(1.06, .10, .78), color=rgb8(81, 186, 255), shader=surface_shader)
        for x in (-.30, .30):
            Entity(parent=self.visual, model='cube', position=(x, .37, -.37),
                   scale=(.09, .45, .025), color=color.white)
        for x in (-.22, 0, .22):
            Entity(parent=self.visual, model='cube', position=(x, .91, 0),
                   scale=(.11, .30, .11), color=rgb8(236, 185, 77), shader=surface_shader)
            Entity(parent=self.visual, model='sphere', position=(x, 1.09, 0),
                   scale=(.11, .17, .11), color=rgb8(255, 223, 138), shader=surface_shader)
        Text(parent=self.visual, text=f'AMMO +{AMMO_PICKUP_AMOUNT}',
             position=(0, 1.50, 0), origin=(0, 0), scale=8,
             billboard=True, color=rgb8(119, 218, 255))

    def reset(self):
        self.cooldown = 0
        self.visual.enabled = True
        self.visual.y = 0
        self.position = random_pickup_position(self)

    def collect(self):
        global reserve_ammo
        if game_over or self.cooldown > 0 or reserve_ammo >= MAX_RESERVE:
            return False
        added = min(AMMO_PICKUP_AMOUNT, MAX_RESERVE - reserve_ammo)
        reserve_ammo += added
        self.cooldown = AMMO_RESPAWN_SECONDS
        self.visual.enabled = False
        update_ammo()
        if ammo <= 0:
            reload()
        elif not reloading:
            message = f'AMMO +{added}'
            status_text.text = message
            invoke(self.clear_notice, message, round_id, delay=1.8)
        return True

    def clear_notice(self, message, token):
        if token == round_id and status_text.text == message:
            status_text.text = ''

    def update(self):
        if game_over:
            return
        if self.cooldown > 0:
            self.cooldown = max(0, self.cooldown - time.dt)
            if self.cooldown == 0:
                self.reset()
            return
        self.float_phase += time.dt * 2
        self.visual.y = math.sin(self.float_phase) * .06
        self.visual.rotation_y += time.dt * 18
        if distance_xz(self, player) < 1.8 and abs(player.y - self.y) < 2.5:
            self.collect()


# ============================================================
# START
# ============================================================

def enemy_target_alive(actor):
    if actor is player:
        return player_health > 0 and not game_over
    # Check membership before touching a destroyed ally's properties.
    return actor is not None and actor in allies and actor.health > 0


def combat_aim_point(actor):
    return actor.world_position + Vec3(0, getattr(actor, 'size', 1.0)*.95, 0)


def enemy_has_firing_lane(enemy, target_actor):
    origin = enemy.world_position + Vec3(0, enemy.size, 0)
    delta = combat_aim_point(target_actor)-origin
    if delta.length() < .01:
        return False
    hit = raycast(origin, delta.normalized(), distance=delta.length(),
                  ignore=[enemy, enemy.body, enemy.left_eye, enemy.right_eye])
    if not hit.hit:
        return True
    actor = hit.entity
    while actor is not None and actor is not scene:
        if actor is target_actor:
            return True
        actor = getattr(actor, 'parent', None)
    return False


def enemy_combat_target(enemy):
    candidates = [actor for actor in [player]+allies if enemy_target_alive(actor)]
    visible = [actor for actor in candidates if enemy_has_sight(enemy, target_actor=actor)]
    # Prefer an exposed opponent; when nobody is visible, approach the nearest.
    pool = visible or candidates
    def priority(actor):
        score = distance(enemy, actor)
        if actor is enemy.combat_target:
            score *= .8  # Keep a target unless there is a better opportunity.
        if actor is enemy.last_attacker and monotonic() < enemy.threat_until:
            score *= .35
        # Spread the squad between the player and nearby fat Oddishes.
        score += 3*sum(other is not enemy and getattr(other, 'combat_target', None) is actor
                       for other in enemies)
        return score
    chosen = min(pool, key=priority) if pool else None
    if chosen is not enemy.combat_target:
        enemy.cover_plan = None
        # Finish a climb safely; only cancel an approach on solid ground.
        if getattr(enemy, 'climb_stage', None) in ('approach', 'approach_down'):
            enemy.climb_route = None
    enemy.combat_target = chosen
    return chosen


def enemy_try_attack(enemy):
    if enemy.attack_timer > 0:
        return False
    fired = enemy.attack()
    enemy.attack_timer = enemy.attack_delay if fired else .15
    return fired


class FriendlyOddish(Oddish):
    def __init__(self, position, slot):
        super().__init__(position)
        self.friendly = True
        self.slot = slot
        self.cautious = False
        self.speed = 4.4
        self.attack_delay = 1.1
        self.attack_damage = 20
        self.collision_radius = self.size * .75
        # Only teammates get a wider, rounder silhouette; enemy models stay intact.
        self.visual_root.scale_x *= 1.35
        self.visual_root.scale_z *= 1.18
        self.marker.color = rgb8(65, 225, 255)
        self.hp.color = rgb8(65, 225, 255)
        Text(parent=self, text=f'ALLY {slot+1}', y=3.65*self.size, origin=(0,0),
             scale=9, billboard=True, color=rgb8(125, 242, 255))
        self.patrol_center = Vec3(*ALLY_PATROL_CENTERS[slot])
        self.follow_offset = Vec3(*ALLY_FORMATION[slot])
        self.rotation_y = math.degrees(math.atan2(self.follow_offset.x, self.follow_offset.z))
        self.patrol_phase = slot*1.7
        self.formation_timer = 0
        self.stuck_time = 0
        self.formation_destination = Vec3(position)

    def update(self):
        if game_over or self.health <= 0:
            return
        dt = min(time.dt,.05)
        target = next((e for e in sorted(enemies, key=lambda e: distance(self,e))
                       if e.health>0 and enemy_has_sight(self,target_actor=e)),None)
        self.formation_timer -= dt
        if (self.formation_timer <= 0 or self.stuck_time > .8
                or distance_xz(self.position,self.formation_destination)<1.3):
            self.formation_timer = random.uniform(3,5)
            self.stuck_time = 0
            self.formation_destination = ally_formation_destination(self)
        destination = self.formation_destination
        before = Vec3(self.position)
        if distance_xz(self.position,destination)>1.3:
            move_enemy_towards(self,destination,dt)
        # Give each teammate personal space even when an obstacle funnels them together.
        separation = Vec3(0,0,0)
        for other in allies:
            if other is self or abs(other.y-self.y)>2:
                continue
            delta=Vec3(self.x-other.x,0,self.z-other.z)
            gap=delta.length()
            if gap<6:
                if gap<.001:
                    delta=Vec3(-1 if self.slot<other.slot else 1,0,0)
                    gap=1
                separation += delta.normalized()*(6-gap)
        if separation.length()>.01:
            move_enemy_safely(self,separation.normalized()*min(3,separation.length())*dt)
        movement=self.position-before
        moving=movement.length()>.001
        self.stuck_time = 0 if moving else self.stuck_time+dt
        update_oddish_visuals(self,moving,dt)
        self.patrol_phase += dt*.35
        if target is not None:
            self.face_direction(target.position-self.position,dt)
        elif moving:
            self.face_direction(movement,dt)
        else:
            # Watch a different sector of the field, rather than staring at the player.
            yaw=math.degrees(math.atan2(self.follow_offset.x,self.follow_offset.z))
            yaw += math.sin(self.patrol_phase)*20
            self.rotation_y=lerp_angle(self.rotation_y,yaw,min(1,dt*5))
        self.attack_timer -= dt
        if self.attack_timer<=0:
            self.attack_timer=self.attack_delay
            self.attack()

    def face_direction(self, direction, dt):
        if abs(direction.x)+abs(direction.z)>.001:
            yaw=math.degrees(math.atan2(direction.x,direction.z))
            self.rotation_y=lerp_angle(self.rotation_y,yaw,min(1,dt*7))

    def attack(self):
        # Unlimited ally ammo is independent of the player's magazine and reserve.
        targets = sorted(enemies, key=lambda e: distance(self,e))
        target = next((e for e in targets if e.health>0 and enemy_has_sight(self,target_actor=e)),None)
        if target is None:
            return False
        self.look_at_2d(target.position,'y')
        origin=self.position+Vec3(0,self.size,0)
        aim=target.position+Vec3(0,target.size,0)
        CombatBullet(origin,(aim-origin).normalized(),'ally',self.attack_damage,
                     ignore_entities=[self,self.body,self.left_eye,self.right_eye], shooter=self)
        return True

    def damage(self, amount, headshot=False):
        if self.health<=0 or game_over:
            return
        self.health=max(0,self.health-amount)
        self.hp.scale_x=self.health/self.max_health
        if self.health<=0:
            GreenBurst(self.position+Vec3(0,self.size,0),self.size)
            if self in allies:
                allies.remove(self)
                layout_hud()
            invoke(respawn_ally,self.slot,round_id,delay=8)
            destroy(self)


def ally_formation_destination(friend):
    desired=Vec3(friend.patrol_center)
    desired.y=friend.y
    # New patrol points keep the formation loose and moving indefinitely.
    candidates=[desired+Vec3(random.uniform(-6,6),0,random.uniform(-6,6)) for _ in range(24)]
    fallback=[desired+Vec3(math.cos(a*math.tau/8)*r,0,math.sin(a*math.tau/8)*r)
              for r in (3,6,10) for a in range(8)]
    random.shuffle(fallback)
    candidates += fallback
    for point in candidates:
        if distance_xz(point,friend.position)<3:
            continue
        if not cover_point_clear(friend,point):
            continue
        if any(other is not friend and distance_xz(point,other.formation_destination)<5
               for other in allies):
            continue
        return point
    return Vec3(friend.position)


def respawn_ally(slot, token):
    if token!=round_id or game_over or any(friend.slot==slot for friend in allies):
        return
    desired=Vec3(*ALLY_PATROL_CENTERS[slot])
    # Respawn within this ally's map sector, independently of player movement.
    probe=type('SpawnProbe',(),{'size':1.6})()
    candidates=[Vec3(desired.x,.05,desired.z)]
    candidates += [Vec3(desired.x+math.cos(a*math.tau/12)*r,.05,desired.z+math.sin(a*math.tau/12)*r)
                   for r in (5,8,12,18) for a in range(12)]
    for position in candidates:
        if cover_point_clear(probe,position) and all(distance_xz(position,f.position)>6 for f in allies):
            allies.append(FriendlyOddish(position,slot))
            layout_hud()
            return
    invoke(respawn_ally,slot,token,delay=2)


def spawn_allies():
    for slot in range(4):
        respawn_ally(slot,round_id)


def enemy_has_sight(enemy, position=None, target_actor=None):
    position = enemy.position if position is None else position
    origin = position + Vec3(0, enemy.size, 0)
    target_actor = player if target_actor is None else target_actor
    target = combat_aim_point(target_actor)
    delta = target-origin
    if delta.length() > ENEMY_ATTACK_RANGE or delta.length() < .01:
        return False
    hit = raycast(origin, delta.normalized(), distance=delta.length(),
                  traverse_target=map_data[selected_map][0])
    return not hit.hit


def cover_point_clear(enemy, point):
    radius = enemy.size*.55 + .2
    if abs(point.x)>84-radius or abs(point.z)>84-radius:
        return False
    return not any(low.y < point.y+enemy.size*1.7 and high.y > point.y+.2
                   and low.x-radius < point.x < high.x+radius
                   and low.z-radius < point.z < high.z+radius for low,high in nearby_solids(point,radius))


def find_enemy_cover(enemy):
    target_actor = enemy.combat_target
    candidates = []
    padding = enemy.size*.55 + .65
    for low,high in solid_bounds:
        width,depth=high.x-low.x,high.z-low.z
        if low.y>.2 or high.y<enemy.size*1.25 or not (1<width<15 and 1<depth<15):
            continue
        center=(low+high)*.5
        if distance_xz(center,enemy.position)>24:
            continue
        # Hide on the face opposite the selected opponent, then peek around either corner.
        if abs(center.z-target_actor.z)>=abs(center.x-target_actor.x):
            z=high.z+padding if center.z>target_actor.z else low.z-padding
            hide=Vec3(center.x,.05,z)
            peeks=[Vec3(x,.05,z) for x in (low.x-padding,high.x+padding)]
        else:
            x=high.x+padding if center.x>target_actor.x else low.x-padding
            hide=Vec3(x,.05,center.z)
            peeks=[Vec3(x,.05,z) for z in (low.z-padding,high.z+padding)]
        if not cover_point_clear(enemy,hide) or enemy_has_sight(enemy,hide,target_actor):
            continue
        if any(other is not enemy and getattr(other,'cover_plan',None)
               and distance_xz(other.cover_plan['hide'],hide)<3 for other in enemies):
            continue
        for peek in peeks:
            if cover_point_clear(enemy,peek) and enemy_has_sight(enemy,peek,target_actor):
                candidates.append((distance_xz(enemy.position,hide)+distance_xz(hide,peek)*.3,hide,peek))
    if not candidates:
        return None
    _,hide,peek=min(candidates,key=lambda item:item[0])
    return dict(hide=hide,peek=peek)


def move_enemy_towards(enemy, target, dt):
    delta=Vec3(target.x-enemy.x,0,target.z-enemy.z)
    if delta.length()<.18:
        return True
    direction=delta.normalized()
    for angle in (0,35,-35,70,-70,105,-105):
        a=math.radians(angle)
        heading=Vec3(direction.x*math.cos(a)-direction.z*math.sin(a),0,
                     direction.x*math.sin(a)+direction.z*math.cos(a))
        if move_enemy_safely(enemy,heading*min(delta.length(),enemy.speed*dt)):
            break
    return False


def enemy_cover_update(enemy):
    target_actor = enemy.combat_target
    if (not enemy_target_alive(target_actor) or enemy.y>2
            or (not enemy.cautious and enemy.health>enemy.max_health*.35)):
        return False
    dt=min(time.dt,.05)
    enemy.cover_search_timer-=dt
    if enemy.cover_plan is None:
        if enemy.cover_search_timer>0 or distance(enemy,target_actor)>ENEMY_ATTACK_RANGE:
            return False
        enemy.cover_search_timer=random.uniform(6,10)
        enemy.cover_plan=find_enemy_cover(enemy)
        if enemy.cover_plan is None:
            return False
        enemy.cover_state='seek'
        enemy.cover_timer=10
        enemy.cover_cycles=0
    enemy.look_at_2d(target_actor.position,'y')
    enemy.cover_timer-=dt
    state=enemy.cover_state
    if distance(enemy,target_actor)>ENEMY_ATTACK_RANGE or enemy.cover_cycles>=2:
        enemy.cover_plan=None
        return False
    if state in ('seek','peek_move','retreat'):
        target=enemy.cover_plan['peek' if state=='peek_move' else 'hide']
        arrived=move_enemy_towards(enemy,target,dt)
        update_oddish_visuals(enemy,not arrived,dt)
        if arrived:
            enemy.cover_state='peek' if state=='peek_move' else 'hide'
            enemy.cover_timer=random.uniform(1.7,3.0)
        elif enemy.cover_timer<=0:
            # Abandon unreachable cover instead of getting stuck on a wall.
            enemy.cover_plan=None
    elif state=='hide':
        update_oddish_visuals(enemy,False,dt)
        if enemy.cover_timer<=0 or enemy_has_sight(enemy,target_actor=target_actor):
            enemy.cover_state='peek_move'
            enemy.cover_timer=6
    elif state=='peek':
        update_oddish_visuals(enemy,False,dt)
        enemy_try_attack(enemy)
        if enemy.cover_timer<=0:
            enemy.cover_cycles+=1
            enemy.cover_state='retreat'
            enemy.cover_timer=6
    return True


def move_enemy_safely(enemy, movement):
    """Sweep the body width and check registered solid footprints before moving."""
    if movement.length() < .00001:
        return False
    radius = getattr(enemy, 'collision_radius', .55 * enemy.size)
    destination = enemy.position + movement
    if abs(destination.x) > 86 - radius or abs(destination.z) > 86 - radius:
        return False
    if enemy.y < 2 and any(abs(destination.x-x) < hx+radius and abs(destination.z-z) < hz+radius
                           for x,z,hx,hz in spawn_obstacles):
        return False
    for low, high in nearby_solids(destination,radius):
        if (destination.y + .2 < high.y and destination.y + 1.7*enemy.size > low.y
                and low.x-radius < destination.x < high.x+radius
                and low.z-radius < destination.z < high.z+radius):
            return False
    direction = movement.normalized()
    side = Vec3(direction.z, 0, -direction.x)
    ignore = [enemy, enemy.body, enemy.left_eye, enemy.right_eye]
    if getattr(enemy, 'friendly', False):
        # Squad spacing handles teammate overlap; walls still block every sweep.
        ignore.extend(part for friend in allies
                      for part in (friend, friend.body, friend.left_eye, friend.right_eye))
    for height in (.35, 1.15 * enemy.size):
        for offset in (-radius, 0, radius):
            hit = raycast(enemy.position + Vec3(0, height, 0) + side*offset, direction,
                          distance=movement.length()+radius, ignore=ignore)
            if hit.hit:
                return False
    enemy.position = destination
    return True


class GreenBurst(Entity):
    """Short-lived, harmless green leaf fragments on a confirmed defeat."""
    def __init__(self, position, size=1):
        super().__init__(position=position)
        self.token = round_id
        self.age = 0
        self.fragments = []
        for _ in range(24):
            piece = Entity(parent=self, model='cube', scale=random.uniform(.08, .19) * size,
                           color=random.choice((rgb8(88, 255, 65), rgb8(160, 244, 52), rgb8(32, 186, 77))),
                           rotation=(random.randrange(180), random.randrange(180), 0))
            piece.velocity = Vec3(random.uniform(-4, 4), random.uniform(2, 7), random.uniform(-4, 4))
            self.fragments.append(piece)

    def update(self):
        if self.token != round_id:
            destroy(self)
            return
        self.age += time.dt
        if self.age > 1.1:
            destroy(self)
            return
        for piece in self.fragments:
            piece.velocity.y -= 9 * time.dt
            piece.position += piece.velocity * time.dt
            piece.rotation += Vec3(90, 180, 60) * time.dt
            piece.alpha = max(0, 1 - self.age / 1.1)


def enemy_climb_update(enemy):
    """Route ground enemies to a ladder, then up its shaft and onto the deck."""
    target_actor = enemy.combat_target
    route = getattr(enemy, 'climb_route', None)
    dt = min(time.dt, .05)
    if route is None and selected_map=='Oddish City':
        if target_actor.y > enemy.y+2:
            options=[item for item in ladders if abs(item['bottom'].y-enemy.y)<.7]
            if options:
                route=min(options,key=lambda item:distance_xz(item['exit_top'],target_actor.position))
                enemy.climb_route=route
                enemy.climb_stage='approach'
        elif enemy.y>target_actor.y+2:
            options=[item for item in ladders if abs(item['top'].y-enemy.y)<.7]
            if options:
                route=min(options,key=lambda item:distance_xz(item['exit_top'],enemy.position))
                enemy.climb_route=route
                enemy.climb_stage='approach_down'
    elif route is None and target_actor.y>5 and enemy.y<2 and ladders:
        route=min(ladders,key=lambda item:distance_xz(item['exit_top'],target_actor.position))
        enemy.climb_route=route
        enemy.climb_stage='approach'
    if route is None:
        # Ground pursuit has no vertical movement; settle any unsupported enemy.
        if enemy.y > .1:
            hit = raycast(enemy.position + Vec3(0, .2, 0), Vec3(0, -1, 0), distance=2,
                          ignore=[enemy, enemy.body, enemy.left_eye, enemy.right_eye])
            if not hit.hit:
                enemy.y = max(.05, enemy.y - 7 * dt)
        return False
    stage = enemy.climb_stage
    if stage == 'approach' and target_actor.y < route['bottom'].y+2:
        enemy.climb_route = None
        return False
    if stage == 'approach_down':
        if move_enemy_towards(enemy,route['exit_top'],dt):
            enemy.position=Vec3(route['top'])
            enemy.climb_stage='down'
    elif stage == 'approach':
        target = route['exit_bottom']
        delta = Vec3(target.x - enemy.x, 0, target.z - enemy.z)
        if delta.length() < .25:
            enemy.position = Vec3(route['bottom'])
            enemy.climb_stage = 'up'
        else:
            direction = delta.normalized()
            ignore = [enemy, enemy.body, enemy.left_eye, enemy.right_eye]
            # Try successively wider detours without walking through walls.
            for angle in (0, 40, -40, 80, -80, 120, -120):
                a = math.radians(angle)
                step = Vec3(direction.x * math.cos(a) - direction.z * math.sin(a), 0,
                            direction.x * math.sin(a) + direction.z * math.cos(a))
                hit = raycast(enemy.position + Vec3(0, .8, 0), step,
                              distance=max(.9, enemy.size * .6), ignore=ignore)
                if not hit.hit and move_enemy_safely(enemy, step * min(delta.length(), enemy.speed * dt)):
                    break
            enemy.look_at_2d(target, 'y')
    elif stage == 'up':
        enemy.rotation_y = 0
        enemy.y = min(route['top'].y, enemy.y + 2.8 * dt)
        if enemy.y >= route['top'].y:
            enemy.position = Vec3(route['exit_top'])
            enemy.climb_stage = 'deck'
    elif stage == 'deck':
        if route.get('indoor') and abs(target_actor.y-enemy.y)>2:
            enemy.climb_route=None
            return True
        # Stay safely inside the platform and fire toward the selected opponent.
        if not getattr(enemy, 'friendly', False):
            enemy.look_at_2d(target_actor.position, 'y')
        elif target_actor.y >= 3:
            # Patrol within the platform rather than stopping at the ladder exit.
            enemy.formation_timer -= dt
            if (enemy.formation_timer<=0 or enemy.stuck_time>.8
                    or distance_xz(enemy.position,enemy.formation_destination)<.35):
                enemy.formation_timer=random.uniform(2,4)
                enemy.stuck_time=0
                center=route.get('patrol_center',Vec3(route['top'].x,route['exit_top'].y,route['top'].z+4.65))
                enemy.formation_destination=center+Vec3(random.uniform(-1.6,1.6),0,random.uniform(-1.6,1.6))
            before=Vec3(enemy.position)
            move_enemy_towards(enemy,enemy.formation_destination,dt)
            movement=enemy.position-before
            enemy.stuck_time=0 if movement.length()>.001 else enemy.stuck_time+dt
            enemy.face_direction(movement,dt)
        if target_actor.y < 3 or (route.get('city') and abs(target_actor.y-route['top'].y)>2.5):
            enemy.position = Vec3(route['top'])
            enemy.climb_stage = 'down'
        else:
            enemy_try_attack(enemy)
    elif stage == 'down':
        enemy.y = max(route['bottom'].y, enemy.y - 2.8 * dt)
        if enemy.y <= route['bottom'].y:
            enemy.position = Vec3(route['exit_bottom'])
            enemy.climb_route = None
    if stage in ('approach', 'approach_down'):
        enemy_try_attack(enemy)
    update_oddish_visuals(enemy, stage != 'deck', dt)
    return True


def random_pickup_position(pickup):
    def clear(x, z):
        # Reserve a generous box around props, other supplies, and ladder mouths.
        if any(low.y < 2 and high.y > .15 and low.x-1.1 < x < high.x+1.1
               and low.z-1.1 < z < high.z+1.1 for low, high in solid_bounds):
            return False
        if any(abs(x - ox) < hx + 1.5 and abs(z - oz) < hz + 1.5
               for ox, oz, hx, hz in spawn_obstacles):
            return False
        if any(distance_xz(Vec3(x, 0, z), item['bottom']) < 3 for item in ladders):
            return False
        if any(p is not pickup and distance_xz(Vec3(x, 0, z), p.position) < 4 for p in pickups):
            return False
        # Check the actual map collider too, including anything not in the registry.
        root = map_data[selected_map][0]
        for dx, dz in ((0, 0), (-.8, -.8), (-.8, .8), (.8, -.8), (.8, .8)):
            hit = raycast(Vec3(x + dx, 2, z + dz), Vec3(0, -1, 0), distance=2.2,
                          traverse_target=root)
            if not hit.hit or abs(hit.world_point.y) > .15:
                return False
        return True
    candidates = [(random.uniform(-76, 76), random.uniform(-76, 76)) for _ in range(400)]
    # Randomize a guaranteed searchable fallback instead of placing in an obstacle.
    grid = [(x, z) for x in range(-72, 73, 6) for z in range(-72, 73, 6)]
    random.shuffle(grid)
    for x, z in candidates + grid:
        if clear(x, z):
            return Vec3(x, .05, z)
    raise RuntimeError('Map has no clear supply location')


class HealthPickup(AmmoPickup):
    def __init__(self, position):
        Entity.__init__(self, position=position)
        self.cooldown = 0
        self.float_phase = random.random() * 6
        self.visual = Entity(parent=self)
        Entity(parent=self.visual, model='cube', y=.45, scale=(1, .8, .72),
               color=rgb8(238, 245, 232), shader=surface_shader)
        for face in (-1, 1):
            for scale in ((.48, .13, .03), (.13, .48, .03)):
                Entity(parent=self.visual, model='cube', position=(0, .45, face * .37),
                       scale=scale, color=rgb8(238, 62, 87))
        Text(parent=self.visual, text='HEALTH +20', y=1.45, origin=(0, 0), scale=8,
             billboard=True, color=rgb8(150, 255, 167))

    def collect(self):
        global player_health
        if game_over or self.cooldown > 0 or player_health >= PLAYER_MAX_HEALTH:
            return False
        player_health = min(PLAYER_MAX_HEALTH, player_health + 20)
        health_text.text = f'HP {player_health}'
        layout_hud()
        self.cooldown = 20
        self.visual.enabled = False
        return True


city_houses = []

def build_oddish_city():
    """Walk-in homes, furnished storeys, rooftop gardens and elevated crossings."""
    global ladders, spawn_obstacles
    before=set(scene.entities)
    ladders,spawn_obstacles=[],[]
    root=Entity()
    city_houses.clear()
    cream=rgb8(227,215,181)
    blue=rgb8(96,154,197)
    green=rgb8(143,177,112)
    wood=rgb8(145,104,62)
    yellow=rgb8(244,202,78)

    def block(pos,size,tint,solid=True):
        e=cube(pos,size,tint,'box' if solid else None,root)
        if solid and pos[1]-size[1]/2<.2 and pos[1]+size[1]/2>.3:
            spawn_obstacles.append((pos[0],pos[2],size[0]/2,size[2]/2))
        return e

    def city_floor(x,y,z,tint,opening=False):
        if not opening:
            # Lift the finished floor above the grass and street surfaces below it.
            # Coplanar grass/wood faces caused the green striped flickering.
            block((x,y-.10,z),(18,.44,16),tint)
            return
        # Real 3 x 3 opening around the interior ladder, not a solid floor to clip through.
        for cx,cz,w,d in ((-2.75,0,12.5,16),(7.75,0,2.5,16),(5,-6.75,3,2.5),(5,2.75,3,10.5)):
            block((x+cx,y-.16,z+cz),(w,.32,d),tint)
        # Guard the back and sides; leave the north landing unobstructed.
        for dx in (-1.5,1.5):
            block((x+5+dx,y+.5,z-4),(.12,1,3),wood)
        block((x+5,y+.5,z-5.5),(3,1,.12),wood)

    def sign(text,pos,tint=color.white,scale=3):
        return Text(parent=root,text=text,position=pos,origin=(0,0),scale=scale,
                    color=tint,double_sided=True)

    def plant(x,y,z):
        block((x,y+.27,z),(.65,.54,.65),wood)
        for dx,rz in ((-.18,25),(0,0),(.18,-25)):
            leaf=sphere((x+dx,y+.85,z),(.33,.95,.35),rgb8(78,159,57),parent=root)
            leaf.rotation_z=rz

    def rail(x,y,z,length,axis='x'):
        size=(length,.65,.22) if axis=='x' else (.22,.65,length)
        block((x,y+.33,z),size,blue)
        top=(length,.10,.24) if axis=='x' else (.24,.10,length)
        block((x,y+1.1,z),top,wood)

    block((0,-.4,0),(180,.8,180),rgb8(127,160,103))
    block((0,.025,0),(22,.05,178),rgb8(95,153,74),False)
    block((0,.026,0),(178,.05,14),rgb8(95,153,74),False)
    for x in (-19,19,-49,49):
        block((x,.025,0),(7,.05,178),rgb8(95,153,74),False)
    for z in (-80,-40,0,40,80):
        block((0,.035,z),(170,.04,6),rgb8(95,153,74),False)
    # Garden-town perimeter with an open, decorative southern gateway.
    for x in (-89,89):
        block((x,2,0),(1.2,4,180),cream)
        block((x,4.1,0),(1.5,.2,180),wood)
    block((0,2,89),(178,4,1.2),cream)
    block((0,4.1,89),(178,.2,1.5),wood)
    for x in (-49,49):
        block((x,2,-89),(80,4,1.2),cream)
        block((x,4.1,-89),(80,.2,1.5),wood)
    for x in (-9,9):
        block((x,3,-89),(2,6,2),wood)
        block((x,6.2,-89),(2.6,.4,2.6),green)
        plant(x,6.4,-89)
    block((0,5.7,-89),(18,1,1.5),wood)
    block((0,6.4,-89),(21,.4,3),green)
    sign('ODDISH MARKET',(0,5.7,-89.8),yellow,3.5)

    # Only the four homes joined by rooftop bridges remain.
    locations=[(x,z,3) for x in (-32,32) for z in (-20,20)]
    for index,(x,z,levels) in enumerate(locations):
        tint=(cream,blue,green)[index%3]
        roof=levels*4.5
        house=dict(x=x,z=z,levels=levels,roof=roof,ladders=[])
        city_houses.append(house)
        # All rooms are enclosed. Door openings, rather than invisible walls,
        # connect the street to interiors and ladder landings on each floor.
        for level in range(levels):
            y=level*4.5
            city_floor(x,y,z,rgb8(145,174,119),opening=level>0)
            block((x-9,y+2.1,z),(.35,4.2,16),tint)
            if level==0:
                # Street entrance is separate from the W-to-climb ladder shafts.
                for dz in (-4.8,4.8):
                    block((x+9,2.1,z+dz),(.35,4.2,6.4),tint)
                block((x+9,3.7,z),(.35,1,3.2),tint)
                label=sign('ENTRY',(x+9.24,3.25,z),rgb8(32,74,55),2)
                label.rotation_y=90
            else:
                block((x+9,y+2.1,z),(.35,4.2,16),tint)
            block((x,y+2.1,z+8),(18,4.2,.35),tint)
            # Private front facade: opaque walls and inset blue window panels.
            # The existing east-side ground-floor doorway remains the entrance.
            block((x,y+2.1,z-8),(18,4.2,.35),tint)
            for edge in (-1,1):
                block((x,y+4.18,z+edge*8),(18.4,.28,.4),blue,False)
                block((x+edge*9,y+4.18,z),(.4,.28,16),blue,False)
            for wx in (-5,0,5):
                block((x+wx,y+2.25,z-8.21),(1.9,2,.10),wood,False)
                block((x+wx,y+2.25,z-8.28),(1.55,1.65,.05),rgb8(57,103,140),False)
                block((x+wx,y+2.25,z-8.32),(.07,1.65,.04),cream,False)
                block((x+wx,y+2.25,z-8.33),(1.55,.07,.04),cream,False)
                block((x+wx,y+1.12,z-8.5),(2.1,.38,.65),wood,False)
                for dx in (-.65,0,.65):
                    sphere((x+wx+dx,y+1.48,z-8.5),(.65,.6,.55),
                           rgb8(86,150,64),parent=root)
                    sphere((x+wx+dx,y+1.78,z-8.5),(.18,.18,.18),
                           rgb8(233,165,100),parent=root)
            # Two rooms per floor with a broad connecting doorway.
            for dz,depth in ((-4.85,6.3),(4.85,6.3)):
                block((x,y+2.1,z+dz),(.25,4.2,depth),cream)
            block((x,y+3.75,z),(.25,.9,3.4),cream)
            # A pocket door gives the room privacy without blocking its only passage.
            for jamb in (-1.62,1.62):
                block((x,y+1.65,z+jamb),(.36,3.3,.16),wood)
            block((x,y+3.25,z),(.36,.16,3.4),wood)
            door=Entity(parent=root,position=(x,y,z))
            cube((0,1.64,0),(.18,3.12,3.08),wood,parent=door)
            for face in (-1,1):
                cube((face*.105,1.64,0),(.025,2.65,2.65),green,parent=door)
                cube((face*.15,1.45,-1.15),(.08,.32,.08),yellow,parent=door)
            door.closed_position=Vec3(x,y,z)
            door.open_amount=0
            door.is_privacy_door=True
            def update_door(d=door):
                center=d.closed_position
                nearby=any(abs(actor.y-center.y)<1.4
                           and abs(actor.x-center.x)<3.5
                           and abs(actor.z-center.z)<2.6
                           for actor in [player]+allies+enemies
                           if not actor.is_empty())
                d.open_amount=lerp(d.open_amount,1 if nearby else 0,min(1,time.dt*10))
                d.z=center.z+d.open_amount*3.25
            door.update=update_door
            # Furniture stays away from the three ladder entrances.
            if level%2==0:
                block((x-5,y+.45,z+4),(3.8,.9,1.4),rgb8(94,145,74))
                block((x-5,y+1.05,z+4.5),(3.8,.8,.35),rgb8(71,119,65))
                block((x-5,y+.4,z+1.7),(2.6,.8,1.2),wood)
                block((x+5,y+.8,z+4),(3,1.6,.6),wood)
                for dx in (-.8,0,.8):
                    block((x+5+dx,y+1.72,z+4),(.4,.35,.45),blue,False)
            else:
                block((x-5,y+.4,z+3),(3,.8,4.1),wood)
                block((x-5,y+.87,z+2.7),(2.85,.15,3.3),blue,False)
                block((x-5,y+.95,z+4.5),(2.4,.22,.65),cream,False)
                block((x+5,y+.8,z+4),(3.3,1.6,1.2),wood)
            plant(x+7,y,z+6)
            # Flat window panes inside; decorative dividers only on the exterior.
            for side in (-1,1):
                for dz in (-3,3):
                    for face in (-.19,.19):
                        block((x+side*9+face,y+2.45,z+dz),(.025,1.7,2.3),rgb8(59,105,135),False)
                        if side * face > 0:
                            block((x+side*9+face*1.03,y+2.45,z+dz),(.03,1.7,.08),cream,False)
            sign(('LOUNGE  |  KITCHEN' if level%2==0 else 'BEDROOM  |  STUDY'),
                 (x-4.5,y+3.35,z-7.78),cream,1.5)
        city_floor(x,roof,z,rgb8(139,179,139),opening=True)
        # Parapets leave centre openings aligned with the rooftop bridges.
        for side in (-1,1):
            for dx in (-5.5,5.5):
                rail(x+dx,roof,z+side*7.9,7)
            rail(x+side*8.9,roof,z,16,'z')
        plant(x-6,roof,z+4)
        plant(x+6,roof,z+4)
        block((x-5,roof+.4,z+1),(3,.8,1),wood)
        shop_name=('LEAF & THINGS','BLOOM CAFE','GREEN NOOK','ODDISH BOOKS')[index]
        block((x,3.5,z-8.28),(7,.85,.15),green,False)
        sign(shop_name,(x,3.5,z-8.39),cream,2.0)
        for stripe in range(8):
            canopy=block((x-3.5+stripe,2.95,z-9.1),(1,.12,1.8),
                         cream if stripe%2 else green,False)
            canopy.rotation_x=-10
        # Roof terrace furniture stays clear of the ladder and bridge approaches.
        block((x-4,roof+.65,z+3),(2.4,.18,2.4),wood)
        block((x-4,roof+.3,z+3),(.25,.6,.25),wood)
        block((x-4,roof+2,z+3),(.12,4,.12),wood)
        sphere((x-4,roof+4,z+3),(6,.65,6),cream,parent=root)
        for dx in (-2,2):
            block((x-4+dx,roof+.4,z+3),(1,.8,1),wood)
        for px in (-7,7):
            plant(x+px,roof,z+6)
        # One interior stairwell-sized shaft; each ladder connects adjacent floors.
        lx,shaft_z=x+5,z-4
        for level in range(levels):
            base,height=level*4.5,(level+1)*4.5
            for dx in (-.65,.65):
                block((lx+dx,base+2.75,shaft_z),(.12,5.5,.13),wood,False)
            for rung in range(12):
                block((lx,base+.2+rung*.38,shaft_z),(1.35,.08,.13),wood,False)
            entry=dict(name=f'HOME {index+1} '+('ROOF' if level+1==levels else f'FLOOR {level+2}'),
                       bottom=Vec3(lx,base+(.17 if level==0 else .05),shaft_z),top=Vec3(lx,height,shaft_z),
                       exit_top=Vec3(lx,height+.05,z-1.25),exit_bottom=Vec3(lx,base+(.17 if level==0 else .05),z-1.25),
                       patrol_center=Vec3(lx,height+.05,z),city=True,indoor=True)
            ladders.append(entry)
            house['ladders'].append(entry)
            instruction=sign('W UP / S DOWN',(lx,base+2.4,z-2.4),yellow,1.4)
            instruction.rotation_y=180

    # Two walkable rooftop bridges connect the middle neighbourhoods.
    for x in (-32,32):
        block((x,13.34,0),(3.5,.32,24.5),rgb8(116,150,98))
        for side in (-1,1):
            rail(x+side*1.65,13.5,0,24,'z')
    # Open-air stalls replace the detached homes, with wide grassy aisles.
    stall_sites=[(x,z) for x in (-36,-24,24,36) for z in (-62,62)]
    stall_sites += [(x,z) for x in (-65,65) for z in (-48,-32,32,48)]
    awnings=(rgb8(223,115,107),rgb8(89,163,188),yellow,green)
    for index,(x,z) in enumerate(stall_sites):
        tint=awnings[index%len(awnings)]
        # Counter and back shelf provide cover; the sides stay open.
        block((x,.65,z-1.7),(7,1.3,1.2),wood)
        block((x,1.35,z-1.7),(7.3,.15,1.4),cream)
        block((x,.9,z+1.8),(6.5,1.8,.6),wood)
        for dx in (-3.4,3.4):
            for dz in (-2.1,2.1):
                block((x+dx,1.7,z+dz),(.18,3.4,.18),wood)
        for stripe in range(8):
            stripe_color=tint if stripe%2==0 else cream
            block((x-3.5+stripe,3.5,z),(1,.16,5.2),stripe_color)
            block((x-3.5+stripe,3.22,z-2.55),(1,.5,.12),stripe_color,False)
        label=('BERRIES','FLOWERS','SEEDS','ODDISH GOODS')[index%4]
        sign(label,(x,2.65,z-2.65),rgb8(38,70,47),1.7)
        for dx in (-2.2,0,2.2):
            block((x+dx,1.55,z-1.7),(1.65,.3,.95),wood,False)
            for offset in (-.45,0,.45):
                sphere((x+dx+offset,1.85,z-1.7),(.38,.4,.38),
                       (rgb8(196,70,110),yellow,rgb8(96,174,76))[index%3],parent=root)
        plant(x+4.3,0,z+1.4)

    # A small plaza leaves broad streets around its fountain.
    block((0,.45,0),(6,.9,6),cream)
    block((0,.92,0),(5,.08,5),rgb8(82,175,211),False)
    block((0,1.4,0),(1.1,1.8,1.1),blue)
    plant(0,2.3,0)
    sign('ODDISH CITY',(0,5,-10),rgb8(246,242,198),5)
    for x in (-13,13):
        for z in (-70,-30,10,50):
            block((x,2.1,z),(.18,4.2,.18),wood)
            block((x,4.3,z),(.6,.5,.6),rgb8(255,231,158),False)
            plant(x+2,0,z)
    for x in (-13,13):
        for z in (-14,14):
            block((x,.8,z),(4,1.6,2),cream)
            block((x,1.65,z),(3.7,.7,1.8),rgb8(77,143,60),False)
    # Leafy neighbourhood gardens frame the market and grassy plaza.
    for tx in (-52,52):
        for tz in (-68,-12,12,68):
            block((tx,.4,tz),(3.8,.8,3.8),cream)
            block((tx,2.3,tz),(.6,4.6,.6),wood)
            for dx,dy,dz in ((0,0,0),(-1,0,.4),(1,.3,-.3),(0,1.2,0)):
                sphere((tx+dx,5+dy,tz+dz),(3.3,3.2,3.3),
                       rgb8(100,163,70),parent=root)
    for tx in (-8,8):
        for tz in (-8,8):
            block((tx,.3,tz),(3,.6,1.2),wood)
            for dx in (-1,0,1):
                sphere((tx+dx,.9,tz),(.8,.85,.8),green,parent=root)
                sphere((tx+dx,1.35,tz),(.22,.22,.22),yellow,parent=root)
    block((8,1.5,-10),(.2,3,.2),wood)
    for n,label in enumerate(('MARKET  >','PLAZA  <','ROOFTOPS  >')):
        block((8,2.8-n*.6,-10),(4,.5,.15),green,False)
        sign(label,(8,2.8-n*.6,-10.12),cream,1.2)

    # A walk-in shophouse: shop at the front, private living room at the back.
    sx,sz=65,0
    block((sx,-.10,sz),(12,.44,12),rgb8(145,174,119))
    spawn_obstacles.append((sx,sz,6,6))
    for side in (-1,1):
        block((sx+side*6,2.3,sz),(.35,4.6,12),cream)
        block((sx+side*3.85,2.3,sz-6),(4.3,4.6,.35),green)
    block((sx,4,sz-6),(3.4,1.2,.35),green)
    block((sx,2.3,sz+6),(12,4.6,.35),cream)
    block((sx,4.7,sz),(12.5,.3,12.5),blue)
    # Rear room doorway stays clear and is wide enough for the player.
    for side in (-1,1):
        block((sx+side*3.8,2.1,sz+1),(4.4,4.2,.25),cream)
    block((sx,3.8,sz+1),(3.2,.8,.25),cream)
    block((sx-3.8,.65,sz+3.8),(3,1.3,1.4),green)
    block((sx-3.8,1.3,sz+4.4),(3,1,.3),green)
    block((sx+3.5,.45,sz+3.6),(2.5,.9,3),wood)
    block((sx+3.5,.95,sz+3.6),(2.4,.15,2.9),blue,False)
    for side in (-1,1):
        block((sx+side*4.4,.7,sz-2.3),(2.3,1.4,3.3),wood)
        for dz in (-3.2,-2.3,-1.4):
            for dx in (-.5,.5):
                sphere((sx+side*4.4+dx,1.65,sz+dz),(.4,.45,.4),
                       yellow if side<0 else green,parent=root)
        block((sx+side*3.7,2.6,sz-6.22),(2.5,1.7,.08),blue,False)
    block((sx,4,sz-6.22),(8,.85,.15),wood,False)
    sign('ODDISH CORNER SHOP',(sx,4,sz-6.34),cream,2)
    for stripe in range(12):
        block((sx-5.5+stripe,3.4,sz-6.9),(1,.15,1.8),
              cream if stripe%2 else green,False)
    plant(sx-7,0,sz-5)
    plant(sx+7,0,sz-5)

    # Oddish-sized parked cars: small cabins, four wheels and clear road space.
    car_sites=((-6,-66),(6,-48),(-6,34),(6,66),(-49,-22),(49,40),(-49,46),(49,-48))
    car_colors=(rgb8(103,169,205),rgb8(226,135,102),rgb8(165,190,106),yellow)
    for index,(cx,cz) in enumerate(car_sites):
        paint=car_colors[index%4]
        # Raised chassis does not touch the ground, so register its full footprint
        # explicitly. Include the wheels so spawns cannot land inside the car.
        spawn_obstacles.append((cx,cz,1.4,1.95))
        block((cx,.65,cz),(2.3,.8,3.6),paint)
        block((cx,1.35,cz+.15),(1.95,.8,1.8),paint)
        block((cx,1.43,cz-.78),(1.65,.55,.06),rgb8(53,93,112),False)
        block((cx,1.43,cz+1.08),(1.65,.55,.06),rgb8(53,93,112),False)
        for side in (-1,1):
            block((cx+side*.99,1.43,cz+.15),(.05,.55,1.4),rgb8(53,93,112),False)
            for dz in (-1.1,1.1):
                sphere((cx+side*1.14,.43,cz+dz),(.38,.8,.8),rgb8(35,42,43),parent=root)
                sphere((cx+side*1.34,.43,cz+dz),(.06,.38,.38),cream,parent=root)
            block((cx+side*.7,.75,cz-1.83),(.45,.28,.06),rgb8(245,223,147),False)
            block((cx+side*.7,.75,cz+1.83),(.45,.22,.06),rgb8(178,66,60),False)
        block((cx,.4,cz-1.84),(2,.18,.12),wood,False)

    # Short meadow grass replaces the pale paving outdoors, not indoor walkways.
    rng=random.Random(613)
    vertices=[]
    for _ in range(16000):
        gx,gz=rng.uniform(-87,87),rng.uniform(-87,87)
        if any(abs(gx-h['x'])<9.5 and abs(gz-h['z'])<8.5 for h in city_houses):
            continue
        if any(abs(gx-ox)<hx+.2 and abs(gz-oz)<hz+.2 for ox,oz,hx,hz in spawn_obstacles):
            continue
        height=rng.uniform(.12,.32)
        for dx,dz in ((.07,0),(0,.07)):
            vertices.extend(((gx-dx,.08,gz-dz),(gx+dx,.08,gz+dz),(gx+.05,height+.08,gz)))
    Entity(parent=root,model=Mesh(vertices=vertices,normals=[(0,1,0)]*len(vertices),mode='triangle'),
           color=rgb8(103,169,69),shader=surface_shader,double_sided=True)
    # Batch unchanged static visuals by colour and neighbourhood. Keep original
    # collision entities and moving doors separate, so physics stays identical.
    static_parts=[e for e in scene.entities if e not in before and e.parent is root
                  and e.model is not None and e.shader == surface_shader
                  and not isinstance(e,Text) and not callable(getattr(e,'update',None))]
    batches={}
    for part in static_parts:
        key=(int(math.floor(part.x/32)),int(math.floor(part.z/32)),
             tuple(part.color),part.double_sided)
        if key not in batches:
            batches[key]=Entity(parent=root,shader=surface_shader,
                                color=part.color,double_sided=part.double_sided)
        batch=batches[key]
        visual=part.model.copy_to(batch)
        visual.set_mat(part.model.get_mat(batch))
        part.model.hide()
        # Static objects do not need per-frame shader callbacks or input checks.
        part.ignore=True
    for batch in batches.values():
        tint=Vec4(batch.color)
        batch.flatten_strong()
        # flatten bakes colour into vertices; this shader uses ColorScale instead.
        batch.set_color_scale(tint)
    root.static_batch_count=len(batches)
    root.static_part_count=len(static_parts)
    entities=[e for e in scene.entities if e not in before and e is not root]
    map_data['Oddish City']=(root,entities,list(ladders),list(spawn_obstacles))


def build_grassy_field():
    global ladders, spawn_obstacles
    before = set(scene.entities)
    ladders, spawn_obstacles = [], []
    cube((0, -.4, 0), (180, .8, 180), rgb8(56, 116, 37), collider='box')
    # Earth trails divide thick meadow grass into readable routes.
    cube((0, .015, 0), (7, .025, 178), rgb8(105, 143, 64))
    cube((0, .018, 0), (178, .025, 5), rgb8(97, 133, 61))
    rng = random.Random(812)
    for tint in ((57, 146, 41), (93, 176, 47), (126, 186, 59)):
        vertices = []
        for _ in range(14000):
            x, z = rng.uniform(-87, 87), rng.uniform(-87, 87)
            if abs(x) < 3.8 or abs(z) < 2.8:
                continue
            height = rng.uniform(.25, .8)
            width = rng.uniform(.06, .14)
            for dx, dz in ((width, 0), (0, width)):
                vertices.extend(((x-dx, .02, z-dz), (x+dx, .02, z+dz),
                                 (x + .12, height, z + .06)))
        mesh = Mesh(vertices=vertices, normals=[(0, 1, 0)] * len(vertices), mode='triangle', static=True)
        Entity(model=mesh, color=rgb8(*tint), double_sided=True, shader=surface_shader)
    for x, z in ((-24, -25), (24, 25), (-62, 35), (62, -35)):
        make_tower(x, z, 10, 'MEADOW LOOKOUT')
    for _ in range(65):
        x, z = rng.uniform(-80, 80), rng.uniform(-80, 80)
        if abs(x) < 12 or any(distance_xz(Vec3(x, 0, z), l['bottom']) < 12 for l in ladders):
            continue
        h = rng.uniform(5, 8)
        cube((x, h/2, z), (.85, h, .85), rgb8(100, 72, 42), collider='box')
        spawn_obstacles.append((x, z, .55, .55))
        for dx, dy, dz, size in ((0, 0, 0, 5), (-1.4, -.8, .2, 3.8), (1.2, -.4, -.5, 4)):
            sphere((x+dx, h+dy, z+dz), (size, size*.8, size), rgb8(57, rng.randrange(120, 170), 43))
    for x, z in ((-13,-12), (15,14), (-40,8), (38,-8), (-12,52), (18,-57)):
        sphere((x, 1, z), (4, 2, 3), rgb8(127, 139, 114), collider='box')
        spawn_obstacles.append((x,z,2,1.5))
    entities = [e for e in scene.entities if e not in before]
    root = Entity()
    for e in entities:
        if e.parent == scene:
            e.parent = root
    map_data['Grassy Field'] = (root, entities, list(ladders), list(spawn_obstacles))


def apply_brightness():
    global brightness_setting
    brightness_setting = round(brightness_slider.value, 2)
    if 'menu_art' in globals():
        for art in menu_art.children:
            art.color = art.base_tint * color.Color(brightness_setting, brightness_setting, brightness_setting, 1)
    for e in scene.entities:
        if e.shader == surface_shader:
            e.set_shader_input('brightness', brightness_setting)
    base = (114, 176, 212) if selected_map in ('Grassy Field', 'Oddish City') else (6, 9, 16)
    window.color = rgb8(*(min(255, int(c * brightness_setting)) for c in base))


def nearby_solids(point, radius=0):
    """Return only nearby collision boxes, retaining exact collision checks."""
    found={}
    for gx in range(math.floor((point.x-radius)/12),math.floor((point.x+radius)/12)+1):
        for gz in range(math.floor((point.z-radius)/12),math.floor((point.z+radius)/12)+1):
            for index in solid_grid.get((gx,gz),()):
                found[index]=solid_bounds[index]
    return found.values()


def batch_static_map(name):
    root,entities,_,_=map_data[name]
    groups={}
    for part in entities:
        if (part.model is None or part.shader != surface_shader
                or isinstance(part,Text) or callable(getattr(part,'update',None))):
            continue
        pos=part.world_position
        # Preserve the object colour, just like the Oddish City batches.
        # Ursina stores this on the model, not on the parent Entity node.
        tint=Vec4(part.color)
        key=(math.floor(pos.x/32),math.floor(pos.z/32),tuple(tint),part.double_sided)
        if key not in groups:
            groups[key]=Entity(parent=root,shader=surface_shader,color=color.Color(*tint),
                               double_sided=part.double_sided)
        batch=groups[key]
        visual=part.model.copy_to(batch)
        visual.set_mat(part.model.get_mat(batch))
        part.model.hide()
        part.ignore=True
    for batch in groups.values():
        tint=Vec4(batch.color)
        batch.flatten_strong()
        batch.set_color_scale(tint)
    entities.extend(groups.values())


def select_map(name):
    global selected_map, ladders, spawn_obstacles, solid_bounds, solid_grid
    selected_map = name
    for key, (root, entities, _, _) in map_data.items():
        active = key == name
        root.enabled = active
        for e in entities:
            if e.collider:
                e.collision = active
    solid_bounds = []
    for e in map_data[name][1]:
        if not isinstance(e.collider, BoxCollider):
            continue
        center, size = Vec3(e.collider.center), Vec3(e.collider.size)
        corners = [scene.get_relative_point(e, center + Vec3(x*size.x, y*size.y, z*size.z))
                   for x in (-.5,.5) for y in (-.5,.5) for z in (-.5,.5)]
        low = Vec3(*(min(v[i] for v in corners) for i in range(3)))
        high = Vec3(*(max(v[i] for v in corners) for i in range(3)))
        solid_bounds.append((low, high))
    solid_grid={}
    for index,(low,high) in enumerate(solid_bounds):
        for gx in range(math.floor(low.x/12),math.floor(high.x/12)+1):
            for gz in range(math.floor(low.z/12),math.floor(high.z/12)+1):
                solid_grid.setdefault((gx,gz),[]).append(index)
    player.traverse_target = map_data[name][0]
    ladders = map_data[name][2]
    spawn_obstacles = map_data[name][3]
    for key, button in map_buttons.items():
        button.color = rgb8(44, 149, 112) if key == name else rgb8(39, 54, 77)
    apply_brightness()


def start_game():
    global in_menu, gravity_setting
    gravity_setting = round(gravity_slider.value, 2)
    in_menu = False
    menu.enabled = False
    gravity_slider.dragging = False
    brightness_slider.dragging = False
    for item in hud_items:
        item.enabled = True
    for pickup in pickups:
        pickup.enabled = True
    restart_game()
    apply_brightness()


def show_menu():
    global game_over, in_menu, round_id, pending_spawns
    in_menu = True
    game_over = True
    round_id += 1
    pending_spawns = 0
    reset_aim()
    player.reset_climbing()
    player.enabled = False
    mouse.locked = False
    mouse.visible = True
    for item in hud_items:
        item.enabled = False
    weapon_root.enabled = False
    hip_crosshair.enabled = False
    game_over_text.enabled = False
    for enemy in enemies[:]:
        destroy(enemy)
    enemies.clear()
    for friend in allies[:]:
        destroy(friend)
    allies.clear()
    for pickup in pickups:
        pickup.enabled = False
    menu.enabled = True
    gravity_slider.dragging = False
    brightness_slider.dragging = False
    layout_menu()


class MenuSlider(Entity):
    """Screen-space slider: no world drag plane or scene collision dependency."""
    def __init__(self, min, max, default, **kwargs):
        super().__init__(**kwargs)
        self.min, self.max = min, max
        self.track_width = .31
        self.dragging = False
        self.on_value_changed = None
        Entity(parent=self, model='quad', origin_x=-.5, scale=(self.track_width, .014),
               color=rgb8(11, 35, 24), z=-.01)
        self.fill = Entity(parent=self, model='quad', origin_x=-.5, scale=(.1, .014),
                           color=rgb8(138, 219, 105), z=-.02)
        self.knob = Entity(parent=self, model='quad', scale=(.026, .045),
                           color=rgb8(237, 255, 198), z=-.03)
        self.readout = Text(parent=self, origin=(0,0), x=self.track_width/2, y=.038,
                            scale=.78, color=rgb8(237,255,209))
        Button(parent=self, text='-', x=-.05, scale=(.05,.05), z=-.03,
               color=rgb8(59,104,66), on_click=Func(self.adjust, -.05))
        Button(parent=self, text='+', x=self.track_width+.05, scale=(.05,.05), z=-.03,
               color=rgb8(59,104,66), on_click=Func(self.adjust, .05))
        self.value = default

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        # Round to the displayed precision and keep both ends reachable.
        self._value = round(clamp(round(value / .05) * .05, self.min, self.max), 2)
        t = (self._value-self.min) / (self.max-self.min)
        self.knob.x = t * self.track_width
        self.fill.scale_x = max(.0001, self.knob.x)
        self.readout.text = f'{self._value:.2f}x'
        if self.on_value_changed:
            self.on_value_changed()

    def adjust(self, amount):
        self.value += amount

    def pointer_local(self):
        return self.get_relative_point(camera.ui, Vec3(mouse.x, mouse.y, 0))

    def set_from_pointer(self, point):
        self.value = lerp(self.min, self.max, clamp(point.x / self.track_width, 0, 1))

    def input(self, key):
        if not in_menu or not self.enabled or self.has_disabled_ancestor():
            self.dragging = False
            return
        if key == 'left mouse up':
            self.dragging = False
        elif key == 'left mouse down':
            point = self.pointer_local()
            if -.015 <= point.x <= self.track_width+.015 and abs(point.y) <= .033:
                self.dragging = True
                self.set_from_pointer(point)

    def update(self):
        if self.dragging and in_menu:
            self.set_from_pointer(self.pointer_local())


def menu_polygon(parent, points, tint, z):
    # UI artwork has no colliders, so it cannot intercept the menu controls.
    mesh = Mesh(vertices=[(x,y,0) for x,y in points],
                triangles=[(0,i,i+1) for i in range(1,len(points)-1)], mode='triangle')
    return Entity(parent=parent, model=mesh, color=tint, z=z, double_sided=True)


def menu_ellipse(parent, x, y, width, height, tint, z=0, angle=0):
    points = [(math.cos(i*math.tau/48)*.5, math.sin(i*math.tau/48)*.5) for i in range(48)]
    entity = menu_polygon(parent, points, tint, z)
    entity.position = (x,y,z)
    entity.scale = (width,height,1)
    entity.rotation_z = angle
    return entity


def draw_menu_oddish(parent, x, y, size, flip=1):
    picture = Entity(parent=parent, position=(x,y,.07), scale=size)
    menu_ellipse(picture,0,-.58,1.22,.19,rgb8(31,80,37),z=.04)
    # Five pointed leaves, with curved outlines and fine central veins.
    for angle, length in ((-65,.99),(-32,1.22),(0,1.3),(34,1.18),(65,.98)):
        leaf = Entity(parent=picture, position=(0,.28,.025), rotation_z=angle*flip)
        menu_polygon(leaf, [(0,0),(-.22,.28),(-.26,.64),(-.16,length*.89),
                            (0,length),(.16,length*.86),(.25,.58),(.19,.22)], rgb8(45,119,36), .005)
        menu_polygon(leaf, [(0,.035),(-.16,.30),(-.19,.63),(-.11,length*.86),
                            (0,length-.04),(.11,length*.82),(.18,.56),(.13,.23)], rgb8(101+int(abs(angle)/3),184,55), 0)
        menu_polygon(leaf, [(-.009,.10),(.009,.10),(.013,length*.86),(0,length-.04)], rgb8(180,224,98), -.005)
    for foot_x, angle in ((-.22,-15),(.22,15)):
        menu_ellipse(picture,foot_x,-.46,.28,.22,rgb8(49,115,155),z=.005,angle=angle*flip)
        menu_ellipse(picture,foot_x-.02,-.44,.14,.09,rgb8(83,154,182),z=0,angle=angle*flip)
    menu_ellipse(picture,0,0,1.03,.96,rgb8(39,86,123),z=-.012)
    menu_ellipse(picture,-.025,.035,.94,.86,rgb8(71,139,173),z=-.018)
    menu_ellipse(picture,-.20,.23,.37,.21,rgb8(100,168,192),z=-.02,angle=20)
    for eye_x in (-.23,.23):
        menu_ellipse(picture,eye_x,.08,.135,.16,rgb8(31,50,74),z=-.026)
        menu_ellipse(picture,eye_x,.09,.087,.115,rgb8(183,60,88),z=-.028)
        menu_ellipse(picture,eye_x-.018,.12,.04,.044,rgb8(255,247,230),z=-.03)
    menu_ellipse(picture,0,-.13,.16,.145,rgb8(61,58,90),z=-.026)
    menu_ellipse(picture,0,-.15,.11,.08,rgb8(244,151,165),z=-.028)
    return picture


def build_menu_art(parent):
    Entity(parent=parent, model='quad', scale=(4,2), color=rgb8(148,209,178), z=.5)
    menu_ellipse(parent,-.7,.33,.22,.22,rgb8(248,243,170),z=.47)
    menu_ellipse(parent,-.65,-.18,2.5,.9,rgb8(94,158,78),z=.44)
    menu_ellipse(parent,.8,-.26,2.8,1.1,rgb8(65,132,60),z=.42)
    Entity(parent=parent, model='quad', y=-.42, scale=(4,.65), color=rgb8(51,110,49), z=.40)
    rng = random.Random(121)
    for tint, depth in ((rgb8(66,143,54),.37),(rgb8(107,170,65),.35),(rgb8(147,195,84),.33)):
        verts=[]
        for _ in range(500):
            x,y=rng.uniform(-1.5,1.5),rng.uniform(-.62,-.15)
            h=rng.uniform(.028,.10)
            verts.extend(((x-.01,y,0),(x+.01,y,0),(x+rng.uniform(-.03,.03),y+h,0)))
        Entity(parent=parent, model=Mesh(vertices=verts,mode='triangle'), color=tint, z=depth, double_sided=True)
    draw_menu_oddish(parent,-.715,-.16,.27,1)
    draw_menu_oddish(parent,.715,-.18,.245,-1)
    for x,y in ((-.82,-.37),(.83,-.36),(-.58,-.42),(.64,-.4)):
        for angle in range(0,360,72):
            a=math.radians(angle)
            menu_ellipse(parent,x+math.cos(a)*.015,y+math.sin(a)*.015,.023,.023,rgb8(250,246,190),z=.06)
        menu_ellipse(parent,x,y,.015,.015,rgb8(250,190,70),z=.05)
    for child in parent.children:
        child.base_tint = color.Color(child.color)


def layout_menu():
    # Keep controls and the two portraits visible in narrow windows too.
    menu.scale = min(1, camera.aspect_ratio / 1.78)



# Build both environments once; inactive map colliders are explicitly disabled.
build_grassy_field()
build_oddish_city()
batch_static_map('Neon Zone')
batch_static_map('Grassy Field')
hud_items = [score_text, wave_text, enemy_text, kills_text, headshot_text, health_text, ammo_text,
             status_text, controls_text, ladder_hint_text, hp_background, hp_bar, ally_panel, ally_text] + ally_segments
menu = Entity(parent=camera.ui)
menu_art = Entity(parent=menu)
menu_content = Entity(parent=menu)
build_menu_art(menu_art)
Entity(parent=menu_content, model='quad', scale=(1.04, .86), color=rgb8(20, 54, 39), z=.15)
Entity(parent=menu_content, model='quad', scale=(1.0, .82), color=rgb8(27, 65, 45), z=.14)
Text(parent=menu_content, text='ODDISH BATTLEFIELD', origin=(0, 0), y=.34, scale=1.65, color=rgb8(221, 255, 169))
Text(parent=menu_content, text='Choose your battlefield', origin=(0, 0), y=.255, scale=.9)
map_buttons = {}
for name, x in (('Neon Zone', -.315), ('Grassy Field', 0), ('Oddish City', .315)):
    map_buttons[name] = Button(parent=menu_content, text=name, x=x, y=.17, scale=(.295,.075),
                               on_click=Func(select_map, name))
Text(parent=menu_content, text='GRAVITY', x=-.45, y=.07, scale=.8)
gravity_slider = MenuSlider(parent=menu_content, min=.35, max=1.8, default=1, x=-.08, y=.04)
Text(parent=menu_content, text='Lower gravity = higher jumps', x=-.45, y=-.012, scale=.7, color=rgb8(193, 226, 168))
Text(parent=menu_content, text='BRIGHTNESS', x=-.45, y=-.085, scale=.8)
brightness_slider = MenuSlider(parent=menu_content, min=.5, max=1.6, default=1, x=-.08, y=-.115)
brightness_slider.on_value_changed = apply_brightness
Button(parent=menu_content, text='PLAY', y=-.23, scale=(.46,.077), color=rgb8(65, 156, 75), on_click=start_game)
Text(parent=menu_content, text='Shift: scope   |   W / S: climb   |   Esc: menu', origin=(0,0), y=-.305, scale=.72)
Text(parent=menu_content, text='Blue: ammo +60   |   White: health +20', origin=(0,0), y=-.346, scale=.68)
Button(parent=menu_content, text='Quit', x=.41, y=-.376, scale=(.12,.04), color=rgb8(49, 91, 57), on_click=application.quit)
select_map('Neon Zone')
for _ in range(8):
    pickups.append(AmmoPickup((0, 0, 0)))
for _ in range(6):
    pickups.append(HealthPickup((0, 0, 0)))
for pickup in pickups:
    pickup.reset()
update_ammo()
camera.fov = NORMAL_FOV
show_menu()
app.run()
#an oddish was made into oddish juice
#oddish comment: im not a grass!

