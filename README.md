<div align="center">

<img src="icon.ico" width="72" alt="icon"/>

# 🔐 MyAccounts

**Локальный менеджер паролей для Windows: зашифрованное хранилище, трей и виджет быстрого доступа**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/Qt-PySide6-41CD52?logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Encryption](https://img.shields.io/badge/шифрование-AES%20(Fernet)-8A2BE2)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

---

## ✨ Возможности

- 🔒 **Зашифрованное хранилище** — Fernet (AES-128-CBC + HMAC-SHA256), ключ из мастер-пароля через PBKDF2-SHA256, 600 000 итераций
- 🧠 **Без облака** — все данные хранятся только локально в `%APPDATA%\MyAccounts`
- ⌨️ **Глобальная горячая клавиша** `Ctrl + Alt + P` — мгновенно показать виджет
- 🪟 **Мини-виджет** поверх окон для быстрого копирования логинов и паролей
- 🎲 **Генератор паролей**: длина, цифры, спецсимволы
- ⏱️ **Автоблокировка** по бездействию и **автоочистка буфера обмена**
- 📥 **Импорт** аккаунтов из текстового файла с автоопределением сервиса (Google, Яндекс, Mail.ru, Microsoft, Apple, Proton…)
- ⚠️ Подсветка **устаревших паролей** (старше года)
- 🌗 Тёмная и светлая темы, сворачивание в трей, автозапуск

## 📸 Скриншоты

> _Добавьте скриншоты в папку `docs/` и раскомментируйте строку ниже._

<!-- ![Главное окно](docs/main.png) -->

## 🚀 Установка и запуск

```bash
git clone https://github.com/Proviser/accounts_manager.git
cd accounts_manager
pip install -r requirements.txt
python app_qt.py
```

Или двойной клик по `start.bat` (запуск без консоли через `pythonw`).

Флаг `--tray` запускает приложение сразу свёрнутым в трей.

## 🗂 Структура

| Файл | Назначение |
|---|---|
| `app_qt.py` | Точка входа, трей, горячая клавиша, единственный экземпляр |
| `vault.py` | Шифрование, хранилище, генератор паролей, импорт |
| `main_window_qt.py` | Главное окно со списком аккаунтов |
| `detail_pane.py` | Панель подробностей аккаунта |
| `dialogs_qt.py` | Диалоги: вход, аккаунт, генератор, настройки |
| `quick_widget.py` | Виджет быстрого доступа |
| `theme.py`, `ui_common.py`, `icon.py` | Темы, общие элементы UI, иконка |
| `old/` | Первая версия на Tkinter (архив) |

## 🛡 Безопасность

- Мастер-пароль нигде не сохраняется
- Файл `accounts.vault` исключён из репозитория через `.gitignore`
- Если забыть мастер-пароль, данные не восстановить. Это сделано специально.

## 📄 Лицензия

[MIT](LICENSE)
