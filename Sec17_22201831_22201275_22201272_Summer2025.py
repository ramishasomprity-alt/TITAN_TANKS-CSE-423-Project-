from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import math
import time
import random


quadric = None

# Window size constants for elements like the minimap
WINDOW_WIDTH, WINDOW_HEIGHT = 1200, 900

# Constants and game parameters

grid_size = 1500
wall_height = 200
max_small_tanks = 6
bomb_warning_time = 2.0
idle_bomb_trigger_time = 8.0
wave_delay = 5.0

# Healing by resting
heal_idle_start = 2.5
heal_rate_per_sec = 6.0

# Player combat
bullet_speed = 50.0
bullet_radius = 4.0
base_bullet_damage = 28
base_fire_cooldown = 0.35
rapid_fire_cooldown = 0.12

# Enemy combat
enemy_bullet_speed = 42.0
enemy_bullet_radius = 4.0
enemy_bullet_damage = 9
small_fire_cooldown_base = 1.75
small_fire_cooldown_random = 1.5
small_fire_range = 360.0
small_tank_aim_duration = 0.6 

# Power ups
powerup_spawn_interval = 12.0
powerup_pick_radius = 35.0
invincibility_duration = 6.0
rapid_fire_duration = 8.0
damage_boost_duration = 10.0
health_pu_amount = 40
powerup_lifetime = 25.0

# Protective shield
shield_radius = 26.0
shield_energy_max = 100.0
shield_drain_rate = 35.0
shield_recharge_rate = 18.0
shield_spark_ttl = 0.35

# Blocks
block_count = 18
block_half = 25
block_health = 85
block_respawn_interval = 12.0

# Collision 
player_radius = 14
small_tank_radius = 14
big_tank_radius = 40


# Player and camera

player = {
    'player_pos': [0, 0, 0],
    'player_angle': 0,
    'player_health': 100,
    'player_max_health': 100,
    'player_score': 0,
    'player_last_move_time': time.time(),
    'player_speed': 6,
    'last_fire_time': 0.0,
    'fire_cooldown': base_fire_cooldown,
    'damage': base_bullet_damage,
    'rapid_fire_until': 0.0,
    'damage_boost_until': 0.0,
    'invincible_until': 0.0,
    'shield_energy': shield_energy_max,
    'shield_active': False,
    'cheat_mode': False 
}

camera = {
    'angle': 45,
    'height': 400,
    'distance': 500,
    'height_offset': 0,
    'mode': 'third_person'
}


# Game state

game_state = {
    'big_tank': None,
    'big_tank_spawn_time': 0,
    'big_tank_stuck_accum': 0.0,
    'small_tanks': [],
    'wave_number': 1,
    'next_wave_time': 0,
    'falling_bombs': [],
    'last_idle_bomb_spawn': 0,
    'game_over': False,
    'game_paused': False,
    'game_start_time': time.time(),
    'bullets': [],
    'enemy_bullets': [],
    'blocks': [],
    'powerups': [],
    'last_powerup_spawn': 0.0,
    'next_boss_time': 0.0,
    'last_update_time': time.time(),
    'last_block_spawn': 0.0,
    'shield_sparks': [],
    'game_over_animation_start_time': None
}


# Entities

def create_big_tank():
    angle = random.uniform(0, 2 * math.pi)
    distance = 400
    return {
        'x': distance * math.cos(angle),
        'z': distance * math.sin(angle),
        'y': 0,
        'speed': 1.0,
        'size': big_tank_radius,
        'angle': 0,
        'health': 450
    }

def create_small_tank():
    angle = random.uniform(0, 2 * math.pi)
    distance = random.uniform(250, 400)
    return {
        'x': distance * math.cos(angle),
        'z': distance * math.sin(angle),
        'y': 0,
        'speed': 1.8,
        'size': small_tank_radius,
        'angle': 0,
        'health': 70,
        'next_fire_time': time.time() + random.uniform(1.0, 3.0),
        'state': 'chasing',
        'aim_start_time': 0,
        'target_pos': (0, 0)
    }

def create_bomb(x, z):
    return {
        'x': x,
        'z': z,
        'y': 250,
        'target_y': 0,
        'warning_time': time.time(),
        'falling': False,
        'exploded': False,
        'explosion_time': 0
    }

def create_block():
    half_grid = grid_size / 2 - 150
    for _ in range(200):
        x = random.uniform(-half_grid, half_grid)
        z = random.uniform(-half_grid, half_grid)
        if abs(x) + abs(z) > 300:
            too_close = False
            for b in game_state['blocks']:
                if abs(x - b['x']) < (block_half * 2.5) and abs(z - b['z']) < (block_half * 2.5):
                    too_close = True
                    break
            if not too_close:
                return {'x': x, 'y': 0, 'z': z, 'half': block_half, 'health': block_health}
    return {'x': 0, 'y': 0, 'z': grid_size * 0.25, 'half': block_half, 'health': block_health}

def create_powerup(ptype=None, x=None, z=None):
    kinds = ['health', 'rapid', 'damage', 'invincible']
    if ptype is None:
        ptype = random.choice(kinds)

    half_grid = grid_size / 2 - 150
    tries = 120
    while tries > 0:
        px = x if x is not None else random.uniform(-half_grid, half_grid)
        pz = z if z is not None else random.uniform(-half_grid, half_grid)
        inside_block = False
        for b in game_state['blocks']:
            if abs(px - b['x']) <= b['half'] + 10 and abs(pz - b['z']) <= b['half'] + 10:
                inside_block = True
                break
        if not inside_block:
            break
        tries -= 1

    return {'type': ptype, 'x': px, 'y': 8, 'z': pz, 'spawn_time': time.time()}

def create_bullet():
    ang = math.radians(player['player_angle'])
    dirx, dirz = math.sin(ang), math.cos(ang)
    speed_boost = 1.8
    vx = dirx * bullet_speed * speed_boost
    vz = dirz * bullet_speed * speed_boost
    bx = player['player_pos'][0] + 20 * dirx
    bz = player['player_pos'][2] + 20 * dirz
    return {
        'x': bx, 'y': 20, 'z': bz,
        'vx': vx, 'vz': vz,
        'r': bullet_radius,
        'spawn_time': time.time(),
        'damage': player['damage']
    }

