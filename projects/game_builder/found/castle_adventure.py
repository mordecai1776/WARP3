import pygame
import math
import random
import time
import traceback

# Initialize Pygame
pygame.init()

# Set up display
WIDTH, HEIGHT = 1280, 720
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Somnia Sommer Adventure")

# Colors
SKY_TOP = (10, 40, 120)
SKY_BOTTOM = (120, 200, 240)
SUN_COLOR = (255, 180, 0)
SUN_GLOW = (255, 220, 80, 100)
CLOUD_COLOR1 = (240, 240, 240, 170)
CLOUD_COLOR2 = (255, 255, 255, 180)
MOUNTAIN_BASE = (40, 30, 60)
MOUNTAIN_MID = (60, 50, 80)
MOUNTAIN_TOP = (80, 70, 100)
MOUNTAIN_MIST = (200, 200, 200, 80)
GROUND_GRASS1 = (50, 40, 30)
GROUND_GRASS2 = (50, 40, 30)
GROUND_PATH = (50, 40, 30)
ROCK_COLOR = (50, 40, 30)
FERN_COLOR = (20, 80, 20)
TREE_COLOR1 = (15, 60, 15)
TREE_COLOR2 = (20, 80, 20)
FENCE_COLOR = (80, 50, 30)
CASTLE_COLOR = (70, 70, 70)
CASTLE_MOSS = (35, 75, 35)
CASTLE_SHADOW = (40, 40, 40)
WINDOW_GLOW1 = (255, 200, 100)
WINDOW_GLOW2 = (255, 230, 120)
SOMNIA_FLAG = (0, 0, 220)
QUILLS_FLAG = (220, 0, 0)
TEXT_COLOR1 = (255, 215, 0)
TEXT_COLOR2 = (200, 200, 200)
DRAGON_COLOR = (180, 20, 0)
DRAGON_WING = (130, 10, 0)
DRAGON_EYE = (255, 200, 0)
DRAGON_SMOKE = (90, 90, 90, 140)
PROJECTILE_E_COLOR = (0, 0, 255)
PROJECTILE_R_COLOR = (128, 0, 128)
HOTDOG_COLOR = (255, 255, 0)
ERUPTION_COLOR = (100, 100, 100)
COLLISION_FLASH = (255, 255, 255)
START_TITLE_COLOR = (0, 0, 255)
START_PROMPT_COLOR = (128, 0, 128)
FIREBALL_COLOR = (255, 50, 0)
FIRE_ERUPTION_COLOR = (255, 100, 0)
EXPLANATION_COLOR = (100, 200, 255)  # Light blue for explanation text

# Fonts
font = pygame.font.SysFont("timesnewroman", 18, bold=True)
title_font = pygame.font.SysFont("timesnewroman", 48, bold=True)
projectile_font = pygame.font.SysFont("timesnewroman", 12, bold=True)

# Load GIF frames
def load_gif_frames(filename):
    try:
        frames = []
        frame = pygame.image.load(filename).convert_alpha()
        frame = pygame.transform.scale(frame, (60, 80))
        frame.set_colorkey((255, 255, 255))
        frame.set_colorkey((0, 0, 0))
        frames.append(frame)
        return frames
    except Exception as e:
        print(f"Error loading {filename}: {e}")
        return [pygame.Surface((60, 80), pygame.SRCALPHA)]

# Load character GIFs
player_frames = load_gif_frames("assets/myplayer.gif")
enemy1_frames = load_gif_frames("assets/ourenemy1.gif")
enemy2_frames = load_gif_frames("assets/ourenemy2.gif")

# Dragon animation
dragon_frames = [pygame.Surface((150, 100), pygame.SRCALPHA) for _ in range(6)]
for i, frame in enumerate(dragon_frames):
    pygame.draw.ellipse(frame, DRAGON_COLOR, (100, 20, 40, 25))
    pygame.draw.circle(frame, DRAGON_EYE, (125, 25), 5)
    if i % 3 == 0:
        pygame.draw.circle(frame, DRAGON_SMOKE, (130, 30), 8)
    pygame.draw.ellipse(frame, DRAGON_COLOR, (30, 30, 90, 50))
    pygame.draw.ellipse(frame, (150, 10, 0), (40, 40, 20, 10))
    pygame.draw.ellipse(frame, (150, 10, 0), (70, 40, 20, 10))
    wing_y = 20 if i % 2 == 0 else 30
    pygame.draw.polygon(frame, DRAGON_WING, [(80, wing_y), (120, wing_y - 25), (120, wing_y + 15)])
    pygame.draw.polygon(frame, DRAGON_WING, [(40, wing_y), (80, wing_y - 25), (80, wing_y + 15)])
    pygame.draw.line(frame, (90, 0, 0), (90, wing_y), (110, wing_y - 15))
    pygame.draw.line(frame, (90, 0, 0), (50, wing_y), (70, wing_y - 15))
    pygame.draw.polygon(frame, DRAGON_COLOR, [(20, 40), (40, 45), (20, 50)])
