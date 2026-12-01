
"""Maze Escape — Pygame arcade edition. Run this file, beside maze_logic.py."""
import json
import math
import os
from pathlib import Path
import time

import pygame
from maze_logic import Game, LEVELS

pygame.init()
W, H = 1120, 800
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption('MAZE ESCAPE  /  FIVE MISSIONS')
clock = pygame.time.Clock()

# Modern dark/neon palette
BG = (8, 13, 26)
PANEL = (19, 29, 49)
CARD = (25, 39, 63)
BORDER = (51, 75, 108)
TEXT = (235, 245, 255)
MUTED = (145, 165, 191)
CYAN = (75, 229, 218)
GOLD = (255, 205, 78)
RED = (255, 112, 135)
WALL = (43, 68, 108)
FLOOR = (15, 26, 45)

FONT_TITLE = pygame.font.SysFont('segoeui', 47, bold=True)
FONT_BIG = pygame.font.SysFont('segoeui', 33, bold=True)
FONT_MED = pygame.font.SysFont('segoeui', 22, bold=True)
FONT = pygame.font.SysFont('segoeui', 18)
FONT_SMALL = pygame.font.SysFont('segoeui', 15)

SAVE_FILE = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'MazeEscape' / 'progress.json'


def load_progress():
    try:
        raw = json.loads(SAVE_FILE.read_text(encoding='utf-8'))
        unlocked = int(raw.get('unlocked', 1))
        stars = raw.get('stars', {})
        return max(1, min(4, unlocked)), {str(i): max(0, min(3, int(stars.get(str(i), 0)))) for i in range(1, 6)}
    except (OSError, ValueError, TypeError, AttributeError):
        return 1, {str(i): 0 for i in range(1, 6)}


def save_progress():
    try:
        SAVE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SAVE_FILE.write_text(json.dumps({'unlocked': unlocked, 'stars': best_stars}, indent=2),
                             encoding='utf-8')
    except OSError:
        pass


unlocked, best_stars = load_progress()


def txt(s, font, color, x, y, center=False):
    surface = font.render(str(s), True, color)
    rect = surface.get_rect(center=(x, y)) if center else surface.get_rect(topleft=(x, y))
    screen.blit(surface, rect)
    return rect


def rounded(rect, fill, radius=14, outline=None, width=1):
    pygame.draw.rect(screen, fill, rect, border_radius=radius)
    if outline:
        pygame.draw.rect(screen, outline, rect, width=width, border_radius=radius)


def pill(label, rect, filled=False, enabled=True):
    mouse = pygame.mouse.get_pos()
    hover = rect.collidepoint(mouse) and enabled
    fill = CYAN if filled else ((39, 62, 92) if hover else PANEL)
    edge = CYAN if filled or hover else BORDER
    rounded(rect, fill, 12, edge)
    txt(label, FONT_MED if filled else FONT, BG if filled else TEXT, rect.centerx, rect.centery, True)


def draw_star(cx, cy, radius, filled=True):
    """Draw real vector stars so missing font symbols cannot become boxes."""
    points = []
    for i in range(10):
        angle = -math.pi / 2 + i * math.pi / 5
        size = radius if i % 2 == 0 else radius * .45
        points.append((round(cx + math.cos(angle) * size), round(cy + math.sin(angle) * size)))
    pygame.draw.polygon(screen, GOLD if filled else (46, 65, 92), points)
    pygame.draw.polygon(screen, (255, 236, 169) if filled else BORDER, points, 2)


def draw_stars(cx, cy, rating, radius=17, gap=42):
    for index in range(3):
        draw_star(cx + (index-1)*gap, cy, radius, index < rating)


def fmt(seconds):
    seconds = int(max(0, seconds))
    return f'{seconds // 60:02}:{seconds % 60:02}'


