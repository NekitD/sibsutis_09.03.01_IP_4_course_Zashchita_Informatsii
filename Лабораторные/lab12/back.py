import random
import math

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
        r = pow_mod(a, n - 1, n)
        if r != 1:
            return False

    return True

def euclid_gcd(a, b):
    u1, v1 = 1, 0
    u2, v2 = 0, 1
    while b != 0:
        q = a // b
        a, b = b, a % b
        u1, u2 = u2, u1 - q * u2
        v1, v2 = v2, v1 - q * v2
    return (a, u1, v1)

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




SUITS = ['♠', '♥', '♦', '♣']
RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
def build_deck():
    return [f"{r}{s}" for s in SUITS for r in RANKS]


class Player:
    def __init__(self, name, P):
        self.name = name
        self.P = P
        while True:
            c = random.randint(2, P - 2)
            g = euclid_gcd(c, P - 1)[0]
            if g != 1:
                continue
            d = modinv(c, P - 1)
            if d is None:
                continue
            self.C = c
            self.D = d
            break


    def encrypt(self, val):
        return pow_mod(val, self.C, self.P)

    def decrypt(self, val):
        return pow_mod(val, self.D, self.P)


class MentalPokerGame:

    def __init__(self, num_players=3):
        self.num_players = num_players
        self.events = []
        self.to_game()


    def add_event(self, etype, text, **payload):
        ev = {"type": etype, "text": text}
        ev.update(payload) #доп поля
        self.events.append(ev)


    def to_game(self):

        n = self.num_players



        P = prime_number(32)
        self.P = P
        self.add_event("system", f"Сгенерировано простое число P = {P}.")


        self.players = []
        for i in range(n):
            name = f"Игрок {i+1}"
            pl = Player(name, P)
            self.players.append(pl)
            self.add_event("player_key", f"{name}: сгенерированы ключи C={pl.C}, " f"D={pl.D}.", player=name, C=pl.C, D=pl.D)


        self.deck = build_deck()
        self.card_to_num = {}

        used = set()
        for card in self.deck:
            while True:
                num = random.randint(2, P - 1)
                if num not in used:
                    used.add(num)
                    self.card_to_num[card] = num
                    break

        self.num_to_card = {v: k for k, v in self.card_to_num.items()} #обратный
        
        mapping_lines = [f"  {card} → {num}" for card, num in self.card_to_num.items()]
        mapping_text = "Соответствие карт и чисел:\n" + "\n".join(mapping_lines)

        self.add_event("deck_mapping", mapping_text, mapping=dict(self.card_to_num), )

        self.add_event("deck_created", f"Создана колода из {len(self.deck)} карт, каждой сопоставлено " f"уникальное число.", deck_size=len(self.deck))

        #шифрование колоды
        current = [self.card_to_num[c] for c in self.deck]
        
        for pl in self.players:
            before = current[:]
            encrypted = []
            for x in before: 
                y = pl.encrypt(x) # y = x^C mod P
                encrypted.append(y)
            random.shuffle(encrypted)
            after = encrypted
            self.add_event("encrypt_shuffle", f"{pl.name} зашифровал всю колоду своим ключом C={pl.C} " f"и перемешал её.", player=pl.name, before=before, after=after)
            current = after


        self.encrypted_deck = current
        self.add_event("deck_ready", f"Колода полностью зашифрована и перемешана.", deck=current)


        self.player_hands = {} #имя-спис.отк.карт
        for p in self.players:
            self.player_hands[p.name] = []

        deck_state = current[:]
        self.add_event("deal_start", ".РАЗДАЧА КАРТ ИГРОКАМ.")


        for i in range(2):
            self.add_event("round", f"___Круг {i+1} раздачи___")

            for pl in self.players:
                c_card = deck_state.pop(0)
                self.add_event("card_drawn", f"{pl.name} берет зашифрованную карту card = {c_card}.", player=pl.name, cipher=c_card, deck_after=deck_state[:])

                #сним.слои
                val = c_card
                order = []
                for p in self.players:
                    if p is not pl:
                        order.append(p)
                order.append(pl)

                for layer in order:
                    prev = val
                    val = layer.decrypt(val)

                    is_owner = (layer is pl)
                    
                    self.add_event("layer_removed",f"  {layer.name} снимает свой слой: {prev}^{layer.D} % P = {val}" + ("  владелец узнаёт карту." if is_owner else ""), player=layer.name, before=prev, after=val, D=layer.D, owner=pl.name, is_owner=is_owner)


                card = self.num_to_card[val]
                self.player_hands[pl.name].append(card)

                self.add_event("card_opened",  f"  Карта открыта: {card} остается у {pl.name}. ", player=pl.name, card=card, num=val)

        #карты на столе
        self.table_cards = []

        self.add_event("deal_start", ".РАЗДАЧА 5 КАРТ НА СТОЛ.")

        for idx in range(5):
            c_card = deck_state.pop(0)
            self.add_event("card_drawn", f"Берем общую карту #{idx+1}: card = {c_card}.", player="стол", cipher=c_card, deck_after=deck_state[:])

            val = c_card
            for layer in self.players:
                prev = val
                val = layer.decrypt(val)
                self.add_event("layer_removed", f"  {layer.name}: {prev}^{layer.D} % P = {val}.", player=layer.name, before=prev, after=val, D=layer.D)

            card = self.num_to_card[val]
            self.table_cards.append(card)
            self.add_event("table_card_opened", f"  Общая карта #{idx+1}: {card}.", card=card, num=val)


        parts = []
        for p in self.players:
            parts.append(f"{p.name}: {self.player_hands[p.name]}")
        summary = " | ".join(parts)

        self.add_event("final", f".РАЗДАЧА ОКОНЧЕНА. {summary} | Стол: {self.table_cards}", hands=self.player_hands, table=self.table_cards)