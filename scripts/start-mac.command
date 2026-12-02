#!/usr/bin/env bash
# DocScan Studio 실행 (macOS) — 더블클릭하면 서버가 켜지고 브라우저가 열립니다.
# 끄려면 이 터미널 창에서 Control + C 를 누르거나 창을 닫으세요.
set -euo pipefail
SELF="$0"
[ -L "$SELF" ] && SELF="$(readlink "$SELF")"
cd "$(dirname "$SELF")/.."

PORT="${PORT:-8000}"
if [ ! -x .venv/bin/python ]; then
  echo "[오류] 아직 설치되지 않았습니다. 먼저 scripts/install-mac.sh 를 실행하세요."
  read -r -p "Enter 키를 누르면 닫힙니다..." _
  exit 1
fi
for b in /opt/homebrew/bin /usr/local/bin; do
  case ":$PATH:" in *":$b:"*) ;; *) [ -d "$b" ] && PATH="$b:$PATH" ;; esac
done
export PATH

echo "DocScan Studio 실행 중 → http://127.0.0.1:$PORT  (종료: Control + C)"
( sleep 3; open "http://127.0.0.1:$PORT" ) &
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "$PORT"