def draw_pacman(cx, cy, r, facing, t):
    # Animated wedge, eye, glow. No external sprites necessary.
    pygame.draw.circle(screen, (40, 58, 72), (cx, cy), r + 5)
    pygame.draw.circle(screen, GOLD, (cx, cy), r)
    a = {'right': 0, 'left': math.pi, 'up': -math.pi / 2,
         'down': math.pi / 2}[facing]
    opening = .16 + .27 * abs(math.sin(t * 8))
    points = [(cx, cy)]
    for i in range(11):
        angle = a - opening + i * (2 * opening / 10)
        points.append((cx + math.cos(angle) * (r + 3),
                       cy + math.sin(angle) * (r + 3)))
    pygame.draw.polygon(screen, FLOOR, points)
    eye_a = a - math.pi / 2
    ex = int(cx + math.cos(eye_a) * r * .44)
    ey = int(cy + math.sin(eye_a) * r * .44)
    pygame.draw.circle(screen, BG, (ex, ey), max(2, int(r * .12)))


# MENU: vertically scrollable cards. Level 5 ALWAYS enabled.
page = 'menu'
scroll_y = 0
menu_clicks = []
game = None
level = 1
started_at = None
paused_since = None
pause_total = 0
hint_penalty = 0
hints = 0
hint_route = []
hint_expiry = 0
show_trail = False
reveal_abyss = False
last_direction = 'right'
status = ''
won_seconds = 0
win_saved = False


def available(n):
    return n == 1 or n == 5 or n <= unlocked


def start_level(n):
    global page, game, level, started_at, paused_since, pause_total
    global hints, hint_penalty, hint_route, show_trail, reveal_abyss, status, win_saved
    if not available(n):
        return
    level = n
    game = Game(n)
    started_at = None
    paused_since = None
    pause_total = 0
    hints = 0
    hint_penalty = 0
    hint_route = []
    show_trail = False
    reveal_abyss = False
    win_saved = False
    status = ('THE ABYSS: Find three keys. Press T to turn off the blindfold.' if n == 5
              else 'Find the key, then reach the glowing exit.')
    page = 'game'


def elapsed():
    if game is None or started_at is None:
        return 0
    if game.won:
        return won_seconds
    now = paused_since if paused_since is not None else time.monotonic()
    return max(0, now - started_at - pause_total + hint_penalty)


def pause_toggle():
    global paused_since, pause_total
    if game.won:
        return
    if paused_since is None:
        paused_since = time.monotonic()
    else:
        pause_total += time.monotonic() - paused_since
        paused_since = None


def do_move(dx, dy):
    global started_at, status, hint_route, last_direction, won_seconds
    global unlocked, win_saved
    if paused_since is not None or game.won:
        return
    if dx > 0:
        last_direction = 'right'
    elif dx < 0:
        last_direction = 'left'
    elif dy > 0:
        last_direction = 'down'
    elif dy < 0:
        last_direction = 'up'
    result = game.move(dx, dy)
    if result == 'wall':
        return
    if result == 'locked':
        status = 'Gate locked. Collect every key first.'
        return
    if started_at is None:
        started_at = time.monotonic()
    hint_route = []
    if result == 'key':
        status = ('All keys collected! Find the real gate.' if game.has_key else
                  f'{len(game.collected_keys)} of 3 keys found. Keep exploring!')
    elif result == 'decoy':
        status = 'False gate! Keep searching for the real exit.'
    elif result == 'win':
        won_seconds = max(0, time.monotonic() - started_at - pause_total + hint_penalty)
        stars = game.stars(won_seconds, hints)
        best_stars[str(level)] = max(best_stars[str(level)], stars)
        if 1 <= level <= 3:
            unlocked = max(unlocked, level + 1)
        save_progress()
        win_saved = True
        status = f'Mission complete! Earned {stars} star(s).'


def request_hint():
    global started_at, hints, hint_penalty, hint_route, hint_expiry, status
    if level == 5 or game.won or paused_since is not None:
        return
    if started_at is None:
        started_at = time.monotonic()
    hints += 1
    hint_penalty += 30
    target = game.maze.exit if game.has_key else game.maze.key
    hint_route = game.maze.path(game.position, target)[1:5]
    hint_expiry = time.monotonic() + 2
    status = 'Next 4 steps shown for 2 seconds. +30s penalty; maximum 2 stars.'


