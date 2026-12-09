@echo off
rem Cree un raccourci "BMO 2.0" sur le Bureau, avec l'icone de l'application.
rem A executer une seule fois par poste : double-cliquez, la fenetre se ferme toute seule.
rem L'icone est copiee en local (Windows affiche mal les icones situees sur un partage reseau).

set "ICOSOURCE=%~dp0icone BMO.ico"
set "ICODOSSIER=%LOCALAPPDATA%\BMO 2.0"
set "ICOLOCALE=%ICODOSSIER%\icone BMO.ico"

if not exist "%ICOSOURCE%" (
  echo.
  echo /!\ Fichier "icone BMO.ico" introuvable a cote de ce script.
  echo     Le raccourci sera cree sans icone personnalisee.
  echo.
)

if exist "%ICOSOURCE%" (
  if not exist "%ICODOSSIER%" mkdir "%ICODOSSIER%"
  copy /Y "%ICOSOURCE%" "%ICOLOCALE%" >nul 2>&1
)

powershell -NoProfile -Command ^
  "$w = New-Object -ComObject WScript.Shell;" ^
  "$bureau = [Environment]::GetFolderPath('Desktop');" ^
  "$s = $w.CreateShortcut($bureau + '\BMO 2.0.lnk');" ^
  "$s.TargetPath = '%~dp0BMO 2.0.pyw';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "if (Test-Path ($env:LOCALAPPDATA + '\BMO 2.0\icone BMO.ico')) { $s.IconLocation = ($env:LOCALAPPDATA + '\BMO 2.0\icone BMO.ico,0') } elseif (Test-Path ('%~dp0icone BMO.ico')) { $s.IconLocation = '%~dp0icone BMO.ico,0' };" ^
  "$s.Save()"

rem Rafraichit le cache des icones de Windows pour que la nouvelle icone
rem apparaisse tout de suite (sans redemarrer l'explorateur).
ie4uinit.exe -show >nul 2>&1

echo.
echo Raccourci "BMO 2.0" cree sur le Bureau (icone copiee en local).
echo Si l'icone n'apparait pas tout de suite : clic droit sur le Bureau puis "Actualiser".
timeout /t 4 >nul
