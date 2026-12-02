@echo off
REM DocScan Studio - Windows installer launcher. Double-click this file.
REM Runs install-windows.ps1 without changing the system PowerShell policy.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1"
echo.
pause
