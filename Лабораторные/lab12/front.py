import tkinter as tk
from tkinter import messagebox, scrolledtext
from back import MentalPokerGame


class Card(tk.Frame):
    def __init__(self, master, width=80, height=110, font_size=12):
        super().__init__(master, width=width, height=height, bg="white", highlightbackground="black", highlightthickness=2)
        self.pack_propagate(False)
        self.card = None
        self.hidden = True

        self._top = tk.Label(self, bg="white", font=("Arial", font_size, "bold"))
        self._top.pack(anchor="center", padx=4, pady=2)
        self._bot = tk.Label(self, bg="white", font=("Arial", font_size, "bold"))
        self._bot.pack(anchor="center", padx=4, pady=2, side="bottom")
        self._render()


    def _render(self):
        if self.hidden or not self.card:
            self._top.config(text="?", fg="black")
            self._bot.config(text="?", fg="black")
        else:
            rank = self.card[:-1]
            suit = self.card[-1]
            
            if suit in "♥♦":
                color = "red"
            else:
                color = "black"
            self._top.config(text=rank, fg=color)
            self._bot.config(text=suit, fg=color)

    def set_card(self, card):
        self.card = card
        self.hidden = False
        self._render()

    def set_hidden(self):
        self.card = None 
        self.hidden = True
        self._render()


class Player(tk.LabelFrame):
    def __init__(self, master, name, card_w=80, card_h=110, font_size=12):
        super().__init__(master, text=name, padx=5, pady=5)

        self.slots = []
        for _ in range(2):
            slot = Card(self, width=card_w, height=card_h, font_size=font_size)
            slot.pack(side=tk.LEFT, padx=3)
            self.slots.append(slot)


    def set_hand(self, cards):
        for i, slot in enumerate(self.slots):
            if i < len(cards):
                slot.set_card(cards[i])
            else:
                slot.set_hidden()


