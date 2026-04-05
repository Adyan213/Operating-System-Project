import pygame
import sys
import math

pygame.init()

W, H = 900, 560
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Process Memory Mapping — Animated")
clock = pygame.time.Clock()

# ── fonts ──────────────────────────────────────────────────────────────────
font_title  = pygame.font.SysFont("segoeui", 15, bold=True)
font_sub    = pygame.font.SysFont("segoeui", 12)
font_head   = pygame.font.SysFont("segoeui", 13, bold=True)
font_small  = pygame.font.SysFont("segoeui", 11)

# ── colors ─────────────────────────────────────────────────────────────────
BG          = (28, 28, 34)
DISK_BG     = (35, 35, 42)
RAM_BG      = (12, 42, 74)
DISK_BORDER = (68, 68, 76)
RAM_BORDER  = (55, 138, 221)
LOADER_BG   = (30, 30, 38)
LOADER_BOR  = (85, 85, 95)
TEXT_PRI    = (220, 218, 210)
TEXT_MUT    = (136, 135, 128)
TEXT_DIM    = (90, 90, 98)

# segment colors: (fill, border, title_color, sub_color)
C_CODE  = ((74, 58, 156),  (127, 119, 221), (206, 203, 246), (175, 169, 236))
C_DATA  = ((15, 74, 58),   (29, 158, 117),  (159, 225, 203), (93, 202, 165))
C_BSS   = ((74, 46, 8),    (186, 117, 23),  (250, 199, 117), (239, 159, 39))
C_RODAT = ((58, 26, 10),   (153, 60, 29),   (245, 196, 179), (216, 90, 48))
C_STACK = ((58, 26, 10),   (153, 60, 29),   (245, 196, 179), (216, 90, 48))

ARROW_COLORS = {
    "code":  (127, 119, 221),
    "data":  (29, 158, 117),
    "bss":   (186, 117, 23),
}

# ── layout constants ────────────────────────────────────────────────────────
DISK_X,  DISK_Y,  DISK_W,  DISK_H  = 20,  20, 180, 480
RAM_X,   RAM_Y,   RAM_W,   RAM_H   = 700, 20, 180, 480
LOAD_X,  LOAD_Y,  LOAD_W,  LOAD_H  = 300, 140, 160, 220

SEG_H = 58
SEG_PAD = 10

disk_segs = [
    {"label": "Code segment", "sub": "Machine instructions",  "colors": C_CODE,  "y": 80,  "key": "code"},
    {"label": "Data segment", "sub": "Global & static vars",  "colors": C_DATA,  "y": 148, "key": "data"},
    {"label": "BSS segment",  "sub": "Uninitialised data",    "colors": C_BSS,   "y": 216, "key": "bss"},
    {"label": ".rodata",      "sub": "Constants, strings",    "colors": C_RODAT, "y": 284, "key": "rodata"},
]
disk_runtime = {"label": "Heap & stack", "sub": "(runtime only)", "y": 352}

ram_segs = [
    {"label": "Code",      "sub": "Read-only, executable", "colors": C_CODE,  "y": 68,  "key": "code"},
    {"label": "Data",      "sub": "Read-write",             "colors": C_DATA,  "y": 136, "key": "data"},
    {"label": "BSS/Heap",  "sub": "Zeroed & grows up",      "colors": C_BSS,   "y": 204, "key": "bss"},
    {"label": "Stack",     "sub": "Grows downward",         "colors": C_STACK, "y": 300, "key": "stack"},
]

loader_steps = [
    "1. Reads ELF/PE header",
    "2. Allocates virtual space",
    "3. Maps pages to frames",
    "4. Sets permissions",
    "5. Transfers control",
    "6. Demand paging",
]

# ── animation state ─────────────────────────────────────────────────────────
# Each element fades in at a certain time (ms)
TIMELINE = {
    "disk_code":   400,
    "disk_data":   800,
    "disk_bss":    1200,
    "disk_rodata": 1600,
    "disk_rt":     2000,
    "loader":      1000,
    "arrow_d0":    1400,
    "arrow_d1":    1800,
    "arrow_d2":    2200,
    "ram_code":    2600,
    "ram_data":    3000,
    "ram_bss":     3400,
    "ram_stack":   3800,
    "arrow_r0":    2800,
    "arrow_r1":    3200,
    "arrow_r2":    3600,
    "pf_label":    4200,
    "legend":      4600,
}
FADE_DUR = 400  # ms to go from 0 to 255 alpha

