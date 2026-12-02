#!/usr/bin/env bash
# DocScan Studio — macOS 설치 스크립트 (Apple Silicon / Intel 공통)
#
# 사용법 (터미널에 붙여넣기):
#   bash -c "$(curl -fsSL https://docscan-studio.ldk221.workers.dev/downloads/install-mac.sh)"
# 또는 저장소를 받은 뒤:
#   bash scripts/install-mac.sh
#
# 하는 일: Homebrew 확인 → Python 3.12 + Tesseract OCR 설치 → 앱 내려받기
#          → 가상환경(.venv) 생성 및 패키지 설치 → 바탕화면 실행 아이콘 생성
set -euo pipefail

REPO_ZIP="${DOCSCAN_REPO_ZIP:-https://github.com/Neotrendset/docscan-studio/archive/refs/heads/main.zip}"
DEFAULT_DIR="${DOCSCAN_DIR:-$HOME/DocScanStudio}"

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[주의]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[오류]\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "이 스크립트는 macOS 전용입니다. Windows는 install-windows.bat 을 사용하세요."

# 1) 앱 위치: 저장소 안에서 실행했으면 그 폴더, 아니면 ~/DocScanStudio 로 내려받기
SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/../app.py" ]; then
  APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
  say "저장소 폴더에서 설치합니다: $APP_DIR"
else
  APP_DIR="$DEFAULT_DIR"
fi

# 2) Homebrew
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
fi
if ! command -v brew >/dev/null 2>&1; then
  say "Homebrew가 없어 설치합니다. (Mac 로그인 암호를 물어볼 수 있습니다)"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
  command -v brew >/dev/null 2>&1 || die "Homebrew 설치를 확인할 수 없습니다. https://brew.sh 안내대로 설치 후 다시 실행하세요."
fi

# 3) Python 3.12 + Tesseract
say "Python 3.12 와 Tesseract OCR 을 설치/확인합니다..."
brew install python@3.12 tesseract
PY="$(brew --prefix python@3.12)/bin/python3.12"
[ -x "$PY" ] || die "Python 3.12 를 찾을 수 없습니다: $PY"

# 4) 앱 파일 내려받기 (저장소 밖에서 실행한 경우)
if [ ! -f "$APP_DIR/app.py" ] || [ "$APP_DIR" = "$DEFAULT_DIR" ]; then
  say "DocScan Studio 를 내려받습니다 → $APP_DIR"
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  curl -fsSL "$REPO_ZIP" -o "$TMP/app.zip"
  unzip -q "$TMP/app.zip" -d "$TMP"
  SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  mkdir -p "$APP_DIR"
  EXCLUDES=(--exclude '.venv' --exclude 'jobs')
  # 사용자가 추가한 언어 설정은 업데이트 때 덮어쓰지 않음
  [ -f "$APP_DIR/languages.json" ] && EXCLUDES+=(--exclude 'languages.json')
  rsync -a "${EXCLUDES[@]}" "$SRC/" "$APP_DIR/"
fi

cd "$APP_DIR"

# 5) 가상환경 + 패키지
say "가상환경을 만들고 패키지를 설치합니다 (몇 분 걸릴 수 있습니다)..."
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip --quiet
.venv/bin/python -m pip install -r requirements.txt --quiet

chmod +x scripts/*.sh scripts/*.command 2>/dev/null || true
xattr -dr com.apple.quarantine scripts 2>/dev/null || true

# 6) 바탕화면 실행 아이콘
if [ -d "$HOME/Desktop" ]; then
  ln -sf "$APP_DIR/scripts/start-mac.command" "$HOME/Desktop/DocScan Studio.command"
  say "바탕화면에 'DocScan Studio' 실행 아이콘을 만들었습니다."
fi

echo
say "설치 완료!"
echo "  실행: 바탕화면의 'DocScan Studio' 더블클릭"
echo "        또는 터미널에서  \"$APP_DIR/scripts/start-mac.command\""
echo "  접속: http://127.0.0.1:8000"
