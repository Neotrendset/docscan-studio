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

## 실행 방법

### 1. 로컬 실행 (macOS / Linux / Windows)
1. [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)을 설치합니다. (macOS: `brew install tesseract`, Windows: UB Mannheim 설치 프로그램, Ubuntu: `sudo apt install tesseract-ocr`)
2. 가상환경에서 의존성을 설치하고 서버를 실행합니다:
   ```bash
   python -m venv .venv
   # macOS/Linux: source .venv/bin/activate
   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app:app --host 0.0.0.0 --port 8000
   ```
3. 브라우저에서 `http://localhost:8000`으로 접속합니다.

### 2. Docker로 실행 (OS 완전 무관)
```bash
docker compose up --build
```
이후 브라우저에서 `http://localhost:8000`으로 접속합니다.

### 3. Cloudflare Tunnel로 외부 HTTPS 공개
로컬 또는 사내 서버에서 앱을 실행한 뒤, `cloudflared`로 Cloudflare HTTPS 주소로 연결할 수 있습니다:
```bash
# 빠른 임시 터널 (계정 불필요)
cloudflared tunnel --url http://127.0.0.1:8000

# 본인 Cloudflare 도메인 연결 (영구 터널)
cloudflared tunnel login
cloudflared tunnel create docscan-studio
cloudflared tunnel route dns docscan-studio docscan.yourdomain.com
cloudflared tunnel run --url http://127.0.0.1:8000 docscan-studio
```

