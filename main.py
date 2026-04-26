import pygame
import sys
import random

pygame.init()

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 480
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Desktop Buddy")

clock = pygame.time.Clock()

# Character
char_x = 400
char_y = 350
char_width = 48
char_height = 48
char_speed = 2

# State machine
state = "idle"
state_timer = 0
state_duration = random.randint(60, 180)

# Special animation timer - counts up independently from state_timer
# This keeps track of how long since the last special animation
special_timer = 0
# First special triggers after ~1.5 to 2.5 minutes
special_cooldown = 60 * random.randint(100, 160)

# Backgrounds
backgrounds = [
    (40, 40, 60),
    (60, 40, 40),
    (40, 60, 40),
    (50, 40, 70),
    (30, 60, 60),
]
current_bg = 0


############# DEBUG ############
# Debug font
debug_font = pygame.font.SysFont("monospace", 16)
#################################


running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.MOUSEBUTTONDOWN:
            current_bg = (current_bg + 1) % len(backgrounds)

    # Both timers count up every frame
    state_timer += 1
    special_timer += 1

    # Check if it's time for a special animation
    # This can interrupt either idle or walking, but not another special
    if state != "special" and state != "transition" and special_timer >= special_cooldown:
        if state == "walking":
            state = "transition"
            state_timer = 0
            state_duration = 30  # half a second pause
        else:
            # Already idle, go straight to special
            state = "special"
            state_timer = 0
            state_duration = 60 * random.randint(50, 90)
            special_timer = 0
            special_cooldown = 60 * random.randint(100, 160)

    if state == "idle":
        # Standing still, waiting for the timer to hit the target
        if state_timer >= state_duration:
            state = "walking"
            state_timer = 0
            # Walk for 1 to 4 seconds
            state_duration = random.randint(60, 240)
            # Pick a random direction
            char_speed = random.choice([-2, 2])

    elif state == "walking":
        # Move the character
        char_x += char_speed
        # Bounce off walls
        if char_x <= 0 or char_x + char_width >= SCREEN_WIDTH:
            char_speed = -char_speed
        # Check if we've walked long enough
        if state_timer >= state_duration:
            state = "idle"
            state_timer = 0
            # Idle for 1 to 3 seconds
            state_duration = random.randint(60, 180)

    elif state == "special":
        # Character is doing a special animation (reading, painting, etc.)
        # For now it just stands still - later this will play a special sprite
        if state_timer >= state_duration:
            # Done with special, go back to idle
            state = "idle"
            state_timer = 0
            state_duration = random.randint(60, 180)

    elif state == "transition":
        # Brief pause before special starts - uses idle sprite later
        if state_timer >= state_duration:
            state = "special"
            state_timer = 0
            state_duration = 60 * random.randint(50, 90)
            special_timer = 0
            special_cooldown = 60 * random.randint(100, 160)

    screen.fill(backgrounds[current_bg])
    pygame.draw.rect(screen, (255, 100, 100), (char_x, char_y, char_width, char_height))


    ############ DEBUG ###########
    # Debug info
    debug_lines = [
        f"State: {state}",
        f"State Timer: {state_timer}/{state_duration}",
        f"Special Timer: {special_timer}/{special_cooldown}",
        f"Position: {char_x}",
        f"Speed: {char_speed}",
    ]
    for i, line in enumerate(debug_lines):
        text = debug_font.render(line, True, (200, 200, 200))
        screen.blit(text, (10, 10 + i * 20))
    ##############################


    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()