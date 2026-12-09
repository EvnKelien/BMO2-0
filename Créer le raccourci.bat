@echo off
rem Cree un raccourci "BMO 2.0" sur le Bureau, avec l'icone de l'application.
rem A executer une seule fois par poste : double-cliquez, la fenetre se ferme toute seule.
powershell -NoProfile -Command ^
  "$w = New-Object -ComObject WScript.Shell;" ^
  "$bureau = [Environment]::GetFolderPath('Desktop');" ^
  "$s = $w.CreateShortcut($bureau + '\BMO 2.0.lnk');" ^
  "$s.TargetPath = '%~dp0BMO 2.0.pyw';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.IconLocation = '%~dp0icone BMO.ico';" ^
  "$s.Save()"
echo.
echo Raccourci "BMO 2.0" cree sur le Bureau.
timeout /t 2 >nul