def create_enemy_bullet(x, z, tx, tz):
    dx = tx - x
    dz = tz - z
    dist = max(1e-3, math.hypot(dx, dz))
    dirx = dx / dist
    dirz = dz / dist
    vx = dirx * enemy_bullet_speed
    vz = dirz * enemy_bullet_speed
    return {
        'x': x + dirx * 18.0,
        'y': 20,
        'z': z + dirz * 18.0,
        'vx': vx,
        'vz': vz,
        'r': enemy_bullet_radius,
        'damage': enemy_bullet_damage
    }


#

def draw_flat_shaded_cube(size=1.0):
    half = size / 2.0
    v = [
        [-half, -half,  half], [ half, -half,  half], [ half,  half,  half], [-half,  half,  half],
        [-half, -half, -half], [ half, -half, -half], [ half,  half, -half], [-half,  half, -half],
    ]
    faces = [
        ([0, 1, 2, 3], (0.6, 0.85, 1.0)),
        ([1, 5, 6, 2], (0.52, 0.78, 1.0)),
        ([5, 4, 7, 6], (0.52, 0.78, 1.0)),
        ([4, 0, 3, 7], (0.52, 0.78, 1.0)),
        ([3, 2, 6, 7], (0.6, 0.85, 1.0)),
        ([4, 5, 1, 0], (0.4, 0.6, 0.8)),
    ]
    glBegin(GL_QUADS)
    for idxs, color in faces:
        glColor3f(*color)
        for i in idxs:
            glVertex3fv(v[i])
    glEnd()

def draw_ring(inner_r=12.0, outer_r=22.0, slices=32):
    global quadric
    height = 0.1
    gluCylinder(quadric, outer_r, outer_r, height, slices, 1)
    gluCylinder(quadric, inner_r, inner_r, height, slices, 1)

def draw_player():
    glPushMatrix()
    glTranslatef(player["player_pos"][0], player["player_pos"][1], player["player_pos"][2])
    glRotatef(player["player_angle"], 0, 1, 0)
    glColor3f(0.0, 0.75, 0.65)
    glPushMatrix()
    glTranslatef(0, 20, 0)
    glScalef(15, 20, 10)
    glutSolidCube(1)
    glPopMatrix()
    glColor3f(1.0, 1.0, 1.0)
    glPushMatrix()
    glTranslatef(0, 35, 0)
    gluSphere(quadric, 8, 16, 16)
    glPopMatrix()
    glColor3f(0.0, 0.5, 0.45)
    glPushMatrix()
    glTranslatef(0, 25, 10)
    gluCylinder(quadric, 2, 1.5, 20, 8, 1)
    glPopMatrix()
    glPopMatrix()

def draw_shield():
    if not player['shield_active']:
        return
    glPushMatrix()
    glTranslatef(player['player_pos'][0], player['player_pos'][1] + 15, player['player_pos'][2])
    size_pulse = 1.0 + 0.05 * math.sin(time.time() * 4.0)
    glColor3f(0.3, 0.9, 1.0)
    gluSphere(quadric, shield_radius * size_pulse, 20, 20)
    glPopMatrix()

def draw_big_tank(tank):
    glPushMatrix()
    glTranslatef(tank['x'], tank["y"], tank["z"])
    glRotatef(tank["angle"], 0, 1, 0)
    glColor3f(0.29, 0.0, 0.51)
    glPushMatrix()
    glTranslatef(0, 30, 0)
    glScalef(50, 30, 40)
    glutSolidCube(1)
    glPopMatrix()
    glColor3f(0.2, 0.0, 0.35)
    glPushMatrix()
    glTranslatef(0, 50, 0)
    gluSphere(quadric, 20, 16, 16)
    glPopMatrix()
    glColor3f(0.15, 0.0, 0.25)
    glPushMatrix()
    glTranslatef(0, 50, 25)
    gluCylinder(quadric, 5, 3, 40, 12, 1)
    glPopMatrix()
    glColor3f(0.11, 0.11, 0.11)
    for side in [-1, 1]:
        glPushMatrix()
        glTranslatef(30 * side, 10, 0)
        glScalef(10, 15, 45)
        glutSolidCube(1)
        glPopMatrix()
    glPopMatrix()

def draw_small_tank(tank):
    glPushMatrix()
    glTranslatef(tank['x'], tank['y'], tank['z'])
    glRotatef(tank['angle'], 0, 1, 0)
    base_color = [0.78, 0.12, 0.22]
    if tank['state'] == 'aiming':
        flash = 0.5 + 0.5 * abs(math.sin(time.time() * 10.0))
        base_color[0] = 0.78 + 0.22 * flash
    glColor3f(base_color[0], base_color[1], base_color[2])
    glPushMatrix()
    glTranslatef(0, 15, 0)
    glScalef(20, 15, 18)
    glutSolidCube(1)
    glPopMatrix()
    glColor3f(0.6, 0.1, 0.18)
    glPushMatrix()
    glTranslatef(0, 25, 0)
    gluSphere(quadric, 8, 12, 12)
    glPopMatrix()
    glColor3f(0.11, 0.11, 0.11)
    glPushMatrix()
    glTranslatef(0, 25, 10)

    gluCylinder(quadric, 2, 1.5, 15, 8, 1)
    glPopMatrix()
    glPopMatrix()

