import base64
import hashlib
import hmac
import json
import math
import os
import secrets
import shutil
import string
import struct
import time
import uuid
from datetime import datetime

from cryptography.fernet import Fernet, InvalidToken  # noqa: F401  (InvalidToken re-exported)
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

APP_NAME = "MyAccounts"
APP_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
VAULT_FILE = os.path.join(APP_DIR, "accounts.vault")
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")
PENDING_IMPORT = os.path.join(APP_DIR, "import_pending.txt")

KNOWN_SERVICES = {
    "gmail.com": "Google", "googlemail.com": "Google",
    "yandex.ru": "Яндекс", "ya.ru": "Яндекс",
    "mail.ru": "Mail.ru", "bk.ru": "Mail.ru", "inbox.ru": "Mail.ru", "list.ru": "Mail.ru",
    "outlook.com": "Microsoft", "hotmail.com": "Microsoft", "live.com": "Microsoft",
    "icloud.com": "Apple", "me.com": "Apple",
    "proton.me": "Proton", "protonmail.com": "Proton",
}

DEFAULT_SETTINGS = {
    "theme": "dark",
    "widget": False,
    "widget_x": None,
    "widget_y": None,
    "autolock_min": 10,
    "clipboard_sec": 20,
    "close_to_tray": True,
    "gen_length": 18,
    "gen_symbols": True,
    "gen_digits": True,
}

OLD_PASSWORD_DAYS = 365


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def make_key(password, salt):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600_000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


# ---------- пароли ----------
def generate_password(length=18, digits=True, symbols=True, upper=True):
    pools = [string.ascii_lowercase]
    if upper:
        pools.append(string.ascii_uppercase)
    if digits:
        pools.append(string.digits)
    if symbols:
        pools.append("!@#$%^&*-_=+?")
    alphabet = "".join(pools)
    length = max(length, len(pools))
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if all(any(c in pool for c in pwd) for pool in pools):
            return pwd


def password_strength(pwd):
    """0..4 и подпись. Грубая оценка энтропии с штрафом за повторы."""
    if not pwd:
        return 0, "Нет пароля"
    pool = 0
    if any(c.islower() for c in pwd):
        pool += 26
    if any(c.isupper() for c in pwd):
        pool += 26
    if any(c.isdigit() for c in pwd):
        pool += 10
    if any(not c.isalnum() for c in pwd):
        pool += 20
    unique = len(set(pwd))
    bits = unique * math.log2(max(pool, 2)) + (len(pwd) - unique) * 1.5
    if bits < 35:
        return 0, "Очень слабый"
    if bits < 50:
        return 1, "Слабый"
    if bits < 65:
        return 2, "Средний"
    if bits < 85:
        return 3, "Надёжный"
    return 4, "Очень надёжный"


# ---------- 2FA (TOTP, RFC 6238) ----------
def clean_totp_secret(secret):
    secret = (secret or "").strip()
    if secret.lower().startswith("otpauth://"):
        from urllib.parse import parse_qs, urlparse
        secret = parse_qs(urlparse(secret).query).get("secret", [""])[0]
    return secret.replace(" ", "").replace("-", "").upper()


def totp_now(secret, period=30, digits=6):
    """Возвращает (код, секунд до смены) или None, если секрет неверный."""
    secret = clean_totp_secret(secret)
    if not secret:
        return None
    try:
        key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    except (ValueError, TypeError):
        return None
    t = time.time()
    counter = int(t // period)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits), period - int(t % period)


# ---------- аккаунты ----------
def service_from_login(login):
    if "@" not in login:
        return "Другое"
    domain = login.rsplit("@", 1)[1].lower()
    return KNOWN_SERVICES.get(domain, domain)


def normalize(acc):
    ts = now_iso()
    acc.setdefault("id", uuid.uuid4().hex)
    for key in ("service", "login", "password", "url", "note", "totp"):
        acc.setdefault(key, "")
    acc.setdefault("favorite", False)
    acc.setdefault("created", ts)
    acc.setdefault("updated", ts)
    acc.setdefault("password_changed", acc["updated"])
    acc.setdefault("history", [])
    return acc


def new_account(**fields):
    return normalize(dict(fields))


def parse_accounts(text):
    """Каждая строка: «логин пароль» (также «логин:пароль» или «логин;пароль»)."""
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            for sep in (";", ":", ","):
                if sep in line:
                    parts = line.split(sep, 1)
                    break
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            continue
        login, password = parts[0].strip(), parts[1].strip()
        items.append(new_account(service=service_from_login(login), login=login, password=password))
    return items


def read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="cp1251") as f:
            return f.read()


