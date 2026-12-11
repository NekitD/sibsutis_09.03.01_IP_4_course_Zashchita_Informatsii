import hashlib
import json
import secrets
import random

#------------labs 1-2----------------------------------------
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


def test_ferma(n, k=100):
    
    if n <= 1:
        return False
    if n <= 3:
        return True
    if n % 2 == 0:
        return False
    
    for i in range(k):
        a = random.randint(2, n - 2)
        
        r = pow_mod(a, n-1, n) # - формула r = a^(n-1) mod n
        if r != 1:
            return False
        
    return True


def euclid_gcd(a, b):
    
    u1, v1 = 1, 0
    u2, v2 = 0, 1
    
    while b != 0:
        q = a // b
        a, b = b, a % b
        
        u1, u2 = u2, u1 - q*u2
        v1, v2 = v2, v1 - q*v2
    
    return (a, u1, v1)


#--------------------------------------------------------------------------

def gen_prime(bits: int): # Случайное простое вида 4k+3 заданной длины.
    while True:
        c = secrets.randbits(bits) | (3 << (bits - 2)) | 3
        if test_ferma(c):
            return c


def random_unit(n: int): # Случайное число из Z*_n (взаимно простое с n).  
    while True:
        r = secrets.randbelow(n - 2) + 2
        if euclid_gcd(r, n)[0] == 1:
            return r


def secret(login: str, password: str, n: int):
    # Закрытый ключ s вычисляется из пароля и нигде не хранится.
    # PBKDF2 замедляет перебор пароля; логин и n выступают солью, поэтому
    # у разных пользователей и разных серверов ключи различаются.
    # Счётчик нужен на случай (практически невозможный), когда gcd(s, n) != 1.
    size = n.bit_length() // 8 + 16  # запас, чтобы s mod n было равномерным
    counter = 0
    while True:
        salt = f"{login}|{n:x}|{counter}".encode()
        raw = hashlib.pbkdf2_hmac("sha512", password.encode(), salt, 200_000, dklen=size)
        s = int.from_bytes(raw, "big") % n
        if s > 1 and euclid_gcd(s, n)[0] == 1:
            return s
        counter += 1


# ---------- Сетевой обмен: JSON-сообщения, по одному в строке ----------

def hex(x: int):
    return format(x, "x")


def unhex(s: str):
    return int(s, 16)

def short(x: int): # Сокращённая запись большого числа для вывода на экран.
    h = hex(x)
    return h if len(h) <= 20 else f"{h[:8]}…{h[-8:]} [{x.bit_length()} бит]"


class Channel:
    MAX_LEN = 65536  # защита от слишком длинных сообщений

    def __init__(self, sock):
        self.sock = sock
        self.f = sock.makefile("rw", encoding="utf-8", newline="\n")

    def send(self, **msg):
        self.f.write(json.dumps(msg) + "\n")
        self.f.flush()

    def recv(self):
        line = self.f.readline(self.MAX_LEN)
        if not line:
            raise ConnectionError("соединение закрыто")
        return json.loads(line)

    def close(self):
        try:
            self.f.close()
        finally:
            self.sock.close()
