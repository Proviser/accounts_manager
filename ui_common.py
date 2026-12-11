from PySide6.QtCore import QPoint, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QWidget

from theme import PALETTES, service_color
from vault import password_strength


def app_icon():
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, size, size), size * 0.24, size * 0.24)
        p.fillPath(path, QColor("#6366f1"))
        pen = QPen(QColor("white"), max(1.5, size * 0.09), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        r = size * 0.16
        cx, cy = size * 0.36, size * 0.5
        p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
        p.drawLine(int(cx + r), int(cy), int(size * 0.8), int(cy))
        p.drawLine(int(size * 0.7), int(cy), int(size * 0.7), int(cy + size * 0.13))
        p.end()
        icon.addPixmap(pm)
    return icon


def check_icon_path():
    import os
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "myaccounts_check.png")
    if not os.path.exists(path):
        pm = QPixmap(36, 36)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("white"), 4.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        path_ = QPainterPath()
        path_.moveTo(9, 19)
        path_.lineTo(15, 25)
        path_.lineTo(27, 11)
        p.drawPath(path_)
        p.end()
        pm.save(path)
    return path.replace("\\", "/")


def avatar_pixmap(name, size=36, favorite=False):
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
    p.fillPath(path, QColor(service_color(name)))
    p.setPen(QColor("white"))
    f = QFont("Segoe UI", max(7, int(size * 0.32)))
    f.setBold(True)
    p.setFont(f)
    letter = (name or "?").strip()[:1].upper() or "?"
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, letter)
    if favorite:
        s = size * 0.42
        p.setBrush(QColor("#f59e0b"))
        p.setPen(QPen(QColor("white"), 1.5))
        p.drawEllipse(QRectF(size - s + 1, -1, s, s))
        p.setPen(QColor("white"))
        f.setPointSizeF(max(5, s * 0.45))
        p.setFont(f)
        p.drawText(QRectF(size - s + 1, -1, s, s), Qt.AlignCenter, "★")
    p.end()
    return pm


class StrengthBar(QWidget):
    COLORS = ["#ef4444", "#f97316", "#eab308", "#22c55e", "#10b981"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.level = -1
        self.label = QLabel("", self)
        self.label.setObjectName("FieldLabel")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        lay.addWidget(self.label)
        self.setFixedHeight(22)

    def set_password(self, pwd):
        if not pwd:
            self.level = -1
            self.label.setText("")
        else:
            self.level, text = password_strength(pwd)
            self.label.setText(text)
            self.label.setStyleSheet(f"color: {self.COLORS[self.level]};")
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width() - self.label.sizeHint().width() - 12
        seg = (w - 12) / 4
        lit = 0 if self.level < 0 else max(1, self.level)
        for i in range(4):
            on = i < lit
            color = QColor(self.COLORS[self.level]) if on else QColor(128, 128, 128, 60)
            path = QPainterPath()
            path.addRoundedRect(QRectF(i * (seg + 4), 9, seg, 4), 2, 2)
            p.fillPath(path, color)
        p.end()


class PasswordEdit(QLineEdit):
    """Поле пароля с кнопкой «показать»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEchoMode(QLineEdit.Password)
        self.toggle = self.addAction(self._eye_icon(False), QLineEdit.TrailingPosition)
        self.toggle.setToolTip("Показать / скрыть")
        self.toggle.triggered.connect(self.flip)

    def flip(self):
        hidden = self.echoMode() == QLineEdit.Password
        self.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        self.toggle.setIcon(self._eye_icon(hidden))

    def reveal(self):
        if self.echoMode() == QLineEdit.Password:
            self.flip()

    @staticmethod
    def _eye_icon(open_):
        pm = QPixmap(40, 40)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#8b93a7"), 3))
        path = QPainterPath()
        path.moveTo(4, 20)
        path.quadTo(20, 4, 36, 20)
        path.quadTo(20, 36, 4, 20)
        p.drawPath(path)
        p.drawEllipse(QRectF(14, 14, 12, 12))
        if not open_:
            p.drawLine(8, 34, 32, 6)
        p.end()
        return QIcon(pm)


class Toast(QLabel):
    """Короткое всплывающее уведомление внизу окна."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAlignment(Qt.AlignCenter)
        self.hide()
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity", self)
        self.timer = QTimer(self, singleShot=True, timeout=self._fade)

    def show_message(self, text, ms=2200):
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        self.move(QPoint((parent.width() - self.width()) // 2, parent.height() - self.height() - 24))
        self.raise_()
        self.show()
        self.anim.stop()
        self.effect.setOpacity(1.0)
        self.timer.start(ms)

    def _fade(self):
        self.anim.setDuration(350)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.finished.connect(self.hide)
        self.anim.start()


def palette(theme):
    return PALETTES[theme]
