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

echo  Verification des composants (rapide si deja installes)...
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
echo  Composants OK.
echo.
echo  Demarrage du serveur BMO 2.0...
echo  Le navigateur va s'ouvrir automatiquement sur http://127.0.0.1:5000
echo  Si la page reste inaccessible, patientez quelques secondes puis
echo  rafraichissez la page (F5).
echo.
echo  IMPORTANT : laissez cette fenetre ouverte pendant l'utilisation.
echo  Pour arreter l'application : fermez cette fenetre.
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
python app.py

echo.
echo  Le serveur s'est arrete. Si un message d'erreur apparait ci-dessus,
echo  faites-en une capture d'ecran pour l'assistance.
pause
