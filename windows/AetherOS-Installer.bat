@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0aetheros-win-installer.ps1" %*
endlocal
