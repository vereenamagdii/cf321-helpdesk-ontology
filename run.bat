@echo off
rem One-step launcher for Windows.
rem Creates a virtual environment, installs the requirements and starts the app.
setlocal
cd /d "%~dp0"

where java >nul 2>nul
if errorlevel 1 (
  echo Java is required: HermiT, the reasoner, runs on Java.
  echo Install Java 11 or newer from https://adoptium.net and run this file again.
  pause
  exit /b 1
)

if not exist .venv (
  echo Creating the virtual environment...
  python -m venv .venv
  if errorlevel 1 (
    echo Could not create the virtual environment. Install Python 3.9 or newer from https://python.org
    pause
    exit /b 1
  )
)

call .venv\Scripts\activate
echo Installing the requirements...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo.
echo Smart IT Help Desk is starting on http://127.0.0.1:5000
echo Close this window to stop it.
echo.
python app.py
pause
