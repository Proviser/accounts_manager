from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from detail_pane import DetailPane
from ui_common import Toast, app_icon, avatar_pixmap


class AccountRow(QWidget):
    def __init__(self, acc, problems):
        super().__init__()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 7, 12, 7)
        lay.setSpacing(12)
        av = QLabel()
        av.setPixmap(avatar_pixmap(acc["service"], 38, acc["favorite"]))
        lay.addWidget(av)
        text = QVBoxLayout()
        text.setSpacing(0)
        title = QLabel(acc["service"])
        title.setObjectName("ItemTitle")
        sub = QLabel(acc["login"])
        sub.setObjectName("ItemSub")
        text.addWidget(title)
        text.addWidget(sub)
        lay.addLayout(text, 1)
        badges = []
        if acc["totp"]:
            badges.append("🛡")
        if problems:
            badges.append("⚠")
        if badges:
            b = QLabel("  ".join(badges))
            b.setToolTip("\n".join((["2FA включена"] if acc["totp"] else []) + problems))
            lay.addWidget(b)


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.filter = "all"
        self.issues = {}
        self.setWindowTitle("Мои аккаунты")
        self.setWindowIcon(app_icon())
        self.resize(1120, 680)
        self.setMinimumSize(860, 520)

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._build_sidebar())

        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(1)
        split.addWidget(self._build_list_pane())
        self.detail = DetailPane(app)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        split.setSizes([460, 440])
        h.addWidget(split, 1)

        self.toast = Toast(self)
        QShortcut(QKeySequence("Ctrl+F"), self, lambda: (self.search.setFocus(), self.search.selectAll()))
        QShortcut(QKeySequence("Ctrl+N"), self, app.add_account)
        QShortcut(QKeySequence("Ctrl+L"), self, app.lock)
        QShortcut(QKeySequence("Ctrl+G"), self, app.open_generator)
        QShortcut(QKeySequence("Ctrl+C"), self.list, lambda: self.detail._copy("password"))
        QShortcut(QKeySequence("Ctrl+B"), self.list, lambda: self.detail._copy("login"))
        QShortcut(QKeySequence("Delete"), self.list, lambda: app.delete_account(self.detail.acc_id))

    # ---------- сайдбар ----------
    def _build_sidebar(self):
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(230)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(12, 18, 12, 14)
        lay.setSpacing(2)

        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(30, 30))
        name = QLabel("Мои аккаунты")
        name.setObjectName("AppTitle")
        brand.addWidget(logo)
        brand.addWidget(name, 1)
        lay.addLayout(brand)
        lay.addSpacing(14)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_all = self._nav(lay, "all")
        self.nav_fav = self._nav(lay, "fav")
        self.nav_sec = self._nav(lay, "sec")

        sec = QLabel("СЕРВИСЫ")
        sec.setObjectName("SectionLabel")
        lay.addWidget(sec)
        self.services_box = QVBoxLayout()
        self.services_box.setSpacing(2)
        holder = QWidget()
        holder.setLayout(self.services_box)
        scroll = QScrollArea()
        scroll.setWidget(holder)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        lay.addWidget(scroll, 1)

        for text, tip, slot in (
            ("🧩  Виджет", "Ctrl + Alt + P из любой программы", lambda: self.app.set_widget(not self.app.settings["widget"])),
            ("🎲  Генератор", "Ctrl + G", self.app.open_generator),
            ("⚙  Настройки", "", self.app.open_settings),
            ("🔒  Заблокировать", "Ctrl + L", self.app.lock),
        ):
            b = QPushButton(text)
            b.setObjectName("NavButton")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            lay.addWidget(b)
        return side

    def _nav(self, layout, key, text=""):
        b = QPushButton(text)
        b.setObjectName("NavButton")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.set_filter(key))
        self.nav_group.addButton(b)
        layout.addWidget(b)
        if key == "all":
            b.setChecked(True)
        return b

    # ---------- список ----------
    def _build_list_pane(self):
        pane = QWidget()
        pane.setObjectName("ListPane")
        pane.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(18, 18, 12, 12)
        lay.setSpacing(12)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setPlaceholderText("🔍  Поиск…   (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        top.addWidget(self.search, 1)
        add = QPushButton("＋  Добавить")
        add.setObjectName("Primary")
        add.setMinimumHeight(38)
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip("Ctrl + N")
        add.clicked.connect(self.app.add_account)
        top.addWidget(add)
        lay.addLayout(top)

        self.header = QLabel()
        self.header.setObjectName("Muted")
        lay.addWidget(self.header)
        self.health_card = QLabel()
        self.health_card.setWordWrap(True)
        self.health_card.setObjectName("Card")
        self.health_card.setStyleSheet("padding: 14px; border-radius: 12px;")
        lay.addWidget(self.health_card)

        self.list = QListWidget()
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.currentItemChanged.connect(self._on_select)
        self.list.itemDoubleClicked.connect(lambda _: self.app.edit_account(self.detail.acc_id))
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list, 1)
        return pane

    def set_filter(self, key):
        self.filter = key
        {"all": self.nav_all, "fav": self.nav_fav, "sec": self.nav_sec}[key].setChecked(True)
        self.refresh()

    def refresh(self, select_id=None):
        vault = self.app.vault
        self.issues, summary = vault.health()
        accounts = vault.accounts
        favs = sum(a["favorite"] for a in accounts)
        self.nav_all.setText(f"🗂  Все аккаунты   {len(accounts)}")
        self.nav_fav.setText(f"★  Избранное   {favs}")
        self.nav_sec.setText(f"🛡  Безопасность   {'⚠ ' + str(len(self.issues)) if self.issues else '✓'}")
        self._rebuild_services(vault.services())

        q = self.search.text().lower().strip()
        f = self.filter
        shown = [
            a for a in accounts
            if (f == "all" or (f == "fav" and a["favorite"]) or (f == "sec" and a["id"] in self.issues)
                or (f.startswith("svc:") and a["service"] == f[4:]))
            and (not q or any(q in a[k].lower() for k in ("service", "login", "url", "note")))
        ]
        shown.sort(key=lambda a: (not a["favorite"], a["service"].lower(), a["login"].lower()))

        titles = {"all": "Все аккаунты", "fav": "Избранное", "sec": "Требуют внимания"}
        self.header.setText(f"{titles.get(f, f[4:])} · {len(shown)}")
        self.health_card.setVisible(f == "sec")
        if f == "sec":
            total = len(accounts) or 1
            score = round(100 * (1 - len(self.issues) / total))
            self.health_card.setText(
                f"<span style='font-size:20pt; font-weight:700'>{score}%</span>&nbsp;&nbsp;надёжность хранилища<br><br>"
                f"🔁 Повторяющиеся пароли: <b>{summary['reused']}</b><br>"
                f"🔓 Слабые пароли: <b>{summary['weak']}</b><br>"
                f"⏳ Не менялись больше года: <b>{summary['old']}</b><br>"
                f"🛡 Без 2FA в приложении: <b>{summary['no2fa']}</b>"
            )

        keep = select_id or self.detail.acc_id
        self.list.blockSignals(True)
        self.list.clear()
        current_row = -1
        for i, a in enumerate(shown):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, a["id"])
            item.setSizeHint(QSize(0, 56))
            self.list.addItem(item)
            self.list.setItemWidget(item, AccountRow(a, self.issues.get(a["id"], [])))
            if a["id"] == keep:
                current_row = i
        self.list.blockSignals(False)
        if current_row < 0 and shown and not q:
            current_row = 0
        if current_row >= 0:
            self.list.setCurrentRow(current_row)
        else:
            self.detail.show_account(None)
        if not shown:
            empty = QListWidgetItem("Ничего не найдено" if q else "Здесь пока пусто")
            empty.setFlags(Qt.NoItemFlags)
            empty.setTextAlignment(Qt.AlignCenter)
            self.list.addItem(empty)

    def _rebuild_services(self, services):
        while self.services_box.count():
            w = self.services_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        for name, count in services:
            b = QPushButton(f"  {name}   {count}")
            b.setIcon(QIcon(avatar_pixmap(name, 18)))
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(self.filter == f"svc:{name}")
            b.clicked.connect(lambda _=False, n=name: self._service_clicked(n))
            self.nav_group.addButton(b)
            self.services_box.addWidget(b)
        self.services_box.addStretch(1)

    def _service_clicked(self, name):
        self.filter = f"svc:{name}"
        self.refresh()

    def _on_select(self, current, _prev):
        acc_id = current.data(Qt.UserRole) if current else None
        self.detail.show_account(acc_id, self.issues)

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        if not item or not item.data(Qt.UserRole):
            return
        self.list.setCurrentItem(item)
        acc_id = item.data(Qt.UserRole)
        acc = self.app.vault.get(acc_id)
        m = QMenu(self)
        m.addAction("📋  Копировать логин", lambda: self.detail._copy("login"))
        m.addAction("🔑  Копировать пароль", lambda: self.detail._copy("password"))
        if acc["totp"]:
            m.addAction("🛡  Копировать код 2FA", self.detail._copy_totp)
        m.addSeparator()
        m.addAction("☆  Убрать из избранного" if acc["favorite"] else "★  В избранное", self.detail._toggle_fav)
        m.addAction("✏  Изменить", lambda: self.app.edit_account(acc_id))
        m.addAction("🗑  Удалить", lambda: self.app.delete_account(acc_id))
        m.exec(self.list.mapToGlobal(pos))

    def closeEvent(self, e):
        if self.app.settings.get("close_to_tray", True) and not self.app.quitting:
            e.ignore()
            self.app.hide_main()
        else:
            e.accept()
