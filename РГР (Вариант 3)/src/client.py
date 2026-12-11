
# Закрытый ключ s вычисляется из пароля при каждом запуске и не сохраняется.
# На сервер уходят только открытый ключ v = s^2 mod n (при регистрации)
# и пары (x, y) в ходе раундов — по ним s восстановить невозможно.

import argparse
import getpass
import socket

from common import Channel, secret, hex, random_unit, short, unhex, pow_mod


def connect(host, port):
    ch = Channel(socket.create_connection((host, port), timeout=30))
    params = ch.recv()
    n, rounds = unhex(params["n"]), params["rounds"]
    print(f"Получены параметры сервера: n={short(n)}, раундов t={rounds}")
    return ch, n, rounds


def register(host, port, login, password):
    ch, n, _ = connect(host, port)
    try:
        # Подготовка, Шаг 2: A выбирает число s, взаимно простое с N, где s ∈ [1, N-1]
        s = secret(login, password, n) 
        # Подготовка, Шаг 3: A вычисляет число v = s^2 mod N
        v = pow_mod(s, 2, n)
        print(f"Открытый ключ v = s^2 mod n = {short(v)}")
        # и отправляет его T в качестве открытого ключа.
        ch.send(type="register", login=login, v=hex(v))
        res = ch.recv()
        print("Регистрация успешна" if res["ok"] else f"Ошибка: {res['reason']}")
        return res["ok"]
    finally:
        ch.close()


def auth(host, port, login, password):
    ch, n, rounds = connect(host, port)
    try:
        s = secret(login, password, n)
        ch.send(type="login", login=login)
        res = ch.recv()
        if res["type"] == "result": # сервер отказал сразу
            print(f"Отказ: {res['reason']}")
            return False

        for i in range(1, rounds + 1):
            # Цикл, Шаг 1: A выбирает случайное r, r ∈ [1, N-1]
            r = random_unit(n) 
            # и отсылает x = r^2 mod N (доказательство)
            x = pow_mod(r, 2, n)
            print(f"\nРаунд {i}/{rounds}\n  r (секретно) = {short(r)}"
                  f"\n  x = r^2 mod n  = {short(x)}  ->")
            ch.send(type="commit", x=hex(x))

            # Цикл, Шаг 2: B случайно выбирает бит e (0 или 1) и отсылает A (вызов)
            e = ch.recv()["e"]
            print(f"  <- вызов e = {e}")
            # Цикл, Шаг 3: A вычисляет y = r * s^2 mod N 
            # Если e = 0, то y = r, иначе y = r * s mod N
            y = r * pow_mod(s, e, n) % n
            print(f"  y = r*s^{e} mod n = {short(y)}  ->")
            # и отсылает B
            ch.send(type="response", y=hex(y))

            # Цикл, Шаг 4: если y = 0, то B отвергает доказательство
            # иначе B проверяет, что y^2 = x * v^e (mod N) 
            # если да - следующий раунд.
            msg = ch.recv()
            if msg["type"] == "result": # сервер прервал протокол
                print(f"  <- раунд провален. Отказ: {msg['reason']}")
                return False
            print("  <- раунд пройден")

        final = ch.recv()
        print("\nАВТОРИЗАЦИЯ УСПЕШНА" if final["ok"] else f"\nОтказ: {final['reason']}")
        return final["ok"]
    finally:
        ch.close()


def main():
    ap = argparse.ArgumentParser(description="Клиент Фиата-Шамира")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    a = ap.parse_args()
    while True:
        cmd = input("\n1 - регистрация, 2 - вход, 0 - выход: ").strip()
        if cmd == "0":
            break
        if cmd not in ("1", "2"):
            continue
        login = input("Логин: ").strip()
        password = getpass.getpass("Пароль: ")
        try:
            if cmd == "1":
                register(a.host, a.port, login, password)
            else:
                auth(a.host, a.port, login, password)
        except (OSError, ConnectionError) as e:
            print(f"Ошибка соединения: {e}")


if __name__ == "__main__":
    main()
