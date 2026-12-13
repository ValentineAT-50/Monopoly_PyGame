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
STEP_DELAY = 200
COLORS = [(255, 0, 0), (0, 0, 255), (0, 160, 0), (220, 150, 0), (150, 0, 150), (0, 150, 150)]
GROUPS = [(150, 75, 0), (135, 206, 235), (255, 105, 180), (255, 140, 0), (255, 0, 0), (255, 255, 0), (0, 160, 0), (0, 0, 200)]
TYPE_COLORS = {"go": (235, 235, 235), "chance": (255, 240, 180), "tax": (230, 200, 200), "jail": (200, 200, 200)}

lock = threading.Lock()
sock = None
running = True
my_name = "P" + str(randint(100, 999))
my_id = None
state = {"phase": "WAITING", "current_turn": None, "players": [], "owners": {}, "board": []}
dice = (0, 0)
msg = ""
disp = {}


def board_len(s):
    # Кількість клітинок береться з сервера; 16 — запасне значення до першого STATE
    return len(s["board"]) or 16


def cell_rect(i, n):
    # Поле з n клітинок по периметру квадрата: на кожній стороні side клітинок, 0 — правий нижній кут
    side = n // 4
    c = board_size // (side + 1)
    if i < side:            # низ, справа наліво
        col, row = side - i, side
    elif i < 2 * side:      # ліва сторона, знизу вгору
        col, row = 0, side - (i - side)
    elif i < 3 * side:      # верх, зліва направо
        col, row = i - 2 * side, 0
    else:                   # права сторона, згори вниз
        col, row = side, i - 3 * side
    return pygame.Rect(board_x + col * c, board_y + row * c, c, c)


def wrap(text, width):
    # Розбиваємо назву клітинки на рядки, щоб вона влазила в клітинку
    lines, cur = [], ""
    for word in text.split():
        test = (cur + " " + word).strip()
        if smallfont.size(test)[0] <= width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def color_of(pid):
    return COLORS[(pid - 1) % len(COLORS)]


def send(cmd, payload=""):
    try:
        sock.sendall((cmd + SEP + payload + "\n").encode("utf-8"))
    except OSError:
        pass


def handle_line(line):
    global state, dice, msg, my_id
    cmd, _, payload = line.partition(SEP)
    with lock:
        if cmd == "STATE":
            try:
                new_state = json.loads(payload)
            except ValueError:
                return
            # Нова партія: сервер скинув усіх на 0 — фішки ставимо одразу, без "пробігу" по колу
            new_game = new_state["phase"] == "TURN" and state["phase"] in ("WAITING", "FINISHED")
            state = new_state
            for p in state["players"]:
                if p["name"] == my_name:
                    my_id = p["id"]
                if p["id"] not in disp or new_game:
                    disp[p["id"]] = p["pos"]
        elif cmd == "INFO":
            msg = payload
        elif cmd == "DICE":
            parts = payload.split(SEP, 4)
            if len(parts) == 5:
                nick, d1, d2, _pos, event = parts
                dice = (d1, d2)
                msg = nick + " " + event
        elif cmd == "CHAT":
            parts = payload.split(SEP, 1)
            if len(parts) == 2:
                msg = parts[0] + ": " + parts[1]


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


def hint(s):
    ph = s["phase"]
    if ph == "WAITING":
        return "R - готовий, ENTER - старт гри"
    if ph == "FINISHED":
        return "Гру завершено. R / ENTER - нова гра"
    if s["current_turn"] != my_id:
        for p in s["players"]:
            if p["id"] == s["current_turn"]:
                return "Ходить " + p["name"]
        return "Очікування"
    if ph == "BUY_DECISION":
        return "B - купити, N - відмовити"
    return "SPACE - підкинути кубики"


def draw(s, d, m):
    screen.fill((200, 230, 200))
    n = board_len(s)
    for i, tile in enumerate(s["board"]):
        r = cell_rect(i, n)
        col = TYPE_COLORS.get(tile["type"], GROUPS[i % len(GROUPS)])
        dark = col == GROUPS[0] or col == GROUPS[7]
        pygame.draw.rect(screen, col, r)
        pygame.draw.rect(screen, (0, 0, 0), r, 1)
        text_col = (255, 255, 255) if dark else (0, 0, 0)
        lines = wrap(tile["name"], r.w - 6)
        if tile["price"]:
            lines.append(str(tile["price"]))
        for k, line in enumerate(lines):
            screen.blit(smallfont.render(line, True, text_col), (r.x + 3, r.y + 3 + k * 14))
        o = s["owners"].get(str(i))
        if o is not None:
            pygame.draw.circle(screen, color_of(o), (r.right - 12, r.bottom - 12), 7)
            pygame.draw.circle(screen, (0, 0, 0), (r.right - 12, r.bottom - 12), 7, 1)
    for k, p in enumerate(s["players"]):
        if p["bankrupt"]:
            continue
        r = cell_rect(disp.get(p["id"], p["pos"]), n)
        cx = r.centerx + (k % 2) * 16 - 8
        cy = r.centery + ((k // 2) % 3) * 16 + 8
        pygame.draw.circle(screen, color_of(p["id"]), (cx, cy), 8)
        pygame.draw.circle(screen, (255, 255, 255) if p["id"] == my_id else (0, 0, 0), (cx, cy), 8, 2)
    screen.blit(font.render("Кубики: " + str(d[0]) + " + " + str(d[1]), True, (0, 0, 0)), (board_x + 140, board_y + 160))
    for k, line in enumerate(wrap(m, 300)[:6]):
        screen.blit(smallfont.render(line, True, (0, 0, 0)), (board_x + 140, board_y + 200 + k * 16))
    screen.blit(smallfont.render(hint(s), True, (150, 0, 0)), (board_x + 140, board_y + 420))
    pygame.draw.rect(screen, (255, 255, 255), (600, 0, 200, 600))
    pygame.draw.line(screen, (0, 0, 0), (600, 0), (600, 600), 2)
    for n, p in enumerate(s["players"]):
        label = p["name"] + ": " + str(p["money"])
        if p["id"] == my_id:
            label += " (ви)"
        if p["bankrupt"]:
            label = p["name"] + " банкрут"
        if s["phase"] == "WAITING" and p["ready"]:
            label += " [готовий]"
        if s["current_turn"] == p["id"] and s["phase"] in ("TURN", "BUY_DECISION"):
            label = "> " + label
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
                n = board_len(state)
                for p in state["players"]:
                    if disp.get(p["id"], p["pos"]) != p["pos"]:
                        # ГОЛОВНИЙ БАГ був тут: "% 40", а на сервері поле з 16 клітинок.
                        # Коли гравець проходив СТАРТ (позиція 14 -> 3), фішка бігла 15..39, 0..3 — ціле коло.
                        disp[p["id"]] = (disp[p["id"]] + 1) % n
            snap_state = {"phase": state["phase"], "current_turn": state["current_turn"],
                          "players": list(state["players"]), "owners": dict(state["owners"]),
                          "board": list(state.get("board", []))}
            snap_dice, snap_msg = dice, msg
        draw(snap_state, snap_dice, snap_msg)
        pygame.display.flip()
        clock.tick(60)
    sock.close()
    pygame.quit()


main()
