from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMenu, QPushButton, QVBoxLayout, QWidget,
)

from ui_common import avatar_pixmap
from vault import totp_now


class QuickWidget(QWidget):
    """Плавающее окно поверх всех: поиск и копирование логина, пароля и кода 2FA."""

    def __init__(self, app):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.app = app
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Мои аккаунты — виджет")
        self._drag = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        self.frame = QFrame()
        self.frame.setObjectName("QuickWidget")
        shadow = QGraphicsDropShadowEffect(self, blurRadius=28, offset=QPoint(0, 6))
        shadow.setColor(Qt.black)
        self.frame.setGraphicsEffect(shadow)
        outer.addWidget(self.frame)

        lay = QVBoxLayout(self.frame)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("🔑  Мои аккаунты")
        title.setObjectName("ItemTitle")
        header.addWidget(title)
        header.addStretch(1)
        for text, tip, slot in (("⤢", "Открыть приложение", app.show_main), ("✕", "Скрыть виджет", app.hide_widget)):
            b = QPushButton(text)
            b.setObjectName("IconButton")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            header.addWidget(b)
        lay.addLayout(header)

        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setPlaceholderText("Поиск…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(lambda: self.copy_current("password", first=True))
        lay.addWidget(self.search)

        self.list = QListWidget()
        self.list.setIconSize(QSize(28, 28))
        self.list.setFixedHeight(300)
        self.list.itemDoubleClicked.connect(lambda _: self.copy_current("password"))
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list)

        self.hint = QLabel()
        self.hint.setObjectName("ItemSub")
        self.hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.hint)
        self._reset_hint()

        self.setFixedWidth(330)
        self._place()

    # ----- позиция и перетаскивание -----
    def _place(self):
        s = self.app.settings
        screen = self.screen().availableGeometry()
        x, y = s.get("widget_x"), s.get("widget_y")
        if x is None or y is None or not screen.adjusted(-50, -50, -100, -100).contains(QPoint(x, y)):
            x, y = screen.right() - self.width() - 10, screen.top() + 60
        self.move(x, y)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 50:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.app.settings["widget_x"], self.app.settings["widget_y"] = self.x(), self.y()
            self.app.persist_settings()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            if self.search.text():
                self.search.clear()
            else:
                self.app.hide_widget()
        elif e.key() == Qt.Key_Down and self.search.hasFocus():
            self.list.setFocus()
            self.list.setCurrentRow(0)
        else:
            super().keyPressEvent(e)

    # ----- данные -----
    def refresh(self):
        q = self.search.text().lower().strip()
        accounts = [
            a for a in self.app.vault.accounts
            if not q or q in a["service"].lower() or q in a["login"].lower()
        ]
        accounts.sort(key=lambda a: (not a["favorite"], a["service"].lower(), a["login"].lower()))
        self.list.clear()
        for a in accounts:
            item = QListWidgetItem(QIcon(avatar_pixmap(a["service"], 28, a["favorite"])), f"{a['service']}\n{a['login']}")
            item.setData(Qt.UserRole, a["id"])
            item.setSizeHint(QSize(0, 46))
            item.setToolTip("Двойной клик — скопировать пароль")
            self.list.addItem(item)
        if not accounts:
            empty = QListWidgetItem("Ничего не найдено" if q else "Аккаунтов пока нет")
            empty.setFlags(Qt.NoItemFlags)
            self.list.addItem(empty)

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def _current(self, first=False):
        item = self.list.currentItem() or (self.list.item(0) if first else None)
        if item is None:
            return None
        return self.app.vault.get(item.data(Qt.UserRole))

    def copy_current(self, field, first=False):
        acc = self._current(first)
        if not acc:
            return
        if field == "totp":
            code = totp_now(acc["totp"])
            if not code:
                return
            self.app.copy(code[0], secret=True)
            self._flash(f"✓ Код 2FA скопирован · {acc['service']}")
            return
        self.app.copy(acc[field], secret=field == "password")
        what = "Пароль" if field == "password" else "Логин"
        self._flash(f"✓ {what} скопирован · {acc['service']}")

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        if not item or not item.data(Qt.UserRole):
            return
        self.list.setCurrentItem(item)
        acc = self.app.vault.get(item.data(Qt.UserRole))
        m = QMenu(self)
        m.addAction("Копировать логин", lambda: self.copy_current("login"))
        m.addAction("Копировать пароль", lambda: self.copy_current("password"))
        if acc and acc["totp"]:
            m.addAction("Копировать код 2FA", lambda: self.copy_current("totp"))
        m.addSeparator()
        m.addAction("Открыть в приложении", lambda: self.app.show_main(acc["id"] if acc else None))
        m.exec(self.list.mapToGlobal(pos))

    def _flash(self, text):
        self.hint.setText(text)
        self.hint.setStyleSheet("color: #22c55e;")
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2500, self._reset_hint)

    def _reset_hint(self):
        self.hint.setStyleSheet("")
        self.hint.setText("2×клик — пароль · ПКМ — ещё")
