@echo off
setlocal
title BMO 2.0
cd /d "%~dp0"

echo ================================================
echo    BMO 2.0 - Gestion du parc d'engins
echo ================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo  Python n'est pas installe sur cet ordinateur.
  echo.
  echo  1. Telechargez-le gratuitement sur https://www.python.org/downloads/
  echo  2. IMPORTANT : cochez la case "Add python.exe to PATH"
  echo     sur le premier ecran de l'installation.
  echo  3. Relancez ce fichier.
  echo.
  pause
  exit /b 1
)

echo  Verification des composants...
python -c "import flask, openpyxl" >nul 2>nul
if errorlevel 1 goto installer
echo  Composants deja installes : demarrage direct.
goto demarrer

:installer
echo.
echo  Premier lancement sur ce poste : installation des composants
echo  (flask, openpyxl). Cela peut prendre une a deux minutes.
echo  Si cette etape reste bloquee plus de 5 minutes, l'acces internet
echo  de votre poste est peut-etre filtre : faites une capture d'ecran.
echo.
python -m pip install --user --quiet --disable-pip-version-check flask openpyxl
if errorlevel 1 (
  echo.
  echo  Erreur pendant l'installation des composants.
  echo  Verifiez votre connexion internet, ou faites une capture d'ecran
  echo  de ce message pour l'assistance.
  echo.
  pause
  exit /b 1
)
echo  Composants installes.

:demarrer
echo.
echo  Demarrage du serveur BMO 2.0...
echo  Le dossier etant sur un partage reseau, le premier demarrage peut
echo  prendre 10 a 30 secondes. Le navigateur s'ouvrira automatiquement
echo  des que le serveur sera pret. Ne fermez pas cette fenetre !
echo.
echo  IMPORTANT : laissez cette fenetre ouverte pendant l'utilisation.
echo  Pour arreter l'application : fermez cette fenetre.
echo.
start "" /min cmd /c """%~dp0ouvrir_navigateur.bat"""
python app.py

echo.
echo  Le serveur s'est arrete. Si un message d'erreur apparait ci-dessus,
echo  faites-en une capture d'ecran pour l'assistance.
pause
