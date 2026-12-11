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

- 🔑 **Коды 2FA (TOTP)** прямо в карточке аккаунта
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

<p align="center">
  <img src="docs/main_dark.png" width="820" alt="Главное окно, тёмная тема"/>
</p>

<table>
  <tr>
    <td align="center"><img src="docs/main_light.png" width="420" alt="Светлая тема"/><br/><sub>Светлая тема</sub></td>
    <td align="center"><img src="docs/widget.png" width="200" alt="Виджет быстрого доступа"/><br/><sub>Виджет · <code>Ctrl + Alt + P</code></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/generator.png" width="300" alt="Генератор паролей"/><br/><sub>Генератор паролей</sub></td>
    <td align="center"><img src="docs/login.png" width="300" alt="Вход по мастер-паролю"/><br/><sub>Вход по мастер-паролю</sub></td>
  </tr>
</table>

> На скриншотах демонстрационные данные.

## 🚀 Установка и запуск

```bash
git clone https://github.com/Proviser/accounts_manager.git
cd accounts_manager
pip install -r requirements.txt
python app_qt.py
```

Или двойной клик по `start.bat` (запуск без консоли через `pythonw`, нужен Python 3.10+ в `PATH`).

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
| `docs/` | Скриншоты для README |

## 🛡 Безопасность

- Мастер-пароль нигде не сохраняется
- Хранилище лежит в `%APPDATA%\MyAccounts\accounts.vault`, а файлы `*.vault` исключены из репозитория через `.gitignore`
- Если забыть мастер-пароль, данные не восстановить. Это сделано специально.

## 📄 Лицензия

[MIT](LICENSE)
