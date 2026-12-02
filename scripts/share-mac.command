#!/usr/bin/env bash
# 내 Mac에서 실행 중인 DocScan Studio 를 Cloudflare 임시 HTTPS 주소로 공유합니다.
# 먼저 start-mac.command 로 앱을 켠 뒤 이 파일을 실행하세요.
# 출력되는 https://xxxx.trycloudflare.com 주소를 다른 사람에게 알려주면 됩니다.
set -euo pipefail
PORT="${PORT:-8000}"
for b in /opt/homebrew/bin /usr/local/bin; do [ -d "$b" ] && PATH="$b:$PATH"; done
export PATH

if ! command -v cloudflared >/dev/null 2>&1; then
  command -v brew >/dev/null 2>&1 || { echo "[오류] Homebrew가 필요합니다. install-mac.sh 를 먼저 실행하세요."; exit 1; }
  echo "cloudflared 를 설치합니다..."
  brew install cloudflared
fi
if ! curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null; then
  echo "[오류] http://127.0.0.1:$PORT 에서 앱이 실행 중이 아닙니다. start-mac.command 를 먼저 실행하세요."
  read -r -p "Enter 키를 누르면 닫힙니다..." _
  exit 1
fi
echo "주의: 주소를 아는 사람은 누구나 접속할 수 있습니다. 공유를 끝내려면 Control + C."
exec cloudflared tunnel --url "http://127.0.0.1:$PORT"
