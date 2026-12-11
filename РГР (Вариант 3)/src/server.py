
# Хранит только открытые данные: модуль n (params.json) и пары «логин -> v»
# (users.json). Простые p, q, на которых построен n, после генерации
# уничтожаются — ни сервер, ни кто-либо иной не может извлечь корень из v.

# Протокол одного раунда (повторяется t раз):
#     клиент -> сервер : x = r^2 mod n          (свидетельство)
#     сервер -> клиент : e ∈ {0, 1}             (случайный вызов)
#     клиент -> сервер : y = r * s^e mod n      (ответ)
#     сервер проверяет : y^2 ≡ x * v^e (mod n)
# Вероятность обмана злоумышленником, не знающим s, равна 2^(-t).

import argparse
import json
import os
import re
import secrets
import socketserver
import threading

from common import Channel, gen_prime, hex, short, unhex, euclid_gcd, pow_mod

DATA_DIR = ".\\data"
PARAMS_FILE = DATA_DIR + "\\" + "params.json"
USERS_FILE = DATA_DIR + "\\" + "users.json"
LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")

print_lock = threading.Lock()
users_lock = threading.Lock()


def log(addr, text):
    with print_lock:
        print(f"[{addr[0]}:{addr[1]}] {text}", flush=True)

# Подготовка, Шаг 1: Доверенный центр Т выбирает и публикует модуль (открытый параметр N)
def load_params(bits: int):
    # Параметры системы: модуль n создаётся один раз и переиспользуется.
    if os.path.exists(PARAMS_FILE):
        with open(PARAMS_FILE) as f:
            n = unhex(json.load(f)["n"])
        print(f"Загружен модуль n из {PARAMS_FILE}: {short(n)}")
        return n
    print(f"Генерация двух простых по {bits} бит...")
    p, q = gen_prime(bits), gen_prime(bits)
    while q == p:
        q = gen_prime(bits)
    n = p * q
    del p, q  # разложение n не должно сохраняться нигде
    with open(PARAMS_FILE, "w") as f:
        json.dump({"n": hex(n)}, f)
    print(f"Создан модуль n: {short(n)} (p и q уничтожены)")
    return n


def get_user(login):
    with users_lock:
        if not os.path.exists(USERS_FILE):
            return None
        with open(USERS_FILE) as f:
            v = json.load(f).get(login)
    return unhex(v) if v else None

def add_user(login, v): # Добавляет пользователя; False, если логин уже занят.
    with users_lock:
        users = {}
        if os.path.exists(USERS_FILE):
            with open(USERS_FILE) as f:
                users = json.load(f)
        if login in users:
            return False
        users[login] = hex(v)
        with open(USERS_FILE, "w") as f:
            json.dump(users, f, indent=2)
    return True


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        addr = self.client_address
        self.request.settimeout(30)
        ch = Channel(self.request)
        n, rounds = self.server.n, self.server.rounds
        print("\n")
        try:
            # открытые параметры рассылаются сразу при подключении
            ch.send(type="params", n=hex(n), rounds=rounds)
            log(addr, f"отправлены параметры: n={short(n)}, раундов t={rounds}")
            msg = ch.recv()
            if msg.get("type") == "register":
                self.register(ch, addr, msg, n)
            elif msg.get("type") == "login":
                self.login(ch, addr, msg, n, rounds)
            else:
                ch.send(type="result", ok=False, reason="неизвестная команда")
        except (ConnectionError, OSError, ValueError, KeyError, TypeError) as e:
            log(addr, f"обрыв/ошибка протокола: {e}")
        finally:
            ch.close()

    def register(self, ch, addr, msg, n):
        login = str(msg.get("login", ""))
        v = unhex(msg["v"])
        if not LOGIN_RE.match(login):
            return ch.send(type="result", ok=False, reason="недопустимый логин")
        # v = s^2 должно быть обратимым элементом кольца Z_n
        if not (1 < v < n) or euclid_gcd(v, n)[0] != 1:
            return ch.send(type="result", ok=False, reason="некорректный открытый ключ")
        if add_user(login, v):
            log(addr, f"зарегистрирован '{login}', открытый ключ v={short(v)}")
            ch.send(type="result", ok=True)
        else:
            ch.send(type="result", ok=False, reason="логин уже занят")

    def login(self, ch, addr, msg, n, rounds):
        login = str(msg.get("login", ""))
        v = get_user(login)
        if v is None:
            log(addr, f"вход: логин '{login}' не найден")
            return ch.send(type="result", ok=False, reason="неверный логин или пароль")
        ch.send(type="ready")
        log(addr, f"вход '{login}': v={short(v)}, начинаем {rounds} раундов")

        for i in range(1, rounds + 1):
            # Цикл, Шаг 1: A выбирает случайное r, r ∈ [1, N-1]
            # и отсылает x = r^2 mod N (доказательство)
            x = unhex(ch.recv()["x"])
            if not (1 < x < n) or euclid_gcd(x, n)[0] != 1:
                return self.fail(ch, addr, i, "некорректное свидетельство x")
            # Цикл, Шаг 2: B случайно выбирает бит e (0 или 1) 
            e = secrets.randbelow(2)
            log(addr, f"раунд {i}: получено x={short(x)}; вызов e={e}")
            # и отсылает A (вызов)
            ch.send(type="challenge", e=e)

            # Цикл, Шаг 3: A вычисляет y = r * s^2 mod N 
            # Если e = 0, то y = r, иначе y = r * s mod N
            # и отсылает B
            y = unhex(ch.recv()["y"])

            # Цикл, Шаг 4: если y = 0, то B отвергает доказательство
            if not (0 < y < n):
                return self.fail(ch, addr, i, "некорректный ответ y")
            # иначе B проверяет, что y^2 = x * v^e mod N 
            left = pow_mod(y, 2, n) # y^2
            right = x * pow_mod(v, e, n) % n # x * v^e mod N 
            log(addr, f"раунд {i}: y^2={short(left)}  x*v^e={short(right)}")
            if left != right:
                return self.fail(ch, addr, i, "проверка y^2 ≡ x*v^e не прошла")
            # если да - следующий раунд.
            ch.send(type="round_result", ok=True)

        log(addr, f"'{login}' АВТОРИЗОВАН (вероятность обмана ≤ 2^-{rounds})")
        ch.send(type="result", ok=True)

    @staticmethod
    def fail(ch, addr, i, why):
        log(addr, f"раунд {i}: ОТКАЗ — {why}")
        # причину клиенту не раскрываем: сообщение одинаково для любой ошибки
        ch.send(type="result", ok=False, reason="неверный логин или пароль")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Сервер Фиата-Шамира")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--rounds", type=int, default=20, help="число раундов t")
    ap.add_argument("--bits", type=int, default=512, help="длина каждого из простых p, q")
    a = ap.parse_args()

    srv = Server((a.host, a.port), Handler)
    srv.n = load_params(a.bits)
    srv.rounds = a.rounds
    print(f"Сервер слушает {a.host}:{a.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановка сервера")