dragon_frame_index = 0.0
dragon_x = -150.0
dragon_y = float(random.randint(50, 150))
dragon_speed = 8.0
last_dragon_time = time.time()
dragon_frame_time = time.time()
dragon_triggered = False

# Clouds
clouds = [
    (150, 60, 160, 50, 0.6), (400, 80, 180, 60, 0.5),
    (700, 70, 140, 40, 0.7), (900, 90, 170, 55, 0.4),
    (1100, 75, 150, 50, 0.6), (1250, 80, 160, 50, 0.5)
]

# Player (myplayer)
player_x = WIDTH / 2 - 30  # Center: 1280/2 - 60/2 = 610
player_y = 480.0 - 80
player_width = 60
player_height = 80
player_speed = 5.0
player_jump_power = 12.0
player_velocity_y = 0.0
player_grounded = True
player_frame_index = 0.0
player_frame_time = time.time()
player_health = 1000
player_max_health = 1000
last_direction = "right"
last_e_attack = 0.0
last_r_attack = 0.0

# Enemies (ourenemy1, ourenemy2)
enemies = [
    (0.0, 480 - 80, 60, 80, 2.0, "ourenemy1", 0.0, 2000, 0.0, False, 0.0, 0.0, 0.0),
    (0.0, 480 - 80, 60, 80, 2.0, "ourenemy2", 0.0, 2000, 0.0, False, 0.0, 0.0, 0.0)
]

# Projectiles
projectiles = []  # (x, y, vx, vy, type, damage, source, target_x, target_y, target_type)
fire_eruptions = []  # (x, y, start_time, radius) - visual only
earthquakes = []  # (x, y, timer, radius)
collision_effects = []  # (x, y, start_time)

# Flag animation
flag_wave = 0.0
ground_shake = 0.0

# Game state
game_state = "start"

# Reset game function
def reset_game():
    global player_x, player_y, player_health, player_velocity_y, player_grounded, last_direction, last_e_attack, last_r_attack
    global enemies, dragon_x, dragon_y, dragon_triggered, last_dragon_time, projectiles, fire_eruptions, earthquakes, collision_effects, game_state
    player_x = WIDTH / 2 - 30
    player_y = 480.0 - 80
    player_health = 1000
    player_velocity_y = 0.0
    player_grounded = True
    last_direction = "right"
    last_e_attack = 0.0
    last_r_attack = 0.0
    enemies = [
        (0.0, 480 - 80, 60, 80, 2.0, "ourenemy1", 0.0, 2000, 0.0, False, 0.0, 0.0, 0.0),
        (0.0, 480 - 80, 60, 80, 2.0, "ourenemy2", 0.0, 2000, 0.0, False, 0.0, 0.0, 0.0)
    ]
    dragon_x = -150.0
    dragon_y = float(random.randint(50, 150))
    dragon_triggered = False
    last_dragon_time = time.time()
    projectiles = []
    fire_eruptions = []
    earthquakes = []
    collision_effects = []
    game_state = "start"
    print("Game reset")

# Game loop
running = True
clock = pygame.time.Clock()