class Poker:
    MAX_COLUMNS = 6

    def __init__(self, root):
        self.root = root
        root.title("Ментальный покер — Техасский холдем")
        root.geometry("1400x900")


        self.events = []
        self.step = 0

    ###1
        top = tk.Frame(root)
        top.pack(pady=8)


        tk.Label(top, text="Количество игроков:").pack(side=tk.LEFT, padx=5)
        self.num_players_var = tk.IntVar(value=3)
        tk.Spinbox(top, from_=2, to=23, textvariable=self.num_players_var, width=5).pack(side=tk.LEFT, padx=5)


        tk.Button(top, text="Раздать",command=self.build_game).pack(side=tk.LEFT, padx=20)
    ###1

    ###2
        bar = tk.Frame(root)
        bar.pack(pady=4)

        tk.Button(bar, text="В начало", command=self.go_first).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Назад", command=self.go_prev).pack(side=tk.LEFT, padx=4)
        
        self.step_label = tk.Label(bar, text="шаг 0 / 0", font=("Arial", 11, "bold"))
        self.step_label.pack(side=tk.LEFT, padx=12)
        
        tk.Button(bar, text="Вперёд", command=self.go_next).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="В конец",command=self.go_last).pack(side=tk.LEFT, padx=4)
    ###2
    
    ###3
        players_outer = tk.Frame(root)
        players_outer.pack(fill=tk.X, padx=10, pady=5)

        self.players_canvas = tk.Canvas(players_outer, bg="#2e7d32", height=280, highlightthickness=0)
        self.players_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ###
        canv_bar = tk.Scrollbar(players_outer, orient=tk.VERTICAL, command=self.players_canvas.yview)
        canv_bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.players_canvas.configure(yscrollcommand=canv_bar.set)
        ###

        ###
        self.players_inner = tk.Frame(self.players_canvas, bg="#2e7d32")
        self.players_canvas.create_window((0, 0), window=self.players_inner, anchor="nw")
        self.players_inner.bind("<Configure>", lambda e: self.players_canvas.configure(scrollregion=self.players_canvas.bbox("all")))
        ###

        self.player_widgets = {}
    ###3

    
    ###4
        table_frame = tk.LabelFrame(root, text="Стол", padx=5, pady=5)
        table_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.table_slots = []
        
        for _ in range(5):
            slot = Card(table_frame)
            slot.pack(side=tk.LEFT, padx=5)
            self.table_slots.append(slot)
    ###4

    ###5
        current_step_frame = tk.LabelFrame(root, text="Текущий шаг", padx=5, pady=5)
        current_step_frame.pack(fill=tk.X, padx=10, pady=5)
        self.event_label = tk.Label(current_step_frame, text="—", justify=tk.LEFT, anchor="w", font=("Courier", 10))
        self.event_label.pack(fill=tk.X)

    ###5
        log_frame = tk.LabelFrame(root, text="Полный лог", padx=5, pady=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        self.log_area = scrolledtext.ScrolledText(log_frame, height=12, font=("Courier", 9))
        self.log_area.pack(fill=tk.BOTH, expand=True)
    ###5


    def build_game(self):
        self.log_area.delete(1.0, tk.END)
        for w in self.player_widgets.values():
            w.destroy()
        self.player_widgets.clear()
        for s in self.table_slots:
            s.set_hidden()


        n = self.num_players_var.get()

        try:
            game = MentalPokerGame(num_players=n)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
            return

        self.events = game.events
        self.n_players = n


        card_w, card_h, font_size = self.card_size(n)
        cols = self.columns_count(n)
        for idx, pl in enumerate(game.players):
            row, col = divmod(idx, cols)
            pw = Player(self.players_inner, pl.name, card_w, card_h, font_size)
            pw.grid(row=row, column=col, padx=6, pady=4, sticky="nsew")
            self.player_widgets[pl.name] = pw


        self.step = 0
        self.refresh()


    def go_first(self):
        self.step = 0
        self.refresh()

    def go_last(self):
        self.step = len(self.events) - 1
        self.refresh()

    def go_prev(self):
        if self.step > 0:
            self.step -= 1
            self.refresh()

    def go_next(self):
        if self.step < len(self.events) - 1:
            self.step += 1
            self.refresh()


    def state_at(self, upto):
        hands = {name: [] for name in self.player_widgets.keys()}
        table = []
        for ev in self.events[:upto + 1]:
            t = ev["type"]
            if t == "card_opened":
                hands[ev["player"]].append(ev["card"])
            elif t == "table_card_opened":
                table.append(ev["card"])
        return hands, table


    def refresh(self):
        total = len(self.events)

        self.step_label.config(text=f"шаг {self.step + 1} / {total}")

        if 0 <= self.step < total:
            ev = self.events[self.step] #по сути руководим фронтом читая логи
            self.event_label.config(text=f"[{ev['type']}] {ev['text']}")
        else:
            self.event_label.config(text="—")


        hands, table = self.state_at(self.step)
        for name, pw in self.player_widgets.items():
            pw.set_hand(hands.get(name, []))
        for i, slot in enumerate(self.table_slots):
            if i < len(table):
                slot.set_card(table[i])
            else:
                slot.set_hidden()


        self.log_area.delete(1.0, tk.END)
        for i, ev in enumerate(self.events[:self.step + 1]):
            marker = "▶ " if i == self.step else "  "
            self.log_area.insert(tk.END, f"{marker}{ev['text']}\n")
        self.log_area.see(tk.END)

        # if 0 <= self.step < total:
        #     print(f"[step {self.step + 1}/{total}] {self.events[self.step]['text']}")


    @staticmethod
    def card_size(n):
        if n <= 6:
            return 80, 110, 12
        if n <= 10:
            return 62, 86, 10
        if n <= 15:
            return 54, 76, 9
        return 48, 66, 8

    @staticmethod
    def columns_count(n):
        return 6 if n <= 18 else 5


if __name__ == "__main__":
    root = tk.Tk()
    app = Poker(root)
    root.mainloop()