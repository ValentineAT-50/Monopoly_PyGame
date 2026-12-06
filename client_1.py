import pygame
import socket
import threading
import json
import sys
import time
from random import randint

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = 5555

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("Monopoly Pygame")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 20)
smallfont = pygame.font.SysFont("Arial", 12)

board_x = 0
board_y = 0
board_size = 600
corner = 75
cell = 50
pawn_pos = 0
steps_left = 0
step_timer = 0
STEP_DELAY = 200
dice = (0, 0)
COLORS = [(255, 0, 0), (0, 0, 255), (0, 160, 0), (220, 150, 0), (150, 0, 150), (0, 150, 150)]
GROUPS = [(150, 75, 0), (135, 206, 235), (255, 105, 180), (255, 140, 0), (255, 0, 0), (255, 255, 0), (0, 160, 0), (0, 0, 200)]
SPECIAL = {0: "СТАРТ", 10: "Prison", 20: "ПАРКОВКА", 30: "В ТЮРЬМУ", 2: "КАЗНА", 17: "КАЗНА", 33: "КАЗНА", 7: "ШАНС", 22: "ШАНС", 36: "ШАНС", 4: "НАЛОГ", 38: "НАЛОГ"}
STATIONS = (5, 15, 25, 35)

my_id = 0
others = {}
pos_x = 0
pos_y = 0
running = True
sock = None


def kubiki():
    kubik1 = randint(1, 6)
    kubik2 = randint(1, 6)
    return kubik1, kubik2, kubik1 + kubik2, kubik1 == kubik2


def name(i):
    if i in SPECIAL:
        return SPECIAL[i]
    if i in STATIONS:
        return "ВОКЗАЛ"
    return "Вулиця " + str(i)


def cell_rect(i):
    if i == 0:
        return pygame.Rect(board_x + board_size - corner, board_y + board_size - corner, corner, corner)
    if i < 10:
        return pygame.Rect(board_x + board_size - corner - i * cell, board_y + board_size - corner, cell, corner)
    if i == 10:
        return pygame.Rect(board_x, board_y + board_size - corner, corner, corner)
    if i < 20:
        return pygame.Rect(board_x, board_y + board_size - corner - (i - 10) * cell, corner, cell)
    if i == 20:
        return pygame.Rect(board_x, board_y, corner, corner)
    if i < 30:
        return pygame.Rect(board_x + corner + (i - 21) * cell, board_y, cell, corner)
    if i == 30:
        return pygame.Rect(board_x + board_size - corner, board_y, corner, corner)
    return pygame.Rect(board_x + board_size - corner, board_y + corner + (i - 31) * cell, corner, cell)


def pawn_point(i, pid):
    r = cell_rect(i)
    return r.centerx + (pid % 2) * 16 - 8, r.centery + ((pid // 2) % 3) * 16 - 16


def read_json(buf):
    decoder = json.JSONDecoder()
    while True:
        try:
            obj, end = decoder.raw_decode(buf)
            return obj, buf[end:]
        except json.JSONDecodeError:
            data = sock.recv(4096).decode("utf-8")
            if not data:
                raise ConnectionError
            buf += data


def net_loop():
    global others, running
    buf = ""
    while running:
        try:
            sock.sendall(json.dumps({"x": pos_x, "y": pos_y}).encode("utf-8"))
            obj, buf = read_json(buf)
            others = obj
        except Exception:
            running = False
            break
        time.sleep(0.03)


def draw():
    screen.fill((200, 230, 200))
    for i in range(40):
        r = cell_rect(i)
        if i in SPECIAL:
            col = (235, 235, 235)
        elif i in STATIONS:
            col = (180, 180, 180)
        else:
            col = GROUPS[(i // 5) % 8]
        dark = col == GROUPS[0] or col == GROUPS[7]
        pygame.draw.rect(screen, col, r)
        pygame.draw.rect(screen, (0, 0, 0), r, 1)
        txt = smallfont.render(name(i), True, (255, 255, 255) if dark else (0, 0, 0))
        screen.blit(txt, (r.x + 3, r.y + 3))
    for k, p in others.items():
        pid = int(k)
        pygame.draw.circle(screen, COLORS[pid % len(COLORS)], (int(p["x"]), int(p["y"])), 8)
        pygame.draw.circle(screen, (255, 255, 255) if pid == my_id else (0, 0, 0), (int(p["x"]), int(p["y"])), 8, 2)
    d = font.render("Кубики: " + str(dice[0]) + " + " + str(dice[1]), True, (0, 0, 0))
    screen.blit(d, (board_x + 230, board_y + 250))
    h = font.render("SPACE - підкинути кубики" if steps_left == 0 else "Ход...", True, (150, 0, 0))
    screen.blit(h, (board_x + 200, board_y + 300))
    pygame.draw.rect(screen, (255, 255, 255), (600, 0, 200, 600))
    pygame.draw.line(screen, (0, 0, 0), (600, 0), (600, 600), 2)
    for n, k in enumerate(sorted(others, key=int)):
        pid = int(k)
        label = "Player " + str(pid + 1) + (" (вы)" if pid == my_id else "")
        t = font.render(label, True, COLORS[pid % len(COLORS)])
        screen.blit(t, (610, 20 + n * 30))


def main():
    global sock, my_id, running, pos_x, pos_y, pawn_pos, steps_left, step_timer, dice
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
        obj, rest = read_json("")
        my_id = obj["id"]
    except Exception:
        print("Unconectble")
        return
    pos_x, pos_y = pawn_point(pawn_pos, my_id)
    threading.Thread(target=net_loop, daemon=True).start()
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE and steps_left == 0:
                k1, k2, total, dbl = kubiki()
                dice = (k1, k2)
                steps_left = total
        now = pygame.time.get_ticks()
        if steps_left > 0 and now - step_timer >= STEP_DELAY:
            step_timer = now
            pawn_pos = (pawn_pos + 1) % 40
            steps_left -= 1
            pos_x, pos_y = pawn_point(pawn_pos, my_id)
        draw()
        pygame.display.flip()
        clock.tick(60)
    sock.close()
    pygame.quit()


main()