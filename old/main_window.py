import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dialogs import AccountDialog, ChangePasswordDialog
from vault import parse_accounts, read_text_file


class MainWindow:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.show_passwords = tk.BooleanVar(value=False)

        root.title("Мои аккаунты")
        root.geometry("760x480")
        root.minsize(560, 320)
        self._build_menu()

        top = ttk.Frame(root, padding=(10, 10, 10, 0))
        top.pack(fill="x")
        ttk.Label(top, text="🔍").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.refresh())
        self.search = ttk.Entry(top, textvariable=self.search_var, font=("Segoe UI", 10))
        self.search.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Checkbutton(top, text="Показать пароли", variable=self.show_passwords, command=self.refresh).pack(side="left")

        middle = ttk.Frame(root, padding=10)
        middle.pack(fill="both", expand=True)
        cols = ("service", "login", "password", "note")
        self.tree = ttk.Treeview(middle, columns=cols, show="headings", selectmode="browse")
        for col, title, width in (
            ("service", "Сервис", 120), ("login", "Логин", 260), ("password", "Пароль", 150), ("note", "Заметка", 160),
        ):
            self.tree.heading(col, text=title, command=lambda c=col: self.sort_by(c))
            self.tree.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(middle, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.sort_col, self.sort_rev = "service", False

        self.tree.bind("<Double-1>", lambda e: self.copy_field("password"))
        self.tree.bind("<Return>", lambda e: self.edit())
        self.tree.bind("<Delete>", lambda e: self.delete())
        self.tree.bind("<Button-3>", self._context_menu)

        self.ctx = tk.Menu(root, tearoff=0)
        self.ctx.add_command(label="Копировать логин", command=lambda: self.copy_field("login"))
        self.ctx.add_command(label="Копировать пароль", command=lambda: self.copy_field("password"))
        self.ctx.add_separator()
        self.ctx.add_command(label="Изменить…", command=self.edit)
        self.ctx.add_command(label="Удалить", command=self.delete)

        bottom = ttk.Frame(root, padding=(10, 0, 10, 6))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="➕ Добавить", command=self.add).pack(side="left")
        ttk.Button(bottom, text="✏ Изменить", command=self.edit).pack(side="left", padx=5)
        ttk.Button(bottom, text="🗑 Удалить", command=self.delete).pack(side="left")
        ttk.Button(bottom, text="📋 Пароль", command=lambda: self.copy_field("password")).pack(side="right")
        ttk.Button(bottom, text="📋 Логин", command=lambda: self.copy_field("login")).pack(side="right", padx=5)

        self.status = ttk.Label(root, text="", padding=(10, 0, 10, 6), foreground="gray")
        self.status.pack(fill="x")

        root.bind("<Control-f>", lambda e: self.search.focus_set())
        root.bind("<Control-n>", lambda e: self.add())
        root.bind("<Control-l>", lambda e: self.app.lock())

    def _build_menu(self):
        bar = tk.Menu(self.root)
        f = tk.Menu(bar, tearoff=0)
        f.add_command(label="Добавить аккаунт", accelerator="Ctrl+N", command=self.add)
        f.add_command(label="Импорт из .txt…", command=self.import_txt)
        f.add_separator()
        f.add_command(label="Сменить мастер-пароль…", command=self.change_password)
        f.add_command(label="Заблокировать", accelerator="Ctrl+L", command=self.app.lock)
        f.add_separator()
        f.add_command(label="Свернуть в трей", command=self.app.hide_main)
        f.add_command(label="Выход", command=self.app.quit)
        bar.add_cascade(label="Файл", menu=f)

        v = tk.Menu(bar, tearoff=0)
        self.widget_var = tk.BooleanVar(value=self.app.settings.get("widget", False))
        v.add_checkbutton(label="Виджет на рабочем столе", variable=self.widget_var,
                          command=lambda: self.app.set_widget(self.widget_var.get()))
        bar.add_cascade(label="Вид", menu=v)

        s = tk.Menu(bar, tearoff=0)
        self.autostart_var = tk.BooleanVar(value=self.app.autostart_enabled())
        s.add_checkbutton(label="Запускать вместе с Windows", variable=self.autostart_var,
                          command=lambda: self.app.set_autostart(self.autostart_var.get()))
        lock_menu = tk.Menu(s, tearoff=0)
        self.autolock_var = tk.IntVar(value=self.app.settings.get("autolock_min", 10))
        for minutes, label in ((5, "5 минут"), (10, "10 минут"), (30, "30 минут"), (60, "1 час"), (0, "Никогда")):
            lock_menu.add_radiobutton(label=label, value=minutes, variable=self.autolock_var,
                                      command=lambda: self.app.set_autolock(self.autolock_var.get()))
        s.add_cascade(label="Автоблокировка", menu=lock_menu)
        bar.add_cascade(label="Настройки", menu=s)
        self.root.config(menu=bar)

    def sort_by(self, col):
        self.sort_rev = not self.sort_rev if self.sort_col == col else False
        self.sort_col = col
        self.refresh()

    def refresh(self):
        q = self.search_var.get().lower()
        accounts = self.app.vault.accounts
        self.tree.delete(*self.tree.get_children())
        order = sorted(range(len(accounts)), key=lambda i: str(accounts[i].get(self.sort_col, "")).lower(),
                       reverse=self.sort_rev)
        shown = 0
        for i in order:
            a = accounts[i]
            if q and not any(q in str(a.get(k, "")).lower() for k in ("service", "login", "note")):
                continue
            pwd = a["password"] if self.show_passwords.get() else "•" * 10
            self.tree.insert("", "end", iid=str(i), values=(a["service"], a["login"], pwd, a.get("note", "")))
            shown += 1
        total = len(accounts)
        self.status.config(text=f"Аккаунтов: {total}" + (f"  ·  найдено: {shown}" if q else ""))
        self.app.on_data_changed()

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Сначала выберите аккаунт в списке.")
            return None
        return int(sel[0])

    def set_status(self, text):
        self.status.config(text=text)

    def _context_menu(self, e):
        row = self.tree.identify_row(e.y)
        if row:
            self.tree.selection_set(row)
            self.ctx.tk_popup(e.x_root, e.y_root)

    def _services(self):
        return [a["service"] for a in self.app.vault.accounts]

    def add(self):
        d = AccountDialog(self.root, services=self._services())
        self.root.wait_window(d)
        if d.result:
            self.app.vault.accounts.append(d.result)
            self.app.save()

    def edit(self):
        i = self.selected()
        if i is None:
            return
        d = AccountDialog(self.root, self.app.vault.accounts[i], services=self._services())
        self.root.wait_window(d)
        if d.result:
            self.app.vault.accounts[i] = d.result
            self.app.save()

    def delete(self):
        i = self.selected()
        if i is None:
            return
        a = self.app.vault.accounts[i]
        if messagebox.askyesno("Удаление", f"Удалить аккаунт «{a['service']} · {a['login']}»?", parent=self.root):
            self.app.vault.accounts.pop(i)
            self.app.save()

    def copy_field(self, field):
        i = self.selected()
        if i is None:
            return
        a = self.app.vault.accounts[i]
        what = "Пароль" if field == "password" else "Логин"
        self.app.copy(a[field], what, auto_clear=field == "password")

    def import_txt(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Импорт аккаунтов",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        items = parse_accounts(read_text_file(path))
        if not items:
            messagebox.showwarning("Импорт", "В файле не найдено строк вида «логин пароль».", parent=self.root)
            return
        added = self.app.vault.add_many(items)
        self.app.save()
        messagebox.showinfo(
            "Импорт",
            f"Добавлено: {added}\nПропущено (уже есть): {len(items) - added}\n\n"
            "Исходный .txt хранит пароли открытым текстом — его лучше удалить.",
            parent=self.root,
        )

    def change_password(self):
        d = ChangePasswordDialog(self.root, self.app.vault)
        self.root.wait_window(d)
        if d.done:
            messagebox.showinfo("Готово", "Мастер-пароль изменён.", parent=self.root)
