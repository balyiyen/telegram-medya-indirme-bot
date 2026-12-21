@echo off
setlocal
cd /d "%~dp0"

if not exist "botapi\telegram-bot-api.exe" (
    echo HATA: botapi\telegram-bot-api.exe bulunamadi.
    echo README'deki "Yerel Bot API sunucusu" bolumune bak.
    pause
    exit /b 1
)

if not exist ".env" (
    echo HATA: .env bulunamadi.
    pause
    exit /b 1
)

for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /i "%%A"=="TELEGRAM_API_ID" set API_ID=%%B
    if /i "%%A"=="TELEGRAM_API_HASH" set API_HASH=%%B
)

if "%API_ID%"=="" (
    echo HATA: .env icinde TELEGRAM_API_ID bos.
    echo https://my.telegram.org/apps adresinden api_id ve api_hash al.
    pause
    exit /b 1
)
if "%API_HASH%"=="" (
    echo HATA: .env icinde TELEGRAM_API_HASH bos.
    pause
    exit /b 1
)

".\botapi\telegram-bot-api.exe" --local --api-id=%API_ID% --api-hash=%API_HASH% --http-port=8081 --dir="%CD%\botapi\data" --temp-dir="%CD%\botapi\temp"