while running:
    try:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if game_state == "start" and event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                game_state = "playing"
                print("Game started")
            if game_state in ["victory", "defeat"] and event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                reset_game()

        if game_state == "start":
            screen.fill((0, 0, 0))
            title_text = title_font.render("Somnia Sommer Adventure", True, START_TITLE_COLOR)
            prompt_text = font.render("Press SPACE to start", True, START_PROMPT_COLOR)
            move_text = font.render("LEFT/RIGHT: Move", True, (255, 255, 255))
            jump_text = font.render("SPACE: Jump", True, (255, 255, 255))
            e_text = font.render("E: Basic Attack", True, (255, 255, 255))
            r_text = font.render("R: Special Attack", True, (255, 255, 255))
            explanation_text = font.render("Move, jump, and shoot to defeat enemies and avoid the dragon's fireball!", True, EXPLANATION_COLOR)
            title_rect = title_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 - 30))
            prompt_rect = prompt_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 30))
            move_rect = move_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 50))
            jump_rect = jump_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 70))
            e_rect = e_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 90))
            r_rect = r_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 110))
            explanation_rect = explanation_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 140))
            screen.blit(title_text, title_rect)
            screen.blit(prompt_text, prompt_rect)
            screen.blit(move_text, move_rect)
            screen.blit(jump_text, jump_rect)
            screen.blit(e_text, e_rect)
            screen.blit(r_text, r_rect)
            screen.blit(explanation_text, explanation_rect)
            # Character proxies
            screen.blit(player_frames[0], (10, 50))
            screen.blit(enemy1_frames[0], (WIDTH - 60 - 10, 50))
            screen.blit(enemy2_frames[0], (10, HEIGHT - 80 - 50))
            screen.blit(dragon_frames[0], (WIDTH - 150 - 10, HEIGHT - 100 - 50))
            pygame.display.flip()
            clock.tick(60)
            continue

        if game_state == "victory":
            screen.fill((0, 0, 0))
            victory_text = title_font.render("QUILL VICTORY", True, (0, 0, 255))
            restart_text = font.render("Press R to restart", True, (255, 255, 255))
            victory_rect = victory_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 - 30))
            restart_rect = restart_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 30))
            screen.blit(victory_text, victory_rect)
            screen.blit(restart_text, restart_rect)
            pygame.display.flip()
            clock.tick(60)
            continue

        if game_state == "defeat":
            screen.fill((0, 0, 0))
            defeat_text = title_font.render("U GOT RUGGED", True, (255, 0, 0))
            restart_text = font.render("Press R to restart", True, (255, 255, 255))
            defeat_rect = defeat_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 - 30))
            restart_rect = restart_text.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 30))
            screen.blit(defeat_text, defeat_rect)
            screen.blit(restart_text, restart_rect)
            pygame.display.flip()
            clock.tick(60)
            continue

        # Player movement
        keys = pygame.key.get_pressed()
        new_player_x = player_x
        if keys[pygame.K_LEFT]:
            new_player_x -= player_speed
            last_direction = "left"
        if keys[pygame.K_RIGHT]:
            new_player_x += player_speed
            last_direction = "right"
        player_x = max(0, min(new_player_x, WIDTH - player_width))
        if keys[pygame.K_SPACE] and player_grounded:
            player_velocity_y = -player_jump_power
            player_grounded = False

        # Player attacks
        current_time = time.time()
        if keys[pygame.K_e] and current_time - last_e_attack >= 1.5:
            vx = 10.0 if last_direction == "right" else -10.0
            projectiles.append((player_x + player_width / 2, player_y + player_height / 2, vx, 0.0, "E", 50, "player", 0.0, 0.0, ""))
            last_e_attack = current_time
        if keys[pygame.K_r] and current_time - last_r_attack >= 5:
            if random.random() < 0.5 and enemies:
                target_enemy = random.choice(enemies)
                target_x, target_y = target_enemy[0] + 60 / 2, target_enemy[1] + 80 / 2
            else:
                target_x = player_x + player_width / 2 + (100 if last_direction == "right" else -100)
                target_y = random.uniform(50, 150)
            for i in range(3):
                angle_offset = (i - 1) * math.radians(10)
                dx = target_x - (player_x + player_width / 2)
                dy = target_y - (player_y + player_height / 2)
                distance = max(1, (dx**2 + dy**2)**0.5)
                angle = math.atan2(dy, dx) + angle_offset
                vx = 6.0 * math.cos(angle)
                vy = 6.0 * math.sin(angle)
                projectiles.append((player_x + player_width / 2, player_y + player_height / 2, vx, vy, "R", 150, "player", target_x, target_y, ""))
            last_r_attack = current_time

        # Player gravity
        player_velocity_y += 0.5
        player_y += player_velocity_y
        if player_y >= 480 - player_height:
            player_y = 480 - player_height
            player_velocity_y = 0.0
            player_grounded = True

        # Animate player
        if current_time - player_frame_time >= 0.1:
            player_frame_index = (player_frame_index + 1.0) % len(player_frames)
            player_frame_time = current_time

        # Enemy movement and attacks
        new_enemies = []
        for x, y, w, h, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x in enemies:
            if health <= 0:
                continue
            target_x_move = player_x + player_width / 2 - w / 2
            distance = target_x_move - x
            new_x = x
            if enemy_type == "ourenemy1":
                min_distance = 500.0
                if abs(distance) < min_distance:
                    move_x = -speed if distance > 0 else speed
                elif abs(distance) > min_distance + 50:
                    move_x = max(min(distance * 0.05, speed), -speed)
                else:
                    move_x = 0.0
                new_x = x + move_x
            else:
                move_x = max(min(distance * 0.05, speed), -speed)
                new_x = x + move_x
            new_x = max(0, min(new_x, WIDTH - w))
            if enemy_type == "ourenemy1" and current_time - last_attack >= 3:
                dx = player_x + player_width / 2 - (new_x + w / 2)
                dy = player_y + player_height / 2 - (y + h / 2)
                distance = max(1, (dx**2 + dy**2)**0.5)
                vx = 6.0 * dx / distance
                vy = 6.0 * dy / distance
                projectiles.append((new_x + w / 2, y + h / 2, vx, vy, "hotdog", 50, "enemy1", 0.0, 0.0, ""))
                last_attack = current_time
            elif enemy_type == "ourenemy2":
                if not jumping and current_time - last_attack >= 5:
                    jumping = True
                    jump_timer = current_time
                    target_y = float(random.randint(50, 150))
                    target_x = player_x + player_width / 2 - w / 2
                if jumping:
                    if current_time - jump_timer < 0.5:
                        y = 480 - h - (480 - h - target_y) * (current_time - jump_timer) / 0.5
                        new_x += (target_x - new_x) * (current_time - jump_timer) / 0.5
                    elif current_time - jump_timer < 1.0:
                        y = target_y + (480 - h - target_y) * (current_time - jump_timer - 0.5) / 0.5
                        new_x += (target_x - new_x) * (current_time - jump_timer - 0.5) / 0.5
                    else:
                        jumping = False
                        last_attack = current_time
                        earthquakes.append((new_x + w / 2, 480.0, current_time, 50.0))
                        y = 480 - h
                        target_y = 0.0
                        target_x = 0.0
                else:
                    y = 480 - h
                new_x = max(0, min(new_x, WIDTH - w))
            frames = enemy1_frames if enemy_type == "ourenemy1" else enemy2_frames
            frame_index = (frame_index + 0.1) % len(frames)
            new_enemies.append((new_x, y, w, h, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x))
        enemies = new_enemies

        # Dragon fireball trigger
        if game_state == "playing" and dragon_x < WIDTH and not dragon_triggered:
            dragon_center_x = dragon_x + 75
            dragon_center_y = dragon_y + 50
            for px, py, vx, vy, p_type, damage, source, _, _, _ in projectiles:
                if p_type == "R" and source == "player":
                    distance = ((px - dragon_center_x)**2 + (py - dragon_center_y)**2)**0.5
                    print(f"R projectile at ({px:.1f}, {py:.1f}), dragon at ({dragon_center_x:.1f}, {dragon_center_y:.1f}), distance: {distance:.1f}")
                    if distance < 100:
                        print("Dragon triggered! Spawning fireball.")
                        dragon_triggered = True
                        targets = [(player_x + player_width / 2, player_y + player_height / 2, "player")]
                        targets.extend([(ex + ew / 2, ey + eh / 2, f"enemy_{ei}") for ei, (ex, ey, ew, eh, _, _, _, _, _, _, _, _, _) in enumerate(enemies)])
                        if targets:
                            target_x, target_y, target_type = random.choice(targets)
                            print(f"Fireball target: {target_type} at ({target_x:.1f}, {target_y:.1f})")
                            dx = target_x - (dragon_x + 75)
                            dy = target_y - (dragon_y + 50)
                            distance = max(1, (dx**2 + dy**2)**0.5)
                            angle = math.atan2(dy, dx)
                            vx = 4.5 * math.cos(angle)
                            vy = 4.5 * math.sin(angle)
                            projectiles.append((dragon_x + 75, dragon_y + 50, vx, vy, "fireball", 500, "dragon", target_x, target_y, target_type))
                        break

        # Update projectiles and check collisions
        try:
            new_projectiles = []
            new_enemies = enemies[:]
            collision_effects = [ce for ce in collision_effects if current_time - ce[2] < 0.2]
            for i, (px1, py1, vx1, vy1, p_type1, damage1, source1, target_x, target_y, target_type) in enumerate(projectiles[:]):
                px1 += vx1
                py1 += vy1
                if not (0 <= px1 <= WIDTH and 0 <= py1 <= HEIGHT):
                    if p_type1 == "fireball":
                        print(f"Fireball exited screen at ({px1:.1f}, {py1:.1f})")
                    continue
                proj1_rect = pygame.Rect(int(px1) - (10 if p_type1 in ["E", "hotdog"] else 20), int(py1) - (10 if p_type1 in ["E", "hotdog"] else 20), 20 if p_type1 in ["E", "hotdog"] else 40, 20 if p_type1 in ["E", "hotdog"] else 40)
                collided = False
                if p_type1 == "fireball":
                    print(f"Fireball at ({px1:.1f}, {py1:.1f}), target: {target_type} at ({target_x:.1f}, {target_y:.1f})")
                    if target_type == "player":
                        player_rect = pygame.Rect(int(player_x), int(player_y), player_width, player_height)
                        if proj1_rect.colliderect(player_rect):
                            player_health -= damage1
                            fire_eruptions.append((px1, py1, current_time, 100.0))
                            print(f"Fireball hit player at ({px1:.1f}, {py1:.1f}), health: {player_health}")
                            collided = True
                    else:
                        for ei, (ex, ey, ew, eh, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x) in enumerate(new_enemies):
                            if target_type == f"enemy_{ei}":
                                enemy_rect = pygame.Rect(int(ex), int(ey), ew, eh)
                                if proj1_rect.colliderect(enemy_rect):
                                    new_enemies[ei] = (ex, ey, ew, eh, speed, enemy_type, frame_index, max(0, health - damage1), last_attack, jumping, jump_timer, target_y, target_x)
                                    fire_eruptions.append((px1, py1, current_time, 100.0))
                                    print(f"Fireball hit enemy {enemy_type} at ({px1:.1f}, {py1:.1f}), health: {max(0, health - damage1)}")
                                    collided = True
                                break
                if collided:
                    continue
                for j, (px2, py2, vx2, vy2, p_type2, damage2, source2, _, _, _) in enumerate(projectiles[:]):
                    if i == j or source1 == source2:
                        continue
                    proj2_rect = pygame.Rect(int(px2) - (10 if p_type2 in ["E", "hotdog"] else 20), int(py2) - (10 if p_type2 in ["E", "hotdog"] else 20), 20 if p_type2 in ["E", "hotdog"] else 40, 20 if p_type2 in ["E", "hotdog"] else 40)
                    if proj1_rect.colliderect(proj2_rect) and p_type1 == "hotdog" and p_type2 in ["E", "R"]:
                        collision_effects.append((px1, py1, current_time))
                        projectiles[j:j+1] = []
                        collided = True
                        break
                if collided:
                    continue
                player_rect = pygame.Rect(int(player_x), int(player_y), player_width, player_height)
                for ei, (ex, ey, ew, eh, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x) in enumerate(new_enemies):
                    enemy_rect = pygame.Rect(int(ex), int(ey), ew, eh)
                    if source1 == "player" and p_type1 in ["E", "R"] and proj1_rect.colliderect(enemy_rect):
                        new_enemies[ei] = (ex, ey, ew, eh, speed, enemy_type, frame_index, max(0, health - damage1), last_attack, jumping, jump_timer, target_y, target_x)
                        collided = True
                        break
                    elif source1 == "enemy1" and proj1_rect.colliderect(player_rect):
                        player_health -= damage1
                        print(f"Player hit by hotdog, health: {player_health}")
                        collided = True
                        break
                if not collided:
                    new_projectiles.append((px1, py1, vx1, vy1, p_type1, damage1, source1, target_x, target_y, target_type))
            projectiles = new_projectiles
            enemies = [e for e in new_enemies if e[7] > 0]
        except Exception as e:
            print(f"Error in projectile collision: {e}")
            print(traceback.format_exc())

        # Check victory condition
        if game_state == "playing" and not enemies:
            game_state = "victory"
            print("Victory: All enemies defeated")

        # Update earthquakes
        new_earthquakes = []
        ground_shake = 0.0
        earthquakes_to_remove = []
        for ex, ey, start_time, radius in earthquakes:
            if current_time - start_time < 0.5:
                new_earthquakes.append((ex, ey, start_time, radius))
                ground_shake = random.uniform(-2.0, 2.0)
            distance = ((player_x + player_width / 2 - ex)**2 + (player_y + player_height / 2 - ey)**2)**0.5
            if distance <= radius:
                player_health -= 100
                print(f"Player hit by earthquake, health: {player_health}")
                earthquakes_to_remove.append((ex, ey, start_time, radius))
        earthquakes = [eq for eq in new_earthquakes if eq not in earthquakes_to_remove]

        # Update fire eruptions (visual only)
        fire_eruptions = [fe for fe in fire_eruptions if current_time - fe[2] < 0.5]

        # Check defeat condition
        if game_state == "playing" and player_health <= 0:
            game_state = "defeat"
            print("Defeat: Player health <= 0")

        # Reset dragon trigger
        if dragon_x >= WIDTH:
            dragon_triggered = False
            print("Dragon left screen, reset dragon_triggered")

        # Clear screen
        screen.fill((0, 0, 0))

        # Sky
        for y in range(300):
            r = int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * y / 300)
            g = int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * y / 300)
            b = int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * y / 300)
            pygame.draw.rect(screen, (r, g, b), (0, y, WIDTH, 1))

        # Sun
        glow_surface = pygame.Surface((200, 200), pygame.SRCALPHA)
        pygame.draw.circle(glow_surface, SUN_GLOW, (100, 100), 100)
        pygame.draw.circle(glow_surface, SUN_GLOW, (100, 100), 70)
        screen.blit(glow_surface, (50, 50))
        pygame.draw.circle(screen, SUN_COLOR, (150, 150), 45)

        # Clouds
        for i, (x, y, w, h, speed) in enumerate(clouds):
            cloud_color = CLOUD_COLOR1 if i % 2 == 0 else CLOUD_COLOR2
            pygame.draw.ellipse(screen, cloud_color, (int(x), int(y), int(w), int(h)))
            inner_w, inner_h = int(w * 0.7), int(h * 0.7)
            if inner_w >= 10 and inner_h >= 10:
                pygame.draw.ellipse(screen, cloud_color, (int(x + w/4), int(y + h/4), inner_w, inner_h))
            clouds[i] = (x + speed, y, w, h, speed)
            if x > WIDTH:
                clouds[i] = (-w, y, w, h, speed)

        # Mountains
        mountain_base = [
            (0, int(300 + ground_shake)), (100, int(220 + ground_shake)), (250, int(180 + ground_shake)),
            (400, int(210 + ground_shake)), (550, int(190 + ground_shake)), (700, int(210 + ground_shake)),
            (850, int(180 + ground_shake)), (1000, int(200 + ground_shake)), (1150, int(220 + ground_shake)),
            (1280, int(300 + ground_shake))
        ]
        mountain_mid = [
            (0, int(280 + ground_shake)), (120, int(200 + ground_shake)), (270, int(170 + ground_shake)),
            (420, int(190 + ground_shake)), (570, int(180 + ground_shake)), (720, int(190 + ground_shake)),
            (870, int(170 + ground_shake)), (1020, int(180 + ground_shake)), (1170, int(200 + ground_shake)),
            (1280, int(280 + ground_shake))
        ]
        mountain_top = [
            (0, int(260 + ground_shake)), (150, int(190 + ground_shake)), (300, int(160 + ground_shake)),
            (450, int(170 + ground_shake)), (600, int(160 + ground_shake)), (750, int(170 + ground_shake)),
            (900, int(150 + ground_shake)), (1050, int(170 + ground_shake)), (1200, int(190 + ground_shake)),
            (1280, int(260 + ground_shake))
        ]
        pygame.draw.polygon(screen, MOUNTAIN_BASE, mountain_base)
        pygame.draw.polygon(screen, MOUNTAIN_MID, mountain_mid)
        pygame.draw.polygon(screen, MOUNTAIN_TOP, mountain_top)
        mist_surface = pygame.Surface((WIDTH, 30), pygame.SRCALPHA)
        pygame.draw.rect(mist_surface, MOUNTAIN_MIST, (0, 0, WIDTH, 30))
        screen.blit(mist_surface, (0, int(270 + ground_shake)))
        for x in range(30, WIDTH, 50):
            pygame.draw.polygon(screen, TREE_COLOR1, [(x, int(300 + ground_shake)), (x + 10, int(260 + ground_shake)), (x + 20, int(300 + ground_shake))])
            pygame.draw.rect(screen, (60, 40, 20), (x + 8, int(300 + ground_shake), 4, 15))

        # Ground
        pygame.draw.rect(screen, GROUND_GRASS1, (0, int(480 + ground_shake), WIDTH, HEIGHT - 480))
        for x in range(0, WIDTH, 80):
            pygame.draw.rect(screen, GROUND_GRASS2, (x, int(480 + ground_shake), 40, HEIGHT - 480))
        for x in range(0, WIDTH, 100):
            pygame.draw.ellipse(screen, ROCK_COLOR, (x, int(500 + ground_shake), 50, 20))
        for x in range(0, WIDTH, 60):
            pygame.draw.rect(screen, GROUND_PATH, (x, int(520 + ground_shake), 30, 15))
            pygame.draw.rect(screen, (50, 40, 30), (x, int(520 + ground_shake), 30, 15), 1)
        for x in range(40, WIDTH, 80):
            pygame.draw.circle(screen, ROCK_COLOR, (x, int(510 + ground_shake)), 6)
            pygame.draw.circle(screen, (40, 30, 20), (x + 2, int(510 + ground_shake)), 4)
            pygame.draw.ellipse(screen, FERN_COLOR, (x + 30, int(530 + ground_shake), 20, 12))
            pygame.draw.ellipse(screen, FERN_COLOR, (x + 35, int(535 + ground_shake), 15, 8))
        for x in range(20, WIDTH, 40):
            pygame.draw.polygon(screen, TREE_COLOR1, [(x, int(480 + ground_shake)), (x + 15, int(400 + ground_shake)), (x + 30, int(480 + ground_shake))])
            pygame.draw.rect(screen, (60, 40, 20), (x + 12, int(480 + ground_shake), 6, 20))
            pygame.draw.polygon(screen, TREE_COLOR2, [(x + 10, int(500 + ground_shake)), (x + 20, int(460 + ground_shake)), (x + 30, int(500 + ground_shake))])
        for x in range(200, WIDTH, 180):
            pygame.draw.rect(screen, FENCE_COLOR, (x, int(500 + ground_shake), 5, 25))
            pygame.draw.rect(screen, FENCE_COLOR, (x + 10, int(500 + ground_shake), 30, 5))
            pygame.draw.rect(screen, (60, 40, 20), (x + 10, int(505 + ground_shake), 30, 1))

        # Castles
        castles = [(150, int(340 + ground_shake)), (450, int(350 + ground_shake)), (750, int(330 + ground_shake)), (1050, int(345 + ground_shake))]
        for i, (x, y) in enumerate(castles):
            pygame.draw.rect(screen, CASTLE_COLOR, (int(x), int(y), 140, 140))
            pygame.draw.rect(screen, CASTLE_SHADOW, (int(x + 3), int(y + 3), 140, 140), 2)
            pygame.draw.rect(screen, CASTLE_MOSS, (int(x + 10), int(y + 110), 30, 20))
            pygame.draw.rect(screen, CASTLE_COLOR, (int(x - 25), int(y - 140), 35, 140))
            pygame.draw.rect(screen, CASTLE_COLOR, (int(x + 130), int(y - 140), 35, 140))
            pygame.draw.polygon(screen, (60, 40, 40), [(int(x - 25), int(y - 140)), (int(x - 7), int(y - 160)), (int(x + 10), int(y - 140))])
            pygame.draw.polygon(screen, (60, 40, 40), [(int(x + 130), int(y - 140)), (int(x + 147), int(y - 160)), (int(x + 165), int(y - 140))])
            for bx in range(int(x), int(x + 140), 15):
                pygame.draw.rect(screen, CASTLE_COLOR, (bx, int(y - 8), 10, 6))
            for wy in range(int(y + 20), int(y + 120), 25):
                glow_color = WINDOW_GLOW1 if wy % 50 == 20 else WINDOW_GLOW2
                pygame.draw.rect(screen, glow_color, (int(x + 40), int(wy), 10, 15))
                pygame.draw.rect(screen, (0, 0, 0), (int(x + 40), int(wy), 10, 15), 1)
                pygame.draw.rect(screen, glow_color, (int(x + 90), int(wy), 10, 15))
                pygame.draw.rect(screen, (0, 0, 0), (int(x + 90), int(wy), 10, 15), 1)
            flag_x = x + 147
            flag_y = y - 160
            flag_wave_offset = math.sin(flag_wave + x / 50) * 10
            flag_surface = pygame.Surface((100, 50), pygame.SRCALPHA)
            flag_color = SOMNIA_FLAG if i % 2 == 0 else QUILLS_FLAG
            text_color = TEXT_COLOR1 if i % 2 == 0 else TEXT_COLOR2
            flag_text = "SOMNIA" if i % 2 == 0 else "QUILLS"
            pygame.draw.rect(flag_surface, flag_color, (0, 0, 100, 50))
            pygame.draw.rect(flag_surface, (0, 0, 0), (0, 0, 100, 50), 2)
            pygame.draw.polygon(flag_surface, (50, 50, 50, 100), [
                (98, 2 + flag_wave_offset / 2), (100, 1 + flag_wave_offset / 2),
                (100, 49 + flag_wave_offset / 2), (98, 48 + flag_wave_offset / 2)
            ])
            text_surface = font.render(flag_text, True, text_color)
            text_rect = text_surface.get_rect(center=(50, 25))
            flag_surface.blit(text_surface, text_rect)
            screen.blit(flag_surface, (int(flag_x), int(flag_y)))
            pygame.draw.rect(screen, (70, 50, 30), (int(flag_x - 2), int(y - 160), 3, 160))

        flag_wave += 0.08

        # Dragon
        if current_time - dragon_frame_time >= 0.2:
            dragon_frame_index = (dragon_frame_index + 1.0) % len(dragon_frames)
            dragon_frame_time = current_time
        if current_time - last_dragon_time >= 10:
            dragon_x = -150.0
            dragon_y = float(random.randint(50, 150))
            last_dragon_time = time.time()
            dragon_triggered = False
            print("New dragon spawned, dragon_triggered reset")
        if dragon_x < WIDTH:
            screen.blit(dragon_frames[int(dragon_frame_index)], (int(dragon_x), int(dragon_y)))
            dragon_x += dragon_speed

        # Draw collision effects
        try:
            for cx, cy, start_time in collision_effects:
                for _ in range(5):
                    offset_x = random.uniform(-10, 10)
                    offset_y = random.uniform(-10, 10)
                    pygame.draw.circle(screen, COLLISION_FLASH, (int(cx + offset_x), int(cy + offset_y)), 3)
        except Exception as e:
            print(f"Error drawing collision effects: {e}")
            print(traceback.format_exc())

        # Draw earthquakes
        try:
            for ex, ey, start_time, radius in earthquakes:
                pygame.draw.circle(screen, (150, 100, 50), (int(ex), int(ey)), int(radius), 2)
                for _ in range(5):
                    px = ex + random.uniform(-radius, radius)
                    py = ey - random.uniform(0, 20)
                    pygame.draw.circle(screen, ERUPTION_COLOR, (int(px), int(py)), 3)
        except Exception as e:
            print(f"Error drawing earthquakes: {e}")
            print(traceback.format_exc())

        # Draw fire eruptions (visual only)
        try:
            for ex, ey, start_time, radius in fire_eruptions:
                pygame.draw.circle(screen, FIRE_ERUPTION_COLOR, (int(ex), int(ey)), int(radius), 2)
                for _ in range(7):
                    px = ex + random.uniform(-radius, radius)
                    py = ey + random.uniform(-radius, radius)
                    fire_color = random.choice([(255, 50, 0), (255, 100, 0), (255, 150, 0)])
                    pygame.draw.circle(screen, fire_color, (int(px), int(py)), 4)
        except Exception as e:
            print(f"Error drawing fire eruptions: {e}")
            print(traceback.format_exc())

        # Draw projectiles
        try:
            for px, py, vx, vy, p_type, damage, source, target_x, target_y, target_type in projectiles:
                size = 10 if p_type in ["E", "hotdog"] else 20
                color = PROJECTILE_E_COLOR if p_type == "E" else PROJECTILE_R_COLOR if p_type == "R" else HOTDOG_COLOR if p_type == "hotdog" else FIREBALL_COLOR
                pygame.draw.circle(screen, color, (int(px), int(py)), size)
                if p_type == "fireball":
                    for _ in range(3):
                        trail_x = px - vx * 0.1 * random.uniform(0.5, 1.5)
                        trail_y = py - vy * 0.1 * random.uniform(0.5, 1.5)
                        pygame.draw.circle(screen, DRAGON_SMOKE, (int(trail_x), int(trail_y)), 5)
                text = "S" if p_type == "E" else "$SOMI" if p_type == "R" else "FUD" if p_type == "hotdog" else "RUGGED"
                text_color = (255, 255, 255) if p_type in ["E", "R"] else (0, 0, 0)
                text_surface = projectile_font.render(text, True, text_color)
                text_rect = text_surface.get_rect(center=(int(px), int(py)))
                screen.blit(text_surface, (int(px - text_rect.width / 2), int(py - text_rect.height / 2)))
        except Exception as e:
            print(f"Error drawing projectiles: {e}")
            print(traceback.format_exc())

        # Draw characters
        try:
            screen.blit(player_frames[int(player_frame_index)], (int(player_x), int(player_y)))
            for x, y, w, h, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x in enemies:
                frames = enemy1_frames if enemy_type == "ourenemy1" else enemy2_frames
                try:
                    screen.blit(frames[int(frame_index)], (int(x), int(y)))
                except IndexError:
                    print(f"IndexError: frame_index={frame_index}, len(frames)={len(frames)}, enemy_type={enemy_type}")
                    screen.blit(frames[0], (int(x), int(y)))
        except Exception as e:
            print(f"Error drawing characters: {e}")
            print(traceback.format_exc())

        # Draw player health bar and cooldowns
        try:
            health_bar_width = 60
            health_bar_height = 8
            health_ratio = player_health / player_max_health
            pygame.draw.rect(screen, (255, 0, 0), (10, 10, health_bar_width, health_bar_height))
            pygame.draw.rect(screen, (0, 0, 255), (10, 10, int(health_bar_width * health_ratio), health_bar_height))
            pygame.draw.rect(screen, (0, 0, 0), (10, 10, health_bar_width, health_bar_height), 1)
            e_cooldown = max(0, 1.5 - (current_time - last_e_attack))
            r_cooldown = max(0, 5.0 - (current_time - last_r_attack))
            e_text = font.render(f"E: {e_cooldown:.1f}s", True, (255, 255, 255))
            r_text = font.render(f"R: {r_cooldown:.1f}s", True, (255, 255, 255))
            screen.blit(e_text, (10, 20))
            screen.blit(r_text, (10, 40))
        except Exception as e:
            print(f"Error drawing health bar/cooldowns: {e}")
            print(traceback.format_exc())

        # Draw enemy health bars
        try:
            for x, y, w, h, speed, enemy_type, frame_index, health, last_attack, jumping, jump_timer, target_y, target_x in enemies:
                health_ratio = health / 2000
                pygame.draw.rect(screen, (255, 255, 255), (int(x), int(y - 15), w, health_bar_height))
                pygame.draw.rect(screen, (255, 0, 0), (int(x), int(y - 15), int(w * health_ratio), health_bar_height))
                pygame.draw.rect(screen, (0, 0, 0), (int(x), int(y - 15), w, health_bar_height), 1)
        except Exception as e:
            print(f"Error drawing enemy health bars: {e}")
            print(traceback.format_exc())

        pygame.display.flip()
        clock.tick(60)

    except Exception as e:
        print(f"Error in game loop: {e}")
        print(traceback.format_exc())
        running = False

pygame.quit()