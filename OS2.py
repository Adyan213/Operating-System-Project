import pygame
import sys
import time

pygame.init()

# ── window ────────────────────────────────────────────────────────────────────
W, H = 960, 620
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Process Memory Map — Heap & Stack Animation")
clock = pygame.time.Clock()

# ── fonts ─────────────────────────────────────────────────────────────────────
try:
    F_TITLE = pygame.font.SysFont("segoeui",  14, bold=True)
    F_SUB   = pygame.font.SysFont("segoeui",  11)
    F_MONO  = pygame.font.SysFont("consolas", 11)
    F_ADDR  = pygame.font.SysFont("consolas", 10)
    F_BIG   = pygame.font.SysFont("segoeui",  13, bold=True)
    F_BTN   = pygame.font.SysFont("segoeui",  12)
    F_WARN  = pygame.font.SysFont("segoeui",  13, bold=True)
except:
    F_TITLE = pygame.font.SysFont(None, 18, bold=True)
    F_SUB   = pygame.font.SysFont(None, 14)
    F_MONO  = pygame.font.SysFont(None, 14)
    F_ADDR  = pygame.font.SysFont(None, 13)
    F_BIG   = pygame.font.SysFont(None, 17, bold=True)
    F_BTN   = pygame.font.SysFont(None, 15)
    F_WARN  = pygame.font.SysFont(None, 17, bold=True)

# ── palette ───────────────────────────────────────────────────────────────────
BG          = (22, 22, 28)
MEM_BG      = (26, 26, 32)
PANEL_BG    = (30, 30, 38)
PANEL_BOR   = (55, 55, 65)

TEXT_PRI    = (220, 218, 210)
TEXT_MUT    = (140, 138, 130)
TEXT_DIM    = (80,  80,  90)
TEXT_WARN   = (226, 75,  74)

C_KERNEL_BG  = (38,  38,  46)
C_KERNEL_TX  = (100, 100, 110)

C_STACK_BG   = (52,  22,   8)
C_STACK_BOR  = (153, 60,  29)
C_STACK_FRM  = (80,  36,  16)
C_STACK_TX   = (245, 196, 179)
C_STACK_HDR  = (215, 90,  48)

C_GAP_BG     = (22,  22,  28)
C_GAP_TX     = (55,  55,  65)

C_HEAP_BG    = (42,  26,   4)
C_HEAP_BOR   = (186, 117, 23)
C_HEAP_BLK   = (76,  50,  10)
C_HEAP_TX    = (250, 199, 117)
C_HEAP_HDR   = (186, 117, 23)

C_BSS_BG     = (48,  30,   4)
C_BSS_BOR    = (186, 117, 23)
C_BSS_TX     = (250, 199, 117)

C_DATA_BG    = (10,  40,  26)
C_DATA_BOR   = (29,  158, 117)
C_DATA_TX    = (159, 225, 203)

C_CODE_BG    = (28,  18,  66)
C_CODE_BOR   = (127, 119, 221)
C_CODE_TX    = (206, 203, 246)

C_BTN_BG     = (40,  40,  50)
C_BTN_BOR    = (70,  70,  85)
C_BTN_HOV    = (55,  55,  68)
C_BTN_TX     = (200, 198, 190)

C_WARN_BG    = (60,  20,  20)
C_WARN_BOR   = (200, 60,  60)

# ── layout ────────────────────────────────────────────────────────────────────
ADDR_W   = 62          # left address column
MEM_X    = ADDR_W + 8
MEM_W    = 340
MEM_Y    = 10
MEM_H    = H - 20
MEM_R    = MEM_X + MEM_W

PANEL_X  = MEM_R + 16
PANEL_W  = W - PANEL_X - 10

# fixed segment heights
SEG_KERNEL = 38
SEG_BSS    = 34
SEG_DATA   = 34
SEG_CODE   = 40

