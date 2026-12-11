import tkinter as tk

BG = "#1e293b"
BG2 = "#334155"
FG = "#e2e8f0"
FG_DIM = "#94a3b8"
ACCENT = "#3b82f6"


class Widget(tk.Toplevel):
    """Маленькое окно поверх всех окон: поиск и копирование логина и пароля одним кликом."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.items = []
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.95)
        self.configure(bg=BG, highlightthickness=1, highlightbackground=ACCENT)

        header = tk.Frame(self, bg=ACCENT, cursor="fleur")
        header.pack(fill="x")
        title = tk.Label(header, text="🔑 Мои аккаунты", bg=ACCENT, fg="white", font=("Segoe UI", 9, "bold"), padx=8, pady=4)
        title.pack(side="left")
        for text, cmd in (("✕", self.app.hide_widget), ("⬜", self.app.show_main)):
            b = tk.Label(header, text=text, bg=ACCENT, fg="white", font=("Segoe UI", 9), padx=8, cursor="hand2")
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, c=cmd: c())
        for w in (header, title):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._do_move)
            w.bind("<ButtonRelease-1>", self._end_move)

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.refresh())
        entry = tk.Entry(
            self, textvariable=self.search_var, bg=BG2, fg=FG, insertbackground=FG,
            relief="flat", font=("Segoe UI", 10),
        )
        entry.pack(fill="x", padx=6, pady=6, ipady=3)
        entry.bind("<Down>", lambda e: (self.listbox.focus_set(), self.listbox.selection_set(0)))
        entry.bind("<Return>", lambda e: self._copy_selected("password", first=True))
        self.entry = entry

        self.listbox = tk.Listbox(
            self, bg=BG, fg=FG, selectbackground=ACCENT, selectforeground="white", relief="flat",
            highlightthickness=0, activestyle="none", font=("Segoe UI", 9), width=34, height=12,
        )
        self.listbox.pack(fill="both", expand=True, padx=6)
        self.listbox.bind("<Double-Button-1>", lambda e: self._copy_selected("password"))
        self.listbox.bind("<Return>", lambda e: self._copy_selected("password"))
        self.listbox.bind("<Button-3>", self._context_menu)

        self.hint = tk.Label(
            self, text="Двойной клик — пароль · ПКМ — меню", bg=BG, fg=FG_DIM, font=("Segoe UI", 8), pady=4
        )
        self.hint.pack(fill="x")

        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Копировать логин", command=lambda: self._copy_selected("login"))
        self.menu.add_command(label="Копировать пароль", command=lambda: self._copy_selected("password"))

        self.bind("<Escape>", lambda e: self.search_var.set(""))
        self._place()
        self.refresh()

    def _place(self):
        s = self.app.settings
        self.update_idletasks()
        x, y = s.get("widget_x"), s.get("widget_y")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if x is None or y is None or not (0 <= x < sw - 50 and 0 <= y < sh - 50):
            x, y = sw - self.winfo_reqwidth() - 20, 60
        self.geometry(f"+{x}+{y}")

    def _start_move(self, e):
        self._dx, self._dy = e.x_root - self.winfo_x(), e.y_root - self.winfo_y()

    def _do_move(self, e):
        self.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _end_move(self, e):
        self.app.settings["widget_x"], self.app.settings["widget_y"] = self.winfo_x(), self.winfo_y()
        self.app.persist_settings()

    def refresh(self):
        q = self.search_var.get().lower()
        self.items = [
            a for a in self.app.vault.accounts
            if q in a["service"].lower() or q in a["login"].lower()
        ]
        self.items.sort(key=lambda a: (a["service"].lower(), a["login"].lower()))
        self.listbox.delete(0, tk.END)
        for a in self.items:
            self.listbox.insert(tk.END, f" {a['service']} · {a['login']}")
        if not self.items:
            self.listbox.insert(tk.END, " Ничего не найдено" if q else " Аккаунтов пока нет")
            self.listbox.itemconfig(0, fg=FG_DIM)

    def _context_menu(self, e):
        idx = self.listbox.nearest(e.y)
        if idx < len(self.items):
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(idx)
            self.menu.tk_popup(e.x_root, e.y_root)

    def _copy_selected(self, field, first=False):
        sel = self.listbox.curselection()
        idx = sel[0] if sel else (0 if first else None)
        if idx is None or idx >= len(self.items):
            return
        acc = self.items[idx]
        self.app.copy(acc[field], "Пароль" if field == "password" else "Логин", auto_clear=field == "password")
        self.flash(f"✓ {'Пароль' if field == 'password' else 'Логин'} скопирован: {acc['service']}")

    def flash(self, text):
        self.hint.config(text=text, fg="#4ade80")
        self.after(2500, lambda: self.hint.config(text="Двойной клик — пароль · ПКМ — меню", fg=FG_DIM))
