import pygame
import socket
import threading
import json
import sys
from random import randint

HOST = "localhost"
PORT = 8080
SEP = "@"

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
STEP_DELAY = 200
COLORS = [(255, 0, 0), (0, 0, 255), (0, 160, 0), (220, 150, 0), (150, 0, 150), (0, 150, 150)]
GROUPS = [(150, 75, 0), (135, 206, 235), (255, 105, 180), (255, 140, 0), (255, 0, 0), (255, 255, 0), (0, 160, 0), (0, 0, 200)]
SPECIAL = {0: "СТАРТ", 10: "В'язниця", 20: "ПАРКОВКА", 30: "В ТЮРЬМУ", 2: "КАЗНА", 17: "КАЗНА", 33: "КАЗНА", 7: "ШАНС", 22: "ШАНС", 36: "ШАНС", 4: "НАЛОГ", 38: "НАЛОГ"}
STATIONS = (5, 15, 25, 35)

lock = threading.Lock()
sock = None
running = True
my_name = "P" + str(randint(100, 999))
my_id = None
players = []
phase = "WAITING"
current = None
dice = ("0", "0")
msg = ""
disp = {}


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


def color_of(pid):
    return COLORS[(pid - 1) % len(COLORS)]


def send(cmd, payload=""):
    try:
        sock.sendall((cmd + SEP + payload + "\n").encode("utf-8"))
    except OSError:
        pass


def handle_line(line):
    global players, phase, current, dice, msg, my_id
    cmd, _, payload = line.partition(SEP)
    with lock:
        if cmd == "STATE":
            try:
                s = json.loads(payload)
            except ValueError:
                return
            players = s["players"]
            phase = s["phase"]
            current = s["current_turn"]
            for p in players:
                if p["name"] == my_name:
                    my_id = p["id"]
                if p["id"] not in disp:
                    disp[p["id"]] = p["pos"]
        elif cmd == "INFO":
            msg = payload
        elif cmd == "DICE":
            parts = payload.split(SEP, 4)
            if len(parts) == 5:
                dice = (parts[1], parts[2])
                msg = parts[0] + " " + parts[4]


def net_loop():
    global running
    buf = b""
    while running:
        try:
            chunk = sock.recv(4096)
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            handle_line(line.decode("utf-8", errors="replace").strip())
    running = False


def hint():
    if phase == "WAITING":
        return "R - готовий, ENTER - старт"
    if phase == "FINISHED":
        return "Гру завершено"
    if current != my_id:
        return "Чекаємо чужий хід"
    return "B - купити, N - відмовити" if phase == "BUY_DECISION" else "SPACE - підкинути кубики"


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
        screen.blit(smallfont.render(name(i), True, (255, 255, 255) if dark else (0, 0, 0)), (r.x + 3, r.y + 3))
    for k, p in enumerate(players):
        if p["bankrupt"]:
            continue
        r = cell_rect(disp.get(p["id"], p["pos"]))
        cx = r.centerx + (k % 2) * 16 - 8
        cy = r.centery + ((k // 2) % 3) * 16 - 16
        pygame.draw.circle(screen, color_of(p["id"]), (cx, cy), 8)
        pygame.draw.circle(screen, (255, 255, 255) if p["id"] == my_id else (0, 0, 0), (cx, cy), 8, 2)
    screen.blit(font.render("Кубики: " + dice[0] + " + " + dice[1], True, (0, 0, 0)), (board_x + 230, board_y + 250))
    screen.blit(font.render(msg, True, (0, 0, 0)), (board_x + 100, board_y + 300))
    screen.blit(font.render(hint(), True, (150, 0, 0)), (board_x + 100, board_y + 350))
    pygame.draw.rect(screen, (255, 255, 255), (600, 0, 200, 600))
    pygame.draw.line(screen, (0, 0, 0), (600, 0), (600, 600), 2)
    for n, p in enumerate(players):
        label = p["name"] + ": " + str(p["money"]) + (" (ви)" if p["id"] == my_id else "")
        if p["bankrupt"]:
            label = p["name"] + " банкрут"
        screen.blit(smallfont.render(label, True, color_of(p["id"])), (610, 20 + n * 30))


def main():
    global sock, running
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
    except OSError:
        print("Без доступу до сервера")
        return
    threading.Thread(target=net_loop, daemon=True).start()
    send("NAME", my_name)
    step_timer = 0
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    send("ROLL")
                elif e.key == pygame.K_b:
                    send("BUY")
                elif e.key == pygame.K_n:
                    send("PASS")
                elif e.key == pygame.K_r:
                    send("READY")
                elif e.key == pygame.K_RETURN:
                    send("START")
        now = pygame.time.get_ticks()
        with lock:
            if now - step_timer >= STEP_DELAY:
                step_timer = now
                for p in players:
                    if disp.get(p["id"], p["pos"]) != p["pos"]:
                        disp[p["id"]] = (disp[p["id"]] + 1) % 40
            draw()
        pygame.display.flip()
        clock.tick(60)
    sock.close()
    pygame.quit()


main()