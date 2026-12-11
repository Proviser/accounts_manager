import os
import tkinter as tk
from tkinter import messagebox, ttk

from cryptography.fernet import InvalidToken

from accounts import VAULT_FILE, generate_password, load_vault, save_vault

CLIPBOARD_CLEAR_MS = 20_000


class LoginWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.result = None
        self.creating = not os.path.exists(VAULT_FILE)
        self.title("Мои аккаунты — вход")
        self.resizable(False, False)

        frame = ttk.Frame(self, padding=20)
        frame.pack()
        text = "Создайте мастер-пароль" if self.creating else "Введите мастер-пароль"
        ttk.Label(frame, text=text, font=("Segoe UI", 12, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 10))

        ttk.Label(frame, text="Пароль:").grid(row=1, column=0, sticky="w")
        self.pwd = ttk.Entry(frame, show="•", width=30)
        self.pwd.grid(row=1, column=1, pady=3)
        self.pwd.focus()

        if self.creating:
            ttk.Label(frame, text="Повторите:").grid(row=2, column=0, sticky="w")
            self.pwd2 = ttk.Entry(frame, show="•", width=30)
            self.pwd2.grid(row=2, column=1, pady=3)

        ttk.Button(frame, text="Создать" if self.creating else "Войти", command=self.submit).grid(
            row=3, column=0, columnspan=2, pady=(10, 0), sticky="ew"
        )
        self.bind("<Return>", lambda e: self.submit())
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def submit(self):
        password = self.pwd.get()
        if self.creating:
            if not password:
                messagebox.showerror("Ошибка", "Пароль не может быть пустым.", parent=self)
                return
            if password != self.pwd2.get():
                messagebox.showerror("Ошибка", "Пароли не совпадают.", parent=self)
                return
            salt = os.urandom(16)
            save_vault([], password, salt)
            self.result = ([], password, salt)
        else:
            try:
                accounts, salt = load_vault(password)
            except InvalidToken:
                messagebox.showerror("Ошибка", "Неверный мастер-пароль.", parent=self)
                self.pwd.delete(0, tk.END)
                return
            self.result = (accounts, password, salt)
        self.destroy()


class AccountDialog(tk.Toplevel):
    def __init__(self, master, account=None):
        super().__init__(master)
        self.result = None
        self.title("Изменить аккаунт" if account else "Новый аккаунт")
        self.resizable(False, False)
        self.transient(master)
        account = account or {}

        frame = ttk.Frame(self, padding=15)
        frame.pack()

        self.service = self._row(frame, 0, "Сервис:", account.get("service", ""))
        self.login = self._row(frame, 1, "Логин/почта:", account.get("login", ""))
        self.password = self._row(frame, 2, "Пароль:", account.get("password", ""), show="•")

        pwd_buttons = ttk.Frame(frame)
        pwd_buttons.grid(row=3, column=1, sticky="w")
        self.show_var = tk.BooleanVar()
        ttk.Checkbutton(pwd_buttons, text="Показать", variable=self.show_var, command=self.toggle).pack(side="left")
        ttk.Button(pwd_buttons, text="Сгенерировать", command=self.generate).pack(side="left", padx=5)

        ttk.Label(frame, text="Заметка:").grid(row=4, column=0, sticky="nw", pady=3)
        self.note = tk.Text(frame, width=34, height=4, font=("Segoe UI", 9))
        self.note.grid(row=4, column=1, pady=3)
        self.note.insert("1.0", account.get("note", ""))

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=2, pady=(10, 0), sticky="e")
        ttk.Button(buttons, text="Сохранить", command=self.save).pack(side="left", padx=5)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left")

        self.service.focus()
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()

    def _row(self, frame, row, label, value, show=""):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(frame, width=36, show=show)
        entry.grid(row=row, column=1, pady=3)
        entry.insert(0, value)
        return entry

    def toggle(self):
        self.password.config(show="" if self.show_var.get() else "•")

    def generate(self):
        self.password.delete(0, tk.END)
        self.password.insert(0, generate_password())
        self.show_var.set(True)
        self.toggle()

    def save(self):
        service = self.service.get().strip()
        if not service:
            messagebox.showerror("Ошибка", "Укажите название сервиса.", parent=self)
            return
        self.result = {
            "service": service,
            "login": self.login.get().strip(),
            "password": self.password.get(),
            "note": self.note.get("1.0", tk.END).strip(),
        }
        self.destroy()


