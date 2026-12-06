import pygame
import socket
import threading
import json
import sys
from random import randint, choice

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
PORT = 5555
MAX_PLAYERS = 4
COLORS = [(255, 0, 0), (0, 0, 255), (0, 160, 0), (220, 150, 0)]
GROUPS = [(150, 75, 0), (135, 206, 235), (255, 105, 180), (255, 140, 0), (255, 0, 0), (255, 255, 0), (0, 160, 0), (0, 0, 200)]
SPECIAL = {0: "СТАРТ", 10: "Player", 20: "ПАРКОВКА", 30: "В ТЮРЬМУ", 2: "КАЗНА", 17: "КАЗНА", 33: "КАЗНА", 7: "ШАНС", 22: "ШАНС", 36: "ШАНС", 4: "НАЛОГ", 38: "НАЛОГ"}
STATIONS = (5, 15, 25, 35)

state = {"phase": "lobby", "turn": 0, "players": [], "owners": {}, "dice": [0, 0], "steps": 0, "double": False, "msg": "", "winner": -1}
lock = threading.Lock()
clients = {}
mode = "server"
my_index = 0
sock = None
step_timer = 0


def kubiki():
    kubik1 = randint(1, 6)
    kubik2 = randint(1, 6)
    return kubik1, kubik2, kubik1 + kubik2, kubik1 == kubik2


def price(i):
    if i in SPECIAL:
        return 0
    if i in STATIONS:
        return 200
    return 60 + i * 10


def rent(i):
    if i in STATIONS:
        return 25
    return price(i) // 10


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


def release(idx):
    for k in [k for k, v in state["owners"].items() if v == idx]:
        del state["owners"][k]


def kill(idx):
    state["players"][idx]["alive"] = False
    release(idx)
    if state["phase"] not in ("lobby", "over") and state["turn"] == idx:
        state["steps"] = 0
        state["double"] = False
        next_turn()


def next_turn(same=False):
    ps = state["players"]
    alive = [i for i, p in enumerate(ps) if p["alive"]]
    if len(alive) <= 1:
        state["phase"] = "over"
        state["winner"] = alive[0] if alive else -1
        return
    if not same or not ps[state["turn"]]["alive"]:
        t = state["turn"]
        while True:
            t = (t + 1) % len(ps)
            if ps[t]["alive"]:
                break
        state["turn"] = t
    state["phase"] = "roll"


def land():
    t = state["turn"]
    p = state["players"][t]
    i = p["pos"]
    if i == 30:
        p["pos"] = 10
        state["msg"] = "Player " + str(t + 1) + " відправлений в Prison"
        state["double"] = False
        next_turn()
        return
    if i in (2, 17, 33, 7, 22, 36):
        d = choice([-100, -50, 50, 100, 150])
        p["money"] += d
        state["msg"] = ("Отримано " if d > 0 else "Штраф ") + str(abs(d))
    elif i in (4, 38):
        tax = 200 if i == 4 else 100
        p["money"] -= tax
        state["msg"] = " Податок " + str(tax)
    elif price(i):
        o = state["owners"].get(str(i))
        if o is None:
            state["phase"] = "buy"
            state["msg"] = name(i) + " коштує " + str(price(i))
            return
        if o != t:
            r = rent(i)
            p["money"] -= r
            state["players"][o]["money"] += r
            state["msg"] = "Аренда " + str(r) + " для Player " + str(o + 1)
    if p["money"] < 0:
        state["msg"] = "Player " + str(t + 1) + " банкрут"
        kill(t)
        return
    next_turn(state["double"])


def handle(idx, a):
    with lock:
        s = state
        if a == "start" and s["phase"] == "lobby" and idx == 0 and len([p for p in s["players"] if p["alive"]]) >= 2:
            s["turn"] = 0
            s["phase"] = "roll"
            s["msg"] = "Гра розпочалась"
            return
        if s["phase"] in ("lobby", "over") or idx != s["turn"]:
            return
        p = s["players"][idx]
        if a == "roll" and s["phase"] == "roll":
            k1, k2, total, dbl = kubiki()
            s["dice"] = [k1, k2]
            s["steps"] = total
            s["double"] = dbl
            s["phase"] = "move"
            s["msg"] = "Випало " + str(total)
        elif a == "buy" and s["phase"] == "buy":
            i = p["pos"]
            if p["money"] >= price(i):
                p["money"] -= price(i)
                s["owners"][str(i)] = idx
                s["msg"] = "Куплено: " + name(i)
                next_turn(s["double"])
            else:
                s["msg"] = "Не хватает денег"
        elif a == "skip" and s["phase"] == "buy":
            next_turn(s["double"])


def tick(now):
    global step_timer
    with lock:
        if state["phase"] == "move" and now - step_timer >= STEP_DELAY:
            step_timer = now
            p = state["players"][state["turn"]]
            p["pos"] = (p["pos"] + 1) % 40
            if p["pos"] == 0:
                p["money"] += 200
            state["steps"] -= 1
            if state["steps"] <= 0:
                land()
            return True
    return False


def broadcast():
    with lock:
        data = (json.dumps(state) + "\n").encode()
        for c in list(clients):
            try:
                c.sendall(data)
            except Exception:
                clients.pop(c, None)


def client_thread(conn, idx):
    buf = ""
    try:
        while True:
            data = conn.recv(4096)
            if not data:
                break
            buf += data.decode()
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                handle(idx, json.loads(line)["a"])
                broadcast()
    except Exception:
        pass
    with lock:
        clients.pop(conn, None)
        if state["players"][idx]["alive"]:
            kill(idx)
    broadcast()
    conn.close()


