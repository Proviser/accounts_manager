import tkinter as tk
from tkinter import messagebox, ttk

from vault import generate_password


def center(win, parent=None):
    win.update_idletasks()
    w, h = win.winfo_width(), win.winfo_height()
    if parent is not None and parent.winfo_viewable():
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
    else:
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 3
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


class LoginDialog(tk.Toplevel):
    """Вход или создание нового хранилища. result = пароль или None."""

    def __init__(self, master, creating, icon=None):
        super().__init__(master)
        self.result = None
        self.creating = creating
        self.title("Мои аккаунты")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        if icon:
            self.iconphoto(False, icon)

        frame = ttk.Frame(self, padding=24)
        frame.pack()
        title = "Создайте мастер-пароль" if creating else "🔒 Хранилище заблокировано"
        ttk.Label(frame, text=title, font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 4))
        hint = (
            "Им будут зашифрованы все ваши аккаунты.\nЗапомните его — восстановить его нельзя."
            if creating
            else "Введите мастер-пароль"
        )
        ttk.Label(frame, text=hint, foreground="gray", justify="center").grid(row=1, column=0, columnspan=2, pady=(0, 12))

        ttk.Label(frame, text="Пароль:").grid(row=2, column=0, sticky="w")
        self.pwd = ttk.Entry(frame, show="•", width=32)
        self.pwd.grid(row=2, column=1, pady=3)
        if creating:
            ttk.Label(frame, text="Повторите:").grid(row=3, column=0, sticky="w")
            self.pwd2 = ttk.Entry(frame, show="•", width=32)
            self.pwd2.grid(row=3, column=1, pady=3)

        self.error = ttk.Label(frame, text="", foreground="#c62828")
        self.error.grid(row=4, column=0, columnspan=2)
        ttk.Button(frame, text="Создать" if creating else "Открыть", command=self.submit).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

        self.bind("<Return>", lambda e: self.submit())
        self.bind("<Escape>", lambda e: self.destroy())
        center(self)
        self.lift()
        self.after(50, self._focus)

    def _focus(self):
        self.focus_force()
        self.pwd.focus_set()

    def submit(self):
        pwd = self.pwd.get()
        if self.creating:
            if len(pwd) < 6:
                self.error.config(text="Минимум 6 символов.")
                return
            if pwd != self.pwd2.get():
                self.error.config(text="Пароли не совпадают.")
                return
        elif not pwd:
            return
        self.result = pwd
        self.destroy()

    def fail(self, text):
        self.error.config(text=text)


class AccountDialog(tk.Toplevel):
    def __init__(self, master, account=None, services=()):
        super().__init__(master)
        self.result = None
        self.title("Изменить аккаунт" if account else "Новый аккаунт")
        self.resizable(False, False)
        self.transient(master)
        account = account or {}

        frame = ttk.Frame(self, padding=16)
        frame.pack()

        ttk.Label(frame, text="Сервис:").grid(row=0, column=0, sticky="w", pady=3)
        self.service = ttk.Combobox(frame, width=34, values=sorted(set(services)))
        self.service.grid(row=0, column=1, pady=3)
        self.service.set(account.get("service", ""))

        ttk.Label(frame, text="Логин/почта:").grid(row=1, column=0, sticky="w", pady=3)
        self.login = ttk.Entry(frame, width=37)
        self.login.grid(row=1, column=1, pady=3)
        self.login.insert(0, account.get("login", ""))

        ttk.Label(frame, text="Пароль:").grid(row=2, column=0, sticky="w", pady=3)
        self.password = ttk.Entry(frame, width=37, show="•")
        self.password.grid(row=2, column=1, pady=3)
        self.password.insert(0, account.get("password", ""))

        row = ttk.Frame(frame)
        row.grid(row=3, column=1, sticky="w")
        self.show_var = tk.BooleanVar()
        ttk.Checkbutton(row, text="Показать", variable=self.show_var, command=self.toggle).pack(side="left")
        ttk.Button(row, text="🎲 Сгенерировать", command=self.generate).pack(side="left", padx=6)

        ttk.Label(frame, text="Заметка:").grid(row=4, column=0, sticky="nw", pady=3)
        self.note = tk.Text(frame, width=37, height=4, font=("Segoe UI", 9), relief="solid", borderwidth=1)
        self.note.grid(row=4, column=1, pady=3)
        self.note.insert("1.0", account.get("note", ""))

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Сохранить", command=self.save).pack(side="left", padx=5)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left")

        self.bind("<Escape>", lambda e: self.destroy())
        center(self, master)
        self.grab_set()
        self.service.focus_set()

    def toggle(self):
        self.password.config(show="" if self.show_var.get() else "•")

    def generate(self):
        self.password.delete(0, tk.END)
        self.password.insert(0, generate_password())
        self.show_var.set(True)
        self.toggle()

    def save(self):
        service = self.service.get().strip()
        login = self.login.get().strip()
        if not service or not login:
            messagebox.showerror("Ошибка", "Заполните сервис и логин.", parent=self)
            return
        self.result = {
            "service": service,
            "login": login,
            "password": self.password.get(),
            "note": self.note.get("1.0", tk.END).strip(),
        }
        self.destroy()


class ChangePasswordDialog(tk.Toplevel):
    def __init__(self, master, vault):
        super().__init__(master)
        self.vault = vault
        self.done = False
        self.title("Смена мастер-пароля")
        self.resizable(False, False)
        self.transient(master)

        frame = ttk.Frame(self, padding=16)
        frame.pack()
        self.entries = []
        for i, label in enumerate(("Текущий пароль:", "Новый пароль:", "Повторите новый:")):
            ttk.Label(frame, text=label).grid(row=i, column=0, sticky="w", pady=3)
            e = ttk.Entry(frame, show="•", width=30)
            e.grid(row=i, column=1, pady=3)
            self.entries.append(e)
        self.error = ttk.Label(frame, text="", foreground="#c62828")
        self.error.grid(row=3, column=0, columnspan=2)
        ttk.Button(frame, text="Сменить", command=self.submit).grid(row=4, column=0, columnspan=2, sticky="ew")

        self.bind("<Return>", lambda e: self.submit())
        self.bind("<Escape>", lambda e: self.destroy())
        center(self, master)
        self.grab_set()
        self.entries[0].focus_set()

    def submit(self):
        old, new, new2 = (e.get() for e in self.entries)
        if not self.vault.check_password(old):
            self.error.config(text="Текущий пароль неверный.")
        elif len(new) < 6:
            self.error.config(text="Минимум 6 символов.")
        elif new != new2:
            self.error.config(text="Новые пароли не совпадают.")
        else:
            self.vault.change_password(new)
            self.done = True
            self.destroy()
