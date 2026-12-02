# DocScan Studio

운영체제(Windows, macOS, Linux)와 무관하게 웹 브라우저로 사용할 수 있는 **문서 수평/왜곡 자동 보정 및 다국어 OCR 웹 애플리케이션**입니다.

## 주요 기능
- **지원 입력 형식:** `PDF`, `JPG`, `JPEG`, `PNG` (다중 페이지 PDF 지원)
- **문서 자동 검토 (Inspection):** 수평 기울기(Skew) 각도, 사다리꼴/원근 왜곡, 페이지 방향, 밝기·선명도 진단
- **자동 & 수동 보정:**
  - 4점 원근 왜곡 보정 (Perspective Transform)
  - 수평 기울기 자동 보정 (Deskew) 및 수동 각도 미세조정
  - 스캔 문서 최적화 (그림자/조명 불균형 완화 + 선명화), 그레이스케일, 흑백 이진화
- **다국어 OCR (기본 5개 언어 + 확장 가능):**
  - 기본 내장: **영어 (`eng`)**, **한국어 (`kor`)**, **일본어 (`jpn`)**, **중국어 간체 (`chi_sim`)**, **중국어 번체 (`chi_tra`)**
  - 상단 **+ 언어 추가 / 관리** 버튼에서 다른 언어팩을 원클릭 다운로드하거나 `.traineddata` 파일을 직접 업로드해 추가 가능
- **결과물 다운로드:** 보정된 PDF, 페이지별 PNG / 전체 ZIP, 추출된 OCR 텍스트(.txt)

---

## 사용 방법 한눈에 보기

> **바로 사용하기:** https://docscan-studio.ldk221.workers.dev  ·  **PC 설치 안내:** https://docscan-studio.ldk221.workers.dev/install

| 방식 | 대상 | 설치 |
|---|---|---|
| **웹 버전** (Cloudflare 배포) | 누구나 | 필요 없음 — 최신 Chrome / Edge / Safari / Firefox |
| **PC 설치 버전** | 정밀 보정·대량 PDF·오프라인 사용 | Windows / macOS 설치 스크립트 1회 실행 |
| **Docker** | 서버 운영자 | Docker |

- Cloudflare 배포 방법: [DEPLOY.md](DEPLOY.md)
- PC 설치 상세 안내: [INSTALL.md](INSTALL.md) (배포 사이트의 `/install` 페이지와 같은 내용)

## 실행 방법

### 1. 웹 버전 (설치 불필요)
`web/index.html` 은 서버 없이 브라우저만으로 동작하는 버전입니다 (PDF.js · jsPDF · Tesseract.js). Cloudflare Workers에 배포하면 사용자는 주소만 열면 됩니다.

```bash
npm install
npx wrangler login
npm run deploy
```
파일을 직접 더블클릭해서 열어도 동작합니다.

### 2. PC 설치 버전 — Windows
PowerShell에서:
```powershell
powershell -ExecutionPolicy Bypass -c "irm https://docscan-studio.ldk221.workers.dev/downloads/install-windows.ps1 | iex"
```
또는 저장소를 내려받아 `scripts\install-windows.bat` 더블클릭. Python 3.12 · Tesseract OCR(winget) 설치 → 가상환경 구성 → 바탕화면 아이콘 생성까지 자동으로 진행됩니다. 실행은 바탕화면의 **DocScan Studio** (또는 `scripts\start-windows.bat`).

### 3. PC 설치 버전 — macOS
터미널에서:
```bash
bash -c "$(curl -fsSL https://docscan-studio.ldk221.workers.dev/downloads/install-mac.sh)"
```
또는 저장소에서 `bash scripts/install-mac.sh`. Homebrew · Python 3.12 · Tesseract 설치 → 가상환경 구성 → 바탕화면 아이콘 생성. 실행은 바탕화면의 **DocScan Studio** (또는 `scripts/start-mac.command`).

### 4. 수동 설치 (모든 OS)
1. [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) 설치 (macOS: `brew install tesseract`, Windows: `winget install UB-Mannheim.TesseractOCR`, Ubuntu: `sudo apt install tesseract-ocr`)
2. Python 3.10~3.12 가상환경에서:
   ```bash
   python -m venv .venv
   # macOS/Linux: source .venv/bin/activate
   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app:app --host 127.0.0.1 --port 8000
   ```
3. 브라우저에서 `http://localhost:8000` 접속

Tesseract가 PATH에 없어도 Windows 기본 설치 경로와 macOS Homebrew 경로는 자동으로 찾습니다. 다른 위치라면 환경 변수 `TESSERACT_CMD` 로 지정하세요.

### 5. Docker로 실행 (OS 완전 무관)
```bash
docker compose up --build
```
이후 브라우저에서 `http://localhost:8000`으로 접속합니다.

### 6. Cloudflare Tunnel로 PC 설치 버전 공유
앱을 켠 뒤 `scripts/share-mac.command` 또는 `scripts\share-windows.bat` 을 실행하면 `https://xxxx.trycloudflare.com` 임시 주소가 생깁니다. 고정 도메인 연결은 [DEPLOY.md](DEPLOY.md#b-cloudflare-tunnel로-python-서버-버전-공개) 참고.
