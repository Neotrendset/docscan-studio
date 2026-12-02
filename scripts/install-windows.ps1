# DocScan Studio - Windows installer (Windows 10 / 11)
#
# One-line install (PowerShell):
#   powershell -ExecutionPolicy Bypass -c "irm https://docscan-studio.ldk221.workers.dev/downloads/install-windows.ps1 | iex"
# Or from a downloaded copy of the repository: double-click scripts\install-windows.bat
#
# What it does: installs Python 3.12 and Tesseract OCR with winget, downloads the app,
# creates a virtual environment (.venv), installs packages and adds a desktop shortcut.
# This file is intentionally ASCII-only so it runs on any Windows code page.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$RepoZip = if ($env:DOCSCAN_REPO_ZIP) { $env:DOCSCAN_REPO_ZIP } else { "https://github.com/Neotrendset/docscan-studio/archive/refs/heads/main.zip" }
$DefaultDir = if ($env:DOCSCAN_DIR) { $env:DOCSCAN_DIR } else { Join-Path $env:USERPROFILE "DocScanStudio" }

function Say($msg)  { Write-Host "==> $msg" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "[!] $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "[ERROR] $msg" -ForegroundColor Red; exit 1 }

function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# 1) Where is the app? Inside the repo -> use it. Otherwise download to %USERPROFILE%\DocScanStudio
$InRepo = $false
if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "..\app.py"))) {
  $AppDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
  $InRepo = $true
  Say "Installing from repository folder: $AppDir"
} else {
  $AppDir = $DefaultDir
}

# 2) winget (App Installer)
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
  Fail "winget not found. Install 'App Installer' from Microsoft Store (https://aka.ms/getwinget), then run this again."
}

function Winget-Install($id) {
  Say "Installing / checking $id ..."
  winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements | Out-Host
  # winget returns non-zero when the package is already installed; that is fine.
}

Winget-Install "Python.Python.3.12"
Winget-Install "UB-Mannheim.TesseractOCR"
Refresh-Path

# 3) Locate Python 3.12 (avoid the Microsoft Store 'python' alias)
$Py = $null
$candidates = @(
  (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
  (Join-Path $env:ProgramFiles "Python312\python.exe")
)
foreach ($c in $candidates) { if (Test-Path $c) { $Py = $c; break } }
if (-not $Py -and (Get-Command py -ErrorAction SilentlyContinue)) {
  try {
    $found = & py -3.12 -c "import sys; print(sys.executable)"
    if ($LASTEXITCODE -eq 0 -and $found) { $Py = "$found".Trim() }
  } catch { }
}
if (-not $Py) { Fail "Python 3.12 was not found. Install it from https://www.python.org/downloads/ and run this again." }
Say "Using Python: $Py"

$TessExe = Join-Path $env:ProgramFiles "Tesseract-OCR\tesseract.exe"
if (-not (Test-Path $TessExe) -and -not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
  Warn "Tesseract OCR was not found. OCR will not work until it is installed:"
  Warn "  https://github.com/UB-Mannheim/tesseract/wiki"
}

# 4) Download / update app files
if (-not $InRepo) {
  Say "Downloading DocScan Studio -> $AppDir"
  $Tmp = Join-Path $env:TEMP ("docscan-" + [guid]::NewGuid().ToString("N"))
  New-Item -ItemType Directory -Path $Tmp | Out-Null
  try {
    $Zip = Join-Path $Tmp "app.zip"
    Invoke-WebRequest -Uri $RepoZip -OutFile $Zip -UseBasicParsing
    Expand-Archive -Path $Zip -DestinationPath $Tmp -Force
    $Src = Get-ChildItem -Path $Tmp -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Path $AppDir -Force | Out-Null
    $robo = @($Src.FullName, $AppDir, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NP", "/XD", ".venv", "jobs")
    # Keep user-added language settings when updating
    if (Test-Path (Join-Path $AppDir "languages.json")) { $robo += @("/XF", "languages.json") }
    & robocopy @robo | Out-Null
    if ($LASTEXITCODE -ge 8) { Fail "Copying app files failed (robocopy code $LASTEXITCODE)." }
  } finally {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
  }
}

Set-Location $AppDir

# 5) Virtual environment + packages
Say "Creating virtual environment and installing packages (this can take a few minutes)..."
$VenvPy = Join-Path $AppDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { & $Py -m venv .venv; if ($LASTEXITCODE -ne 0) { Fail "venv creation failed." } }
& $VenvPy -m pip install --upgrade pip --quiet
& $VenvPy -m pip install -r requirements.txt --quiet
if ($LASTEXITCODE -ne 0) { Fail "Package installation failed. Check your internet connection and run this again." }

# 6) Desktop shortcut
try {
  $Desktop = [Environment]::GetFolderPath("Desktop")
  $Shell = New-Object -ComObject WScript.Shell
  $Lnk = $Shell.CreateShortcut((Join-Path $Desktop "DocScan Studio.lnk"))
  $Lnk.TargetPath = Join-Path $AppDir "scripts\start-windows.bat"
  $Lnk.WorkingDirectory = $AppDir
  $Lnk.Save()
  Say "Desktop shortcut 'DocScan Studio' created."
} catch {
  Warn "Could not create a desktop shortcut: $_"
}

Write-Host ""
Say "Done!"
Write-Host "  Start: double-click 'DocScan Studio' on the desktop"
Write-Host "         or run $AppDir\scripts\start-windows.bat"
Write-Host "  Open : http://127.0.0.1:8000"