class App:
    def __init__(self, root, accounts, password, salt):
        self.root = root
        self.accounts = accounts
        self.password = password
        self.salt = salt
        self.clear_job = None

        root.title("Мои аккаунты")
        root.geometry("640x420")
        root.minsize(500, 300)

        top = ttk.Frame(root, padding=(10, 10, 10, 0))
        top.pack(fill="x")
        ttk.Label(top, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.refresh())
        search = ttk.Entry(top, textvariable=self.search_var)
        search.pack(side="left", fill="x", expand=True, padx=5)

        middle = ttk.Frame(root, padding=10)
        middle.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(middle, columns=("service", "login"), show="headings", selectmode="browse")
        self.tree.heading("service", text="Сервис")
        self.tree.heading("login", text="Логин")
        self.tree.column("service", width=200)
        self.tree.column("login", width=300)
        scroll = ttk.Scrollbar(middle, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.tree.bind("<Delete>", lambda e: self.delete())

        bottom = ttk.Frame(root, padding=(10, 0, 10, 10))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="➕ Добавить", command=self.add).pack(side="left")
        ttk.Button(bottom, text="✏ Изменить", command=self.edit).pack(side="left", padx=5)
        ttk.Button(bottom, text="🗑 Удалить", command=self.delete).pack(side="left")
        ttk.Button(bottom, text="📋 Копировать пароль", command=self.copy_password).pack(side="right")
        ttk.Button(bottom, text="📋 Копировать логин", command=self.copy_login).pack(side="right", padx=5)

        self.status = ttk.Label(root, text="", padding=(10, 0, 10, 5), foreground="gray")
        self.status.pack(fill="x")

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh()

    def refresh(self):
        query = self.search_var.get().lower()
        self.tree.delete(*self.tree.get_children())
        for i, acc in enumerate(self.accounts):
            if query in acc["service"].lower() or query in acc["login"].lower():
                self.tree.insert("", "end", iid=str(i), values=(acc["service"], acc["login"]))
        self.status.config(text=f"Всего аккаунтов: {len(self.accounts)}")

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Выберите аккаунт", "Сначала выберите аккаунт в списке.")
            return None
        return int(sel[0])

    def save(self):
        save_vault(self.accounts, self.password, self.salt)
        self.refresh()

    def add(self):
        dialog = AccountDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result:
            self.accounts.append(dialog.result)
            self.save()

    def edit(self):
        i = self.selected()
        if i is None:
            return
        dialog = AccountDialog(self.root, self.accounts[i])
        self.root.wait_window(dialog)
        if dialog.result:
            self.accounts[i] = dialog.result
            self.save()

    def delete(self):
        i = self.selected()
        if i is None:
            return
        if messagebox.askyesno("Удаление", f"Удалить аккаунт «{self.accounts[i]['service']}»?"):
            self.accounts.pop(i)
            self.save()

    def copy(self, text, what, auto_clear=False):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        if self.clear_job:
            self.root.after_cancel(self.clear_job)
            self.clear_job = None
        if auto_clear:
            self.status.config(text=f"{what} скопирован. Буфер очистится через {CLIPBOARD_CLEAR_MS // 1000} сек.")
            self.clear_job = self.root.after(CLIPBOARD_CLEAR_MS, self.clear_clipboard)
        else:
            self.status.config(text=f"{what} скопирован.")

    def clear_clipboard(self):
        self.root.clipboard_clear()
        self.clear_job = None
        self.status.config(text="Буфер обмена очищен.")

    def copy_login(self):
        i = self.selected()
        if i is not None:
            self.copy(self.accounts[i]["login"], "Логин")

    def copy_password(self):
        i = self.selected()
        if i is not None:
            self.copy(self.accounts[i]["password"], "Пароль", auto_clear=True)

    def on_close(self):
        if self.clear_job:
            self.root.clipboard_clear()
        self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    login = LoginWindow(root)
    root.wait_window(login)
    if not login.result:
        root.destroy()
        return
    root.deiconify()
    App(root, *login.result)
    root.mainloop()


if __name__ == "__main__":
    main()
