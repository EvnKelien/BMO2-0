@echo off
rem ================================================================
rem  Attend que le serveur BMO 2.0 reponde, puis ouvre le navigateur.
rem  (lance automatiquement par Lancer_BMO_2.0.bat - ne pas ouvrir
rem   directement)
rem ================================================================
set "URL=http://127.0.0.1:5000"
set /a ESSAIS=0

:attente
timeout /t 2 /nobreak >nul
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri '%URL%' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 (
  start "" %URL%
  exit /b 0
)
set /a ESSAIS+=1
if %ESSAIS% lss 45 goto attente

echo.
echo  Le serveur BMO 2.0 n'a pas repondu apres 90 secondes.
echo  Regardez la fenetre noire de l'application : si un message
echo  d'erreur y apparait, faites-en une capture d'ecran.
echo.
pause
