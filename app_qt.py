import ctypes
import ctypes.wintypes
import os
import sys
import time

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from dialogs_qt import AccountDialog, ChangePasswordDialog, GeneratorDialog, LoginDialog, SettingsDialog
from main_window_qt import MainWindow
from quick_widget import QuickWidget
from theme import stylesheet
from ui_common import app_icon, check_icon_path
from vault import (
    APP_DIR, APP_NAME, PENDING_IMPORT, InvalidToken, Vault, load_settings, parse_accounts,
    read_text_file, save_settings, wipe_file,
)

SERVER_NAME = "MyAccounts-single-instance"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WM_HOTKEY = 0x0312
HOTKEY_ID = 0xB00B
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000


def launch_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(__file__)}" --tray'


class HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                QTimer.singleShot(0, self.callback)
                return True, 0
        return False, 0


class ActivityFilter(QObject):
    EVENTS = {QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.Wheel}

    def __init__(self, app):
        super().__init__()
        self.app = app

    def eventFilter(self, obj, event):
        if event.type() in self.EVENTS:
            self.app.last_activity = time.monotonic()
        return False


class App:
    def __init__(self, qapp, start_in_tray):
        self.qapp = qapp
        self.vault = Vault()
        self.settings = load_settings()
        self.widget = None
        self.quitting = False
        self.login_open = False
        self.last_activity = time.monotonic()
        self.last_copied = None
        self.tray_hint_shown = False

        self.check_icon = check_icon_path()
        qapp.setStyleSheet(stylesheet(self.settings["theme"], self.check_icon))
        self.main = MainWindow(self)
        self._build_tray()

        self.activity = ActivityFilter(self)
        qapp.installEventFilter(self.activity)
        self.hotkey = HotkeyFilter(self.toggle_widget_hotkey)
        qapp.installNativeEventFilter(self.hotkey)
        self.hotkey_ok = bool(ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("P")))

        self.clip_timer = QTimer(singleShot=True, timeout=self._clear_clipboard)
        self.lock_timer = QTimer(interval=15_000, timeout=self._autolock_check)
        self.lock_timer.start()

        if start_in_tray:
            self.tray.showMessage(APP_NAME, "Работаю в трее. Ctrl+Alt+P — быстрый поиск.", app_icon(), 3000)
        else:
            QTimer.singleShot(0, lambda: self.unlock_then(self.show_main))

    # ---------- трей ----------
    def _build_tray(self):
        self.tray = QSystemTrayIcon(app_icon())
        self.tray.setToolTip("Мои аккаунты")
        menu = QMenu()
        menu.addAction("Открыть", lambda: self.unlock_then(self.show_main))
        self.tray_widget = QAction("Виджет  (Ctrl+Alt+P)", checkable=True)
        self.tray_widget.setChecked(self.settings["widget"])
        self.tray_widget.triggered.connect(self.set_widget)
        menu.addAction(self.tray_widget)
        menu.addAction("Генератор паролей", self.open_generator)
        menu.addSeparator()
        self.tray_lock = menu.addAction("Заблокировать", self.lock)
        menu.addSeparator()
        menu.addAction("Выход", self.quit)
        menu.aboutToShow.connect(lambda: self.tray_lock.setEnabled(self.vault.unlocked))
        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.main.isVisible() and not self.main.isMinimized():
                self.hide_main()
            else:
                self.unlock_then(self.show_main)

    # ---------- блокировка ----------
    def unlock_then(self, action):
        if self.vault.unlocked:
            action()
            return
        if self.login_open:
            return
        self.login_open = True
        creating = not self.vault.exists()
        try:
            while True:
                dlg = LoginDialog(creating)
                dlg.activateWindow()
                if not dlg.exec():
                    return
                try:
                    if creating:
                        self.vault.create(dlg.password)
                    else:
                        QApplication.setOverrideCursor(Qt.WaitCursor)
                        try:
                            self.vault.unlock(dlg.password)
                        finally:
                            QApplication.restoreOverrideCursor()
                    break
                except InvalidToken:
                    QMessageBox.warning(None, "Мои аккаунты", "Неверный мастер-пароль.")
        finally:
            self.login_open = False
        self.last_activity = time.monotonic()
        self._import_pending()
        self.refresh_all()
        action()
        if self.settings["widget"] and action != self._show_widget:
            self._show_widget()

    def lock(self):
        if not self.vault.unlocked:
            return
        self.vault.lock()
        self.main.hide()
        self._destroy_widget()
        self.main.search.clear()
        self.main.detail.show_account(None)
        self.main.list.clear()
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and w is not self.main and w.isWindow() and w.windowType() == Qt.Dialog:
                w.reject() if hasattr(w, "reject") else w.close()
        self.tray.showMessage(APP_NAME, "Хранилище заблокировано", app_icon(), 2000)

    def _autolock_check(self):
        minutes = self.settings.get("autolock_min", 10)
        if minutes and self.vault.unlocked and not self.login_open and time.monotonic() - self.last_activity > minutes * 60:
            self.lock()

    def _import_pending(self):
        if not os.path.exists(PENDING_IMPORT):
            return
        items = parse_accounts(read_text_file(PENDING_IMPORT))
        added = self.vault.add_many(items)
        self.vault.save()
        wipe_file(PENDING_IMPORT)
        if added:
            QMessageBox.information(None, "Импорт", f"Импортировано и зашифровано аккаунтов: {added}")

    # ---------- окна ----------
    def show_main(self, acc_id=None):
        if not self.vault.unlocked:
            return self.unlock_then(lambda: self.show_main(acc_id))
        if acc_id:
            self.main.set_filter("all")
            self.main.refresh(select_id=acc_id)
        self.main.showNormal()
        self.main.raise_()
        self.main.activateWindow()

    def hide_main(self):
        self.main.hide()
        if not self.tray_hint_shown:
            self.tray.showMessage(APP_NAME, "Программа продолжает работать в трее", app_icon(), 2500)
            self.tray_hint_shown = True

    def set_widget(self, on):
        self.settings["widget"] = bool(on)
        self.persist_settings()
        self.tray_widget.setChecked(bool(on))
        if on:
            self.unlock_then(self._show_widget)
        else:
            self._destroy_widget()

    def hide_widget(self):
        self.set_widget(False)

    def toggle_widget_hotkey(self):
        if self.widget and self.widget.isVisible() and self.widget.isActiveWindow():
            self.widget.hide()
            return
        self.unlock_then(self._show_widget)
        if self.widget:
            self.widget.activateWindow()
            self.widget.focus_search()

    def _show_widget(self):
        if self.widget is None:
            self.widget = QuickWidget(self)
        self.widget.refresh()
        self.widget.show()
        self.widget.raise_()
        self.widget.activateWindow()

    def _destroy_widget(self):
        if self.widget is not None:
            self.widget.close()
            self.widget.deleteLater()
            self.widget = None

    def set_theme(self, theme):
        self.settings["theme"] = theme
        self.persist_settings()
        self.qapp.setStyleSheet(stylesheet(theme, self.check_icon))
        self.refresh_all()

    # ---------- действия ----------
    def refresh_all(self):
        if not self.vault.unlocked:
            return
        self.main.refresh()
        if self.widget:
            self.widget.refresh()

    def toast(self, text):
        if self.main.isVisible():
            self.main.toast.show_message(text)

    def add_account(self):
        d = AccountDialog(self.settings, services=[s for s, _ in self.vault.services()], parent=self.main)
        if d.exec():
            acc = self.vault.upsert(d.result_data)
            self.persist_settings()
            self.main.refresh(select_id=acc["id"])
            self.refresh_all()
            self.toast("Аккаунт добавлен")

    def edit_account(self, acc_id):
        acc = self.vault.get(acc_id)
        if not acc:
            return
        d = AccountDialog(self.settings, acc, [s for s, _ in self.vault.services()], parent=self.main)
        if d.exec():
            self.vault.upsert(d.result_data)
            self.refresh_all()
            self.toast("Сохранено")

    def delete_account(self, acc_id):
        acc = self.vault.get(acc_id)
        if not acc:
            return
        box = QMessageBox(QMessageBox.Warning, "Удаление", f"Удалить «{acc['service']} · {acc['login']}»?\nЭто нельзя отменить.",
                          QMessageBox.Yes | QMessageBox.No, self.main)
        box.button(QMessageBox.Yes).setText("Удалить")
        box.button(QMessageBox.No).setText("Отмена")
        if box.exec() == QMessageBox.Yes:
            self.vault.delete(acc_id)
            self.refresh_all()
            self.toast("Аккаунт удалён")

    def open_generator(self):
        d = GeneratorDialog(self.settings, self.main if self.main.isVisible() else None)
        d.use_btn.setText("Копировать и закрыть")
        if d.exec():
            self.copy(d.value(), secret=True)
            self.toast("Пароль скопирован")
        self.persist_settings()

    def open_settings(self):
        SettingsDialog(self, self.main).exec()

    def change_master(self):
        if ChangePasswordDialog(self.vault, self.main).exec():
            QMessageBox.information(self.main, "Готово", "Мастер-пароль изменён.")

    def import_txt(self):
        path, _ = QFileDialog.getOpenFileName(self.main, "Импорт аккаунтов", "", "Текстовые файлы (*.txt);;Все файлы (*)")
        if not path:
            return
        items = parse_accounts(read_text_file(path))
        if not items:
            QMessageBox.warning(self.main, "Импорт", "Не найдено строк вида «логин пароль».")
            return
        added = self.vault.add_many(items)
        self.vault.save()
        self.refresh_all()
        QMessageBox.information(self.main, "Импорт", f"Добавлено: {added}\nУже были: {len(items) - added}\n\n"
                                "Исходный .txt хранит пароли открытым текстом — его лучше удалить.")

    def export_backup(self):
        name = f"accounts-backup-{time.strftime('%Y-%m-%d')}.vault"
        path, _ = QFileDialog.getSaveFileName(self.main, "Резервная копия", name, "Хранилище (*.vault)")
        if path:
            self.vault.export_backup(path)
            QMessageBox.information(self.main, "Готово", "Резервная копия сохранена.\nОна зашифрована тем же мастер-паролем.")

    def open_data_dir(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(APP_DIR))

    def copy(self, text, secret=False):
        QGuiApplication.clipboard().setText(text)
        if secret:
            self.last_copied = text
            self.clip_timer.start(self.settings.get("clipboard_sec", 20) * 1000)

    def _clear_clipboard(self):
        cb = QGuiApplication.clipboard()
        if self.last_copied is not None and cb.text() == self.last_copied:
            cb.clear()
        self.last_copied = None

    def persist_settings(self):
        save_settings(self.settings)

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
        self.quitting = True
        if self.last_copied is not None:
            self._clear_clipboard()
        ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        self.vault.lock()
        self.tray.hide()
        self.qapp.quit()


def main():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MyAccounts.App")
    qapp = QApplication(sys.argv)
    qapp.setApplicationName(APP_NAME)
    qapp.setWindowIcon(app_icon())
    qapp.setQuitOnLastWindowClosed(False)

    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0

    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)
    app = App(qapp, start_in_tray="--tray" in sys.argv)

    def on_connection():
        conn = server.nextPendingConnection()
        conn.waitForReadyRead(300)
        conn.readAll()
        conn.close()
        app.unlock_then(app.show_main)

    server.newConnection.connect(on_connection)
    return qapp.exec()


if __name__ == "__main__":
    sys.exit(main())
