@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

cls
echo hélii Installer
echo =====================
echo.
echo Before continuing:
echo 1. Install Cryptomator.
echo 2. Create and unlock your hélii vault in Cryptomator.
echo 3. Keep the unlocked vault path ready, for example: X:\
echo.
pause
echo.

set "PYTHON_CMD="

py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=py -3"

if not defined PYTHON_CMD (
  py -3.11 -c "import sys" >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=py -3.11"
)

if not defined PYTHON_CMD (
  python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
  echo Python 3.11 or newer was not found.
  echo Please install Python from https://www.python.org/downloads/
  echo.
  echo During installation, check "Add python.exe to PATH" if shown.
  echo Then run this installer again.
  echo.
  pause
  exit /b 1
)

echo Using Python:
%PYTHON_CMD% --version
echo.

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
  if errorlevel 1 (
    echo Existing .venv is not usable with Python 3.11 or newer. Recreating it...
    rmdir /s /q ".venv"
  )
) else (
  if exist ".venv" (
    echo Existing .venv is not usable on Windows. Recreating it...
    rmdir /s /q ".venv"
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating the app's private Python environment...
  %PYTHON_CMD% -m venv .venv
  if errorlevel 1 goto :error
) else (
  echo Using existing .venv environment.
)

echo Installing app requirements...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo.

echo Running first-time hélii setup...
echo When asked for the vault path, paste the unlocked Cryptomator path.
echo Example Windows paths:
echo   X:\
echo   X:\helii
echo.
".venv\Scripts\python.exe" setup.py
if errorlevel 1 goto :error

echo.
echo Installation complete.
echo To start hélii later, double-click run-helii-windows.bat.
echo.
pause
exit /b 0

:error
echo.
echo Something went wrong during installation.
echo Please read the error message above.
echo.
pause
exit /b 1
