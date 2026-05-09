@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

cls
echo Starting hélii
echo ================
echo.

if not exist ".venv\Scripts\python.exe" (
  echo The app has not been installed yet.
  echo Please double-click install-windows.bat first.
  echo.
  pause
  exit /b 1
)

if not exist "config.json" (
  echo config.json was not found.
  echo Please double-click install-windows.bat first.
  echo.
  pause
  exit /b 1
)

for /f "usebackq delims=" %%P in (`".venv\Scripts\python.exe" -c "import json; print(json.load(open('config.json')).get('app_port', 8000))" 2^>nul`) do set "PORT=%%P"
if not defined PORT set "PORT=8000"

set "URL=http://localhost:%PORT%"

echo Make sure your Cryptomator vault is unlocked.
echo Opening %URL%
echo.
echo Leave this window open while using the journal.
echo Close this window when you are done.
echo.

start "" "%URL%"
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port %PORT%

echo.
echo hélii has stopped.
pause
