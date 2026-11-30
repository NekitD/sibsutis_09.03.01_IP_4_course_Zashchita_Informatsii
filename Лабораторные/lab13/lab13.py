import hashlib
import random

def pow_mod(a, x, p):
    if p == 0:
        raise ValueError("число p не может быть равным 0")
    res = 1
    onestep = a % p
    while x > 0:
        if x & 1:
            res = (onestep * res) % p
        onestep = pow(onestep, 2) % p
        x >>= 1
    return res

def euclid_gcd(a, b):
    u1, v1 = 1, 0
    u2, v2 = 0, 1
    while b != 0:
        q = a // b
        a, b = b, a % b
        u1, u2 = u2, u1 - q * u2
        v1, v2 = v2, v1 - q * v2
    return (a, u1, v1)

def test_ferma(n, k=100):
    if n <= 1:
        return False
    if n <= 3:
        return True
    if n % 2 == 0:
        return False
    for i in range(k):
        a = random.randint(2, n - 2)
        r = pow_mod(a, n - 1, n)
        if r != 1:
            return False
    return True


def modinv(a, m):
    g, u, v = euclid_gcd(a, m)
    if g != 1:
        return None
    return u % m


def prime_number(bits=32):
    while True:
        p = random.getrandbits(bits) | (1 << (bits - 1)) | 1
        if test_ferma(p):
            return p


def gcd(a, b):
    while b != 0:
        a, b = b, a % b
    return a


def sha3_int(data_bytes):
    """Хэш SHA3-256, возвращённый как целое число"""
    return int(hashlib.sha3_256(data_bytes).hexdigest(), 16)