def draw_bomb(bomb):
    if not bomb["falling"]:
        glPushMatrix()
        glTranslatef(bomb['x'], 1, bomb['z'])
        glColor3f(0.1, 0.1, 0.1)
        glBegin(GL_QUADS)
        glVertex3f(-20, 0, -20); glVertex3f(20, 0, -20)
        glVertex3f(20, 0, 20); glVertex3f(-20, 0, 20)
        glEnd()
        time_left = bomb_warning_time - (time.time() - bomb["warning_time"])
        if time_left > 0:
            flash = abs(math.sin(time.time() * 15)) > 0.5
            glColor3f(1, 0, 0) if flash else glColor3f(1, 1, 0)
            countdown_size = (time_left / bomb_warning_time) * 15
            glBegin(GL_QUADS)
            glVertex3f(-countdown_size, 0.1, -countdown_size); glVertex3f(countdown_size, 0.1, -countdown_size)
            glVertex3f(countdown_size, 0.1, countdown_size); glVertex3f(-countdown_size, 0.1, countdown_size)
            glEnd()
        glPopMatrix()
    else:
        glPushMatrix()
        glTranslatef(bomb['x'], bomb['y'], bomb['z'])
        glColor3f(0.2, 0.2, 0.2)
        gluSphere(quadric, 10, 12, 12)
        glPopMatrix()

    if bomb["exploded"]:
        glPushMatrix()
        glTranslatef(bomb['x'], 10, bomb['z'])
        explosion_time = time.time() - bomb['explosion_time']
        if explosion_time < 0.2:
            glColor3f(1, 1, 0.2)
        elif explosion_time < 0.5:
            glColor3f(1, 0.5, 0)
        else:
            fade = max(0, 1.0 - (explosion_time - 0.5) / 0.5)
            glColor3f(0.4 * fade, 0.4 * fade, 0.4 * fade)
        explosion_scale = explosion_time * 40
        glScalef(explosion_scale, explosion_scale, explosion_scale)
        gluSphere(quadric, 1, 12, 12)
        glPopMatrix()

def draw_block(b):
    glPushMatrix()
    glTranslatef(b['x'], 0.15, b['z'])
    shadow_half = b['half'] * 1.15
    glColor3f(0.1, 0.1, 0.1)
    glBegin(GL_QUADS)
    glVertex3f(-shadow_half, 0.0, -shadow_half); glVertex3f(shadow_half, 0.0, -shadow_half)
    glVertex3f(shadow_half, 0.0,  shadow_half); glVertex3f(-shadow_half, 0.0,  shadow_half)
    glEnd()
    glPopMatrix()
    glPushMatrix()
    glTranslatef(b['x'], b['y'] + b['half'], b['z'])
    glScalef(b['half'] * 2, b['half'] * 2, b['half'] * 2)
    draw_flat_shaded_cube(1.0)
    glPopMatrix()

def draw_powerup(p):
    t = time.time()
    bob = math.sin(t * 3.0 + (p['x'] + p['z']) * 0.02) * 2.5
    spin = (t * 90.0) % 360.0

    glPushMatrix()
    glTranslatef(p['x'], 0.12, p['z'])
    pulse_factor = 0.7 + 0.3 * (0.5 + 0.5 * math.sin(t * 4.0))
    if p['type'] == 'health':
        glColor3f(0.1 * pulse_factor, 0.9 * pulse_factor, 0.2 * pulse_factor)
    elif p['type'] == 'rapid':
        glColor3f(0.95 * pulse_factor, 0.95 * pulse_factor, 0.2 * pulse_factor)
    elif p['type'] == 'damage':
        glColor3f(0.2 * pulse_factor, 0.6 * pulse_factor, 1.0 * pulse_factor)
    else:
        glColor3f(1.0 * pulse_factor, 0.6 * pulse_factor, 0.1 * pulse_factor)
    draw_ring(12.0, 22.0, 36)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(p['x'], p['y'] + bob, p['z'])
    glRotatef(spin, 0, 1, 0)
    if p['type'] == 'health': glColor3f(0.1, 0.9, 0.2)
    elif p['type'] == 'rapid': glColor3f(0.95, 0.95, 0.2)
    elif p['type'] == 'damage': glColor3f(0.2, 0.6, 1.0)
    else: glColor3f(1.0, 0.6, 0.1)
    gluSphere(quadric, 10, 16, 16)
    glPopMatrix()

def draw_bullet(b):
    glPushMatrix()
    glTranslatef(b['x'], b['y'], b['z'])
    glColor3f(1.0, 1.0, 1.0)
    gluSphere(quadric, 3.5, 8, 8)
    glPopMatrix()

def draw_enemy_bullet(b):
    glPushMatrix()
    glTranslatef(b['x'], b['y'], b['z'])
    glColor3f(1.0, 0.2, 0.2)
    gluSphere(quadric, 3.5, 8, 8)
    glPopMatrix()

def draw_shield_sparks():
    now = time.time()
    keep = []
    for s in game_state['shield_sparks']:
        t = now - s['t0']
        if t < shield_spark_ttl:
            keep.append(s)
            k = t / shield_spark_ttl
            r1 = 6.0 + 20.0 * k
            r2 = r1 + 4.0
            fade_factor = 0.8 * (1.0 - k)
            glPushMatrix()
            glTranslatef(s['x'], 0.14, s['z'])
            glColor3f(0.8 * fade_factor, 0.95 * fade_factor, 1.0 * fade_factor)
            draw_ring(r1, r2, 24)
            glPopMatrix()
    game_state['shield_sparks'] = keep

