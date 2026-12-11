PALETTES = {
    "dark": {
        "bg": "#0f1117", "sidebar": "#151821", "surface": "#1b1f2a", "surface2": "#242936",
        "border": "#2c3242", "text": "#e6e9f0", "muted": "#8b93a7", "accent": "#6366f1",
        "accent_hover": "#7c7ff5", "accent_soft": "#262a4d", "danger": "#ef4444", "success": "#22c55e",
        "warning": "#f59e0b", "selection": "#2a2f45",
    },
    "light": {
        "bg": "#f5f6fa", "sidebar": "#ffffff", "surface": "#ffffff", "surface2": "#eef0f5",
        "border": "#e2e5ee", "text": "#1a1d29", "muted": "#6b7285", "accent": "#5b5bd6",
        "accent_hover": "#6e6ee0", "accent_soft": "#e9e9fc", "danger": "#dc2626", "success": "#16a34a",
        "warning": "#d97706", "selection": "#e6e7fb",
    },
}

AVATAR_COLORS = [
    "#6366f1", "#ec4899", "#f59e0b", "#10b981", "#3b82f6", "#8b5cf6",
    "#ef4444", "#14b8a6", "#f97316", "#0ea5e9", "#84cc16", "#d946ef",
]

SERVICE_COLORS = {
    "google": "#4285f4", "яндекс": "#fc3f1d", "mail.ru": "#005ff9", "microsoft": "#00a4ef",
    "apple": "#555555", "vk": "#0077ff", "вконтакте": "#0077ff", "telegram": "#26a5e4",
    "github": "#6e5494", "steam": "#1b2838", "discord": "#5865f2", "proton": "#6d4aff",
}


def service_color(name):
    key = (name or "?").strip().lower()
    if key in SERVICE_COLORS:
        return SERVICE_COLORS[key]
    return AVATAR_COLORS[sum(map(ord, key)) % len(AVATAR_COLORS)]


def stylesheet(name, check_icon=""):
    p = PALETTES[name]
    check = f"image: url({check_icon});" if check_icon else ""
    return f"""
QSplitter::handle {{ background: {p['border']}; }}
QProgressBar {{ background: {p['border']}; border: none; border-radius: 2px; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 2px; }}
QCheckBox::indicator:checked {{ {check} }}
* {{ font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif; font-size: 10pt; color: {p['text']}; }}
QMainWindow, QDialog, #Root {{ background: {p['bg']}; }}
QToolTip {{ background: {p['surface2']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 4px 8px; border-radius: 6px; }}

#Sidebar {{ background: {p['sidebar']}; border-right: 1px solid {p['border']}; }}
#AppTitle {{ font-size: 13pt; font-weight: 700; }}
#SectionLabel {{ color: {p['muted']}; font-size: 8pt; font-weight: 600; letter-spacing: 1px; padding: 10px 12px 4px 12px; }}
#NavButton {{ text-align: left; padding: 8px 12px; border: none; border-radius: 8px; background: transparent; color: {p['text']}; }}
#NavButton:hover {{ background: {p['surface2']}; }}
#NavButton:checked {{ background: {p['accent_soft']}; color: {p['accent']}; font-weight: 600; }}

QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 7px 10px;
    selection-background-color: {p['accent']}; selection-color: white;
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {p['accent']}; }}
QLineEdit[readOnly="true"] {{ background: transparent; border: 1px solid transparent; padding-left: 0; }}
#SearchBox {{ padding: 9px 12px; font-size: 10.5pt; border-radius: 10px; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {p['surface']}; border: 1px solid {p['border']}; selection-background-color: {p['selection']}; outline: none; }}

QPushButton {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {p['accent']}; }}
QPushButton:pressed {{ background: {p['selection']}; }}
QPushButton:disabled {{ color: {p['muted']}; }}
#Primary {{ background: {p['accent']}; color: white; border: none; font-weight: 600; }}
#Primary:hover {{ background: {p['accent_hover']}; }}
#Danger {{ color: {p['danger']}; }}
#Danger:hover {{ border-color: {p['danger']}; }}
#IconButton {{ background: transparent; border: none; border-radius: 6px; padding: 4px; min-width: 26px; min-height: 26px; }}
#IconButton:hover {{ background: {p['surface2']}; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border-radius: 10px; margin: 1px 6px; }}
QListWidget::item:hover {{ background: {p['surface2']}; }}
QListWidget::item:selected {{ background: {p['selection']}; }}

#ListPane {{ background: {p['bg']}; }}
#DetailPane {{ background: {p['surface']}; border-left: 1px solid {p['border']}; }}
#Card {{ background: {p['surface2']}; border-radius: 12px; }}
#FieldLabel {{ color: {p['muted']}; font-size: 8.5pt; }}
#Title {{ font-size: 16pt; font-weight: 700; }}
#Subtitle {{ color: {p['muted']}; }}
#Muted {{ color: {p['muted']}; }}
#ItemTitle {{ font-weight: 600; }}
#ItemSub {{ color: {p['muted']}; font-size: 9pt; }}
#Totp {{ font-family: "Cascadia Mono", Consolas, monospace; font-size: 18pt; font-weight: 700; color: {p['accent']}; letter-spacing: 2px; }}
#Mono {{ font-family: "Cascadia Mono", Consolas, monospace; }}
#BigNumber {{ font-size: 22pt; font-weight: 700; }}
#Warning {{ color: {p['warning']}; }}
#Error {{ color: {p['danger']}; }}
#Success {{ color: {p['success']}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {p['border']}; background: {p['surface2']}; }}
QCheckBox::indicator:checked {{ background: {p['accent']}; border-color: {p['accent']}; }}
QSlider::groove:horizontal {{ height: 4px; background: {p['border']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; border: 2px solid {p['accent']}; width: 14px; height: 14px; margin: -6px 0; border-radius: 8px; }}

QMenu {{ background: {p['surface']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['selection']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 4px 8px; }}

#Toast {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 10px; padding: 10px 16px; }}
#QuickWidget {{ background: {p['surface']}; border: 1px solid {p['border']}; border-radius: 14px; }}
#QuickHeader {{ background: transparent; }}
"""
