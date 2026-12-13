import json
import random
from socket import socket, AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR
from threading import Thread, RLock

# Мережеві налаштування сервера
HOST = '0.0.0.0'
PORT = 8080

# Параметри потокового протоколу: 1 повідомлення = 1 рядок (роздільник '\n', поля через '@')
ENC = 'utf-8'
BUFF = 4096
SEPAR = '@'
END = '\n'

# Ігрові константи
DEF_NAME = 'Гравець'
NAME_LEN = 20
START_MONEY = 1500
GO_BONUS = 200
MAX_PLAYERS = 4


# Ігрове поле (16 клітинок для швидкого тестування і базової логіки)
BOARD = [
    {"id": 0,  "name": "СТАРТ",          "type": "go",       "price": 0,   "rent": 0},
    {"id": 1,  "name": "Стара Вулиця",   "type": "property", "price": 120, "rent": 30},
    {"id": 2,  "name": "Скарбниця",      "type": "chance",   "price": 0,   "rent": 0},
    {"id": 3,  "name": "Центральна",     "type": "property", "price": 160, "rent": 40},
    {"id": 4,  "name": "Податок",        "type": "tax",      "price": 0,   "rent": 100},
    {"id": 5,  "name": "Вокзал Північ",  "type": "property", "price": 200, "rent": 50},
    {"id": 6,  "name": "Парк",           "type": "property", "price": 220, "rent": 55},
    {"id": 7,  "name": "Шанс",           "type": "chance",   "price": 0,   "rent": 0},
    {"id": 8,  "name": "В'язниця / Візит","type": "jail",    "price": 0,   "rent": 0},
    {"id": 9,  "name": "Ринок",          "type": "property", "price": 260, "rent": 65},
    {"id": 10, "name": "Банк",           "type": "property", "price": 300, "rent": 75},
    {"id": 11, "name": "Скарбниця",      "type": "chance",   "price": 0,   "rent": 0},
    {"id": 12, "name": "Аеропорт",       "type": "property", "price": 340, "rent": 85},
    {"id": 13, "name": "Штраф",          "type": "tax",      "price": 0,   "rent": 150},
    {"id": 14, "name": "Елітний Квартал", "type": "property", "price": 400, "rent": 100},
    {"id": 15, "name": "Пентхаус",       "type": "property", "price": 450, "rent": 120},
]