# dynamic zone heights (total pool for heap+stack+gap)
DYNAMIC_H  = MEM_H - SEG_KERNEL - SEG_BSS - SEG_DATA - SEG_CODE

STACK_TOP_Y = MEM_Y + SEG_KERNEL         # stack grows DOWN from here
HEAP_BOT_Y  = MEM_Y + MEM_H - SEG_CODE - SEG_DATA - SEG_BSS  # heap grows UP into here

FRAME_H    = 28   # height of one stack frame or heap block
FRAME_GAP  = 3    # gap between frames
MAX_SLOTS  = 8    # max frames/blocks each side

# animation
ANIM_SPEED = 12   # px per frame for slide-in

# ── state ─────────────────────────────────────────────────────────────────────
# Each frame: {"label": str, "anim": 0..FRAME_H, "removing": bool}
stack_frames = []
heap_blocks  = []

STACK_NAMES = ["main()", "readFile()", "parseData()", "processChunk()",
               "validateInput()", "sortArray()", "computeHash()", "writeOutput()"]
HEAP_NAMES  = ["buf[512]", "node* n", "char* str", "int arr[100]",
               "struct S", "listItem*", "double* vec", "Matrix* m"]

# event log
log_entries = []   # list of (text, color)
MAX_LOG = 10

# auto demo
AUTO_SCRIPT = [
    ("push", None), ("push", None), ("malloc", None),
    ("push", None), ("malloc", None), ("malloc", None),
    ("push", None), ("pop", None),  ("malloc", None),
    ("push", None), ("free", None), ("push", None),
    ("malloc", None), ("push", None), ("malloc", None),
    ("pop", None),  ("free", None), ("malloc", None),
    ("push", None), ("pop", None),  ("pop", None),
    ("free", None), ("push", None),
]
auto_running  = False
auto_idx      = 0
auto_interval = 0.8   # seconds between steps
auto_last     = 0.0

overflow_flash = 0   # countdown frames for red flash

# ── helpers ───────────────────────────────────────────────────────────────────
def draw_rect_border(surf, bg, border, rect, radius=6, bw=1):
    pygame.draw.rect(surf, bg, rect, border_radius=radius)
    pygame.draw.rect(surf, border, rect, width=bw, border_radius=radius)

