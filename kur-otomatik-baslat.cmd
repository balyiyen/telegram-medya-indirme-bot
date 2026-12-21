@echo off
setlocal
cd /d "%~dp0"

echo Windows acilisinda botu otomatik baslatma kuruluyor...
echo.

if not exist ".venv\Scripts\pythonw.exe" (
    echo HATA: .venv bulunamadi. Once baslat.cmd dosyasini calistir.
    pause
    exit /b 1
)

schtasks /Create /TN "Yeb downloader" /SC ONLOGON /RL LIMITED /F ^
 /TR "\"%CD%\.venv\Scripts\pythonw.exe\" \"%CD%\bot.py\""

if errorlevel 1 (
    echo.
    echo HATA: gorev olusturulamadi.
    pause
    exit /b 1
)

echo.
echo Tamam. Bot her oturum acilisinda kendiliginden baslar.
echo Kaldirmak icin: kaldir-otomatik-baslat.cmd
pause
