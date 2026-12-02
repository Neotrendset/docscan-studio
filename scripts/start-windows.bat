@echo off
REM DocScan Studio - start the app and open the browser. Close this window to stop.
cd /d "%~dp0.."
if "%PORT%"=="" set PORT=8000
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Not installed yet. Run scripts\install-windows.bat first.
  pause
  exit /b 1
)
echo DocScan Studio is running at http://127.0.0.1:%PORT%   (close this window to stop)
start "" /min cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:%PORT%"
".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port %PORT%
pause