def int_to_bytes(x):
    """Преобразование целого в байты"""
    return x.to_bytes((x.bit_length() + 7) // 8, 'big')



class Server:
    def __init__(self, bits=256):
        print("\n" + "_" * 50)
        print("СЕРВЕР: Инициализация параметров сервера...")
        print("-" * 50)


        self.P = prime_number(bits)
        self.Q = prime_number(bits)
        while self.P == self.Q:
            self.Q = prime_number(bits)

        self.N = self.P * self.Q
        self.phi = (self.P - 1) * (self.Q - 1)

        print(f"[Сервер] P = {self.P}\n")
        print(f"[Сервер] Q = {self.Q}\n")
        print(f"[Сервер] N = P*Q = {self.N}\n")
        print(f"[Сервер] φ(N) = (P-1)(Q-1) = {self.phi}\n")


        while True:
            self.D = random.randint(2, self.phi - 1)
            if gcd(self.D, self.phi) == 1:
                break

        # C = D^(-1) mod φ(N)
        self.C = modinv(self.D, self.phi)
        assert self.C is not None

        print(f"[Сервер] D (открытый ключ) = {self.D}")
        print(f"[Сервер] C (секретный ключ) = {self.C}")
        assert (self.D * self.C) % self.phi == 1

        self.issued_tokens = set() # кому уже выдан бюллетень
        self.votes_db = [] # открытая база голосов
        self.used_signatures = set() # учтённые подписи

        print("\n[Сервер] Открытые параметры: (N, D)")
        print("[Сервер] Секретные параметры: (P, Q, C)")

    def get_public_key(self):
        return self.N, self.D

    def sign_blinded(self, blinded_hash, user_id):
        if user_id in self.issued_tokens:
            print(f"[Сервер] ОШИБКА: пользователь {user_id} уже получал бюллетень!")
            return None

        self.issued_tokens.add(user_id)
        print(f"[Сервер] Пользователь {user_id} получил бюллетень (запомнил)")

        # s_bar = h_bar^C mod N
        s_bar = pow_mod(blinded_hash, self.C, self.N) #слепая подпись на слепой хеш (сервер не знает реального h)
        print(f"[Сервер] s_bar = h_bar^C mod N = {s_bar}\n")
        return s_bar

    def verify_and_accept(self, n, s):
        print("\n[Сервер] Проверка подписанного бюллетеня <n, s>...\n")

        h = sha3_int(int_to_bytes(n))
        print(f"[Сервер] SHA3(n) = {h}\n")

        s_d = pow_mod(s, self.D, self.N)
        print(f"[Сервер] s^D mod N = {s_d}\n")

        if h % self.N != s_d:
            print("[Сервер] ОШИБКА: подпись недействительна!\n")
            return False

        if s in self.used_signatures:
            print("[Сервер] ОШИБКА: этот бюллетень уже был учтён!\n")
            return False

        self.used_signatures.add(s)

        # Извлекаем голос (младший байт n)
        vote_code = n & 0xFF
        vote_map = {0: "Да", 1: "Нет", 2: "Воздержался"}
        vote = vote_map.get(vote_code, "Неизвестно")

        print(f"[Сервер] Подпись ВЕРНА! Голос принят: {vote}")

        self.votes_db.append({
            'n_hash': hashlib.sha3_256(str(n).encode()).hexdigest()[:16] + "...",
            'vote': vote,
        })
        return True

    def show_results(self):
        print("\n" + "_" * 50)
        print("рЕзультаты анонимного голосования:")
        print("-" * 50)

        counts = {"Да": 0, "Нет": 0, "Воздержался": 0}
        for v in self.votes_db:
            if v['vote'] in counts:
                counts[v['vote']] += 1

        print(f"Всего учтено бюллетеней: {len(self.votes_db)}")
        for vote, count in counts.items():
            print(f"  {vote}: {count}")




class Client:
    def __init__(self, server, user_id):
        self.server = server
        self.user_id = user_id
        self.N, self.D = server.get_public_key() #сразу получает открытые параметры сервера

    def create_vote(self):
        print("\n" + "-" * 70)
        print(f"КЛИЕНТ {self.user_id}: Создание бюллетеня")
        print("-" * 70)

        print("\nВыберите вариант ответа:")
        print("  1 - Да")
        print("  2 - Нет")
        print("  3 - Воздержался")

        choice = input("Выбор (1/2/3): ").strip()
        vote_map = {"1": 0, "2": 1, "3": 2}
        vote_code = vote_map.get(choice, 2)

        # v - закодированный результат голосования + служебная информация (512бит)
        service_info = random.getrandbits(504) << 8 # голос 8 бит - младшие, служебная 504 бит
        v = service_info | vote_code

        # n = rnd | v (случайная часть + голос) = 1024бита
        rnd_part = random.getrandbits(512) << 512
        n = rnd_part | v

        print(f"\n[Клиент] Голос (код): {vote_code} ({['Да','Нет','Воздержался'][vote_code]})")
        print(f"[Клиент] n = {n}")
        print(f"[Клиент] Размер n: {n.bit_length()} бит")
        return n

    def blind_and_send(self, n):

        # r — случайное, взаимно простое с N
        while True:
            r = random.randint(2, self.N - 2)
            if gcd(r, self.N) == 1:
                break
        print(f"[Клиент] Случайное r (взаимно простое с N) = {r}\n")

        # h = SHA3(n)
        h = sha3_int(int_to_bytes(n)) #256 бит
        print(f"[Клиент] h = SHA3(n) = {h}\n")

        # h_bar = h * r^D mod N
        rD = pow_mod(r, self.D, self.N) #r^D mod N
        h_bar = (h * rD) % self.N #замаскированный хеш - для анонимности голосования(чтобы даже сервер не знал)
        print(f"[Клиент] h_bar = h * r^D mod N = {h_bar}\n")

        print("\n[Клиент] Отправка h_bar на сервер...")
        s_bar = self.server.sign_blinded(h_bar, self.user_id)
        return s_bar, r

    def unblind(self, s_bar, r):
        r_inv = modinv(r, self.N)

        # s = s_bar * r^(-1) mod N
        s = (s_bar * r_inv) % self.N # вычисляет реальную подпись по своему хешу
        print(f"[Клиент] Вычисление реальной подписи: s = s_bar * r^(-1) mod N = {s}\n")
        return s

    def send_ballot(self, n, s):
        print("\n[Клиент] Отправка подписанного бюллетеня <n, s> (анонимный канал)...")
        return self.server.verify_and_accept(n, s)


# ==================== ОСНОВНАЯ ПРОГРАММА ====================

def main():
    
    print("Анонимное голосование")

    server = Server(bits=1024)

    try:
        num_users = int(input("\nКоличество голосующих пользователей (например, 3): ") or "3")
    except ValueError:
        num_users = 3

    for i in range(1, num_users + 1):
        print("\n" + "_" * 50)
        print(f"Голосование пользователя #{i}")
        print("-" * 50)

        client = Client(server, user_id=f"user_{i}")

        n = client.create_vote()
        s_bar, r = client.blind_and_send(n)

        if s_bar is None:
            print("[!] Бюллетень не выдан, пропускаем голосование")
            continue

        s = client.unblind(s_bar, r)
        accepted = client.send_ballot(n, s)

        if accepted:
            print("\n[✓] Голос успешно учтён!")
        else:
            print("\n[✗] Голос не был учтён!")

    server.show_results()


if __name__ == "__main__":
    main()