def text_center(surf, font, txt, color, cx, cy):
    ts = font.render(txt, True, color)
    surf.blit(ts, (cx - ts.get_width()//2, cy - ts.get_height()//2))

def text_left(surf, font, txt, color, x, cy):
    ts = font.render(txt, True, color)
    surf.blit(ts, (x, cy - ts.get_height()//2))

def add_log(msg, color):
    log_entries.append((msg, color))
    if len(log_entries) > MAX_LOG:
        log_entries.pop(0)

def total_used():
    return len(stack_frames) + len(heap_blocks)

def gap_ok():
    return total_used() < MAX_SLOTS * 2 - 2

# ── actions ───────────────────────────────────────────────────────────────────
def push_stack():
    global overflow_flash
    alive = [f for f in stack_frames if not f["removing"]]
    if len(alive) >= MAX_SLOTS:
        add_log("STACK OVERFLOW!", TEXT_WARN)
        overflow_flash = 90
        return
    name = STACK_NAMES[len(alive) % len(STACK_NAMES)]
    stack_frames.append({"label": name, "anim": 0, "removing": False})
    add_log("PUSH  " + name, C_STACK_TX)

def pop_stack():
    alive = [f for f in stack_frames if not f["removing"]]
    if not alive:
        add_log("Stack is empty", TEXT_MUT)
        return
    alive[-1]["removing"] = True
    add_log("POP   " + alive[-1]["label"], TEXT_MUT)

def malloc_heap():
    global overflow_flash
    alive = [b for b in heap_blocks if not b["removing"]]
    if len(alive) >= MAX_SLOTS:
        add_log("OUT OF MEMORY!", TEXT_WARN)
        overflow_flash = 90
        return
    name = HEAP_NAMES[len(alive) % len(HEAP_NAMES)]
    heap_blocks.append({"label": "malloc → " + name, "anim": 0, "removing": False})
    add_log("ALLOC " + name, C_HEAP_TX)

def free_heap():
    alive = [b for b in heap_blocks if not b["removing"]]
    if not alive:
        add_log("Nothing to free", TEXT_MUT)
        return
    alive[-1]["removing"] = True
    add_log("FREE  " + alive[-1]["label"].replace("malloc → ",""), TEXT_MUT)

def reset_all():
    global stack_frames, heap_blocks, log_entries, auto_running, auto_idx, overflow_flash
    stack_frames  = []
    heap_blocks   = []
    log_entries   = []
    auto_running  = False
    auto_idx      = 0
    overflow_flash = 0

# ── buttons ───────────────────────────────────────────────────────────────────
class Button:
    def __init__(self, label, x, y, w, h, action):
        self.label  = label
        self.rect   = pygame.Rect(x, y, w, h)
        self.action = action
        self.hov    = False

    def draw(self, surf):
        bg  = C_BTN_HOV if self.hov else C_BTN_BG
        draw_rect_border(surf, bg, C_BTN_BOR, self.rect, radius=5)
        text_center(surf, F_BTN, self.label, C_BTN_TX,
                    self.rect.centerx, self.rect.centery)

    def check(self, pos):
        self.hov = self.rect.collidepoint(pos)

    def click(self, pos):
        if self.rect.collidepoint(pos):
            self.action()
            return True
        return False

def toggle_auto():
    global auto_running, auto_idx, auto_last
    auto_running = not auto_running
    if auto_running:
        auto_idx  = 0
        auto_last = time.time()

BW = PANEL_W - 4
BH = 30
bx = PANEL_X + 2

buttons = [
    Button("Push stack frame  ↓",     bx, 0, BW, BH, push_stack),
    Button("Pop  stack frame  ↑",     bx, 0, BW, BH, pop_stack),
    Button("malloc()  heap block  ↑", bx, 0, BW, BH, malloc_heap),
    Button("free()    heap block  ↓", bx, 0, BW, BH, free_heap),
    Button("▶  Auto demo",            bx, 0, BW, BH, toggle_auto),
    Button("↺  Reset",                bx, 0, BW, BH, reset_all),
]

def layout_buttons():
    info_h   = 110
    log_h    = 160
    warn_h   = 36
    gap_v    = 8
    btn_area_top = MEM_Y + info_h + gap_v + log_h + gap_v + warn_h + gap_v
    for i, btn in enumerate(buttons):
        btn.rect.y = btn_area_top + i * (BH + 5)

layout_buttons()

# ── draw memory column ────────────────────────────────────────────────────────
def draw_memory():
    # background
    pygame.draw.rect(screen, MEM_BG, (MEM_X, MEM_Y, MEM_W, MEM_H), border_radius=10)
    pygame.draw.rect(screen, PANEL_BOR, (MEM_X, MEM_Y, MEM_W, MEM_H), width=1, border_radius=10)

    # ── kernel (top) ──────────────────────────────────────────────────────────
    ky = MEM_Y
    pygame.draw.rect(screen, C_KERNEL_BG,
                     (MEM_X, ky, MEM_W, SEG_KERNEL),
                     border_radius=10)
    pygame.draw.line(screen, PANEL_BOR,
                     (MEM_X, ky + SEG_KERNEL), (MEM_R, ky + SEG_KERNEL))
    text_center(screen, F_BIG, "Kernel space", C_KERNEL_TX,
                MEM_X + MEM_W//2, ky + SEG_KERNEL//2 - 7)
    text_center(screen, F_SUB, "protected — user code cannot access",
                TEXT_DIM, MEM_X + MEM_W//2, ky + SEG_KERNEL//2 + 8)

    # ── stack zone ────────────────────────────────────────────────────────────
    stack_alive = [f for f in stack_frames if not f["removing"] or f["anim"] > 0]
    stack_zone_h = max(44, len([f for f in stack_frames if not f["removing"]]) * (FRAME_H + FRAME_GAP) + 44)
    sz_y = ky + SEG_KERNEL

    pygame.draw.rect(screen, C_STACK_BG,
                     (MEM_X, sz_y, MEM_W, stack_zone_h))
    pygame.draw.line(screen, C_STACK_BOR,
                     (MEM_X, sz_y + stack_zone_h), (MEM_R, sz_y + stack_zone_h))

    # stack header
    text_center(screen, F_BIG, "↓  Stack", C_STACK_HDR,
                MEM_X + MEM_W//2, sz_y + 20)

    # stack frames (newest at top = lowest address)
    alive_stack = [f for f in stack_frames if not f["removing"] or f["anim"] > 0]
    for i, frame in enumerate(reversed(alive_stack)):
        fh = frame["anim"]
        fy = sz_y + 38 + i * (FRAME_H + FRAME_GAP)
        if fh <= 0:
            continue
        fr = pygame.Rect(MEM_X + 10, fy, MEM_W - 20, fh)
        draw_rect_border(screen, C_STACK_FRM, C_STACK_BOR, fr, radius=5)
        if fh >= FRAME_H - 4:
            text_center(screen, F_MONO, frame["label"], C_STACK_TX,
                        fr.centerx, fr.centery)

    # ── gap ───────────────────────────────────────────────────────────────────
    gap_top = sz_y + stack_zone_h
    heap_alive = [b for b in heap_blocks if not b["removing"]]
    heap_zone_h = max(44, len(heap_alive) * (FRAME_H + FRAME_GAP) + 44)
    gap_bot = HEAP_BOT_Y - heap_zone_h
    gap_h   = max(0, gap_bot - gap_top)

    pygame.draw.rect(screen, C_GAP_BG, (MEM_X, gap_top, MEM_W, gap_h))
    pygame.draw.line(screen, C_GAP_TX,
                     (MEM_X, gap_top), (MEM_R, gap_top), 1)

    if gap_h > 18:
        text_center(screen, F_SUB, "— unmapped gap —", C_GAP_TX,
                    MEM_X + MEM_W//2, gap_top + gap_h//2)

    # overflow collision warning fill
    global overflow_flash
    if overflow_flash > 0 and gap_h <= 0:
        alpha = min(180, overflow_flash * 3)
        s = pygame.Surface((MEM_W, 20), pygame.SRCALPHA)
        s.fill((220, 40, 40, alpha))
        screen.blit(s, (MEM_X, gap_top))

    # ── heap zone ─────────────────────────────────────────────────────────────
    hz_y = gap_bot
    pygame.draw.rect(screen, C_HEAP_BG,
                     (MEM_X, hz_y, MEM_W, heap_zone_h))
    pygame.draw.line(screen, C_HEAP_BOR,
                     (MEM_X, hz_y), (MEM_R, hz_y))

    # heap blocks (newest at top of heap zone = highest heap address)
    alive_heap = [b for b in heap_blocks if not b["removing"] or b["anim"] > 0]
    for i, blk in enumerate(reversed(alive_heap)):
        bh_px = blk["anim"]
        by = hz_y + heap_zone_h - 38 - i * (FRAME_H + FRAME_GAP) - bh_px
        if bh_px <= 0:
            continue
        br = pygame.Rect(MEM_X + 10, by, MEM_W - 20, bh_px)
        draw_rect_border(screen, C_HEAP_BLK, C_HEAP_BOR, br, radius=5)
        if bh_px >= FRAME_H - 4:
            text_center(screen, F_MONO, blk["label"], C_HEAP_TX,
                        br.centerx, br.centery)

    # heap footer header
    text_center(screen, F_BIG, "Heap  ↑", C_HEAP_HDR,
                MEM_X + MEM_W//2, hz_y + heap_zone_h - 18)
    pygame.draw.line(screen, C_HEAP_BOR,
                     (MEM_X, hz_y + heap_zone_h), (MEM_R, hz_y + heap_zone_h))

    # ── BSS ───────────────────────────────────────────────────────────────────
    by2 = HEAP_BOT_Y
    pygame.draw.rect(screen, C_BSS_BG, (MEM_X, by2, MEM_W, SEG_BSS))
    pygame.draw.line(screen, C_BSS_BOR, (MEM_X, by2 + SEG_BSS), (MEM_R, by2 + SEG_BSS))
    text_center(screen, F_BIG, "BSS", C_BSS_TX,
                MEM_X + MEM_W//2, by2 + SEG_BSS//2 - 7)
    text_center(screen, F_SUB, "uninitialised globals — zero-filled",
                C_HEAP_BOR, MEM_X + MEM_W//2, by2 + SEG_BSS//2 + 8)

    # ── Data ──────────────────────────────────────────────────────────────────
    dy = by2 + SEG_BSS
    pygame.draw.rect(screen, C_DATA_BG, (MEM_X, dy, MEM_W, SEG_DATA))
    pygame.draw.line(screen, C_DATA_BOR, (MEM_X, dy + SEG_DATA), (MEM_R, dy + SEG_DATA))
    text_center(screen, F_BIG, "Data  (.data)", C_DATA_TX,
                MEM_X + MEM_W//2, dy + SEG_DATA//2 - 7)
    text_center(screen, F_SUB, "initialised global variables",
                C_DATA_BOR, MEM_X + MEM_W//2, dy + SEG_DATA//2 + 8)

    # ── Code ──────────────────────────────────────────────────────────────────
    cy2 = dy + SEG_DATA
    pygame.draw.rect(screen, C_CODE_BG,
                     (MEM_X, cy2, MEM_W, SEG_CODE),
                     border_radius=10)
    text_center(screen, F_BIG, "Code  (.text)", C_CODE_TX,
                MEM_X + MEM_W//2, cy2 + SEG_CODE//2 - 7)
    text_center(screen, F_SUB, "machine instructions — read-only",
                C_CODE_BOR, MEM_X + MEM_W//2, cy2 + SEG_CODE//2 + 8)

# ── draw address bar ──────────────────────────────────────────────────────────
def draw_addr_bar():
    addrs = [
        (MEM_Y + 4,                           "0xFFFF"),
        (MEM_Y + SEG_KERNEL + 4,              "stack"),
        (MEM_Y + MEM_H//2,                    "···"),
        (MEM_Y + MEM_H - SEG_CODE - SEG_DATA - SEG_BSS - 4, "heap"),
        (MEM_Y + MEM_H - SEG_CODE - 4,       "0x0100"),
        (MEM_Y + MEM_H - 4,                   "0x0000"),
    ]
    for y, label in addrs:
        ts = F_ADDR.render(label, True, TEXT_DIM)
        screen.blit(ts, (ADDR_W - ts.get_width() - 2, y))
        pygame.draw.line(screen, TEXT_DIM,
                         (ADDR_W + 1, y + 6), (MEM_X - 1, y + 6), 1)

# ── draw right panel ──────────────────────────────────────────────────────────
def draw_panel():
    # ── info box ──────────────────────────────────────────────────────────────
    ix, iy, iw, ih = PANEL_X, MEM_Y, PANEL_W, 108
    draw_rect_border(screen, PANEL_BG, PANEL_BOR,
                     (ix, iy, iw, ih), radius=8)
    text_left(screen, F_BIG, "Memory stats", TEXT_PRI, ix + 12, iy + 16)

    alive_s = len([f for f in stack_frames if not f["removing"]])
    alive_h = len([b for b in heap_blocks  if not b["removing"]])
    total   = alive_s + alive_h
    pct     = int(total / (MAX_SLOTS * 2) * 100)
    gap_slots = MAX_SLOTS * 2 - total

    rows = [
        ("Stack frames",  str(alive_s),          C_STACK_TX),
        ("Heap blocks",   str(alive_h),           C_HEAP_TX),
        ("Gap slots free",str(gap_slots),         TEXT_PRI if gap_slots > 4 else TEXT_WARN),
        ("Fill %",        str(pct) + "%",         TEXT_PRI),
    ]
    for i, (lbl, val, col) in enumerate(rows):
        ry = iy + 34 + i * 18
        text_left(screen,  F_SUB, lbl, TEXT_MUT, ix + 14, ry)
        ts = F_MONO.render(val, True, col)
        screen.blit(ts, (ix + iw - ts.get_width() - 14, ry - ts.get_height()//2))

    # fill bar
    bar_x, bar_y, bar_w, bar_h = ix + 14, iy + 88, iw - 28, 10
    pygame.draw.rect(screen, C_BTN_BG, (bar_x, bar_y, bar_w, bar_h), border_radius=4)
    fill_w = int(bar_w * total / (MAX_SLOTS * 2))
    if fill_w > 0:
        fc = C_STACK_BOR if pct > 70 else C_HEAP_BOR
        pygame.draw.rect(screen, fc, (bar_x, bar_y, fill_w, bar_h), border_radius=4)

    # ── log box ───────────────────────────────────────────────────────────────
    lx, ly, lw, lh = PANEL_X, MEM_Y + 116, PANEL_W, 158
    draw_rect_border(screen, PANEL_BG, PANEL_BOR,
                     (lx, ly, lw, lh), radius=8)
    text_left(screen, F_BIG, "Event log", TEXT_PRI, lx + 12, ly + 14)
    pygame.draw.line(screen, PANEL_BOR,
                     (lx + 8, ly + 26), (lx + lw - 8, ly + 26))

    visible = log_entries[-9:]
    for i, (msg, color) in enumerate(visible):
        ts = F_MONO.render(msg, True, color)
        screen.blit(ts, (lx + 12, ly + 34 + i * 14))

    # ── overflow warning ──────────────────────────────────────────────────────
    global overflow_flash
    wx, wy, ww, wh = PANEL_X, MEM_Y + 282, PANEL_W, 34
    if overflow_flash > 0:
        draw_rect_border(screen, C_WARN_BG, C_WARN_BOR,
                         (wx, wy, ww, wh), radius=6)
        text_center(screen, F_WARN, "Stack overflow / Out of memory!",
                    TEXT_WARN, wx + ww//2, wy + wh//2)
        overflow_flash -= 1
    else:
        draw_rect_border(screen, PANEL_BG, PANEL_BOR,
                         (wx, wy, ww, wh), radius=6)
        gap_slots2 = MAX_SLOTS * 2 - alive_s - alive_h
        msg = "Gap: " + str(gap_slots2) + " slots remaining"
        col = TEXT_WARN if gap_slots2 <= 2 else (C_HEAP_BOR if gap_slots2 <= 5 else TEXT_MUT)
        text_center(screen, F_SUB, msg, col, wx + ww//2, wy + wh//2)

    # ── buttons ───────────────────────────────────────────────────────────────
    for i, btn in enumerate(buttons):
        if i == 4:  # auto button
            btn.label = "⏸  Stop auto" if auto_running else "▶  Auto demo"
        btn.draw(screen)

    # ── speed label ───────────────────────────────────────────────────────────
    sx = PANEL_X + 2
    sy = buttons[-1].rect.bottom + 10
    text_left(screen, F_SUB, "Auto speed:", TEXT_MUT, sx, sy + 8)
    speeds = ["Slow", "Med", "Fast"]
    sw = (PANEL_W - 8) // 3
    for i, lbl in enumerate(speeds):
        sr = pygame.Rect(sx + i * (sw + 2), sy + 18, sw, 22)
        vals = [1.4, 0.8, 0.35]
        active = abs(auto_interval - vals[i]) < 0.1
        bg = C_STACK_BOR if active else C_BTN_BG
        draw_rect_border(screen, bg, C_BTN_BOR, sr, radius=4)
        col = TEXT_PRI if active else TEXT_MUT
        text_center(screen, F_BTN, lbl, col, sr.centerx, sr.centery)

    # ── instructions ──────────────────────────────────────────────────────────
    tips = ["SPACE = push stack", "D = pop stack",
            "M = malloc heap",   "F = free heap",
            "A = auto demo",     "R = reset"]
    ty = sy + 50
    text_left(screen, F_SUB, "Keyboard shortcuts:", TEXT_DIM, sx, ty)
    for i, tip in enumerate(tips):
        col = C_STACK_TX if "stack" in tip else (C_HEAP_TX if "heap" in tip or "malloc" in tip else TEXT_DIM)
        text_left(screen, F_ADDR, tip, col, sx + 6, ty + 16 + i * 14)

# ── update animations ─────────────────────────────────────────────────────────
def update_anims():
    # grow in
    for f in stack_frames:
        if not f["removing"] and f["anim"] < FRAME_H:
            f["anim"] = min(FRAME_H, f["anim"] + ANIM_SPEED)
    for b in heap_blocks:
        if not b["removing"] and b["anim"] < FRAME_H:
            b["anim"] = min(FRAME_H, b["anim"] + ANIM_SPEED)

    # shrink out
    for f in stack_frames:
        if f["removing"]:
            f["anim"] = max(0, f["anim"] - ANIM_SPEED)
    for b in heap_blocks:
        if b["removing"]:
            b["anim"] = max(0, b["anim"] - ANIM_SPEED)

    # purge fully removed
    stack_frames[:] = [f for f in stack_frames if not (f["removing"] and f["anim"] == 0)]
    heap_blocks[:]  = [b for b in heap_blocks  if not (b["removing"] and b["anim"] == 0)]

# ── speed buttons ─────────────────────────────────────────────────────────────
def check_speed_click(pos):
    global auto_interval
    sx = PANEL_X + 2
    sy = buttons[-1].rect.bottom + 28
    sw = (PANEL_W - 8) // 3
    vals = [1.4, 0.8, 0.35]
    for i in range(3):
        sr = pygame.Rect(sx + i * (sw + 2), sy, sw, 22)
        if sr.collidepoint(pos):
            auto_interval = vals[i]
            return True
    return False

# ── main loop ─────────────────────────────────────────────────────────────────
running = True
while running:
    mx, my = pygame.mouse.get_pos()
    for btn in buttons:
        btn.check((mx, my))

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not check_speed_click(event.pos):
                for btn in buttons:
                    btn.click(event.pos)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:  push_stack()
            if event.key == pygame.K_d:      pop_stack()
            if event.key == pygame.K_m:      malloc_heap()
            if event.key == pygame.K_f:      free_heap()
            if event.key == pygame.K_r:      reset_all()
            if event.key == pygame.K_a:      toggle_auto()
            if event.key == pygame.K_ESCAPE: running = False

    # auto demo tick
    if auto_running:
        now = time.time()
        if now - auto_last >= auto_interval:
            auto_last = now
            if auto_idx < len(AUTO_SCRIPT):
                action, _ = AUTO_SCRIPT[auto_idx]
                auto_idx += 1
                if action == "push":   push_stack()
                elif action == "pop":  pop_stack()
                elif action == "malloc": malloc_heap()
                elif action == "free":   free_heap()
            else:
                auto_running = False
                auto_idx = 0

    update_anims()

    screen.fill(BG)
    draw_addr_bar()
    draw_memory()
    draw_panel()

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()