def draw_floor():
    tile_size = 50
    tiles = 60
    for i in range(-tiles//2, tiles//2):
        for j in range(-tiles//2, tiles//2):
            if (i + j) % 2 == 0:
                glColor3f(0.18, 0.18, 0.18)
            else:
                glColor3f(0.23, 0.31, 0.42)
            glBegin(GL_QUADS)
            glVertex3f(i * tile_size, 0, j * tile_size)
            glVertex3f((i+1) * tile_size, 0, j * tile_size)
            glVertex3f((i+1) * tile_size, 0, (j+1) * tile_size)
            glVertex3f(i * tile_size, 0, (j+1) * tile_size)
            glEnd()

def draw_walls():
    half = grid_size / 2
    walls = [
        ([-half, 0, -half], [half, 0, -half], [half, wall_height, -half], [-half, wall_height, -half]),
        ([half, 0, -half], [half, 0, half], [half, wall_height, half], [half, wall_height, -half]),
        ([half, 0, half], [-half, 0, half], [-half, wall_height, half], [half, wall_height, half]),
        ([-half, 0, half], [-half, 0, -half], [-half, wall_height, -half], [-half, wall_height, half])
    ]
    glColor3f(0.48, 0.48, 0.48)
    for wall in walls:
        glBegin(GL_QUADS)
        for v in wall:
            glVertex3fv(v)
        glEnd()

def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    glColor3f(1, 1, 1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def draw_mini_map():
    map_size = 180
    map_x = WINDOW_WIDTH - map_size - 20
    map_y = WINDOW_HEIGHT - map_size - 20
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glColor3f(0.1, 0.1, 0.15)
    glBegin(GL_QUADS)
    glVertex2f(map_x, map_y)
    glVertex2f(map_x + map_size, map_y)
    glVertex2f(map_x + map_size, map_y + map_size)
    glVertex2f(map_x, map_y + map_size)
    glEnd()
    glColor3f(0.5, 0.8, 1.0)
    glLineWidth(1.5)
    glBegin(GL_LINE_LOOP)
    glVertex2f(map_x, map_y)
    glVertex2f(map_x + map_size, map_y)
    glVertex2f(map_x + map_size, map_y + map_size)
    glVertex2f(map_x, map_y + map_size)
    glEnd()
    scale = map_size / grid_size
    center_x = map_x + map_size / 2
    center_y = map_y + map_size / 2
    glColor3f(0.0, 1.0, 1.0)
    glPointSize(6)
    glBegin(GL_POINTS)
    player_map_x = center_x - player['player_pos'][0] * scale
    player_map_y = center_y - player['player_pos'][2] * scale
    glVertex2f(player_map_x, player_map_y)
    glEnd()
    glColor3f(1.0, 0.2, 0.2)
    glPointSize(4)
    glBegin(GL_POINTS)
    for tank in game_state['small_tanks']:
        tank_map_x = center_x - tank['x'] * scale
        tank_map_y = center_y - tank['z'] * scale
        glVertex2f(tank_map_x, tank_map_y)
    glEnd()
    if game_state['big_tank']:
        glColor3f(0.8, 0.2, 1.0)
        glPointSize(8)
        glBegin(GL_POINTS)
        big_tank = game_state['big_tank']
        tank_map_x = center_x - big_tank['x'] * scale
        tank_map_y = center_y - big_tank['z'] * scale
        glVertex2f(tank_map_x, tank_map_y)
        glEnd()
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)

def draw_hud():
    draw_text(10, 870, f"Score: {player['player_score']}")
    draw_text(10, 840, f"Health: {int(player['player_health'])}/{player['player_max_health']}")
    draw_text(10, 810, f"Wave: {game_state['wave_number']}")
    now = time.time()
    if player['rapid_fire_until'] > now:
        draw_text(10, 780, f"Rapid Fire: {player['rapid_fire_until'] - now:.1f}s")
    if player['damage_boost_until'] > now:
        draw_text(10, 750, f"Damage Boost: {player['damage_boost_until'] - now:.1f}s")
    if player['invincible_until'] > now:
        draw_text(10, 720, f"Invincible: {player['invincible_until'] - now:.1f}s")
    shield_pct = int((player['shield_energy'] / shield_energy_max) * 100.0)
    draw_text(10, 690, f"Shield: {shield_pct}%")
    if player['shield_active']:
        draw_text(10, 660, "Shield is up")
    
    #Cheat mode indicator
    if player['cheat_mode']:
        glColor3f(1.0, 0.2, 0.2)
        draw_text(10, 630, "CHEAT MODE ON")
        glColor3f(1.0, 1.0, 1.0)

    if not game_state['game_over']:
        idle_time = time.time() - player["player_last_move_time"]
        if idle_time > 1.0:
            if idle_time >= heal_idle_start and idle_time < idle_bomb_trigger_time:
                glColor3f(0.3, 1.0, 0.3)
                draw_text(500, 430, "Resting to heal...")
        glColor3f(1, 1, 1)
        if idle_time > 3.0:
            if idle_time < idle_bomb_trigger_time:
                warning_intensity = (idle_time - 3.0) / (idle_bomb_trigger_time - 3.0)
                if warning_intensity > 0.5: glColor3f(1, 0, 0)
                else: glColor3f(1, 1, 0)
                draw_text(500, 400, f"WARNING: MOVE OR BOMBS WILL FALL! ({idle_bomb_trigger_time - idle_time:.1f}s)")
            else:
                if abs(math.sin(time.time() * 5)) > 0.5:
                    glColor3f(1, 0, 0)
                    draw_text(500, 400, "BOMBS FALLING! MOVE NOW!")
    if game_state['game_over']:
        start_time = game_state.get('game_over_animation_start_time')
        animation_duration = 0
        if start_time:
            animation_duration = time.time() - start_time
        if animation_duration > 2.5:
            glColor3f(1, 1, 1)
            draw_text(500, 450, "GAME OVER!", GLUT_BITMAP_TIMES_ROMAN_24)
            draw_text(480, 420, f"Final Score: {player['player_score']}")
            draw_text(480, 390, "Press R to restart")
    glColor3f(1, 1, 1)
    draw_text(10, 60, "W S: Move, A D: Rotate, Mouse or Space: Fire")
    draw_text(10, 30, "Left Click: Fire, Right Click: Shield, C: Camera, R: Restart, Q: Cheat")


# Game logic, updates, and input handlers

#  function to find the closest enemy for cheat mode
def find_closest_enemy():
    closest_enemy = None
    min_dist_sq = float('inf')
    px, pz = player['player_pos'][0], player['player_pos'][2]

    # Combine all tanks into one list to check
    all_tanks = game_state['small_tanks'][:]
    if game_state['big_tank']:
        all_tanks.append(game_state['big_tank'])

    for tank in all_tanks:
        dist_sq = (tank['x'] - px)**2 + (tank['z'] - pz)**2
        if dist_sq < min_dist_sq:
            min_dist_sq = dist_sq
            closest_enemy = tank
            
    return closest_enemy

# Update function for cheat mode logic
def update_cheat_mode():
    if not player['cheat_mode']:
        return

    target = find_closest_enemy()
    if target:
        px, pz = player['player_pos'][0], player['player_pos'][2]
        dx = target['x'] - px
        dz = target['z'] - pz

        # Calculate the angle to the target
        target_angle = math.degrees(math.atan2(dx, dz))
        current_angle = player['player_angle']

        # Smoothly rotate the player's tank towards the target angle
        # handles the rotation from 359 to 0 degrees
        angle_diff = (target_angle - current_angle + 180) % 360 - 180
        player['player_angle'] += angle_diff * 0.15 # controls rotation speed

        # Automatically fire if the tank is aimed close enough to the target
        if abs(angle_diff) < 10:
            try_fire()

def trigger_game_over():
    if not game_state['game_over']:
        game_state['game_over'] = True
        game_state['game_over_animation_start_time'] = time.time()
        game_state['falling_bombs'].clear(); game_state['enemy_bullets'].clear()
        player['shield_active'] = False

def circle_aabb_overlap(cx, cz, cr, bx, bz, half):
    dx = abs(cx - bx)
    dz = abs(cz - bz)
    if dx <= half and dz <= half: 
        return True
    if dx > half + cr or dz > half + cr:
        return False
    closest_x = max(-half, min(cx - bx, half))
    closest_z = max(-half, min(cz - bz, half))
    return (cx - bx - closest_x) ** 2 + (cz - bz - closest_z) ** 2 <= cr ** 2
def collides_with_any_block(nx, nz, radius):
    for bl in game_state['blocks']:
        if circle_aabb_overlap(nx, nz, radius, bl['x'], bl['z'], bl['half']):
            return True
    return False
def slide_around_blocks(px, pz, nx, nz, radius):
    if not collides_with_any_block(nx, nz, radius):
        return nx, nz
    if not collides_with_any_block(nx, pz, radius): 
        return nx, pz
    if not collides_with_any_block(px, nz, radius): 
        return px, nz
    return px, pz
def segment_intersects_aabb(x1, z1, x2, z2, bx, bz, half):
    minx, maxx, minz, maxz = bx - half, bx + half, bz - half, bz + half
    dx, dz = x2 - x1, z2 - z1
    tmin, tmax = 0.0, 1.0
    if abs(dx) < 1e-6:
        if x1 < minx or x1 > maxx: 
            return False
    else:
        tx1, tx2 = (minx - x1) / dx, (maxx - x1) / dx
        tmin, tmax = max(tmin, min(tx1, tx2)), min(tmax, max(tx1, tx2))
        if tmax < tmin: 
            return False
    if abs(dz) < 1e-6:
        if z1 < minz or z1 > maxz: 
            return False
    else:
        tz1, tz2 = (minz - z1) / dz, (maxz - z1) / dz
        tmin, tmax = max(tmin, min(tz1, tz2)), min(tmax, max(tz1, tz2))
        if tmax < tmin: 
            return False
    return True
def has_line_of_sight(x1, z1, x2, z2):
    for bl in game_state['blocks']:
        if segment_intersects_aabb(x1, z1, x2, z2, bl['x'], bl['z'], bl['half']):
            return False
    return True

def spawn_big_tank():
    game_state['big_tank'] = create_big_tank()
    game_state['big_tank_spawn_time'] = time.time()
    game_state['big_tank_stuck_accum'] = 0.0
def spawn_small_tanks_wave():
    num_tanks = min(game_state['wave_number'] * 2, max_small_tanks)
    for _ in range(num_tanks):
        game_state['small_tanks'].append(create_small_tank())
    game_state['wave_number'] += 1
    game_state['next_wave_time'] = time.time() + wave_delay
def spawn_bomb_at_player():
    for _ in range(10):
        angle = random.uniform(0, 2 * math.pi)
        distance = random.uniform(30, 80)
        bomb_x, bomb_z = player["player_pos"][0] + distance * math.cos(angle), player["player_pos"][2] + distance * math.sin(angle)
        half_grid = grid_size / 2 - 100
        if abs(bomb_x) < half_grid and abs(bomb_z) < half_grid:
            game_state["falling_bombs"].append(create_bomb(bomb_x, bomb_z))
            break
def spawn_initial_blocks():
    game_state['blocks'] = [create_block() for _ in range(block_count)]
def maybe_respawn_block():
    now = time.time()
    if now - game_state['last_block_spawn'] >= block_respawn_interval and len(game_state['blocks']) < block_count:
        for _ in range(50):
            b = create_block()
            if math.hypot(b['x'] - player['player_pos'][0], b['z'] - player['player_pos'][2]) > 220:
                game_state['blocks'].append(b)
                game_state['last_block_spawn'] = now
                break

def update_bombs():
    current_time = time.time()
    idle_time = current_time - player["player_last_move_time"]
    if idle_time > idle_bomb_trigger_time:
        if current_time - game_state["last_idle_bomb_spawn"] > (2.0 + min(idle_time - idle_bomb_trigger_time, 10.0) * 0.5):
            game_state["last_idle_bomb_spawn"] = current_time
            spawn_bomb_at_player()
    new_bombs = []
    for bomb in game_state['falling_bombs']:
        if not bomb['falling']:
            if current_time - bomb["warning_time"] > bomb_warning_time: bomb["falling"] = True
        else:
            bomb['y'] -= 8
            if bomb['y'] <= 0:
                bomb['exploded'], bomb['explosion_time'] = True, current_time
                dist_to_player = math.hypot(bomb['x'] - player['player_pos'][0], bomb['z'] - player['player_pos'][2])
                if dist_to_player < 50 and not is_invincible():
                    if player['shield_active']:
                        player['shield_energy'] = max(0.0, player['shield_energy'] - 30)
                    else:
                        player["player_health"] -= 30
                        if player["player_health"] <= 0: trigger_game_over()
        if not bomb['exploded'] or current_time - bomb['explosion_time'] < 1.0:
            new_bombs.append(bomb)
    game_state['falling_bombs'] = new_bombs

def update_big_tank(dt):
    if not game_state['big_tank']:
        return
    t = game_state['big_tank']
    dx, dz = player['player_pos'][0] - t['x'], player['player_pos'][2] - t['z']
    dist = math.hypot(dx, dz)
    if dist > 1e-3:
        want_x, want_z = t['x'] + (dx / dist) * t['speed'], t['z'] + (dz / dist) * t['speed']
        moved = False
        for r_factor in [0.75, 0.40]:
            rx, rz = slide_around_blocks(t['x'], t['z'], want_x, want_z, t['size'] * r_factor)
            if abs(rx - t['x']) + abs(rz - t['z']) > 1e-3:
                t['x'], t['z'] = rx, rz
                moved = True
                break
        if not moved:
            game_state['big_tank_stuck_accum'] += dt
            if game_state['big_tank_stuck_accum'] > 0.6:
                t['x'], t['z'] = want_x, want_z
                for bl in list(game_state['blocks']):
                    if circle_aabb_overlap(t['x'], t['z'], t['size'] * 0.85, bl['x'], bl['z'], bl['half']):
                        bl['health'] -= 180.0 * dt
                        if bl['health'] <= 0: game_state['blocks'].remove(bl)
        else:
            game_state['big_tank_stuck_accum'] = max(0.0, game_state['big_tank_stuck_accum'] - dt * 0.5)
        t['angle'] = math.degrees(math.atan2(dx, dz))
    
    if dist < t['size'] + 15 and not is_invincible():
        if player['shield_active']:
            player['shield_energy'] = max(0.0, player['shield_energy'] - 1.5)
        else:
            player["player_health"] -= 1
            if player["player_health"] <= 0: trigger_game_over()

def update_small_tanks():
    now = time.time()
    for t in list(game_state['small_tanks']):
        if t['state'] == 'chasing':
            dx = player['player_pos'][0] - t['x']
            dz = player['player_pos'][2] - t['z']
            dist = math.hypot(dx, dz)
            if dist > 0:
                step = t['speed']
                nx = t['x'] + (dx / dist) * step
                nz = t['z'] + (dz / dist) * step
                nx, nz = slide_around_blocks(t['x'], t['z'], nx, nz, t['size'])
                t['x'], t['z'] = nx, nz
                t['angle'] = math.degrees(math.atan2(dx, dz))
            
            if dist < t["size"] + 10 and not is_invincible():
                if player['shield_active']:
                    player['shield_energy'] = max(0.0, player['shield_energy'] - 0.75)
                else:
                    player["player_health"] -= 0.5
                    if player["player_health"] <= 0: trigger_game_over()

            if dist <= small_fire_range and now >= t['next_fire_time']:
                if has_line_of_sight(t['x'], t['z'], player['player_pos'][0], player['player_pos'][2]):
                    t['state'] = 'aiming'
                    t['aim_start_time'] = now
                    t['target_pos'] = (player['player_pos'][0], player['player_pos'][2])

        elif t['state'] == 'aiming':
            dx = t['target_pos'][0] - t['x']
            dz = t['target_pos'][1] - t['z']
            t['angle'] = math.degrees(math.atan2(dx, dz))
            if now - t['aim_start_time'] > small_tank_aim_duration:
                game_state['enemy_bullets'].append(create_enemy_bullet(t['x'], t['z'], t['target_pos'][0], t['target_pos'][1]))
                t['state'] = 'chasing'
                t['next_fire_time'] = now + small_fire_cooldown_base + random.uniform(0, small_fire_cooldown_random)

def update_bullets(dt):
    half, new_list = grid_size / 2, []
    for b in list(game_state['bullets']):
        b['x'] += b['vx'] * dt; b['z'] += b['vz'] * dt
        if abs(b['x']) > half or abs(b['z']) > half: 
            continue
        hit = False
        for bl in list(game_state['blocks']):
            if circle_hits_block(b['x'], b['z'], b['r'], bl):
                bl['health'] -= b['damage']; hit = True
                if bl['health'] <= 0:
                    game_state['blocks'].remove(bl)
                    if random.random() < 0.1: game_state['powerups'].append(create_powerup(x=bl['x'], z=bl['z']))
                break
        if not hit and game_state['big_tank'] and circle_hit_box(b['x'], b['z'], b['r'], game_state['big_tank']['x'], game_state['big_tank']['z'], game_state['big_tank']['size']):
            game_state['big_tank']['health'] -= b['damage']; hit = True
            if game_state['big_tank']['health'] <= 0:
                player['player_score'] += 200; bt = game_state['big_tank']
                game_state['big_tank'], game_state['next_boss_time'] = None, time.time() + 3.0
                game_state['powerups'].append(create_powerup(x=bt['x'], z=bt['z']))
        if not hit:
            for t in list(game_state['small_tanks']):
                if circle_hit_box(b['x'], b['z'], b['r'], t['x'], t['z'], t['size']):
                    t['health'] -= b['damage']; hit = True
                    if t['health'] <= 0:
                        player['player_score'] += 50; game_state['small_tanks'].remove(t)
                        if random.random() < 0.2: game_state['powerups'].append(create_powerup(x=t['x'], z=t['z']))
                    break
        if not hit: new_list.append(b)
    game_state['bullets'] = new_list
def update_enemy_bullets(dt):
    half, new_list = grid_size / 2, []
    for b in list(game_state['enemy_bullets']):
        b['x'] += b['vx'] * dt; b['z'] += b['vz'] * dt
        if abs(b['x']) > half or abs(b['z']) > half: continue
        if any(circle_hits_block(b['x'], b['z'], b['r'], bl) for bl in game_state['blocks']): continue
        dx, dz = b['x'] - player['player_pos'][0], b['z'] - player['player_pos'][2]
        if player['shield_active'] and (dx*dx + dz*dz) <= (shield_radius + b['r']) ** 2:
            player['shield_energy'] = max(0.0, player['shield_energy'] - enemy_bullet_damage * 1.5)
            game_state['shield_sparks'].append({'x': b['x'], 'z': b['z'], 't0': time.time()})
            continue
        if (dx*dx + dz*dz) <= (player_radius + b['r']) ** 2:
            if not is_invincible():
                player['player_health'] -= b['damage']
                if player['player_health'] <= 0: trigger_game_over()
            continue
        new_list.append(b)
    game_state['enemy_bullets'] = new_list
def update_powerups():
    now = time.time()
    if now - game_state['last_powerup_spawn'] > powerup_spawn_interval:
        game_state['powerups'].append(create_powerup())
        game_state['last_powerup_spawn'] = now
    game_state['powerups'][:] = [p for p in game_state['powerups'] if now - p['spawn_time'] <= powerup_lifetime]
    for p in list(game_state['powerups']):
        if math.hypot(p['x'] - player['player_pos'][0], p['z'] - player['player_pos'][2]) <= powerup_pick_radius:
            apply_powerup(p['type'])
            game_state['powerups'].remove(p)
    player['fire_cooldown'] = rapid_fire_cooldown if player['rapid_fire_until'] > now else base_fire_cooldown
    player['damage'] = base_bullet_damage * (1.6 if player['damage_boost_until'] > now else 1.0)
def update_shield(dt):
    if game_state['game_over'] or game_state['game_paused']:
        player['shield_active'] = False
        return
    if player['shield_active']:
        if player['shield_energy'] > 0.0:
            player['shield_energy'] -= shield_drain_rate * dt
        if player['shield_energy'] <= 0.0:
            player['shield_energy'] = 0.0
            player['shield_active'] = False
    elif player['shield_energy'] < shield_energy_max:
        player['shield_energy'] = min(shield_energy_max, player['shield_energy'] + shield_recharge_rate * dt)
def apply_powerup(ptype):
    now = time.time()
    if ptype == 'health': player['player_health'] = min(player['player_max_health'], player['player_health'] + health_pu_amount)
    elif ptype == 'rapid': player['rapid_fire_until'] = max(player['rapid_fire_until'], now + rapid_fire_duration)
    elif ptype == 'damage': player['damage_boost_until'] = max(player['damage_boost_until'], now + damage_boost_duration)
    elif ptype == 'invincible': player['invincible_until'] = max(player['invincible_until'], now + invincibility_duration)
def is_invincible():
    return time.time() < player['invincible_until']
def circle_hit_box(cx, cz, cr, bx, bz, bsize):
    dx, dz, half = abs(cx - bx), abs(cz - bz), bsize
    if dx <= half and dz <= half: return True
    closest_x, closest_z = max(-half, min(dx, half)), max(-half, min(dz, half))
    return (dx - closest_x) ** 2 + (dz - closest_z) ** 2 <= cr ** 2
def circle_hits_block(cx, cz, cr, block):
    return circle_aabb_overlap(cx, cz, cr, block['x'], block['z'], block['half'])
def heal_if_resting(dt):
    if time.time() - player['player_last_move_time'] >= heal_idle_start and player['player_health'] < player['player_max_health']:
        player['player_health'] = min(player['player_max_health'], player['player_health'] + heal_rate_per_sec * dt)

def draw_game_over_animation():
    start_time = game_state.get('game_over_animation_start_time')
    if not start_time:
        return
    elapsed_time = time.time() - start_time
    glPushMatrix()
    glTranslatef(player['player_pos'][0], player['player_pos'][1] + 20, player['player_pos'][2])
    scale = (elapsed_time**1.5) * 250.0
    if elapsed_time < 0.2:
        glColor3f(1.0, 1.0, 1.0)
    elif elapsed_time < 0.7:
        glColor3f(1.0, 0.6, 0.1)
    elif elapsed_time < 2.5:
        fade_factor = max(0, 1.0 - (elapsed_time - 0.7) / 1.8)
        glColor3f(0.8 * fade_factor, 0.2 * fade_factor, 0.1 * fade_factor)
    else:
        glColor3f(0.0, 0.0, 0.0)
        scale = (2.5**1.5) * 250.0
    glScalef(scale, scale, scale)
    gluSphere(quadric, 1, 32, 32)
    glPopMatrix()


# Camera and render loop
def setup_camera():
    glMatrixMode(GL_PROJECTION); 
    glLoadIdentity()
    gluPerspective(60, WINDOW_WIDTH / WINDOW_HEIGHT, 0.1, 4000)
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()
    if camera['mode'] == 'first_person':
        angle_rad = math.radians(player['player_angle'])
        sin_a, cos_a = math.sin(angle_rad), math.cos(angle_rad)
        cam_x, cam_y, cam_z = player['player_pos'][0] - 8 * sin_a, player['player_pos'][1] + 35, player['player_pos'][2] - 8 * cos_a
        look_x, look_y, look_z = cam_x + 100 * sin_a, cam_y - 5, cam_z + 100 * cos_a
        gluLookAt(cam_x, cam_y, cam_z, look_x, look_y, look_z, 0, 1, 0)
    else:
        cam_x = player['player_pos'][0] - camera['distance'] * math.sin(math.radians(camera['angle']))
        cam_z = player['player_pos'][2] - camera['distance'] * math.cos(math.radians(camera['angle']))
        cam_y = player['player_pos'][1] + camera['height'] + camera['height_offset']
        gluLookAt(cam_x, cam_y, cam_z, player['player_pos'][0], player['player_pos'][1] + 25, player['player_pos'][2], 0, 1, 0)

def showScreen():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    setup_camera()
    if game_state['game_over'] and game_state.get('game_over_animation_start_time'):
        draw_game_over_animation()
    else:
        draw_floor(); draw_walls()
        if camera["mode"] != "first_person": draw_player()
        draw_shield()
        if game_state['big_tank']: draw_big_tank(game_state['big_tank'])
        for tank in game_state['small_tanks']: draw_small_tank(tank)
        for bomb in game_state['falling_bombs']: draw_bomb(bomb)
        for bl in game_state['blocks']: draw_block(bl)
        for pu in game_state['powerups']: draw_powerup(pu)
        for b in game_state['bullets']: draw_bullet(b)
        for eb in game_state['enemy_bullets']: draw_enemy_bullet(eb)
        draw_shield_sparks()
    draw_hud()
    if not game_state['game_over']:
        draw_mini_map()
    glutSwapBuffers()

def idle():
    now = time.time()
    dt = max(0.0001, now - game_state['last_update_time'])
    game_state['last_update_time'] = now
    
    #  Call cheat mode update every frame
    update_cheat_mode()

    if not game_state['game_over'] and not game_state['game_paused']:
        # Don't update tanks if cheat mode is handling rotation
        if not player['cheat_mode']:
            # This block is for normal updates, but we'll let cheat mode handle player angle.
            # We can still update other things if needed.
            pass

        update_big_tank(dt); update_small_tanks(); update_bombs()
        update_bullets(dt); update_enemy_bullets(dt); update_powerups()
        update_shield(dt); heal_if_resting(dt); maybe_respawn_block()
        if (time.time() > game_state['next_wave_time'] and len(game_state['small_tanks']) < 3):
            spawn_small_tanks_wave()
        if game_state['big_tank'] is None and time.time() >= game_state['next_boss_time']:
            spawn_big_tank()
    glutPostRedisplay()

def note_player_moved():
    # Don't update last move time if cheat mode is on, to prevent idle bombs
    if not player['cheat_mode']:
        player['player_last_move_time'] = time.time()
def move_player(forward_speed):
    angle_rad = math.radians(player["player_angle"])
    px, pz = player["player_pos"][0], player["player_pos"][2]
    nx, nz = px + forward_speed * math.sin(angle_rad), pz + forward_speed * math.cos(angle_rad)
    half_boundary = (grid_size / 2) - 20
    nx, nz = max(-half_boundary, min(half_boundary, nx)), max(-half_boundary, min(half_boundary, nz))
    sx, sz = slide_around_blocks(px, pz, nx, nz, player_radius)
    if sx != px or sz != pz:
        player['player_pos'][0], player["player_pos"][2] = sx, sz
        note_player_moved()
def try_fire():
    now = time.time()
    if now - player['last_fire_time'] >= player['fire_cooldown']:
        game_state['bullets'].append(create_bullet())
        player['last_fire_time'] = now
def keyboardListener(key, x, y):
    if game_state["game_over"]:
        if key in (b'r', b'R'): 
            reset_game()
        return
    
    # Allow cheat toggle even if paused, but not movement
    if key in (b'q', b'Q'):
        player['cheat_mode'] = not player['cheat_mode']

    # Normal controls
    if key in (b'w', b'W'): move_player(10)
    elif key in (b's', b'S'): move_player(-10)
    # Manual rotation is disabled in cheat mode
    elif key in (b'a', b'A') and not player['cheat_mode']:
        player["player_angle"] = (player["player_angle"] + 5) % 360; note_player_moved()
    elif key in (b'd', b'D') and not player['cheat_mode']:
        player["player_angle"] = (player["player_angle"] - 5) % 360; note_player_moved()
    elif key == b' ':
        try_fire()
    elif key in (b'c', b'C'): 
        camera["mode"] = "first_person" if camera["mode"] == "third_person" else "third_person"
    elif key in (b'p', b'P'): 
        game_state['game_paused'] = not game_state['game_paused']
    elif key in (b'r', b'R'): 
        reset_game()
    elif key == b'\x1b': 
        glutDestroyWindow(glutGetWindow())
def mouseListener(button, state, x, y):
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN and not game_state["game_over"]: 
        try_fire()
    elif button == GLUT_RIGHT_BUTTON:
        if state == GLUT_DOWN and not game_state['game_over'] and player['shield_energy'] > 0.0:
            player['shield_active'] = True
        elif state == GLUT_UP: 
            player['shield_active'] = False
def specialKeyListener(key, x, y):
    if key == GLUT_KEY_LEFT:
        camera['angle'] -= 5
    elif key == GLUT_KEY_RIGHT:
        camera['angle'] += 5
    elif key == GLUT_KEY_UP: 
        camera['height_offset'] += 20
    elif key == GLUT_KEY_DOWN:
        camera['height_offset'] -= 20

def reset_game():
    global player, game_state
    player.update({
        'player_pos': [0, 0, 0], 'player_angle': 0, 'player_health': 100,
        'player_score': 0, 'player_last_move_time': time.time(),
        'last_fire_time': 0.0, 'fire_cooldown': base_fire_cooldown, 'damage': base_bullet_damage,
        'rapid_fire_until': 0.0, 'damage_boost_until': 0.0, 'invincible_until': 0.0,
        'shield_energy': shield_energy_max, 'shield_active': False, 'cheat_mode': False
    })
    game_state.update({
        'big_tank': create_big_tank(), 'small_tanks': [], 'wave_number': 1,
        'next_wave_time': time.time() + 3, 'falling_bombs': [],
        'game_over': False, 'game_paused': False, 'bullets': [], 'enemy_bullets': [],
        'powerups': [], 'last_powerup_spawn': 0.0, 'next_boss_time': 0.0,
        'last_update_time': time.time(), 'blocks': [], 'last_block_spawn': time.time(),
        'shield_sparks': [], 'game_over_animation_start_time': None
    })
    spawn_initial_blocks()
    game_state['next_wave_time'] = time.time() + 2.0

def main():
    global quadric
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(50, 50)
    glutCreateWindow(b"Attack on Tanken")
    glEnable(GL_DEPTH_TEST)
    glClearColor(0.05, 0.05, 0.1, 1.0)
    quadric = gluNewQuadric()
    reset_game()
    glutDisplayFunc(showScreen)
    glutIdleFunc(idle)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutMainLoop()

if __name__ == "__main__":
    main()