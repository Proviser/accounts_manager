import ctypes
import os
import queue
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

import pystray
from PIL import ImageTk

from dialogs import LoginDialog
from icon import make_icon_image
from main_window import MainWindow
from vault import (
    APP_NAME, PENDING_IMPORT, InvalidToken, Vault, load_settings, parse_accounts,
    read_text_file, save_settings, wipe_file,
)
from widget import Widget

CLIPBOARD_CLEAR_MS = 20_000
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def launch_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(__file__)}" --tray'


class App:
    def __init__(self, start_in_tray=False):
        self.vault = Vault()
        self.settings = load_settings()
        self.events = queue.Queue()
        self.widget = None
        self.login_open = False
        self.clear_job = None
        self.last_activity = time.monotonic()
        self.tray_hint_shown = False

        self.root = tk.Tk()
        self.root.withdraw()
        self.icon_img = make_icon_image(64)
        self.tk_icon = ImageTk.PhotoImage(self.icon_img)
        self.root.iconphoto(True, self.tk_icon)
        ttk.Style().theme_use("vista" if "vista" in ttk.Style().theme_names() else "clam")

        self.main = MainWindow(self.root, self)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_main)
        self.root.bind_all("<Any-KeyPress>", self._touch, add="+")
        self.root.bind_all("<Any-ButtonPress>", self._touch, add="+")

        self._start_tray()
        self.root.after(100, self._poll_events)
        self.root.after(30_000, self._autolock_check)

        if start_in_tray:
            self.tray.notify("Программа запущена и ждёт в трее.", APP_NAME)
        else:
            self.root.after(10, lambda: self.unlock_then(self.show_main))

    # ---------- трей ----------
    def _start_tray(self):
        def send(cmd):
            return lambda icon, item: self.events.put(cmd)

        menu = pystray.Menu(
            pystray.MenuItem("Открыть", send("open"), default=True),
            pystray.MenuItem("Виджет", send("widget"), checked=lambda i: bool(self.settings.get("widget"))),
            pystray.MenuItem("Заблокировать", send("lock"), enabled=lambda i: self.vault.unlocked),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", send("quit")),
        )
        self.tray = pystray.Icon(APP_NAME, self.icon_img, "Мои аккаунты", menu)
        self.tray.run_detached()

    def _poll_events(self):
        try:
            while True:
                cmd = self.events.get_nowait()
                if cmd == "open":
                    self.unlock_then(self.show_main)
                elif cmd == "widget":
                    self.set_widget(not self.settings.get("widget"))
                elif cmd == "lock":
                    self.lock()
                elif cmd == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        self.root.after(150, self._poll_events)

    # ---------- блокировка ----------
    def unlock_then(self, action):
        if self.vault.unlocked:
            action()
            return
        if self.login_open:
            return
        self.login_open = True
        creating = not Vault.exists()
        while True:
            dlg = LoginDialog(self.root, creating, self.tk_icon)
            self.root.wait_window(dlg)
            if dlg.result is None:
                self.login_open = False
                return
            try:
                if creating:
                    self.vault.create(dlg.result)
                else:
                    self.vault.unlock(dlg.result)
                break
            except InvalidToken:
                messagebox.showerror("Ошибка", "Неверный мастер-пароль.")
        self.login_open = False
        self.last_activity = time.monotonic()
        self._import_pending()
        self.main.refresh()
        action()
        if self.settings.get("widget"):
            self._show_widget()

    def lock(self):
        if not self.vault.unlocked:
            return
        self.vault.lock()
        self.root.withdraw()
        self._destroy_widget()
        self.main.search_var.set("")
        self.main.refresh()
        self.tray.update_menu()
        self.tray.notify("Хранилище заблокировано.", APP_NAME)

    def _touch(self, _event=None):
        self.last_activity = time.monotonic()

    def _autolock_check(self):
        minutes = self.settings.get("autolock_min", 10)
        if minutes and self.vault.unlocked and time.monotonic() - self.last_activity > minutes * 60:
            self.lock()
        self.root.after(30_000, self._autolock_check)

    def _import_pending(self):
        if not os.path.exists(PENDING_IMPORT):
            return
        items = parse_accounts(read_text_file(PENDING_IMPORT))
        added = self.vault.add_many(items)
        self.vault.save()
        wipe_file(PENDING_IMPORT)
        if added:
            messagebox.showinfo("Импорт", f"Импортировано и зашифровано аккаунтов: {added}")

    # ---------- окна ----------
    def show_main(self):
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(200, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

    def hide_main(self):
        self.root.withdraw()
        if not self.tray_hint_shown:
            self.tray.notify("Программа продолжает работать в трее.", APP_NAME)
            self.tray_hint_shown = True

    def set_widget(self, on):
        self.settings["widget"] = bool(on)
        self.persist_settings()
        self.main.widget_var.set(bool(on))
        self.tray.update_menu()
        if on:
            self.unlock_then(self._show_widget)
        else:
            self._destroy_widget()

    def hide_widget(self):
        self.set_widget(False)

    def _show_widget(self):
        if self.widget is None or not self.widget.winfo_exists():
            self.widget = Widget(self.root, self)
        self.widget.deiconify()
        self.widget.lift()

    def _destroy_widget(self):
        if self.widget is not None and self.widget.winfo_exists():
            self.widget.destroy()
        self.widget = None

    # ---------- данные ----------
    def save(self):
        self.vault.save()
        self.main.refresh()

    def on_data_changed(self):
        if self.widget is not None and self.widget.winfo_exists():
            self.widget.refresh()

    def persist_settings(self):
        save_settings(self.settings)

    def set_autolock(self, minutes):
        self.settings["autolock_min"] = minutes
        self.persist_settings()

    def copy(self, text, what, auto_clear=False):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        if self.clear_job:
            self.root.after_cancel(self.clear_job)
            self.clear_job = None
        if auto_clear:
            self.main.set_status(f"{what} скопирован — буфер очистится через {CLIPBOARD_CLEAR_MS // 1000} сек.")
            self.clear_job = self.root.after(CLIPBOARD_CLEAR_MS, self._clear_clipboard)
        else:
            self.main.set_status(f"{what} скопирован.")

    def _clear_clipboard(self):
        self.root.clipboard_clear()
        self.root.update()
        self.clear_job = None
        self.main.set_status("Буфер обмена очищен.")

    # ---------- автозапуск ----------
    def autostart_enabled(self):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, APP_NAME)
                return True
        except OSError:
            return False

    def set_autostart(self, on):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except OSError:
                    pass

    def quit(self):
        if self.clear_job:
            self.root.clipboard_clear()
        self.vault.lock()
        self.tray.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\MyAccountsSingleInstance")
    if ctypes.windll.kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(
            None, "Программа уже запущена — её значок в трее (возле часов).", "Мои аккаунты", 0x40
        )
        return
    App(start_in_tray="--tray" in sys.argv).run()
    del mutex


if __name__ == "__main__":
    main()