def draw_background():
    screen.fill(BG)
    for y in range(0, H, 40):
        pygame.draw.line(screen, (13, 24, 42), (0, y), (W, y))
    for x in range(0, W, 40):
        pygame.draw.line(screen, (13, 24, 42), (x, 0), (x, H))


def draw_menu():
    global menu_clicks
    draw_background()
    txt('MAZE  /  ESCAPE', FONT_TITLE, TEXT, 62, 39)
    txt('FIVE MISSIONS. ONE WAY OUT.', FONT_MED, CYAN, 65, 106)
    txt('Beat each mission to unlock the next. The Abyss is always available.',
        FONT, MUTED, 65, 147)
    pygame.draw.line(screen, BORDER, (65, 184), (1055, 184), 1)

    menu_clicks = []
    viewport = pygame.Rect(60, 197, 1000, 526)
    screen.set_clip(viewport)
    for i in range(5):
        n = i + 1
        y = 215 + i * 132 - scroll_y
        rect = pygame.Rect(65, y, 990, 112)
        if rect.bottom < viewport.top or rect.top > viewport.bottom:
            continue
        active = available(n)
        special = n == 5
        rounded(rect, PANEL if active else (16, 25, 41), 17,
                GOLD if special else CYAN if active and rect.collidepoint(pygame.mouse.get_pos()) else BORDER,
                2 if special else 1)
        pygame.draw.circle(screen, GOLD if special else CYAN if active else MUTED,
                           (115, y + 56), 27, 2)
        txt(f'{n:02}', FONT_MED, GOLD if special else TEXT if active else MUTED, 115, y + 55, True)
        txt(LEVELS[i][0].split(' - ')[1].upper(), FONT_MED,
            GOLD if special else TEXT if active else MUTED, 163, y + 20)
        explanation = ('3 keys  /  false gates  /  darkness  /  no hints' if special else
                       f'{LEVELS[i][1]} x {LEVELS[i][2]}  /  random maze')
        txt(explanation, FONT_SMALL, MUTED, 164, y + 61)
        starcount = best_stars[str(n)]
        draw_stars(764, y + 53, starcount, radius=13, gap=29)
        button = pygame.Rect(866, y + 31, 160, 50)
        pill('PLAY' if active else 'LOCKED', button, filled=active, enabled=active)
        if active:
            menu_clicks.append((rect, n))

    screen.set_clip(None)
    rounded(pygame.Rect(65, 732, 990, 46), PANEL, 10, BORDER)
    txt('SCROLL MOUSE WHEEL TO SEE ALL LEVELS   |   CLICK PLAY',
        FONT_SMALL, MUTED, 560, 754, True)


