# DocScan Studio PC 설치 안내 (Windows / macOS)

> 설치 없이 쓰려면 [https://docscan-studio.ldk221.workers.dev](https://docscan-studio.ldk221.workers.dev) 를 브라우저(Chrome · Edge · Safari · Firefox 최신 버전)로 열기만 하면 됩니다.
> 아래는 더 정밀한 보정과 오프라인 사용을 위한 **PC 설치 버전** 안내입니다. 배포 사이트의 `/install` 페이지에도 같은 내용이 있습니다.

## 설치되는 것

| 항목 | Windows | macOS |
|---|---|---|
| 패키지 관리자 | winget (Windows 10 1809+ / 11 기본 포함) | Homebrew (없으면 자동 설치) |
| Python | 3.12 | 3.12 |
| OCR 엔진 | Tesseract OCR (UB Mannheim) | Tesseract OCR |
| 앱 위치 | `C:\Users\사용자이름\DocScanStudio` | `~/DocScanStudio` |
| 필요 공간 | 약 1.5GB | 약 2GB |

설치할 때만 인터넷이 필요하고, 이후 문서 처리·OCR은 오프라인으로 동작합니다.

## Windows

### 방법 A — 명령 한 줄 (추천)
1. 시작 메뉴에서 **PowerShell** 실행 (관리자 권한 불필요)
2. 붙여넣고 Enter:
   ```powershell
   powershell -ExecutionPolicy Bypass -c "irm https://docscan-studio.ldk221.workers.dev/downloads/install-windows.ps1 | iex"
   ```
3. "이 앱이 디바이스를 변경하도록 허용하시겠어요?" → **예**
4. `Done!` 이 나오면 완료. 바탕화면에 **DocScan Studio** 아이콘이 생깁니다.

### 방법 B — 파일로 설치
1. [앱 ZIP](https://github.com/Neotrendset/docscan-studio/archive/refs/heads/main.zip) 내려받아 압축 풀기
2. `scripts\install-windows.bat` 더블클릭
3. "Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행**

### 실행 / 종료
- 바탕화면 **DocScan Studio** 더블클릭 → 몇 초 뒤 브라우저가 `http://127.0.0.1:8000` 으로 열림
- 끝낼 때는 검은 창 닫기

## macOS (Apple Silicon · Intel)

### 방법 A — 명령 한 줄 (추천)
1. Spotlight(⌘ + Space)에서 **터미널** 실행
2. 붙여넣고 Return:
   ```bash
   bash -c "$(curl -fsSL https://docscan-studio.ldk221.workers.dev/downloads/install-mac.sh)"
   ```
3. Homebrew를 처음 설치하면 Mac 로그인 암호를 묻습니다 (입력이 화면에 안 보이는 것이 정상). 개발자 도구 설치 창이 뜨면 **설치**.
4. `설치 완료!` 가 나오면 완료. 바탕화면에 **DocScan Studio** 아이콘이 생깁니다.

### 방법 B — 파일로 설치
1. [앱 ZIP](https://github.com/Neotrendset/docscan-studio/archive/refs/heads/main.zip) 내려받아 압축 풀기
2. 터미널에서 `bash scripts/install-mac.sh` 실행 (압축 푼 폴더에서)

### 실행 / 종료
- 바탕화면 **DocScan Studio** 더블클릭 → 터미널 창이 열리고 브라우저가 `http://127.0.0.1:8000` 으로 열림
- 끝낼 때는 터미널에서 **Control + C** 또는 창 닫기
- "확인되지 않은 개발자" 경고가 나오면 **Control + 클릭 → 열기** 로 한 번 실행

## 다른 사람과 공유 (Cloudflare Tunnel)
앱을 켠 상태에서:
- Windows: `scripts\share-windows.bat`
- macOS: `scripts/share-mac.command`

`https://xxxx.trycloudflare.com` 주소가 출력되면 그 주소를 알려주면 됩니다. Cloudflare 계정은 필요 없고 `cloudflared` 는 자동 설치됩니다. 주소를 아는 누구나 접속할 수 있으니 필요할 때만 켜세요.

## 문제 해결

| 증상 | 해결 |
|---|---|
| OCR 결과가 비거나 `tesseract is not installed` | 설치 명령 다시 실행. 직접 설치했다면 기본 경로에 설치하거나 `TESSERACT_CMD` 환경 변수에 실행 파일 경로 지정 |
| `winget` 을 찾을 수 없음 (Windows) | Microsoft Store에서 [App Installer](https://aka.ms/getwinget) 설치/업데이트 |
| 8000번 포트 사용 중 | 해당 프로그램 종료 또는 `PORT` 환경 변수를 다른 값(예: 8080)으로 지정 |
| 업데이트 | 설치 명령(방법 A) 다시 실행 — 추가한 언어팩·언어 설정은 유지 |
| 삭제 | `DocScanStudio` 폴더와 바탕화면 아이콘 삭제 (Python·Tesseract는 Windows 설정→앱 / `brew uninstall tesseract python@3.12`) |