class MonopolyServer:
    def __init__(self, host=HOST, port=PORT):
        self.host = host
        self.port = port
        # RLock (а не Lock): broadcast() теж бере self.lock, а його викликають з методів,
        # які вже тримають блокування. Звичайний Lock у такій ситуації вішав сервер.
        self.lock = RLock()

        # Сокет клієнта -> словник зі станом гравця
        self.clients = {}
        self.next_player_id = 1

        # Фази гри: WAITING (лобі) | TURN (хід/кидок) | BUY_DECISION (рішення купити) | FINISHED
        self.phase = "WAITING"
        self.turn_order = []      # Черга сокетів активних гравців
        self.turn_idx = 0         # Індекс поточного гравця в turn_order
        self.owners = {}          # tile_id -> player_id

        # Диспетчер команд від клієнта
        self.handlers = {
            "NAME": self.on_name,
            "READY": self.on_ready,
            "START": self.on_start,
            "ROLL": self.on_roll,
            "BUY": self.on_buy,
            "PASS": self.on_pass,
            "CHAT": self.on_chat,
        }

    def start(self):
        # Налаштування TCP-сокету з повторним використанням адреси після перезапуску
        server_socket = socket(AF_INET, SOCK_STREAM)
        server_socket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(8)
        print(f"Сервер Монополії запущено на {self.host}:{self.port}")

        while True:
            client_socket, address = server_socket.accept()
            with self.lock:
                # Під час активної гри або в повній кімнаті нових гравців не пускаємо
                if self.phase not in ("WAITING", "FINISHED") or len(self.clients) >= MAX_PLAYERS:
                    self.send_to(client_socket, f"INFO{SEPAR}Гра вже триває або кімната заповнена")
                    client_socket.close()
                    continue

                pid = self.next_player_id
                self.next_player_id += 1
                default_nick = f"{DEF_NAME}_{pid}"
                self.clients[client_socket] = {
                    "id": pid,
                    "name": default_nick,
                    "money": START_MONEY,
                    "pos": 0,
                    "ready": False,
                    "bankrupt": False,
                }

            print(f"Підключився гравець #{pid} ({address})")
            # Кожному клієнту — власний daemon-потік читання сокету
            Thread(target=self.listen_client, args=(client_socket, address), daemon=True).start()
            self.broadcast(f"INFO{SEPAR}{default_nick} приєднався до кімнати")
            self.broadcast_state()

    def listen_client(self, client_socket, address):
        buffer = b''
        while True:
            try:
                chunk = client_socket.recv(BUFF)
            except OSError:
                break

            if not chunk:
                break
            buffer += chunk
            while b'\n' in buffer:
                line, buffer = buffer.split(b'\n', 1)
                line = line.decode(ENC, errors='replace').strip('\r ')
                self.handle_line(client_socket, line)
        self.disconnect(client_socket, address)

    def disconnect(self, client_socket, address):
        with self.lock:
            player = self.clients.pop(client_socket, None)
            was_current = False
            if player and client_socket in self.turn_order:
                idx = self.turn_order.index(client_socket)
                was_current = (self.phase in ("TURN", "BUY_DECISION") and idx == self.turn_idx)
                self.turn_order.remove(client_socket)

                # Якщо вийшов гравець, що стояв у черзі ДО поточного, усі зсунулись на 1 вліво
                if idx < self.turn_idx:
                    self.turn_idx -= 1
                if self.turn_order:
                    self.turn_idx %= len(self.turn_order)
                else:
                    self.turn_idx = 0

                # Повертаємо клітинки гравця у вільний стан
                lost_tiles = [tid for tid, owner_id in self.owners.items() if owner_id == player["id"]]
                for tid in lost_tiles:
                    del self.owners[tid]

            if self.phase in ("TURN", "BUY_DECISION"):
                alive = [s for s in self.turn_order if not self.clients[s]["bankrupt"]]
                if len(alive) <= 1:
                    self._finish_locked(alive)
                elif was_current:
                    # Після remove() на індексі turn_idx вже стоїть наступний гравець,
                    # тому НЕ викликаємо _advance_turn_locked (інакше він пропустив би хід)
                    self.phase = "TURN"
                    while self.clients[self.turn_order[self.turn_idx]]["bankrupt"]:
                        self.turn_idx = (self.turn_idx + 1) % len(self.turn_order)

        print(f"Відключився клієнт {address}")
        if player:
            self.broadcast(f"INFO{SEPAR}{player['name']} вийшов з гри")
            self.broadcast_state()

        try:
            client_socket.close()
        except OSError:
            pass

    def handle_line(self, client_socket, line):
        # Відсікаємо порожні та надто довгі рядки як базовий захист від спаму/переповнення
        if not line or len(line) > 2048:
            return
        cmd, payload = (line.split(SEPAR, 1) + [''])[:2]
        handler = self.handlers.get(cmd)
        if not handler:
            self.send_to(client_socket, f"INFO{SEPAR}Невідома команда: {cmd}")
            return
        handler(client_socket, payload)

    def on_name(self, client_socket, payload):
        # Забороняємо '@' у ніку, щоб не ламати формат протоколу, та обмежуємо довжину
        clean = payload.replace(SEPAR, '').strip()[:NAME_LEN]
        if not clean:
            return
        with self.lock:
            player = self.clients.get(client_socket)
            if not player:
                return
            old = player["name"]
            player["name"] = clean
        self.broadcast(f"INFO{SEPAR}{old} змінив нік на {clean}")
        self.broadcast_state()

    def on_ready(self, client_socket, _payload):
        with self.lock:
            if self.phase not in ("WAITING", "FINISHED"):
                return
            player = self.clients.get(client_socket)
            if not player:
                return
            player["ready"] = not player["ready"]
            ready_count = sum(1 for p in self.clients.values() if p["ready"])
            total = len(self.clients)
            can_start = (total >= 2 and ready_count == total)

        self.broadcast_state()
        if can_start:
            self.start_game()

    def on_start(self, _client_socket, _payload):
        # Дозволяє запустити партію вручну, коли набралося щонайменше 2 гравці
        self.start_game()

    def start_game(self):
        with self.lock:
            if self.phase not in ("WAITING", "FINISHED"):
                return  # гра вже йде — ENTER просто ігноруємо
            if len(self.clients) < 2:
                self.send_info_all("Потрібно мінімум 2 гравці для старту")
                return

            # Скидаємо показники всіх гравців і поле перед новою партією
            for p in self.clients.values():
                p["money"] = START_MONEY
                p["pos"] = 0
                p["bankrupt"] = False
                p["ready"] = False
            self.owners.clear()

            self.turn_order = list(self.clients.keys())
            random.shuffle(self.turn_order)
            self.turn_idx = 0
            self.phase = "TURN"
            first_name = self.clients[self.turn_order[0]]["name"]

        self.broadcast(f"INFO{SEPAR}Гра почалась! Перший хід: {first_name}")
        self.broadcast_state()

    def on_roll(self, client_socket, _payload):
        with self.lock:
            # Перевіряємо фазу та чи дійсно зараз черга цього клієнта
            if self.phase != "TURN" or not self._is_current_turn_locked(client_socket):
                self.send_to(client_socket, f"INFO{SEPAR}Зараз не ваш хід")
                return

            player = self.clients[client_socket]
            d1 = random.randint(1, 6)
            d2 = random.randint(1, 6)
            steps = d1 + d2

            old_pos = player["pos"]
            new_pos = (old_pos + steps) % len(BOARD)
            passed_go = (old_pos + steps) >= len(BOARD)
            player["pos"] = new_pos

            if passed_go:
                player["money"] += GO_BONUS

            tile = BOARD[new_pos]
            event_msg = f"перейшов на '{tile['name']}'"
            if passed_go:
                event_msg += f" (+{GO_BONUS} за СТАРТ)"

            # Обов'язковий платіж (податок / штраф)
            if tile["type"] == "tax":
                player["money"] -= tile["rent"]
                event_msg += f", сплатив податок {tile['rent']}"
                self._check_bankruptcy_locked(client_socket)
                if self.phase != "FINISHED":
                    self._advance_turn_locked()

            # Випадкова подія "Шанс / Скарбниця"
            elif tile["type"] == "chance":
                delta = random.choice([-150, -100, -50, 50, 100, 150, 200])
                player["money"] += delta
                sign = "+" if delta >= 0 else ""
                event_msg += f", подія: {sign}{delta}"
                self._check_bankruptcy_locked(client_socket)
                if self.phase != "FINISHED":
                    self._advance_turn_locked()

            # Нерухомість: вільна (можна купити), чужа (рента) або своя
            elif tile["type"] == "property":
                owner_id = self.owners.get(tile["id"])
                if owner_id is None:
                    if player["money"] >= tile["price"]:
                        # Чекаємо від клієнта BUY або PASS перед передачею ходу
                        self.phase = "BUY_DECISION"
                        event_msg += f" (можна купити за {tile['price']})"
                    else:
                        event_msg += f" (недостатньо коштів для покупки за {tile['price']})"
                        self._advance_turn_locked()
                elif owner_id != player["id"]:
                    owner_sock = self._find_socket_by_id_locked(owner_id)
                    rent = tile["rent"]
                    player["money"] -= rent
                    if owner_sock and owner_sock in self.clients:
                        self.clients[owner_sock]["money"] += rent
                        owner_name = self.clients[owner_sock]["name"]
                    else:
                        owner_name = "гравцю"
                    event_msg += f", сплатив ренту {rent} ({owner_name})"
                    self._check_bankruptcy_locked(client_socket)
                    if self.phase != "FINISHED":
                        self._advance_turn_locked()
                else:
                    event_msg += " (своя клітинка)"
                    self._advance_turn_locked()

            # Нейтральні клітинки (СТАРТ, В'язниця/Візит) — одразу передаємо хід
            else:
                self._advance_turn_locked()

            nick = player["name"]

        self.broadcast(f"DICE{SEPAR}{nick}{SEPAR}{d1}{SEPAR}{d2}{SEPAR}{new_pos}{SEPAR}{event_msg}")
        self.broadcast_state()

    def on_buy(self, client_socket, _payload):
        with self.lock:
            if self.phase != "BUY_DECISION" or not self._is_current_turn_locked(client_socket):
                return
            player = self.clients[client_socket]
            tile = BOARD[player["pos"]]

            # Повторно перевіряємо умови покупки на сервері, щоб уникнути підробки запитів
            if tile["type"] == "property" and tile["id"] not in self.owners and player["money"] >= tile["price"]:
                player["money"] -= tile["price"]
                self.owners[tile["id"]] = player["id"]
                msg = f"{player['name']} купив '{tile['name']}' за {tile['price']}"
            else:
                msg = "Не вдалося купити клітинку"

            self._advance_turn_locked()

        self.broadcast(f"INFO{SEPAR}{msg}")
        self.broadcast_state()

    def on_pass(self, client_socket, _payload):
        with self.lock:
            if not self._is_current_turn_locked(client_socket):
                return
            if self.phase == "BUY_DECISION":
                self._advance_turn_locked()
        self.broadcast_state()

    def on_chat(self, client_socket, payload):
        text = payload.strip()
        if not text:
            return
        with self.lock:
            player = self.clients.get(client_socket)
            name = player["name"] if player else DEF_NAME
        self.broadcast(f"CHAT{SEPAR}{name}{SEPAR}{text}")

    def _is_current_turn_locked(self, client_socket):
        # Викликати лише під self.lock
        if not self.turn_order or self.turn_idx >= len(self.turn_order):
            return False
        return self.turn_order[self.turn_idx] is client_socket

    def _find_socket_by_id_locked(self, player_id):
        # Викликати лише під self.lock
        for sock, p in self.clients.items():
            if p["id"] == player_id:
                return sock
        return None

    def _check_bankruptcy_locked(self, client_socket):
        # Викликати лише під self.lock
        player = self.clients.get(client_socket)
        if not player or player["money"] >= 0:
            return

        player["bankrupt"] = True
        player["money"] = 0

        # Вільні після банкрутства клітинки знову можна купити
        lost_tiles = [tid for tid, oid in self.owners.items() if oid == player["id"]]
        for tid in lost_tiles:
            del self.owners[tid]

        # Банкрута НЕ видаляємо з turn_order: _advance_turn_locked і так пропускає банкрутів.
        # Раніше remove() зсував чергу, і наступний гравець втрачав свій хід.
        alive = [s for s in self.turn_order if not self.clients[s]["bankrupt"]]
        if len(alive) <= 1:
            self._finish_locked(alive)

    def _finish_locked(self, alive):
        # Викликати лише під self.lock; завершує партію (після неї можна почати нову: R / ENTER)
        self.phase = "FINISHED"
        for p in self.clients.values():
            p["ready"] = False
        if alive:
            self.broadcast(f"INFO{SEPAR}Переможець гри: {self.clients[alive[0]]['name']}!")

    def _advance_turn_locked(self):
        # Викликати лише під self.lock; переводить хід на наступного живого гравця
        alive = [s for s in self.turn_order if not self.clients[s]["bankrupt"]]
        if len(alive) <= 1:
            self._finish_locked(alive)
            return

        self.turn_idx = (self.turn_idx + 1) % len(self.turn_order)
        while self.clients[self.turn_order[self.turn_idx]]["bankrupt"]:
            self.turn_idx = (self.turn_idx + 1) % len(self.turn_order)
        self.phase = "TURN"

    def build_state_json_locked(self):
        current_pid = None
        if self.turn_order and 0 <= self.turn_idx < len(self.turn_order):
            cur_player = self.clients.get(self.turn_order[self.turn_idx])
            if cur_player:
                current_pid = cur_player["id"]

        players_data = [
            {
                "id": p["id"],
                "name": p["name"],
                "money": p["money"],
                "pos": p["pos"],
                "ready": p["ready"],
                "bankrupt": p["bankrupt"],
            }
            for p in self.clients.values()
        ]
        return json.dumps({
            "phase": self.phase,
            "current_turn": current_pid,
            "players": players_data,
            "owners": self.owners,
            # Клієнт малює саме те поле, яке є на сервері (раніше клієнт мав своє поле на 40 клітинок)
            "board": [{"name": t["name"], "type": t["type"], "price": t["price"]} for t in BOARD],
        }, ensure_ascii=False)

    def send_info_all(self, text):
        self.broadcast(f"INFO{SEPAR}{text}")

    def broadcast_state(self):
        with self.lock:
            payload = self.build_state_json_locked()
        self.broadcast(f"STATE{SEPAR}{payload}")

    def send_to(self, client_socket, line):
        try:
            client_socket.sendall((line + END).encode(ENC))
        except OSError:
            pass

    def broadcast(self, line, exclude=None):
        # Копіюємо список сокетів під lock, щоб не тримати блокування під час мережевого запису
        with self.lock:
            receivers = list(self.clients)
        for client_socket in receivers:
            if client_socket is not exclude:
                self.send_to(client_socket, line)


if __name__ == '__main__':
    MonopolyServer().start()
