@echo off
REM Share the DocScan Studio running on this PC through a temporary Cloudflare HTTPS URL.
REM Start the app first (start-windows.bat), then run this file.
REM Give the printed https://xxxx.trycloudflare.com address to others.
if "%PORT%"=="" set PORT=8000
where cloudflared >nul 2>nul
if not errorlevel 1 goto have_cloudflared
echo Installing cloudflared...
winget install --id Cloudflare.cloudflared -e --silent --accept-package-agreements --accept-source-agreements
set "PATH=%PATH%;%ProgramFiles(x86)%\cloudflared;%ProgramFiles%\cloudflared"
:have_cloudflared
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:%PORT%/api/health | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
  echo [ERROR] The app is not running at http://127.0.0.1:%PORT%. Run start-windows.bat first.
  pause
  exit /b 1
)
echo NOTE: anyone with the address can use it. Press Ctrl+C to stop sharing.
cloudflared tunnel --url http://127.0.0.1:%PORT%
pause
