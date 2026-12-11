@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw app_qt.py & exit /b)
where pyw >nul 2>nul && (start "" pyw app_qt.py & exit /b)
start "" python app_qt.py
