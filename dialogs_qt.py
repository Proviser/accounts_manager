from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from ui_common import PasswordEdit, StrengthBar, app_icon
from vault import clean_totp_secret, generate_password, totp_now


def _label(text, name="FieldLabel"):
    lbl = QLabel(text)
    lbl.setObjectName(name)
    return lbl


def _button(text, name=None, slot=None):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    if slot:
        b.clicked.connect(slot)
    b.setCursor(Qt.PointingHandCursor)
    return b


class LoginDialog(QDialog):
    def __init__(self, creating, parent=None):
        super().__init__(parent)
        self.creating = creating
        self.setWindowTitle("Мои аккаунты")
        self.setWindowIcon(app_icon())
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setFixedWidth(400)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 32, 36, 32)
        lay.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(64, 64))
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)
        title = _label("Добро пожаловать" if creating else "С возвращением", "Title")
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)
        sub = _label(
            "Придумайте мастер-пароль. Им будут зашифрованы все аккаунты — восстановить его нельзя."
            if creating else "Введите мастер-пароль, чтобы открыть хранилище",
            "Subtitle",
        )
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)
        lay.addSpacing(8)

        self.pwd = PasswordEdit()
        self.pwd.setPlaceholderText("Мастер-пароль")
        lay.addWidget(self.pwd)
        if creating:
            self.strength = StrengthBar()
            self.pwd.textChanged.connect(self.strength.set_password)
            lay.addWidget(self.strength)
            self.pwd2 = PasswordEdit()
            self.pwd2.setPlaceholderText("Повторите пароль")
            lay.addWidget(self.pwd2)

        self.error = _label("", "Error")
        self.error.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.error)
        btn = _button("Создать хранилище" if creating else "Открыть", "Primary", self.submit)
        btn.setDefault(True)
        btn.setMinimumHeight(40)
        lay.addWidget(btn)
        self.password = None

    def submit(self):
        pwd = self.pwd.text()
        if self.creating:
            if len(pwd) < 8:
                return self.fail("Минимум 8 символов")
            if pwd != self.pwd2.text():
                return self.fail("Пароли не совпадают")
        elif not pwd:
            return
        self.password = pwd
        self.accept()

    def fail(self, text):
        self.error.setText(text)
        self.pwd.selectAll()
        self.pwd.setFocus()


class GeneratorDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Генератор паролей")
        self.setFixedWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)
        lay.addWidget(_label("Генератор паролей", "Title"))

        self.out = QLineEdit()
        self.out.setObjectName("Mono")
        self.out.setReadOnly(False)
        self.out.setMinimumHeight(42)
        lay.addWidget(self.out)
        self.strength = StrengthBar()
        self.out.textChanged.connect(self.strength.set_password)
        lay.addWidget(self.strength)

        row = QHBoxLayout()
        row.addWidget(QLabel("Длина"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(8, 64)
        self.slider.setValue(settings.get("gen_length", 18))
        self.len_label = QLabel()
        self.len_label.setFixedWidth(28)
        row.addWidget(self.slider, 1)
        row.addWidget(self.len_label)
        lay.addLayout(row)

        self.digits = QCheckBox("Цифры 0-9")
        self.digits.setChecked(settings.get("gen_digits", True))
        self.symbols = QCheckBox("Символы !@#$%")
        self.symbols.setChecked(settings.get("gen_symbols", True))
        opts = QHBoxLayout()
        opts.addWidget(self.digits)
        opts.addWidget(self.symbols)
        opts.addStretch(1)
        lay.addLayout(opts)

        buttons = QHBoxLayout()
        buttons.addWidget(_button("🔄 Ещё", slot=self.generate))
        buttons.addWidget(_button("📋 Копировать", slot=self.copy))
        buttons.addStretch(1)
        self.use_btn = _button("Использовать", "Primary", self.accept)
        buttons.addWidget(self.use_btn)
        lay.addLayout(buttons)

        self.slider.valueChanged.connect(self.generate)
        self.digits.toggled.connect(self.generate)
        self.symbols.toggled.connect(self.generate)
        self.generate()

    def generate(self):
        self.len_label.setText(str(self.slider.value()))
        self.out.setText(generate_password(self.slider.value(), self.digits.isChecked(), self.symbols.isChecked()))
        self.settings.update(gen_length=self.slider.value(), gen_digits=self.digits.isChecked(),
                             gen_symbols=self.symbols.isChecked())

    def copy(self):
        QGuiApplication.clipboard().setText(self.out.text())
        self.use_btn.setText("Скопировано ✓")

    def value(self):
        return self.out.text()


class AccountDialog(QDialog):
    def __init__(self, settings, account=None, services=(), parent=None):
        super().__init__(parent)
        self.settings = settings
        self.account = account or {}
        self.setWindowTitle("Изменить аккаунт" if account else "Новый аккаунт")
        self.setMinimumWidth(480)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(6)
        lay.addWidget(_label("Изменить аккаунт" if account else "Новый аккаунт", "Title"))
        lay.addSpacing(8)

        a = self.account
        self.service = QComboBox()
        self.service.setEditable(True)
        self.service.addItems(sorted(set(services), key=str.lower))
        self.service.setCurrentText(a.get("service", ""))
        self.service.lineEdit().setPlaceholderText("Google, VK, Steam…")
        self.login = QLineEdit(a.get("login", ""))
        self.login.setPlaceholderText("Почта, телефон или логин")

        self.password = PasswordEdit()
        self.password.setText(a.get("password", ""))
        gen = _button("🎲", "IconButton", self.open_generator)
        gen.setToolTip("Сгенерировать пароль")
        pwd_row = QHBoxLayout()
        pwd_row.addWidget(self.password, 1)
        pwd_row.addWidget(gen)
        self.strength = StrengthBar()
        self.password.textChanged.connect(self.strength.set_password)
        self.strength.set_password(self.password.text())

        self.url = QLineEdit(a.get("url", ""))
        self.url.setPlaceholderText("https://…")
        self.totp = QLineEdit(a.get("totp", ""))
        self.totp.setPlaceholderText("Секретный ключ 2FA или ссылка otpauth://")
        self.totp_status = _label("", "FieldLabel")
        self.totp.textChanged.connect(self._check_totp)
        self._check_totp()
        self.note = QPlainTextEdit(a.get("note", ""))
        self.note.setFixedHeight(72)
        self.favorite = QCheckBox("★  В избранное")
        self.favorite.setChecked(a.get("favorite", False))

        for title, widget in (("Сервис", self.service), ("Логин", self.login)):
            lay.addWidget(_label(title))
            lay.addWidget(widget)
            lay.addSpacing(4)
        lay.addWidget(_label("Пароль"))
        lay.addLayout(pwd_row)
        lay.addWidget(self.strength)
        lay.addWidget(_label("Сайт"))
        lay.addWidget(self.url)
        lay.addSpacing(4)
        lay.addWidget(_label("Двухфакторная аутентификация (необязательно)"))
        lay.addWidget(self.totp)
        lay.addWidget(self.totp_status)
        lay.addWidget(_label("Заметка"))
        lay.addWidget(self.note)
        lay.addSpacing(4)
        lay.addWidget(self.favorite)

        self.error = _label("", "Error")
        lay.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(_button("Отмена", slot=self.reject))
        save = _button("Сохранить", "Primary", self.submit)
        save.setDefault(True)
        buttons.addWidget(save)
        lay.addLayout(buttons)
        self.result_data = None

    def _check_totp(self):
        text = self.totp.text().strip()
        if not text:
            self.totp_status.setText("Коды будут показываться прямо в карточке аккаунта")
            self.totp_status.setObjectName("FieldLabel")
        elif totp_now(text):
            self.totp_status.setText("✓ Ключ распознан")
            self.totp_status.setObjectName("Success")
        else:
            self.totp_status.setText("Ключ не распознан")
            self.totp_status.setObjectName("Error")
        self.totp_status.style().unpolish(self.totp_status)
        self.totp_status.style().polish(self.totp_status)

    def open_generator(self):
        d = GeneratorDialog(self.settings, self)
        if d.exec():
            self.password.setText(d.value())
            self.password.reveal()

    def submit(self):
        service, login = self.service.currentText().strip(), self.login.text().strip()
        if not service or not login:
            self.error.setText("Заполните сервис и логин")
            return
        totp = self.totp.text().strip()
        if totp and not totp_now(totp):
            self.error.setText("Неверный ключ 2FA — исправьте или очистите поле")
            return
        self.result_data = {
            "id": self.account.get("id"),
            "service": service, "login": login, "password": self.password.text(),
            "url": self.url.text().strip(), "totp": clean_totp_secret(totp) if totp else "",
            "note": self.note.toPlainText().strip(), "favorite": self.favorite.isChecked(),
        }
        self.accept()


class ChangePasswordDialog(QDialog):
    def __init__(self, vault, parent=None):
        super().__init__(parent)
        self.vault = vault
        self.setWindowTitle("Смена мастер-пароля")
        self.setFixedWidth(400)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.addWidget(_label("Смена мастер-пароля", "Title"))
        self.old, self.new, self.new2 = PasswordEdit(), PasswordEdit(), PasswordEdit()
        self.old.setPlaceholderText("Текущий пароль")
        self.new.setPlaceholderText("Новый пароль")
        self.new2.setPlaceholderText("Повторите новый")
        strength = StrengthBar()
        self.new.textChanged.connect(strength.set_password)
        for w in (self.old, self.new, strength, self.new2):
            lay.addWidget(w)
        self.error = _label("", "Error")
        lay.addWidget(self.error)
        lay.addWidget(_button("Сменить", "Primary", self.submit))

    def submit(self):
        if not self.vault.check_password(self.old.text()):
            self.error.setText("Текущий пароль неверный")
        elif len(self.new.text()) < 8:
            self.error.setText("Минимум 8 символов")
        elif self.new.text() != self.new2.text():
            self.error.setText("Новые пароли не совпадают")
        else:
            self.vault.change_password(self.new.text())
            self.accept()


class SettingsDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        s = app.settings
        self.setWindowTitle("Настройки")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(10)
        lay.addWidget(_label("Настройки", "Title"))

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignLeft)
        self.theme = QComboBox()
        self.theme.addItem("🌙  Тёмная", "dark")
        self.theme.addItem("☀️  Светлая", "light")
        self.theme.setCurrentIndex(0 if s["theme"] == "dark" else 1)
        self.theme.currentIndexChanged.connect(lambda: app.set_theme(self.theme.currentData()))
        form.addRow("Тема", self.theme)

        self.autolock = QComboBox()
        for minutes, text in ((1, "1 минута"), (5, "5 минут"), (10, "10 минут"), (30, "30 минут"), (60, "1 час"), (0, "Никогда")):
            self.autolock.addItem(text, minutes)
        self.autolock.setCurrentIndex(max(0, self.autolock.findData(s["autolock_min"])))
        form.addRow("Автоблокировка", self.autolock)

        self.clip = QSpinBox()
        self.clip.setRange(5, 300)
        self.clip.setSuffix(" сек")
        self.clip.setValue(s["clipboard_sec"])
        form.addRow("Очищать буфер через", self.clip)
        lay.addLayout(form)

        self.tray = QCheckBox("Крестик сворачивает в трей")
        self.tray.setChecked(s["close_to_tray"])
        self.autostart = QCheckBox("Запускать вместе с Windows")
        self.autostart.setChecked(app.autostart_enabled())
        lay.addWidget(self.tray)
        lay.addWidget(self.autostart)
        hk = _label("Быстрый виджет в любой программе: Ctrl + Alt + P", "Muted")
        lay.addWidget(hk)

        lay.addSpacing(6)
        lay.addWidget(_label("ДАННЫЕ", "SectionLabel"))
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.addWidget(_button("🔑  Сменить мастер-пароль", slot=app.change_master), 0, 0)
        grid.addWidget(_button("📥  Импорт из .txt", slot=app.import_txt), 0, 1)
        grid.addWidget(_button("💾  Резервная копия", slot=app.export_backup), 1, 0)
        grid.addWidget(_button("📂  Открыть папку данных", slot=app.open_data_dir), 1, 1)
        lay.addLayout(grid)

        lay.addSpacing(6)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_button("Готово", "Primary", self.accept))
        lay.addLayout(row)
        self.accepted.connect(self.apply)

    def apply(self):
        s = self.app.settings
        s["autolock_min"] = self.autolock.currentData()
        s["clipboard_sec"] = self.clip.value()
        s["close_to_tray"] = self.tray.isChecked()
        self.app.set_autostart(self.autostart.isChecked())
        self.app.persist_settings()


__all__ = ["LoginDialog", "AccountDialog", "GeneratorDialog", "ChangePasswordDialog", "SettingsDialog", "QWidget"]
