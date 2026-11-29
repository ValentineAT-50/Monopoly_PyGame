import socket
import threading
import json

HOST = '127.0.0.15'  # Локальний хост (для гри по мережі змініть на '0.0.0.0')
PORT = 5555

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen()

# Словник для зберігання позицій гравців: {id_гравця: {"x": 0, "y": 0}}
players_data = {}
clients = []

class ClientMonopoly:
    def handle_client(conn, player_id):
        print(f"[НОВЕ ПІДКЛЮЧЕННЯ] Гравець {player_id} приєднався.")
        players_data[player_id] = {"x": 100, "y": 100}

    # Відправляємо гравцю його унікальний ID
        conn.send(json.dumps({"id": player_id}).encode('utf-8'))

        while True:
            try:
                # Отримуємо дані від гравця (наприклад, нові координати)
                data = conn.recv(1024).decode('utf-8')
                if not data:
                    break

            # Оновлюємо дані гравця на сервері
        players_data[player_id] = json.loads(data)

            # Відправляємо гравцю актуальні дані про ВСІХ гравців
        conn.sendall(json.dumps(players_data).encode('utf-8'))

    except (ConnectionResetError, json.JSONDecodeError):
        break


    # Видаляємо гравця при відключенні
    print(f"[ВІДКЛЮЧЕННЯ] Гравець {player_id} вийшов.")
    del players_data[player_id]
    clients.remove(conn)
    conn.close()


print(f"[ЗАПУСК] Сервер працює на {HOST}:{PORT}...")
current_id = 0

while True:
    conn, addr = server.accept()
    clients.append(conn)

    # Запускаємо окремий потік для кожного гравця
    thread = threading.Thread(target=handle_client, args=(conn, current_id))
    thread.start()
    current_id += 1


#import socket
#import threading
#import json

#HOST = '127.0.0.1'  # Стандартний локальний хост
#PORT = 5555

#server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
#server.bind((HOST, PORT))
#server.listen()

#players_data = {}
#clients = []

#def handle_client(conn, player_id):
#    print(f"[НОВЕ ПІДКЛЮЧЕННЯ] Гравець {player_id} приєднався.")
#    players_data[player_id] = {"x": 100, "y": 100}

#    conn.send(json.dumps({"id": player_id}).encode('utf-8'))

#    while True:
#        try:
#            data = conn.recv(1024).decode('utf-8')
#            if not data:
#                break

#            players_data[player_id] = json.loads(data)
#            conn.sendall(json.dumps(players_data).encode('utf-8'))

#        except (ConnectionResetError, json.JSONDecodeError):
#            break

#    print(f"[ВІДКЛЮЧЕННЯ] Гравець {player_id} вийшов.")
#    if player_id in players_data:
#        del players_data[player_id]
#    if conn in clients:
#        clients.remove(conn)
#    conn.close()

#print(f"[ЗАПУСК] Сервер працює на {HOST}:{PORT}...")
#current_id = 0

#while True:
#    conn, addr = server.accept()
#    clients.append(conn)


#    thread = threading.Thread(target=handle_client, args=(conn, current_id))
#    thread.start()
#    current_id += 1