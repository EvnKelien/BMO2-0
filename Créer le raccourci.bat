@echo off
rem Cree un raccourci "BMO 2.0" sur le Bureau, avec l'icone de l'application.
rem A executer une seule fois par poste : double-cliquez, la fenetre se ferme toute seule.

if not exist "%~dp0icone BMO.ico" (
  echo.
  echo /!\ Fichier "icone BMO.ico" introuvable a cote de ce script.
  echo     Le raccourci sera cree sans icone personnalisee.
  echo.
)

powershell -NoProfile -Command ^
  "$w = New-Object -ComObject WScript.Shell;" ^
  "$bureau = [Environment]::GetFolderPath('Desktop');" ^
  "$s = $w.CreateShortcut($bureau + '\BMO 2.0.lnk');" ^
  "$s.TargetPath = '%~dp0BMO 2.0.pyw';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "if (Test-Path ('%~dp0icone BMO.ico')) { $s.IconLocation = '%~dp0icone BMO.ico,0' };" ^
  "$s.Save()"

rem Rafraichit le cache des icones de Windows pour que la nouvelle icone
rem apparaisse tout de suite (sans redemarrer l'explorateur).
ie4uinit.exe -show >nul 2>&1

echo.
echo Raccourci "BMO 2.0" cree sur le Bureau.
echo Si l'icone n'apparait pas tout de suite : clic droit sur le Bureau puis "Actualiser".
timeout /t 4 >nul