def wipe_file(path):
    try:
        size = os.path.getsize(path)
        with open(path, "r+b") as f:
            f.write(b"\0" * size)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass
    try:
        os.remove(path)
    except OSError:
        pass


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            settings.update(json.load(f))
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    os.makedirs(APP_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)


class Vault:
    def __init__(self, path=None):
        self.path = path or VAULT_FILE
        self.accounts = []
        self._key = None
        self._salt = None

    def exists(self):
        return os.path.exists(self.path)

    @property
    def unlocked(self):
        return self._key is not None

    def create(self, password):
        self._salt = os.urandom(16)
        self._key = make_key(password, self._salt)
        self.accounts = []
        self.save()

    def unlock(self, password):
        with open(self.path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        salt = base64.b64decode(raw["salt"])
        key = make_key(password, salt)
        data = json.loads(Fernet(key).decrypt(raw["data"].encode()).decode("utf-8"))
        self._salt, self._key = salt, key
        self.accounts = [normalize(a) for a in data]

    def check_password(self, password):
        return self.unlocked and hmac.compare_digest(make_key(password, self._salt), self._key)

    def change_password(self, new_password):
        self._salt = os.urandom(16)
        self._key = make_key(new_password, self._salt)
        self.save()

    def _encrypted_blob(self):
        token = Fernet(self._key).encrypt(json.dumps(self.accounts, ensure_ascii=False).encode("utf-8"))
        return {"salt": base64.b64encode(self._salt).decode(), "data": token.decode()}

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._encrypted_blob(), f)
        if os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
        os.replace(tmp, self.path)

    def export_backup(self, path):
        """Зашифрованная копия тем же мастер-паролем."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._encrypted_blob(), f)

    def lock(self):
        self.accounts = []
        self._key = None
        self._salt = None

    # ----- операции -----
    def get(self, acc_id):
        return next((a for a in self.accounts if a["id"] == acc_id), None)

    def upsert(self, data):
        ts = now_iso()
        acc = self.get(data.get("id")) if data.get("id") else None
        if acc is None:
            acc = new_account(**data)
            self.accounts.append(acc)
        else:
            if data.get("password") != acc["password"] and acc["password"]:
                acc["history"] = ([{"password": acc["password"], "changed": ts}] + acc["history"])[:10]
                acc["password_changed"] = ts
            protected = {"id", "history", "created", "updated", "password_changed"}
            acc.update({k: v for k, v in data.items() if k not in protected})
            acc["updated"] = ts
        self.save()
        return acc

    def delete(self, acc_id):
        self.accounts = [a for a in self.accounts if a["id"] != acc_id]
        self.save()

    def toggle_favorite(self, acc_id):
        acc = self.get(acc_id)
        if acc:
            acc["favorite"] = not acc["favorite"]
            self.save()

    def add_many(self, items):
        existing = {(a["service"].lower(), a["login"].lower()) for a in self.accounts}
        added = 0
        for item in items:
            key = (item["service"].lower(), item["login"].lower())
            if key in existing:
                continue
            self.accounts.append(normalize(item))
            existing.add(key)
            added += 1
        return added

    def services(self):
        counts = {}
        for a in self.accounts:
            counts[a["service"]] = counts.get(a["service"], 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))

    def health(self):
        """Проблемы безопасности: {id: [описания]} и сводка."""
        by_pwd = {}
        for a in self.accounts:
            if a["password"]:
                by_pwd.setdefault(a["password"], []).append(a["id"])
        issues = {}
        summary = {"reused": 0, "weak": 0, "old": 0, "no2fa": 0}
        cutoff = time.time() - OLD_PASSWORD_DAYS * 86400
        for a in self.accounts:
            problems = []
            same = len(by_pwd.get(a["password"], []))
            if same > 1:
                problems.append(f"Пароль повторяется ещё в {same - 1} акк.")
                summary["reused"] += 1
            if a["password"] and password_strength(a["password"])[0] <= 1:
                problems.append("Слабый пароль")
                summary["weak"] += 1
            try:
                if datetime.fromisoformat(a["password_changed"]).timestamp() < cutoff:
                    problems.append("Пароль не менялся больше года")
                    summary["old"] += 1
            except ValueError:
                pass
            if not a["totp"]:
                summary["no2fa"] += 1
            if problems:
                issues[a["id"]] = problems
        return issues, summary
