@echo off
setlocal
schtasks /Delete /TN "Yeb downloader" /F
if errorlevel 1 (
    echo Gorev bulunamadi veya silinemedi.
    pause
    exit /b 1
)
echo Otomatik baslatma kaldirildi.
pause
