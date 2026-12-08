@echo off
title GestiParc
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python n'est pas installe sur cet ordinateur.
  echo  Telechargez-le gratuitement sur https://www.python.org/downloads/
  echo  IMPORTANT : cochez la case "Add python.exe to PATH" pendant l'installation.
  echo.
  pause
  exit /b 1
)

if not exist ".venv" (
  echo  Premiere utilisation : preparation de l'application...
  python -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip --quiet
  python -m pip install -r requirements.txt --quiet
) else (
  call .venv\Scripts\activate.bat
)

start "" http://127.0.0.1:5000
python app.py
pause
