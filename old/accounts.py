import base64
import getpass
import json
import os
import secrets
import string
import sys

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

VAULT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounts.vault")


def make_key(password, salt):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600_000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


def load_vault(password):
    with open(VAULT_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)
    salt = base64.b64decode(raw["salt"])
    fernet = Fernet(make_key(password, salt))
    data = json.loads(fernet.decrypt(raw["data"].encode()).decode("utf-8"))
    return data, salt


def save_vault(accounts, password, salt):
    fernet = Fernet(make_key(password, salt))
    token = fernet.encrypt(json.dumps(accounts, ensure_ascii=False).encode("utf-8"))
    tmp = VAULT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"salt": base64.b64encode(salt).decode(), "data": token.decode()}, f)
    os.replace(tmp, VAULT_FILE)


def generate_password(length=16):
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def print_list(accounts):
    if not accounts:
        print("Аккаунтов пока нет.")
        return
    for i, acc in enumerate(accounts, 1):
        print(f"{i}. {acc['service']} — {acc['login']}")


def choose(accounts):
    print_list(accounts)
    if not accounts:
        return None
    try:
        n = int(input("Номер: "))
        if 1 <= n <= len(accounts):
            return n - 1
    except ValueError:
        pass
    print("Неверный номер.")
    return None


def add(accounts):
    service = input("Сервис (сайт/приложение): ").strip()
    login = input("Логин/почта: ").strip()
    pwd = getpass.getpass("Пароль (пусто — сгенерировать): ")
    if not pwd:
        pwd = generate_password()
        print(f"Сгенерирован пароль: {pwd}")
    note = input("Заметка (необязательно): ").strip()
    accounts.append({"service": service, "login": login, "password": pwd, "note": note})
    print("Добавлено.")


def show(accounts):
    i = choose(accounts)
    if i is None:
        return
    acc = accounts[i]
    print(f"\nСервис: {acc['service']}\nЛогин:  {acc['login']}\nПароль: {acc['password']}")
    if acc.get("note"):
        print(f"Заметка: {acc['note']}")


def search(accounts):
    q = input("Что искать: ").strip().lower()
    found = [a for a in accounts if q in a["service"].lower() or q in a["login"].lower()]
    print_list(found)


def edit(accounts):
    i = choose(accounts)
    if i is None:
        return
    acc = accounts[i]
    print("Оставьте поле пустым, чтобы не менять.")
    for field, title in (("service", "Сервис"), ("login", "Логин"), ("note", "Заметка")):
        value = input(f"{title} [{acc.get(field, '')}]: ").strip()
        if value:
            acc[field] = value
    pwd = getpass.getpass("Новый пароль (пусто — не менять, 'gen' — сгенерировать): ")
    if pwd == "gen":
        pwd = generate_password()
        print(f"Сгенерирован пароль: {pwd}")
    if pwd:
        acc["password"] = pwd
    print("Сохранено.")


def delete(accounts):
    i = choose(accounts)
    if i is None:
        return
    if input(f"Удалить {accounts[i]['service']}? (да/нет): ").strip().lower() == "да":
        accounts.pop(i)
        print("Удалено.")


def main():
    if os.path.exists(VAULT_FILE):
        password = getpass.getpass("Мастер-пароль: ")
        try:
            accounts, salt = load_vault(password)
        except InvalidToken:
            print("Неверный мастер-пароль.")
            sys.exit(1)
    else:
        print("Хранилище не найдено — создаём новое.")
        password = getpass.getpass("Придумайте мастер-пароль: ")
        if not password or password != getpass.getpass("Повторите: "):
            print("Пароли не совпадают или пустые.")
            sys.exit(1)
        accounts, salt = [], os.urandom(16)
        save_vault(accounts, password, salt)

    actions = {
        "1": ("Список аккаунтов", print_list),
        "2": ("Показать аккаунт (с паролем)", show),
        "3": ("Добавить", add),
        "4": ("Изменить", edit),
        "5": ("Удалить", delete),
        "6": ("Поиск", search),
    }
    while True:
        print("\n=== Мои аккаунты ===")
        for key, (title, _) in actions.items():
            print(f"{key}. {title}")
        print("7. Сгенерировать пароль\n0. Выход")
        cmd = input("> ").strip()
        if cmd == "0":
            break
        if cmd == "7":
            print(generate_password())
        elif cmd in actions:
            actions[cmd][1](accounts)
            if cmd in ("3", "4", "5"):
                save_vault(accounts, password, salt)
        else:
            print("Нет такой команды.")


if __name__ == "__main__":
    main()