# ── helper functions ─────────────────────────────────────────────────────────
def alpha_surface(w, h, color, alpha):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.fill((*color[:3], alpha))
    return s

def draw_rect_rounded(surf, color, rect, radius=10, border=0, border_color=None, alpha=255):
    if alpha < 255:
        tmp = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*color, alpha), (0, 0, rect[2], rect[3]), border_radius=radius)
        if border_color and border > 0:
            pygame.draw.rect(tmp, (*border_color, alpha), (0, 0, rect[2], rect[3]),
                             width=border, border_radius=radius)
        surf.blit(tmp, (rect[0], rect[1]))
    else:
        pygame.draw.rect(surf, color, rect, border_radius=radius)
        if border_color and border > 0:
            pygame.draw.rect(surf, border_color, rect, width=border, border_radius=radius)

def blit_alpha(surf, text_surf, pos, alpha):
    tmp = text_surf.copy()
    tmp.set_alpha(alpha)
    surf.blit(tmp, pos)

def draw_text_centered(surf, font, text, color, cx, cy, alpha=255):
    ts = font.render(text, True, color)
    ts.set_alpha(alpha)
    surf.blit(ts, (cx - ts.get_width() // 2, cy - ts.get_height() // 2))

def draw_arrow(surf, x1, y1, x2, y2, color, alpha=255, width=2):
    if alpha <= 0:
        return
    tmp = pygame.Surface((W, H), pygame.SRCALPHA)
    c = (*color, alpha)
    pygame.draw.line(tmp, c, (x1, y1), (x2, y2), width)
    # arrowhead
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 10
    p1 = (x2 - size * math.cos(angle - 0.4), y2 - size * math.sin(angle - 0.4))
    p2 = (x2 - size * math.cos(angle + 0.4), y2 - size * math.sin(angle + 0.4))
    pygame.draw.polygon(tmp, c, [(x2, y2), p1, p2])
    surf.blit(tmp, (0, 0))

def draw_dashed_line(surf, color, x1, y1, x2, y2, alpha=255, dash=8, gap=5):
    if alpha <= 0:
        return
    tmp = pygame.Surface((W, H), pygame.SRCALPHA)
    length = math.hypot(x2 - x1, y2 - y1)
    dx, dy = (x2 - x1) / length, (y2 - y1) / length
    pos = 0
    drawing = True
    while pos < length:
        seg = min(dash if drawing else gap, length - pos)
        sx, sy = x1 + dx * pos, y1 + dy * pos
        ex, ey = x1 + dx * (pos + seg), y1 + dy * (pos + seg)
        if drawing:
            pygame.draw.line(tmp, (*color, alpha), (int(sx), int(sy)), (int(ex), int(ey)), 1)
        pos += seg
        drawing = not drawing
    surf.blit(tmp, (0, 0))

def get_alpha(key, elapsed_ms):
    t0 = TIMELINE.get(key, 99999)
    if elapsed_ms < t0:
        return 0
    progress = min(1.0, (elapsed_ms - t0) / FADE_DUR)
    return int(progress * 255)

def draw_segment(surf, seg, x, w, elapsed_ms, anim_key):
    a = get_alpha(anim_key, elapsed_ms)
    if a <= 0:
        return
    colors = seg["colors"]
    rect = (x + SEG_PAD, seg["y"], w - SEG_PAD * 2, SEG_H - 4)
    draw_rect_rounded(surf, colors[0], rect, radius=8, border=1,
                      border_color=colors[1], alpha=a)
    draw_text_centered(surf, font_title, seg["label"], colors[2],
                       x + w // 2, seg["y"] + 20, alpha=a)
    draw_text_centered(surf, font_sub, seg["sub"], colors[3],
                       x + w // 2, seg["y"] + 40, alpha=a)

def draw_container(surf, x, y, w, h, bg, border_col, alpha=255):
    draw_rect_rounded(surf, bg, (x, y, w, h), radius=14, border=1,
                      border_color=border_col, alpha=alpha)

def draw_loader(surf, elapsed_ms):
    a = get_alpha("loader", elapsed_ms)
    if a <= 0:
        return
    draw_rect_rounded(surf, LOADER_BG, (LOAD_X, LOAD_Y, LOAD_W, LOAD_H),
                      radius=10, border=1, border_color=LOADER_BOR, alpha=a)
    draw_text_centered(surf, font_head, "OS loader", TEXT_PRI,
                       LOAD_X + LOAD_W // 2, LOAD_Y + 20, alpha=a)
    for i, step in enumerate(loader_steps):
        ts = font_small.render(step, True, TEXT_MUT)
        ts.set_alpha(a)
        surf.blit(ts, (LOAD_X + 10, LOAD_Y + 42 + i * 28))

# ── arrow paths (disk → loader, loader → ram) ────────────────────────────────
# disk seg center-right → loader center-left
def arrow_disk_to_loader(seg_y):
    x1 = DISK_X + DISK_W
    y1 = seg_y + SEG_H // 2
    x2 = LOAD_X
    y2 = LOAD_Y + LOAD_H // 2
    return x1, y1, x2, y2

def arrow_loader_to_ram(ram_seg_y):
    x1 = LOAD_X + LOAD_W
    y1 = LOAD_Y + LOAD_H // 2
    x2 = RAM_X
    y2 = ram_seg_y + SEG_H // 2
    return x1, y1, x2, y2

# ── info panel text ────────────────────────────────────────────────────────
INFO = {
    "idle": "Press SPACE to animate  |  Press R to reset",
    "disk_code":  "Code segment: compiled machine instructions stored in .text section",
    "disk_data":  "Data segment: global variables with initial values (e.g. int x = 42;)",
    "disk_bss":   "BSS: only SIZE recorded on disk. OS zero-fills this in RAM.",
    "disk_rodata":"rodata: read-only constants and string literals",
    "loader":     "OS loader reads file header, allocates virtual address space",
    "ram_code":   "Code loaded as read-only + executable pages in physical RAM",
    "ram_data":   "Data copied as read-write pages. Each process gets its own copy.",
    "ram_bss":    "BSS zero-filled. Heap initialised just above BSS, grows upward.",
    "ram_stack":  "Stack created fresh, grows downward. Holds function frames.",
    "done":       "Loading complete! Every segment is now in physical RAM.",
}

current_info = "idle"

def get_current_info(elapsed_ms):
    if elapsed_ms == 0:
        return "idle"
    checks = [
        (TIMELINE["ram_stack"] + FADE_DUR, "done"),
        (TIMELINE["ram_stack"], "ram_stack"),
        (TIMELINE["ram_bss"],   "ram_bss"),
        (TIMELINE["ram_data"],  "ram_data"),
        (TIMELINE["ram_code"],  "ram_code"),
        (TIMELINE["loader"],    "loader"),
        (TIMELINE["disk_bss"],  "disk_bss"),
        (TIMELINE["disk_data"], "disk_data"),
        (TIMELINE["disk_code"], "disk_code"),
    ]
    for t, key in checks:
        if elapsed_ms >= t:
            return key
    return "idle"

# ── legend ─────────────────────────────────────────────────────────────────
LEGEND = [
    ("Code",      C_CODE[0],  C_CODE[1]),
    ("Data",      C_DATA[0],  C_DATA[1]),
    ("BSS/Heap",  C_BSS[0],   C_BSS[1]),
    ("Stack",     C_STACK[0], C_STACK[1]),
]

# ── main loop ───────────────────────────────────────────────────────────────
elapsed_ms = 0
running_anim = False
start_ticks = 0

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE and not running_anim:
                running_anim = True
                start_ticks = pygame.time.get_ticks()
                elapsed_ms = 0
            if event.key == pygame.K_r:
                running_anim = False
                elapsed_ms = 0

    if running_anim:
        elapsed_ms = pygame.time.get_ticks() - start_ticks

    screen.fill(BG)

    # containers
    draw_container(screen, DISK_X, DISK_Y, DISK_W, DISK_H, DISK_BG, DISK_BORDER)
    draw_container(screen, RAM_X, RAM_Y, RAM_W, RAM_H, RAM_BG, RAM_BORDER)

    # container labels
    draw_text_centered(screen, font_head, "Secondary storage", TEXT_PRI, DISK_X + DISK_W // 2, 42)
    draw_text_centered(screen, font_sub,  "Executable on disk", TEXT_MUT, DISK_X + DISK_W // 2, 60)
    draw_text_centered(screen, font_head, "Physical memory", TEXT_PRI, RAM_X + RAM_W // 2, 42)
    draw_text_centered(screen, font_sub,  "RAM frames", TEXT_MUT, RAM_X + RAM_W // 2, 60)

    # High/Low labels
    ts = font_small.render("High", True, (133, 183, 235))
    screen.blit(ts, (RAM_X + RAM_W + 6, 68))
    ts = font_small.render("Low", True, (133, 183, 235))
    screen.blit(ts, (RAM_X + RAM_W + 6, 370))

    # disk segments
    disk_keys = ["disk_code", "disk_data", "disk_bss", "disk_rodata"]
    for i, seg in enumerate(disk_segs):
        draw_segment(screen, seg, DISK_X, DISK_W, elapsed_ms, disk_keys[i])

    # runtime placeholder (dashed)
    a_rt = get_alpha("disk_rt", elapsed_ms)
    if a_rt > 0:
        tmp = pygame.Surface((DISK_W - SEG_PAD * 2, SEG_H - 4), pygame.SRCALPHA)
        pygame.draw.rect(tmp, (0, 0, 0, 0), tmp.get_rect())
        pygame.draw.rect(tmp, (*DISK_BORDER, a_rt), tmp.get_rect(), width=1,
                         border_radius=8)
        screen.blit(tmp, (DISK_X + SEG_PAD, disk_runtime["y"]))
        draw_text_centered(screen, font_sub, disk_runtime["label"], (*TEXT_DIM, a_rt)[:3],
                           DISK_X + DISK_W // 2, disk_runtime["y"] + 20, alpha=a_rt)
        draw_text_centered(screen, font_small, disk_runtime["sub"], (*TEXT_DIM, a_rt)[:3],
                           DISK_X + DISK_W // 2, disk_runtime["y"] + 38, alpha=a_rt)

    # loader
    draw_loader(screen, elapsed_ms)

    # ram segments
    ram_keys = ["ram_code", "ram_data", "ram_bss", "ram_stack"]
    for i, seg in enumerate(ram_segs):
        draw_segment(screen, seg, RAM_X, RAM_W, elapsed_ms, ram_keys[i])

    # grow arrows inside ram
    a_bss = get_alpha("ram_bss", elapsed_ms)
    if a_bss > 0:
        ts = font_small.render("grows up", True, (*C_BSS[3][:3],))
        ts.set_alpha(a_bss)
        screen.blit(ts, (RAM_X + 20, ram_segs[2]["y"] + 38))

    # arrows disk → loader
    arrow_keys_d = ["arrow_d0", "arrow_d1", "arrow_d2"]
    arrow_seg_keys = ["code", "data", "bss"]
    for i, (akey, skey) in enumerate(zip(arrow_keys_d, arrow_seg_keys)):
        a = get_alpha(akey, elapsed_ms)
        if a > 0:
            x1, y1, x2, y2 = arrow_disk_to_loader(disk_segs[i]["y"])
            draw_arrow(screen, x1, y1, x2, y2, ARROW_COLORS[skey], alpha=a)

    # arrows loader → ram
    arrow_keys_r = ["arrow_r0", "arrow_r1", "arrow_r2"]
    for i, (akey, skey) in enumerate(zip(arrow_keys_r, arrow_seg_keys)):
        a = get_alpha(akey, elapsed_ms)
        if a > 0:
            x1, y1, x2, y2 = arrow_loader_to_ram(ram_segs[i]["y"])
            draw_arrow(screen, x1, y1, x2, y2, ARROW_COLORS[skey], alpha=a)

    # page fault dashed line
    a_pf = get_alpha("pf_label", elapsed_ms)
    if a_pf > 0:
        mid_y = 430
        draw_dashed_line(screen, DISK_BORDER, DISK_X + DISK_W, mid_y,
                         RAM_X, mid_y, alpha=a_pf)
        label = font_small.render("Page fault -> demand paging", True, TEXT_DIM)
        label.set_alpha(a_pf)
        screen.blit(label, (W // 2 - label.get_width() // 2, mid_y + 8))

    # legend
    a_leg = get_alpha("legend", elapsed_ms)
    if a_leg > 0:
        lx = 20
        for name, fill, border in LEGEND:
            pygame.draw.rect(screen, fill, (lx, H - 36, 14, 14), border_radius=3)
            pygame.draw.rect(screen, border, (lx, H - 36, 14, 14), width=1, border_radius=3)
            ts = font_small.render(name, True, TEXT_PRI)
            ts.set_alpha(a_leg)
            screen.blit(ts, (lx + 18, H - 36))
            lx += 90

    # info bar
    info_text = INFO.get(get_current_info(elapsed_ms), "")
    ts = font_sub.render(info_text, True, TEXT_MUT)
    screen.blit(ts, (W // 2 - ts.get_width() // 2, H - 18))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()