def draw_board():
    maze = game.maze
    # Level 5 starts in torch mode. T zooms out to reveal the entire maze.
    cols, rows = ((21, 15) if not reveal_abyss else (maze.width, maze.height)) if level == 5 else (maze.width, maze.height)
    region = pygame.Rect(36, 204, 1048, 490)
    tile = min(region.width // cols, region.height // rows)
    cam_x = max(0, min(maze.width - cols, game.position[0] - cols // 2))
    cam_y = max(0, min(maze.height - rows, game.position[1] - rows // 2))
    left = region.x + (region.width - cols * tile) // 2
    top = region.y + (region.height - rows * tile) // 2
    board = pygame.Rect(left - 4, top - 4, cols * tile + 8, rows * tile + 8)
    rounded(board, (5, 12, 25), 8, BORDER, 2)
    visible = None if (level == 5 and reveal_abyss) else game.visible_tiles()

    def on_screen(pos):
        x, y = pos
        return (cam_x <= x < cam_x + cols and cam_y <= y < cam_y + rows
                and (visible is None or pos in visible))

    def cell(pos):
        x, y = pos
        return (left + (x - cam_x) * tile + tile // 2,
                top + (y - cam_y) * tile + tile // 2)

    for y in range(cam_y, cam_y + rows):
        for x in range(cam_x, cam_x + cols):
            pos = (x, y)
            if visible is not None and pos not in visible:
                continue
            color = FLOOR if pos in maze.floor else WALL
            block = pygame.Rect(left + (x - cam_x) * tile,
                                top + (y - cam_y) * tile, tile, tile)
            pygame.draw.rect(screen, color, block)
            if pos not in maze.floor:
                pygame.draw.rect(screen, (36, 62, 102), block, 1)

    if show_trail and level != 5:
        for pos in game.visited - {game.position}:
            if on_screen(pos):
                pygame.draw.circle(screen, (60, 150, 179), cell(pos), max(2, tile // 9))

    if time.monotonic() <= hint_expiry:
        for pos in hint_route:
            if on_screen(pos):
                pygame.draw.circle(screen, GOLD, cell(pos), max(3, tile // 7))

    for pos in game.keys - game.collected_keys:
        if on_screen(pos):
            cx, cy = cell(pos)
            r = max(5, tile // 3)
            pygame.draw.polygon(screen, GOLD, [(cx, cy-r), (cx+r, cy), (cx, cy+r), (cx-r, cy)])
            pygame.draw.circle(screen, BG, (cx, cy), max(2, r // 4))

    for pos in game.decoys | {maze.exit}:
        if on_screen(pos):
            cx, cy = cell(pos)
            r = max(6, tile // 2 - 3)
            color = RED if pos in game.revealed_decoys else CYAN if game.has_key else (111, 138, 155)
            pygame.draw.rect(screen, color, (cx-r, cy-r, 2*r, 2*r), 3, border_radius=3)
            if not game.has_key:
                pygame.draw.line(screen, color, (cx, cy-r+3), (cx, cy+r-3), 2)

    # Soft concentric torch aura follows Pac-Man in The Abyss.
    if level == 5 and not reveal_abyss:
        px, py = cell(game.position)
        for radius, alpha in [(tile * 4, 10), (tile * 3, 16), (tile * 2, 26)]:
            glow = pygame.Surface((int(radius * 2 + 2), int(radius * 2 + 2)), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 204, 94, alpha),
                               (glow.get_width() // 2, glow.get_height() // 2), int(radius))
            screen.blit(glow, (px - glow.get_width() // 2, py - glow.get_height() // 2))
    draw_pacman(*cell(game.position), max(5, tile // 3), last_direction, time.monotonic())


def draw_game():
    draw_background()
    txt('MAZE ESCAPE', FONT_BIG, TEXT, 35, 21)
    txt(LEVELS[level - 1][0].upper(), FONT_MED, GOLD if level == 5 else CYAN, 38, 73)
    pill('MENU  [ESC]', pygame.Rect(925, 28, 157, 47))
    rounded(pygame.Rect(36, 114, 1048, 73), PANEL, 14, BORDER)
    key_status = f'{len(game.collected_keys)} / 3' if level == 5 else ('FOUND' if game.has_key else 'MISSING')
    info = [('TIME', fmt(elapsed())), ('MOVES', str(game.moves)),
            ('KEYS', key_status), ('BEST', f'{best_stars[str(level)]} / 3')]
    for i, (heading, value) in enumerate(info):
        x = 58 + i * 257
        txt(heading, FONT_SMALL, MUTED, x, 125)
        txt(value, FONT_MED, CYAN if i == 2 else TEXT, x, 147)
    draw_board()
    targets = game.targets()
    rounded(pygame.Rect(36, 707, 1048, 76), PANEL, 12, BORDER)
    txt(status[:105], FONT, GOLD, 53, 716)
    txt(f'3 STAR TARGET: {targets["three_moves"]} moves AND {fmt(targets["three_seconds"])}',
        FONT_SMALL, CYAN, 53, 749)
    txt('ARROWS move  |  P pause  |  N restart  |  ESC menu',
        FONT_SMALL, MUTED, 575, 749)
    if level != 5:
        txt(f'T trail: {"ON" if show_trail else "OFF"}    |    H hint (+30s)',
            FONT_SMALL, MUTED, 740, 79)
    else:
        txt(f'T: {"FULL MAP" if reveal_abyss else "TORCHLIGHT"}   |   HINTS OFF', FONT_SMALL, GOLD, 727, 79)

    if paused_since is not None or game.won:
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((3, 9, 22, 190))
        screen.blit(shade, (0, 0))
        box = pygame.Rect(279, 212, 562, 350)
        rounded(box, PANEL, 20, CYAN, 2)
        if game.won:
            title = 'MISSION COMPLETE'
            rating = game.stars(won_seconds, hints)
            txt(title, FONT_BIG, CYAN, W // 2, 262, True)
            draw_stars(W // 2, 336, rating, radius=29, gap=81)
            txt(f'{fmt(won_seconds)} elapsed    •    {game.moves} moves',
                FONT_MED, TEXT, W // 2, 399, True)
            if level in (1, 2, 3):
                txt(f'LEVEL {level+1} UNLOCKED!', FONT, GOLD, W // 2, 445, True)
            elif level == 5:
                txt('THE ABYSS CONQUERED', FONT, GOLD, W // 2, 445, True)
            else:
                txt('ALL MAIN LEVELS CLEARED', FONT, GOLD, W // 2, 445, True)
            txt('ENTER: next level / menu    •    ESC: menu    •    N: retry',
                FONT_SMALL, MUTED, W // 2, 515, True)
        else:
            txt('PAUSED', FONT_TITLE, TEXT, W // 2, 289, True)
            txt('Press P to resume or ESC for the menu', FONT, MUTED, W // 2, 402, True)


def handle_key(key):
    global page, scroll_y, show_trail, reveal_abyss, status
    if page == 'menu':
        if key == pygame.K_DOWN:
            scroll_y = min(365, scroll_y + 100)
        elif key == pygame.K_UP:
            scroll_y = max(0, scroll_y - 100)
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
            if available(key - pygame.K_0):
                start_level(key - pygame.K_0)
        return
    if key == pygame.K_ESCAPE:
        page = 'menu'
    elif key == pygame.K_n:
        start_level(level)
    elif key == pygame.K_p:
        pause_toggle()
    elif key == pygame.K_h:
        request_hint()
    elif key == pygame.K_t:
        if level == 5:
            reveal_abyss = not reveal_abyss
            status = 'Full map revealed. Press T to return to torchlight.' if reveal_abyss else 'Torchlight enabled. Follow your Pac-Man.'
        else:
            show_trail = not show_trail
    elif key == pygame.K_RETURN and game.won:
        if level < 4:
            start_level(level + 1)
        else:
            page = 'menu'
    elif key in (pygame.K_LEFT, pygame.K_a):
        do_move(-1, 0)
    elif key in (pygame.K_RIGHT, pygame.K_d):
        do_move(1, 0)
    elif key in (pygame.K_UP, pygame.K_w):
        do_move(0, -1)
    elif key in (pygame.K_DOWN, pygame.K_s):
        do_move(0, 1)


running = True
pygame.key.set_repeat(175, 60)
while running:
    clock.tick(60)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            handle_key(event.key)
        elif event.type == pygame.MOUSEWHEEL and page == 'menu':
            scroll_y = max(0, min(365, scroll_y - event.y * 76))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if page == 'menu':
                for rect, n in menu_clicks:
                    if pygame.Rect(60, 197, 1000, 526).collidepoint(event.pos) and rect.collidepoint(event.pos):
                        start_level(n)
                        break
            elif page == 'game' and pygame.Rect(925, 28, 157, 47).collidepoint(event.pos):
                page = 'menu'
    if page == 'menu':
        draw_menu()
    else:
        draw_game()
    pygame.display.flip()
pygame.quit()