def accept_loop(srv):
    while True:
        conn, addr = srv.accept()
        with lock:
            if state["phase"] != "lobby" or len(state["players"]) >= MAX_PLAYERS:
                conn.close()
                continue
            idx = len(state["players"])
            state["players"].append({"pos": 0, "money": 1500, "alive": True})
            clients[conn] = idx
            conn.sendall((json.dumps({"you": idx}) + "\n").encode())
        threading.Thread(target=client_thread, args=(conn, idx), daemon=True).start()
        broadcast()


def listen_loop():
    global state, my_index
    buf = ""
    while True:
        try:
            data = sock.recv(8192)
        except Exception:
            break
        if not data:
            break
        buf += data.decode()
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            msg = json.loads(line)
            if "you" in msg:
                my_index = msg["you"]
            else:
                with lock:
                    state = msg


def act(a):
    if mode == "server":
        handle(0, a)
        broadcast()
    else:
        try:
            sock.sendall((json.dumps({"a": a}) + "\n").encode())
        except Exception:
            pass


def hint(s, me):
    if s["phase"] == "lobby":
        return "ENTER - старт гри" if me == 0 else "Очікування старту"
    if s["phase"] == "over":
        return "Переміг Player " + str(s["winner"] + 1)
    if s["turn"] != me:
        return "Ходить Player " + str(s["turn"] + 1)
    return {"roll": "SPACE - підкинути кубик", "buy": "B - купити, N - відмовити", "move": "Хід..."}[s["phase"]]


def draw(s, me, ip):
    screen.fill((200, 230, 200))
    for i in range(40):
        r = cell_rect(i)
        if i in SPECIAL:
            col = (235, 235, 235)
        elif i in STATIONS:
            col = (180, 180, 180)
        else:
            col = GROUPS[(i // 5) % 8]
        pygame.draw.rect(screen, col, r)
        pygame.draw.rect(screen, (0, 0, 0), r, 1)
        txt = smallfont.render(name(i), True, (0, 0, 0) if col != GROUPS[7] and col != GROUPS[0] else (255, 255, 255))
        screen.blit(txt, (r.x + 3, r.y + 3))
        if price(i):
            pr = smallfont.render(str(price(i)), True, (0, 0, 0) if col != GROUPS[7] and col != GROUPS[0] else (255, 255, 255))
            screen.blit(pr, (r.x + 3, r.y + 18))
        o = s["owners"].get(str(i))
        if o is not None:
            pygame.draw.circle(screen, COLORS[o], (r.centerx, r.bottom - 10), 6)
            pygame.draw.circle(screen, (0, 0, 0), (r.centerx, r.bottom - 10), 6, 1)
    for k, p in enumerate(s["players"]):
        if not p["alive"]:
            continue
        r = cell_rect(p["pos"])
        cx = r.centerx + (k % 2) * 16 - 8
        cy = r.centery + (k // 2) * 16 - 8
        pygame.draw.circle(screen, COLORS[k], (cx, cy), 8)
        pygame.draw.circle(screen, (0, 0, 0), (cx, cy), 8, 1)
    d1 = font.render("Кубіки: " + str(s["dice"][0]) + " + " + str(s["dice"][1]), True, (0, 0, 0))
    screen.blit(d1, (board_x + 250, board_y + 250))
    m = font.render(s["msg"], True, (0, 0, 0))
    screen.blit(m, (board_x + 100, board_y + 300))
    h = font.render(hint(s, me), True, (150, 0, 0))
    screen.blit(h, (board_x + 100, board_y + 350))
    if s["phase"] == "lobby" and ip:
        a = font.render("Адреса сервера: " + ip + ":" + str(PORT), True, (0, 0, 0))
        screen.blit(a, (board_x + 100, board_y + 200))
    pygame.draw.rect(screen, (255, 255, 255), (600, 0, 200, 600))
    pygame.draw.line(screen, (0, 0, 0), (600, 0), (600, 600), 2)
    for k, p in enumerate(s["players"]):
        label = "Player " + str(k + 1) + ": " + str(p["money"])
        if k == me:
            label += " (ви)"
        if not p["alive"]:
            label = "Player " + str(k + 1) + "покинув гру"
        t = smallfont.render(("> " if s["turn"] == k and s["phase"] not in ("lobby", "over") else "") + label, True, COLORS[k])
        screen.blit(t, (610, 20 + k * 30))


def main():
    global mode, sock, state, my_index
    ip = ""
    if len(sys.argv) > 1:
        mode = "client"
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.connect((sys.argv[1], PORT))
        except Exception:
            print("Без доступу до сервера")
            return
        threading.Thread(target=listen_loop, daemon=True).start()
    else:
        mode = "server"
        my_index = 0
        state["players"].append({"pos": 0, "money": 1500, "alive": True})
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", PORT))
        srv.listen(MAX_PLAYERS)
        threading.Thread(target=accept_loop, args=(srv,), daemon=True).start()
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip = "127.0.0.1"
    running = True
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    act("roll")
                elif e.key == pygame.K_b:
                    act("buy")
                elif e.key == pygame.K_n:
                    act("skip")
                elif e.key == pygame.K_RETURN:
                    act("start")
        if mode == "server" and tick(pygame.time.get_ticks()):
            broadcast()
        with lock:
            snap = json.loads(json.dumps(state))
        draw(snap, my_index, ip)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


main()