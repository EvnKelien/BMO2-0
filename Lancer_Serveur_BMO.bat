@echo off
setlocal
title BMO 2.0 - Serveur reseau
cd /d "%~dp0"

echo ================================================================
echo    BMO 2.0 - LANCEMENT DU SERVEUR (a faire sur UN SEUL PC)
echo ================================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo  Python n'est pas installe sur ce PC.
  echo  Telechargez-le sur https://www.python.org/downloads/
  echo  en cochant la case "Add python.exe to PATH".
  echo.
  pause
  exit /b 1
)

echo  Verification des composants (rapide si deja installes)...
python -m pip install --user --quiet --disable-pip-version-check flask openpyxl
if errorlevel 1 (
  echo  Erreur pendant l'installation des composants (connexion internet ?).
  echo.
  pause
  exit /b 1
)
echo  Composants OK.
echo.

echo ================================================================
echo   ADRESSES A DONNER AUX UTILISATEURS (a ouvrir dans le
echo   navigateur de leur PC, ou via Ouvrir_BMO_Serveur.bat) :
echo.
ipconfig | findstr /i "IPv4"
echo.
echo   Format : http://ADRESSE:5000    exemple : http://10.1.2.33:5000
echo.
echo   Au premier lancement, Windows demandera l'autorisation
echo   d'acces au reseau : cliquez sur "Autoriser l'acces"
echo   (cochez les reseaux prives).
echo ================================================================
echo.

echo  Demarrage du serveur... laissez cette fenetre OUVERTE.
echo  Pour arreter l'application : fermez cette fenetre.
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
python app.py

echo.
echo  Le serveur s'est arrete. Si un message d'erreur apparait ci-dessus,
echo  faites-en une capture d'ecran pour l'assistance.
pause
