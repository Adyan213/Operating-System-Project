import pygame
import sys

# --- Configuration ---
WIDTH, HEIGHT = 900, 600
BG_COLOR = (30, 30, 30)
DISK_COLOR = (60, 60, 60)
RAM_COLOR = (20, 60, 100)
LOADER_COLOR = (45, 45, 45)

# Colors for Segments
COLORS = {
    "CODE": (80, 60, 150),
    "DATA": (20, 100, 80),
    "BSS": (160, 100, 20),
    "STACK": (140, 50, 30)
}

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("OS Loader Animation")
font = pygame.font.SysFont("Arial", 16)
large_font = pygame.font.SysFont("Arial", 22, bold=True)

class Segment:
    def __init__(self, name, start_pos, target_pos, color):
        self.name = name
        self.pos = list(start_pos)
        self.target = target_pos
        self.color = color
        self.active = False
        self.reached = False
        self.speed = 4

    def update(self):
        if self.active and not self.reached:
            # Move towards target
            if self.pos[0] < self.target[0]: self.pos[0] += self.speed
            if self.pos[1] > self.target[1]: self.pos[1] -= self.speed
            if self.pos[1] < self.target[1]: self.pos[1] += self.speed
            
            # Check if arrived
            if abs(self.pos[0] - self.target[0]) < 5 and abs(self.pos[1] - self.target[1]) < 5:
                self.pos = list(self.target)
                self.reached = True

    def draw(self, surf):
        rect = pygame.Rect(self.pos[0], self.pos[1], 160, 60)
        pygame.draw.rect(surf, self.color, rect, border_radius=8)
        label = font.render(self.name, True, (255, 255, 255))
        surf.blit(label, (self.pos[0] + 10, self.pos[1] + 10))

# Create Segments (Start on Disk -> Move to RAM)
segments = [
    Segment("CODE SEGMENT", (100, 150), (650, 150), COLORS["CODE"]),
    Segment("DATA SEGMENT", (100, 230), (650, 230), COLORS["DATA"]),
    Segment("BSS / HEAP", (100, 310), (650, 310), COLORS["BSS"]),
    Segment("STACK", (650, 600), (650, 390), COLORS["STACK"]) # Stack comes from "nowhere" (bottom)
]

def draw_static_elements():
    # Secondary Storage Box
    pygame.draw.rect(screen, DISK_COLOR, (70, 80, 220, 450), 2, border_radius=15)
    screen.blit(large_font.render("Secondary storage", True, (200, 200, 200)), (80, 90))
    
    # Physical Memory Box
    pygame.draw.rect(screen, RAM_COLOR, (620, 80, 220, 450), 0, border_radius=15)
    screen.blit(large_font.render("Physical memory", True, (255, 255, 255)), (630, 90))

    # OS Loader Box
    loader_rect = pygame.Rect(350, 200, 200, 200)
    pygame.draw.rect(screen, LOADER_COLOR, loader_rect, border_radius=10)
    pygame.draw.rect(screen, (100, 100, 100), loader_rect, 1, border_radius=10)
    screen.blit(font.render("OS LOADER", True, (255, 255, 0)), (405, 210))

clock = pygame.time.Clock()
step = 0
timer = 0

while True:
    screen.fill(BG_COLOR)
    draw_static_elements()
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    # Animation Trigger Logic
    timer += 1
    if timer == 60: segments[0].active = True
    if segments[0].reached and timer > 120: segments[1].active = True
    if segments[1].reached and timer > 180: segments[2].active = True
    if segments[2].reached and timer > 240: segments[3].active = True

    for seg in segments:
        seg.update()
        seg.draw(screen)

    pygame.display.flip()
    clock.tick(60)