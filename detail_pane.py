from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ui_common import StrengthBar, avatar_pixmap
from vault import totp_now


def fmt_date(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return "—"


def icon_button(text, tip, slot):
    b = QPushButton(text)
    b.setObjectName("IconButton")
    b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(slot)
    return b


class FieldCard(QFrame):
    """Подпись + значение + кнопки справа."""

    def __init__(self, label, mono=False):
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(2)
        cap = QLabel(label)
        cap.setObjectName("FieldLabel")
        lay.addWidget(cap)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.value = QLineEdit()
        self.value.setReadOnly(True)
        if mono:
            self.value.setObjectName("Mono")
        row.addWidget(self.value, 1)
        self.buttons = row
        lay.addLayout(row)
        self.extra = lay

    def add_button(self, text, tip, slot):
        b = icon_button(text, tip, slot)
        self.buttons.addWidget(b)
        return b


class DetailPane(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.acc_id = None
        self.revealed = False
        self.setObjectName("DetailPane")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumWidth(380)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.empty = QLabel("Выберите аккаунт слева\nили нажмите «＋ Добавить»")
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        outer.addWidget(self.empty)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        outer.addWidget(self.scroll)
        body = QWidget()
        self.scroll.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 26, 28, 20)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.avatar = QLabel()
        head.addWidget(self.avatar)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.title = QLabel()
        self.title.setObjectName("Title")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("Subtitle")
        names.addWidget(self.title)
        names.addWidget(self.subtitle)
        head.addLayout(names, 1)
        self.fav_btn = icon_button("☆", "Избранное", self._toggle_fav)
        self.fav_btn.setStyleSheet("font-size: 16pt;")
        head.addWidget(self.fav_btn)
        lay.addLayout(head)
        lay.addSpacing(8)

        self.issues = QLabel()
        self.issues.setObjectName("Warning")
        self.issues.setWordWrap(True)
        self.issues.setStyleSheet("background: rgba(245,158,11,0.12); border-radius: 10px; padding: 10px 12px;")
        lay.addWidget(self.issues)

        self.login_card = FieldCard("Логин")
        self.login_card.add_button("📋", "Копировать логин", lambda: self._copy("login"))
        lay.addWidget(self.login_card)

        self.pwd_card = FieldCard("Пароль", mono=True)
        self.eye = self.pwd_card.add_button("👁", "Показать / скрыть", self._toggle_reveal)
        self.pwd_card.add_button("📋", "Копировать пароль", lambda: self._copy("password"))
        self.strength = StrengthBar()
        self.pwd_card.extra.addWidget(self.strength)
        lay.addWidget(self.pwd_card)

        self.totp_card = FieldCard("Код 2FA")
        self.totp_card.value.setObjectName("Totp")
        self.totp_card.add_button("📋", "Копировать код", self._copy_totp)
        self.totp_bar = QProgressBar()
        self.totp_bar.setRange(0, 30)
        self.totp_bar.setTextVisible(False)
        self.totp_bar.setFixedHeight(4)
        self.totp_card.extra.addWidget(self.totp_bar)
        lay.addWidget(self.totp_card)

        self.url_card = FieldCard("Сайт")
        self.url_card.add_button("↗", "Открыть в браузере", self._open_url)
        self.url_card.add_button("📋", "Копировать", lambda: self._copy("url"))
        lay.addWidget(self.url_card)

        self.note_card = QFrame()
        self.note_card.setObjectName("Card")
        nl = QVBoxLayout(self.note_card)
        nl.setContentsMargins(14, 10, 14, 12)
        cap = QLabel("Заметка")
        cap.setObjectName("FieldLabel")
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        nl.addWidget(cap)
        nl.addWidget(self.note)
        lay.addWidget(self.note_card)

        self.history = QLabel()
        self.history.setObjectName("ItemSub")
        self.history.setWordWrap(True)
        self.history.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.history)

        self.meta = QLabel()
        self.meta.setObjectName("ItemSub")
        lay.addWidget(self.meta)
        lay.addStretch(1)

        actions = QHBoxLayout()
        edit = QPushButton("✏  Изменить")
        edit.setObjectName("Primary")
        edit.clicked.connect(lambda: self.app.edit_account(self.acc_id))
        delete = QPushButton("🗑  Удалить")
        delete.setObjectName("Danger")
        delete.clicked.connect(lambda: self.app.delete_account(self.acc_id))
        for b in (edit, delete):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(36)
        actions.addWidget(edit, 1)
        actions.addWidget(delete)
        lay.addLayout(actions)

        self.timer = QTimer(self, interval=1000, timeout=self._tick_totp)
        self.show_account(None)

    def show_account(self, acc_id, issues=None):
        if acc_id != self.acc_id:
            self.revealed = False
        self.acc_id = acc_id
        acc = self.app.vault.get(acc_id) if acc_id else None
        self.empty.setVisible(acc is None)
        self.scroll.setVisible(acc is not None)
        if acc is None:
            self.timer.stop()
            return
        self.avatar.setPixmap(avatar_pixmap(acc["service"], 56))
        self.title.setText(acc["service"])
        self.subtitle.setText(acc["login"])
        self.fav_btn.setText("★" if acc["favorite"] else "☆")
        self.fav_btn.setStyleSheet(f"font-size: 16pt; color: {'#f59e0b' if acc['favorite'] else ''};")

        problems = (issues or {}).get(acc_id, [])
        self.issues.setVisible(bool(problems))
        self.issues.setText("⚠  " + "\n⚠  ".join(problems))

        self.login_card.value.setText(acc["login"])
        self.login_card.value.setCursorPosition(0)
        self._render_password(acc)
        self.strength.set_password(acc["password"])

        self.totp_card.setVisible(bool(acc["totp"]))
        if acc["totp"]:
            self._tick_totp()
            self.timer.start()
        else:
            self.timer.stop()
        self.url_card.setVisible(bool(acc["url"]))
        self.url_card.value.setText(acc["url"])
        self.note_card.setVisible(bool(acc["note"]))
        self.note.setText(acc["note"])

        hist = acc.get("history") or []
        if hist:
            lines = [f"• {fmt_date(h['changed'])} — {'•' * 8}" for h in hist[:5]]
            self.history.setText(f"Предыдущие пароли: {len(hist)}\n" + "\n".join(lines))
        self.history.setVisible(bool(hist))
        self.meta.setText(f"Создан: {fmt_date(acc['created'])}   ·   Пароль изменён: {fmt_date(acc['password_changed'])}")

    def _render_password(self, acc):
        self.pwd_card.value.setText(acc["password"] if self.revealed else "•" * min(16, max(8, len(acc["password"]))))
        self.pwd_card.value.setCursorPosition(0)
        self.eye.setText("🙈" if self.revealed else "👁")

    def _toggle_reveal(self):
        acc = self.app.vault.get(self.acc_id)
        if acc:
            self.revealed = not self.revealed
            self._render_password(acc)

    def _toggle_fav(self):
        self.app.vault.toggle_favorite(self.acc_id)
        self.app.refresh_all()

    def _copy(self, field):
        acc = self.app.vault.get(self.acc_id)
        if acc and acc[field]:
            self.app.copy(acc[field], secret=field == "password")
            names = {"login": "Логин", "password": "Пароль", "url": "Адрес"}
            self.app.toast(f"{names[field]} скопирован" + (" — буфер скоро очистится" if field == "password" else ""))

    def _tick_totp(self):
        acc = self.app.vault.get(self.acc_id) if self.acc_id else None
        res = totp_now(acc["totp"]) if acc and acc["totp"] else None
        if not res:
            self.totp_card.value.setText("ключ неверный")
            return
        code, left = res
        self.totp_card.value.setText(f"{code[:3]} {code[3:]}")
        self.totp_bar.setValue(left)

    def _copy_totp(self):
        acc = self.app.vault.get(self.acc_id)
        res = totp_now(acc["totp"]) if acc else None
        if res:
            self.app.copy(res[0], secret=True)
            self.app.toast("Код 2FA скопирован")

    def _open_url(self):
        acc = self.app.vault.get(self.acc_id)
        if acc and acc["url"]:
            url = acc["url"] if "://" in acc["url"] else "https://" + acc["url"]
            QDesktopServices.openUrl(QUrl(url))
