# Cloudflare 배포 가이드

DocScan Studio는 두 가지 방식으로 Cloudflare를 통해 서비스할 수 있습니다.

| | A. Cloudflare Workers (권장) | B. Cloudflare Tunnel |
|---|---|---|
| 무엇이 올라가나 | 브라우저 전용 버전(`web/index.html`) + PC 설치 안내 페이지 + 설치 스크립트 | 내 PC/서버에서 돌아가는 Python 서버 버전 |
| 처리 위치 | 사용자 브라우저 (서버로 파일 업로드 없음) | 서버를 켠 PC |
| 서버 비용 | 무료 플랜으로 충분 (정적 파일만 제공) | PC를 계속 켜 둬야 함 |
| 사용자 PC 설치 | 없음 (최신 브라우저만) | 없음 (접속자는 브라우저만) |

Python 서버 버전은 OpenCV·Tesseract 같은 네이티브 프로그램이 필요해 Cloudflare Workers에서 직접 실행할 수 없습니다. 그래서 A는 브라우저에서 동작하는 단일 HTML 버전을 배포하고, 정밀 처리가 필요한 사용자에게는 `/install` 페이지에서 PC 설치 버전을 안내합니다.

---

## A. Cloudflare Workers로 배포

### 배포 결과물
현재 운영 중인 주소: https://docscan-studio.ldk221.workers.dev

포크해서 새로 배포하면 아래 형태의 주소가 생깁니다.
```
https://docscan-studio.<계정>.workers.dev/            ← 브라우저 전용 앱
https://docscan-studio.<계정>.workers.dev/install     ← Windows/macOS 설치 안내
https://docscan-studio.<계정>.workers.dev/downloads/  ← 설치·실행 스크립트
```

### 준비물 (배포하는 사람 PC, Windows/macOS 공통)
- [Node.js](https://nodejs.org/) 20 이상 (LTS 권장)
  - Windows: `winget install OpenJS.NodeJS.LTS`
  - macOS: `brew install node`
- Cloudflare 계정 (무료)

### 1) 명령줄에서 배포
```bash
npm install
npx wrangler login     # 브라우저가 열리면 Cloudflare 로그인 후 허용
npm run deploy         # web/ + scripts/ → dist/ 빌드 후 배포
```
로컬 미리보기: `npm run dev` → http://localhost:8787

### 2) GitHub 연동 자동 배포 (선택)
1. Cloudflare 대시보드 → **Workers & Pages → Create → Import a repository**
2. 이 저장소 선택
3. Build command: 비워 둠 / Deploy command: `npx wrangler deploy` (기본값)
4. 이후 `main` 브랜치에 push 할 때마다 자동 배포됩니다.

### 3) 내 도메인 연결 (선택)
대시보드 → Workers & Pages → `docscan-studio` → **Settings → Domains & Routes → Add → Custom domain** 에서 `docscan.example.com` 처럼 Cloudflare에 등록된 도메인을 연결합니다.

### 설치 스크립트가 받는 앱 위치
설치 스크립트는 기본적으로 `https://github.com/Neotrendset/docscan-studio` 의 `main` 브랜치 ZIP을 내려받습니다. 저장소를 포크했다면 `scripts/install-mac.sh`, `scripts/install-windows.ps1`, `web/install.html` 의 주소를 바꾸거나, 실행 시 환경 변수 `DOCSCAN_REPO_ZIP` 으로 지정하세요.

---

## B. Cloudflare Tunnel로 Python 서버 버전 공개

### 임시 주소 (계정 불필요)
PC 설치 버전을 켠 뒤:
- Windows: `scripts\share-windows.bat`
- macOS: `scripts/share-mac.command`

또는 직접:
```bash
cloudflared tunnel --url http://127.0.0.1:8000
```

### 고정 주소 (내 도메인)
```bash
cloudflared tunnel login
cloudflared tunnel create docscan-studio
cloudflared tunnel route dns docscan-studio docscan.example.com
cloudflared tunnel run --url http://127.0.0.1:8000 docscan-studio
```
`cloudflared` 설치: Windows `winget install Cloudflare.cloudflared` / macOS `brew install cloudflared`

### 공개 전 주의사항
- 서버 버전에는 로그인 기능이 없습니다. 주소를 아는 누구나 문서를 처리하고 **언어팩을 추가(파일 쓰기)** 할 수 있습니다.
- 외부에 오래 공개한다면 [Cloudflare Zero Trust Access](https://developers.cloudflare.com/cloudflare-one/policies/access/) 로 이메일 인증을 거는 것을 권장합니다.
- 처리 결과는 `jobs/` 폴더에 계속 쌓이므로 주기적으로 비워 주세요.
