@echo off
setlocal
rem Crea en el escritorio el acceso directo "Pasteleria 2.0" (se puede ejecutar varias veces).
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Pasteleria 2.0.lnk')); $s.TargetPath='%~dp0ABRIR_PASTELERIA.cmd'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Description='Abrir Pasteleria 2.0 (catalogo de fichas)'; $s.Save(); Write-Host ('Acceso directo creado en: ' + $d)"
pause
