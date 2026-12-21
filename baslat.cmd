@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

if not exist ".venv\Scripts\python.exe" (
    echo Sanal ortam olusturuluyor...
    where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
    if not exist ".venv\Scripts\python.exe" (
        echo HATA: Python 3.11+ bulunamadi. https://www.python.org/downloads/
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not exist ".env" (
    echo HATA: .env bulunamadi. .env.example dosyasini .env olarak kopyalayip
    echo TELEGRAM_BOT_TOKEN satirina tokenini yaz.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" bot.py
if errorlevel 1 pause
