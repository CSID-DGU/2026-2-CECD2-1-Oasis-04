# Senior Voice · 어르신 목소리 기반 대중교통 길찾기 키오스크

**동국대학교 2026학년도 2학기 종합설계2 01분반** · 오아시스(Oasis) 04조 · 산학협력 ㈜넥스브이

[서비스 화면](#서비스-화면) · [팀 구성](#팀-구성) · [시스템 구성](#시스템-구성) · [평가 결과](#음성-인식-평가-결과) · [실행 방법](#1-화면-시연) · [데이터 준비](#저장소에-없는-데이터와-모델)

## 프로젝트 소개

> “명동 어떻게 가요?”

스마트폰에서 출발지와 목적지를 입력하고 여러 경로를 비교하기 어려운 어르신을 위해, 버스 정류장과 지하철역에서 **목적지만 말하면 길을 안내하는 키오스크**를 만들었습니다.

키오스크가 설치된 곳을 출발지로 삼습니다. 시연에서는 “명동”이라고 말하면 명동역, 명동성당 등 후보를 보여 줍니다. 목적지를 고르면 걷는 거리와 환승 부담을 고려해 서울 대중교통 경로를 최대 3개까지 안내합니다.

## 서비스 화면

| ① 출발지 확인 | ② 목적지 말하기 |
| :---: | :---: |
| ![종로3가역 키오스크에서 말하기 또는 손으로 고르기 선택](design/after/IDLE.png) | ![마이크 입력에 따라 음량이 표시되는 듣는 중 화면](design/after/LISTENING.png) |
| **③ 경로 비교와 환승 안내** | **④ QR 코드로 휴대폰에서 다시 보기** |
| ![종로3가역에서 충무로역을 거쳐 명동역으로 가는 경로와 대안 비교](design/after/ROUTE_GUIDE.png) | ![선택한 경로를 휴대폰으로 보내는 QR 코드 예시](design/after/QR_HANDOFF.png) |

[시연 모드](#1-화면-시연)에서 `1`을 누르고 오른쪽 방향키로 진행하면 종로3가역에서 명동역으로 가는 과정을 볼 수 있습니다. 위 QR은 시연용 예시입니다.

### 주요 기능

- **음성·터치 입력** — 고령자 음성으로 미세 조정한 Whisper가 목적지를 인식합니다. 두 번 알아듣지 못하면 손으로 고르는 화면으로 전환합니다. 처음부터 터치로 선택할 수도 있습니다.
- **역·정류장 이름 보정** — “설릉역”처럼 들린 말을 서울 교통 데이터의 발음, 별칭, 위치와 대조합니다. 보정으로 목적지가 바뀌거나 후보를 구분하기 어려우면 사용자가 확인한 뒤 경로를 찾습니다.
- **경로 비교** — 한 구간에서 300m를 넘게 걸으면 초과 거리에 더 큰 가중치를 둡니다. 경로 점수에는 환승 1회당 10분을 더하고, 버스와 지하철 사이를 갈아탈 때는 3분을 더 반영합니다. [경로 점수 계산과 근거](docs/route-ranking.md)
- **큰 글씨와 음성 안내** — 어디서 타고, 갈아타고, 내리는지 순서대로 표시하고 한국어 음성으로 읽어 줍니다. 선택한 경로는 QR 코드로 열어 조회 후 24시간 동안 다시 확인할 수 있습니다.

## 팀 구성

| 이름 | 담당 | 주요 업무 |
| --- | --- | --- |
| 이창민 | 팀장 · 프론트엔드 | 키오스크 화면 설계와 구현, 어르신을 위한 사용자 인터페이스 |
| 방선우 | AI · 음성 처리 | Whisper 미세 조정, 교통 고유명사 보정, 음성 안내 |
| 박영하 | 백엔드 | FastAPI 경로 서버, 카카오맵 API 연동, 대중교통 경로 조회 |
| 페이자오넴 | 문서 · 발표 | 계획서와 보고서 작성, 발표 자료 준비 |

## 시스템 구성

```mermaid
flowchart LR
    K["키오스크 화면<br/>React · Vite"] -->|"음성 · 현재 위치"| S["음성 인식 서버<br/>FastAPI · 8001"]
    S --> M["Whisper + LoRA<br/>한국어 음성 인식"]
    S --> B["서울 교통 지식베이스<br/>SQLite · FAISS"]
    K -->|"출발지 · 목적지 좌표"| R["경로 서버<br/>FastAPI · 8000"]
    R --> P["카카오맵 · ODsay<br/>대중교통 경로 조회"]
    R --> Q["QR 안내 페이지<br/>SQLite · 24시간"]
```

### 음성에서 경로까지

1. **음성 인식** — `POST /api/v1/stt`가 녹음을 16 kHz 모노로 변환합니다. Whisper가 받아쓴 문장에서 장소 이름으로 보이는 부분을 찾습니다.
2. **이름 보정과 목적지 확인** — 자모·발음 유사도, 문장 임베딩, 출발지와의 거리로 후보를 찾습니다. 후보 이름을 Whisper에 제시해 다시 인식한 뒤 `POST /api/v1/resolve`가 목적지 후보와 확인 질문을 반환합니다.
3. **경로 조회와 공유** — 화면이 확정한 좌표로 `GET /routes/transit`을 호출합니다. 경로 서버가 카카오맵에서 경로를 찾고, 조회가 실패하면 설정에 따라 ODsay를 사용합니다. 화면은 선택한 경로의 `landing_url`을 QR 코드로 표시합니다.

### 기술 스택과 저장소 구조

| 영역 | 주요 기술 | 코드 |
| --- | --- | --- |
| 키오스크 | React 19, Vite, JavaScript, Web Speech API, QR Code | [frontend/](frontend/README.md) |
| 음성 인식과 학습 | Python 3.11, PyTorch, Transformers, Whisper large-v3-turbo, PEFT·LoRA | [stt/](stt) · [전처리 도구](scripts) |
| 교통 지식베이스 | SQLite, RapidFuzz, Sentence Transformers, FAISS | [kb/](kb) |
| API 서버 | FastAPI, Uvicorn, 카카오맵, ODsay | [음성 API](stt/api.py) · [경로 API](server/app.py) |
| 테스트와 자동화 | pytest, Ruff, Vitest, ESLint, GitHub Actions | [tests/](tests) · [CI](.github/workflows/ci.yml) |

[키오스크 상태 전이도](docs/kiosk-workflow.md) · [화면 디자인 가이드](docs/design-guidelines.md) · [프론트엔드 개발 문서](frontend/README.md)

## 음성 인식 평가 결과

AI Hub 음성 **55,324개(약 85.1시간)**로 Whisper large-v3-turbo를 LoRA 방식으로 미세 조정했습니다. 학습에 쓰지 않은 교통 발화 6,885개에서 글자 오류율은 **3.85%에서 0.62%로**, 문장 전체가 일치한 비율은 **70.7%에서 93.9%로** 개선됐습니다.

| 시험 데이터 | 발화 수 | 기본 Whisper CER | LoRA 적용 후 CER |
| --- | ---: | ---: | ---: |
| 교통 | 6,885 | 3.85% | **0.62%** |
| 방언 | 1,688 | 22.50% | **9.73%** |
| 숫자·소음 명령·노인 대화·주소 | 1,183 | 7.69% | **1.81%** |
| 소음 대화 | 327 | 5.55% | **3.83%** |

글자 오류율(CER)은 구두점과 공백을 제거한 전사를 기준으로 계산하며 낮을수록 좋습니다. 위 수치는 [팀의 음성 인식 실험 기록](https://github.com/CSID-DGU/2026-2-CECD2-1-Oasis-04/commit/43063ffa83365e853cfe5b37cd36392c5ba23434)입니다. 목적지 선택 정확도와 최종 길찾기 성공률은 별도 지표입니다.

## 저장소에 없는 데이터와 모델

**화면 시연에는 Node.js와 npm만 필요합니다.** 팀이 학습한 LoRA 어댑터와 AI Hub 음성은 저장소에 포함하지 않았습니다. 실제 마이크는 기본 Whisper와 저장소의 샘플 CSV로 시험할 수 있습니다. 음성 모델을 직접 학습하거나 성능을 평가하려면 4~6절을 참고하세요.

| 목적 | 별도로 준비할 항목 | 방법 |
| --- | --- | --- |
| 발표용 시연 | 별도 데이터나 키 없음 | [1. 화면 시연](#1-화면-시연) |
| 마이크로 목적지 찾기 | 기본 Whisper 최초 다운로드, 샘플 KB 생성 | [2. 실제 서버 연동](#2-실제-서버-연동) |
| 서울 대중교통 길찾기 | 서울 교통 원본과 검색 색인, 길찾기 API 키 | [3. 서울 교통 데이터 구축](#3-서울-교통-데이터-구축) |
| 음성 학습 목록 생성 | 직접 신청해 받은 AI Hub 원천 음성·라벨·대본 | [4. 교통 음성](#4-교통-음성-전처리) · [5. 추가 음성](#5-추가-음성-데이터) |
| 모델 학습과 평가 | 16 kHz WAV와 학습·검증·시험 목록 | [6. 학습과 평가](#6-학습과-평가) |
| 코드 검사와 문제 해결 | 단위 테스트는 모델이나 외부 API 키 없이 실행 가능 | [7. 테스트와 문제 해결](#7-테스트와-문제-해결) |

## 1. 화면 시연

[CI](.github/workflows/ci.yml)와 같은 Node.js 24와 npm을 권장합니다. 처음 받는 경우 아래 명령을 실행합니다. 이미 저장소가 있다면 그 폴더에서 `cd frontend`부터 시작하세요.

```bash
git clone https://github.com/CSID-DGU/2026-2-CECD2-1-Oasis-04.git
cd 2026-2-CECD2-1-Oasis-04
cd frontend
npm ci
npm run dev:demo
```

브라우저에서 [localhost:5173](http://localhost:5173)을 엽니다. 포트가 사용 중이면 터미널에 표시된 주소를 따르세요. 화면을 한 번 누른 뒤 **숫자 `1`을 누르고 오른쪽 방향키를 반복해서 누르면** “명동” 입력, 명동역 확인, 경로 선택, QR 표시까지 진행됩니다. 왼쪽 방향키는 이전 화면, `Home`은 해당 흐름의 시작으로 돌아갑니다.

| `frontend/`에서 실행 | 사용하는 데이터와 조작법 |
| --- | --- |
| `npm run dev:demo` | 설치 후 서버·마이크·API 키 없이 동작합니다. `1` 기본 안내, `2` 다시 말하기, `3` 경로 없음, `4` 손으로 고르기, `5` 음성 사용 불가를 시연합니다. QR도 예시입니다. |
| `npm run dev` | 연습용 데이터로 개발합니다. `Ctrl+Shift+D`로 개발자 패널을 열고 듣는 중에 `명동`, `서울역`, `웅얼` 등을 입력해 봅니다. |
| `npm run dev:real` | 음성 인식 서버와 경로 서버를 연결합니다. 브라우저에 저장된 연동 설정에 따라 동작이 달라집니다. |

실행 중인 터미널에서 `Ctrl+C`로 종료합니다. Windows PowerShell에서 npm 스크립트 실행이 차단되면 `npm.cmd ci`, `npm.cmd run dev:demo`를 사용하세요.

## 2. 실제 서버 연동

아래부터는 **Ubuntu 또는 WSL2 Ubuntu의 Bash**를 기준으로 합니다. 각 터미널은 `README.md`가 있는 저장소 루트에서 시작합니다. 1절에 이어 같은 창을 쓰면 `cd ..`로 돌아오세요. Windows에서 WSL로 옮겼다면 WSL에서도 Node.js와 npm을 준비하고 `frontend/`에서 `npm ci`를 다시 실행하세요.

### 2.1 Python 환경 준비

Python 3.11 환경을 만들고 두 서버의 패키지를 함께 설치합니다. [uv](https://docs.astral.sh/uv/getting-started/installation/)가 설치되어 있어야 합니다.

```bash
sudo apt update
sudo apt install -y ffmpeg libsndfile1 curl
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r requirements.txt -r server/requirements.txt pyyaml python-dotenv
python -c "import torch; print('CUDA available', torch.cuda.is_available())"
ffmpeg -version
```

- 새 터미널에서는 `source .venv/bin/activate`만 다시 실행합니다. [scripts/setup_env.sh](scripts/setup_env.sh)를 이미 사용했다면 가상환경이 `~/senior-voice/.venv`에 있습니다. 그 환경을 활성화하고 위 `uv pip install`을 실행해 경로 서버 패키지와 `openpyxl` 등을 보충하세요.
- 최초 실행 시 기본 음성 모델 `openai/whisper-large-v3-turbo`를 내려받습니다. CUDA를 사용할 수 있으면 GPU에서, 그 외에는 CPU에서 추론합니다. CPU에서는 응답이 늦을 수 있습니다.
- **음성 인식**은 녹음을 문자로 변환하는 STT(Speech-to-Text)입니다. **교통 지식베이스(KB)**는 역·정류장 이름, 별칭, 발음과 좌표를 저장해 인식 결과를 보정하고 목적지를 찾는 데 씁니다.

### 2.2 샘플 교통 데이터로 첫 실행 준비

[저장소에 들어 있는 CSV 3개](tests/fixtures)로 작은 KB를 만듭니다. 서울 전체 데이터가 있다면 [3절](#3-서울-교통-데이터-구축)에서 구축한 뒤 2.3절로 가세요.

```bash
python kb/build_kb.py \
  --bus tests/fixtures/bus_stops_sample.csv \
  --bus-seoul tests/fixtures/seoul_bus_stops_sample.csv \
  --subway tests/fixtures/subway_stations_sample.csv \
  --regions 서울 --no-embedding --out "$HOME/data/kb_sample"

sed 's|~/data/kb_seoul|~/data/kb_sample|' stt/config.yaml > "$HOME/data/kb_sample/config.yaml"
python kb/demo_search.py --kb "$HOME/data/kb_sample" --no-embedding 설릉역 종노삼가
```

`pois: 17`(버스 9개, 지하철 8개)이 출력되고 `설릉역`에 선릉역, `종노삼가`에 종로3가가 후보로 나오면 성공입니다. `--no-embedding`은 임베딩 모델 다운로드를 생략합니다. 이 샘플에는 서울역·명동역이 없으므로 실제 입력 시험에는 **선릉역**을 쓰세요.

### 2.3 경로 서버 설정

```bash
# 이미 작성한 .env는 유지합니다.
test -f .env || cp .env.example .env
```

루트 [설정 예시](.env.example)를 복사한 `.env`에 필요한 값만 입력합니다. 경로 서버는 프로세스 환경변수를 읽으므로 아래 실행 명령에 `--env-file .env`를 넣습니다. 변경 후 서버를 재시작하세요.

| 변수 | 용도 |
| --- | --- |
| `KAKAO_REST_API_KEY` | 기본 길찾기에 사용합니다. [카카오디벨로퍼스](https://developers.kakao.com/console/app) 앱의 REST API 키를 넣고 [카카오맵 사용 설정](https://developers.kakao.com/docs/ko/kakaomap/common)을 켭니다. |
| `ODSAY_API_KEY` | 선택 사항입니다. [ODsay LAB](https://lab.odsay.com/)에서 서버용 키를 받아 등록하면 카카오맵 요청 실패 시 백업으로 사용합니다. |
| `ROUTE_PUBLIC_BASE_URL` | 휴대폰에서 접속할 수 있는 경로 서버의 기본 주소입니다. 예를 들어 `https://kiosk.example.org`로 설정하면 그 주소의 `/routes/qr` 요청이 경로 서버로 전달돼야 합니다. |
| `ROUTE_LANDING_DB` | QR 안내를 보관하는 SQLite 파일 경로입니다. 기본값은 `server/route_landings.sqlite3`입니다. |

키가 없어도 서버 상태, 장소 검색, 음성 인식과 목적지 확인까지 점검할 수 있습니다. 실제 경로 조회에는 사용 가능한 길찾기 키가 필요합니다. **키를 `frontend/.env.*`나 `VITE_*` 변수에 넣지 마세요.**

### 2.4 터미널 세 개에서 실행

| 순서 | 서비스 | 기본 주소 | 준비 상태 |
| --- | --- | --- | --- |
| A | 경로 서버 | [localhost:8000](http://127.0.0.1:8000/health) | 장소 목록을 읽고 `status`가 `ok`로 표시됨 |
| B | 음성 인식 서버 | [localhost:8001](http://127.0.0.1:8001/api/v1/health) | 음성 모델과 교통 KB가 모두 로드됨 |
| C | 키오스크 | [localhost:5173](http://localhost:5173) | 서버 연동 설정에서 연결 상태 확인 |

**터미널 A · 경로 서버** — [server/app.py](server/app.py)가 장소 검색, 길찾기, 경로 순위와 QR 안내를 담당합니다.

```bash
source .venv/bin/activate
python -m uvicorn app:app --app-dir server --host 127.0.0.1 --port 8000 --env-file .env
```

**터미널 B · 음성 인식 서버** — [stt/api.py](stt/api.py)가 현재 위치, 음성 인식, 목적지 검색과 확인 질문을 담당합니다.

```bash
source .venv/bin/activate
STT_CONFIG="$HOME/data/kb_sample/config.yaml" STT_ADAPTER=none \
  python -m uvicorn stt.api:app --host 127.0.0.1 --port 8001
```

- **서울 전체 KB**를 쓰려면 위 명령에서 `STT_CONFIG=...`를 빼세요. 기본값은 [stt/config.yaml](stt/config.yaml)의 `rag.kb_dir`인 `~/data/kb_seoul`입니다.
- `STT_ADAPTER=none`은 기본 Whisper를 지정합니다. 직접 학습한 어댑터는 [6절](#6-학습과-평가)에서 연결합니다. `STT_DOCS=1`을 함께 지정하면 개발용 [STT API 문서](http://127.0.0.1:8001/docs)를 볼 수 있습니다.

**터미널 C · 상태 확인과 화면 실행** — 두 서버의 시작 로그에 `Application startup complete`가 나온 뒤 진행합니다.

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/routes/status
curl -fsS http://127.0.0.1:8001/api/v1/health
curl -fsS http://127.0.0.1:8001/api/v1/resolve \
  -H 'Content-Type: application/json' \
  -d '{"text":"선릉역","kiosk_id":"KIOSK_JONGNO_01","input_mode":"TOUCH"}'

cd frontend
# 1절에서 설치하지 않았다면 여기서 npm ci를 먼저 실행합니다.
npm run dev:real
```

| 확인할 곳 | 정상 동작 |
| --- | --- |
| `:8000/health` · `:8000/routes/status` | `{"status":"ok"}`가 나오고 등록한 제공자의 `configured`가 `true`입니다. 이 값은 키 등록 여부만 나타냅니다. |
| `:8001/api/v1/health` | `data.stt.loaded`와 `data.knowledge_base.loaded`가 `true`입니다. `data.stt.engine`, `data.knowledge_base.poi_count`, `data.audio.ffmpeg`, `data.warnings`도 확인합니다. |
| `POST /api/v1/resolve` | `success`가 `true`이고 `data.destination_candidates`에 선릉역이 보입니다. HTTP 200이어도 응답 본문의 `success`가 `false`일 수 있습니다. |

1. [서버 연동 설정](http://localhost:5173/#settings)에서 **서버 연동 → 켜기**를 선택하고 저장합니다. 기본값인 **자동**은 페이지를 열 때 한 번만 STT 서버를 확인합니다. 2.5초 안에 응답이 없으면 연습용 데이터로 전환되므로 모델 로딩 후 새로고침하세요.
2. 브라우저에서 마이크 사용을 허용합니다. 위치 권한이 없으면 기본 키오스크 `KIOSK_JONGNO_01`의 종로3가역 좌표를 사용합니다. 설정의 **위치** 탭에서 출발지를 직접 고를 수도 있습니다.
3. **말하기**를 누르고 “선릉역 가는 길 알려 주세요”라고 말합니다. 목적지를 확인한 뒤 경로를 고르고 **휴대폰으로 보내기**를 누릅니다. 실제 QR 링크는 경로 조회 시점부터 24시간 유효합니다. 휴대폰에서 `localhost`는 휴대폰 자신을 가리키므로 외부에서 접근 가능한 주소를 설정해야 합니다.

[개발 서버](frontend/vite.config.js)는 `/api` 요청을 8001번, `/routes` 요청을 8000번으로 전달합니다. 서버 위치가 다르면 `frontend/`에서 `STT_SERVER_URL=http://127.0.0.1:8001 ROUTE_SERVER_URL=http://127.0.0.1:8000 npm run dev:real`처럼 지정합니다. 배포용 `npm run build:real` 결과는 `frontend/dist/`에 생깁니다. STT 서버가 이 화면을 제공할 수 있으나 Vite의 프록시는 빌드에 포함되지 않습니다. 배포 시에는 같은 도메인의 `/routes`가 경로 서버로 가도록 별도 프록시를 구성하세요.

## 3. 서울 교통 데이터 구축

[server/data](server/data)의 마스터 CSV는 경로 서버의 장소 검색 등에 쓰입니다. STT 서버가 읽는 `transit.db`와 검색 색인은 아래 공공데이터로 별도 생성합니다. **음성 학습 데이터 없이도 구축할 수 있습니다.**

### 3.1 원본 준비

`mkdir -p "$HOME/data/public"`으로 폴더를 만들고 아래 파일을 받습니다. 표의 파일명은 명령을 그대로 실행할 수 있도록 정한 로컬 이름입니다. XLSX는 첫 시트의 첫 번째 비어 있지 않은 행을 헤더로 읽습니다. CSV는 UTF-8 또는 CP949를 사용할 수 있습니다.

| 출처와 받을 자료 | `~/data/public/` 아래 파일명 | 확인할 열 |
| --- | --- | --- |
| [국토교통부 전국 버스정류장 위치정보](https://www.data.go.kr/data/15067528/fileData.do) | `bus.csv` | 정류장번호, 정류장명, 위도, 경도, 도시명 또는 관리도시명 |
| [서울시 버스정류소 위치정보](https://data.seoul.go.kr/dataList/OA-15067/A/1/datasetView.do) | `seoul_stops.xlsx` | NODE_ID, ARS_ID, 정류소명, X좌표, Y좌표, 정류소타입 |
| [전국도시철도역사정보표준데이터](https://www.data.go.kr/data/15013205/standard.do) | `subway.xlsx` | 역번호, 역사명, 노선명, 역위도, 역경도, 역사도로명주소, 운영기관명 |
| [서울시 버스 노선 정보 조회](https://data.seoul.go.kr/dataList/OA-1095/L/1/datasetView.do)의 **서울시버스노선별정류소정보** 파일 | `routes.xlsx` (선택) | ROUTE_ID, 노선명, 순번, NODE_ID, ARS_ID, 정류소명, X좌표, Y좌표 |

### 3.2 색인 생성과 확인

처음에는 빈 출력 폴더를 사용하세요. [빌더](kb/build_kb.py)는 기존 `transit.db`를 교체하며, 이전에 만든 임베딩이나 선택 파일은 남을 수 있습니다. 기존 KB를 유지하려면 새 경로를 `--out`과 설정의 `rag.kb_dir`에 함께 지정합니다.

```bash
source .venv/bin/activate
P="$HOME/data/public"
python kb/build_kb.py \
  --bus "$P/bus.csv" --bus-seoul "$P/seoul_stops.xlsx" \
  --subway "$P/subway.xlsx" --bus-routes "$P/routes.xlsx" \
  --regions 서울 --out "$HOME/data/kb_seoul"

python kb/demo_search.py --kb "$HOME/data/kb_seoul" \
  --kiosk-x 126.9918 --kiosk-y 37.5704 선릉역 종로삼가 청량리
```

- `routes.xlsx`가 없으면 `--bus-routes "$P/routes.xlsx"`를 빼세요. 정류장 검색은 가능하며 앞·다음 정류장과 버스 번호 정보가 생략됩니다.
- 전국 자료와 서울 자료에서 이름이 같고 100m 이내인 정류장은 서울 자료를 우선합니다. 같은 자료 안의 상·하행 정류장은 각각 유지합니다. [통칭과 옛 이름](kb/data/extra_aliases.csv)도 반영합니다.
- 기본 설정은 `jhgan/ko-sroberta-multitask`로 임베딩을 생성합니다. 자모·발음·거리 검색만 시험할 때는 빌드와 검색 양쪽에 `--no-embedding`을 추가합니다.
- `meta.json`의 `by_type`, `regions`, `stop_routes`와 콘솔의 열 매핑을 확인합니다. 팀의 2026년 원본에서는 **버스 정류장 11,846개와 지하철역 407개**, 총 12,253개가 나왔습니다. 원본의 기준일과 노선별 역 집계에 따라 달라질 수 있습니다.
- `transit.db`, `terms.jsonl`, `meta.json`은 함께 보관합니다. 임베딩을 만들었다면 `terms.faiss`와 `terms_uniq.json`도 같은 빌드 결과를 사용합니다. `national_names.json`, `national_stations.json`은 서울 밖 지명 판별에, `station_lines.json`과 `stop_routes.json`은 인접 역·정류장 안내에 쓰입니다.

생성이 끝나면 [2.4절](#24-터미널-세-개에서-실행)의 터미널 B에서 `STT_CONFIG` 지정을 빼고 서버를 다시 시작합니다. `/api/v1/health`의 `poi_count`가 여전히 17이라면 샘플 설정을 읽고 있는지 확인하세요.

## 4. 교통 음성 전처리

**여기부터는 모델을 직접 학습하거나 평가할 때만 필요합니다.** 원본 음성, 대본, 전사 라벨, 선별 목록, 변환한 WAV, 학습 가중치는 Git에 포함하지 않습니다. 각자 데이터 제공처에서 이용 조건을 확인하고 승인받은 범위에서 사용하세요.

| 단계 | 입력 | 생성되는 파일 |
| --- | --- | --- |
| 4.1 자료 준비 | AI Hub 94의 정형 대본, 키오스크·AI로봇 라벨과 원천 음성 | `~/data/aihub94/original/` 아래 병합한 ZIP |
| 4.2 발화 선별 | 대본 엑셀과 JSON 라벨 | `subway_training.tsv`, `subway_validation.tsv`, `bus_training.tsv`, `bus_validation.tsv` |
| 4.3 추출과 변환 | 선별 목록과 원천 ZIP | `subway_16k/`와 `bus_16k/`의 WAV, `manifests/`의 분할 목록 |
| 4.4 검증 | `manifests/stats.json` | 분할별 건수와 시간, 화자 중복 및 누락 수 확인 |

### 4.1 AI Hub에서 받을 파일

한국지능정보사회진흥원(NIA) AI Hub의 [명령어 음성(노인남여) · 94](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=94)에서 이용 신청 후 **정형 대본, 라벨링 데이터, 원천 음성**을 받습니다. 지하철은 `3.키오스크`, 버스·정류장 관련 문장은 `2.AI로봇`에 들어 있습니다.

| 구분 | Training | Validation |
| --- | --- | --- |
| 공통 대본 | `명령어_노년(정형)_대본.zip` 1개 (`43599`) | 같은 대본 사용 |
| 키오스크 라벨 | `43717` | `43664` |
| AI로봇 라벨 | `43716` | `43663` |
| 키오스크 원천 음성 | 원천 1~6 (`43645`~`43650`) | 원천 1 (`43669`) |
| AI로봇 원천 음성 | 원천 1~7 (`43638`~`43644`) | 원천 1~2 (`43667`, `43668`) |

숫자는 팀이 사용한 파일 목록의 `filekey`입니다. 다운로드 전 현재 목록에서 **이름·대상 분할·용량**을 대조하세요. 대본과 라벨을 먼저 받고 원천 음성은 한 묶음씩 추가할 수 있습니다. 다운로드 중 TAR, 분할 조각, 병합한 ZIP이 함께 존재할 수 있으므로 여유 공간을 확인하세요.

<details>
<summary><strong>4.1 다운로드 명령과 파일 선택 방법</strong></summary>

[AI Hub의 aihubshell 안내](https://aihub.or.kr/devsport/apishell/list.do?currMenu=403)에 따라 도구를 설치하고 API 키를 발급받았다면 다음처럼 선택 다운로드합니다. 키는 입력할 때 화면에 표시되지 않습니다.

```bash
D="$HOME/data/aihub94"
mkdir -p "$D/original"
(
  cd "$D/original" || exit 1
  aihubshell -mode l -datasetkey 94
  read -rsp 'AI Hub API key> ' AIHUB_APIKEY
  echo
  aihubshell -mode d -datasetkey 94 -filekey 43599,43717,43664,43716,43663 \
    -aihubapikey "$AIHUB_APIKEY"
)
```

위 다운로드 예시는 **대본과 라벨만** 받습니다. 같은 폴더에서 `-filekey` 뒤를 선택한 원천 음성 번호로 바꿔 반복합니다. 4.3절의 명령을 그대로 실행하려면 키오스크와 AI로봇 각각에 대해 학습용과 검증용 원천 ZIP을 최소 한 개씩 받으세요. `-filekey`를 생략하면 데이터셋 전체를 요청하므로 주의하세요.

</details>

### 4.2 대본과 라벨을 연결해 교통 발화 선별

병합이 끝난 ZIP은 압축을 풀지 않고 `~/data/aihub94/original/` 아래에 둡니다. 아래 코드는 하위 폴더까지 검색합니다. 원래 파일명의 `키오스크`, `AI로봇`, `training`, `validation` 구분을 유지하세요. 이후 명령은 다시 저장소 루트에서 실행합니다.

<details>
<summary><strong>4.2 대본 변환, 라벨 색인, 교통 발화 선별 명령</strong></summary>

```bash
source .venv/bin/activate
D="$HOME/data/aihub94"
(
  set -eu
  shopt -s globstar nullglob
  src="$D/original"
  scripts_zip=("$src"/**/*정형*대본*.zip)
  [ "${#scripts_zip[@]}" -eq 1 ] || { echo "정형 대본 ZIP을 하나만 두세요."; exit 1; }
  python scripts/xlsx_dump.py "${scripts_zip[0]}" 키오스크 "$D/kiosk_script.tsv" 0
  python scripts/xlsx_dump.py "${scripts_zip[0]}" 로봇 "$D/robot_script.tsv" 0

  for split in training validation; do
    for kind in kiosk robot; do
      label=키오스크
      if [ "$kind" = robot ]; then label=AI로봇; fi
      zips=("$src"/**/*"$label"*라벨링*"$split".zip)
      [ "${#zips[@]}" -eq 1 ] || { echo "$label $split 라벨 ZIP 개수를 확인하세요."; exit 1; }
      python scripts/tally_prefix.py "${zips[0]}" "$D/${kind}_${split}_index.tsv"
    done

    python scripts/select_utterances.py \
      --script "$D/kiosk_script.tsv" --index "$D/kiosk_${split}_index.tsv" \
      --script-base 21000 --domains 지하철 --out "$D/subway_${split}.tsv"

    python scripts/select_utterances.py \
      --script "$D/robot_script.tsv" --index "$D/robot_${split}_index.tsv" \
      --script-base 15000 --intents '시내 버스,시외 버스,버스 정류장 검색,택시,공항 전철,지하철역 검색' \
      --keywords '버스,정류장' --out "$D/bus_${split}.tsv"
  done
)
```

</details>

1. `xlsx_dump.py`는 대본 ZIP에서 종류별 엑셀 파일을 골라 TSV로 변환합니다. 파일을 못 찾으면 `python scripts/inspect_zip.py 경로/대본.zip`으로 내부 이름을 확인합니다.
2. `tally_prefix.py`는 JSON 라벨에서 WAV 이름, 대본 번호, 길이, 화자와 전사 문장을 추출합니다. 출력의 `bad`는 읽지 못한 JSON 개수입니다.
3. `select_utterances.py`는 라벨의 대본 번호에서 키오스크 **21000**, AI로봇 **15000**을 빼서 엑셀의 문장 번호와 연결합니다. AI로봇은 의도 또는 키워드 중 하나라도 일치하면 포함합니다. `unknown script no`가 많으면 대본 종류와 기준값을 먼저 확인하세요.

### 4.3 선택한 WAV 추출과 16 kHz 변환

<details>
<summary><strong>4.3 WAV 추출, 리샘플링, 학습 목록 생성 명령</strong></summary>

```bash
D="$HOME/data/aihub94"
(
  set -eu
  shopt -s globstar nullglob
  for group in subway bus; do
    label=키오스크
    if [ "$group" = bus ]; then label=AI로봇; fi
    for split in training validation; do
      list="$D/${group}_${split}.tsv"
      wav="$D/${group}_wav/$split"
      archives=("$D/original"/**/*"$label"*원천*"$split".zip)
      [ "${#archives[@]}" -gt 0 ] || { echo "$label $split 원천 ZIP이 없습니다."; exit 1; }
      for zip in "${archives[@]}"; do
        python scripts/extract_from_zip.py "$zip" "$list" "$wav"
      done
      python stt/resample.py --src "$wav" --dst "$D/${group}_16k/$split" --workers 4
    done
  done
  python stt/build_manifest.py --config stt/config.yaml
  cat "$D/manifests/stats.json"
)
```

</details>

- `extract_from_zip.py`는 목록의 첫 열과 ZIP 안의 WAV 파일명을 대조합니다. 추출 명령 끝에 `--list-only`를 붙이면 일치 개수와 예상 용량만 확인할 수 있습니다. 한 ZIP의 `.zip.part*` 조각이 들어 있는 비압축 TAR은 같은 인자 순서로 `scripts/extract_from_tar.py`를 사용합니다.
- `resample.py`는 채널을 평균 내고 16 kHz, 모노, PCM 16비트 WAV로 저장합니다. 새 묶음을 추가한 뒤 같은 명령을 반복하면 기존 변환 파일은 건너뜁니다. `error`가 0인지 확인하세요.
- 한 종류만 실험할 때는 해당 종류에 필요한 명령만 실행하고, `stt/config.yaml`을 저장소 밖에 복사해 `data.sources`에 준비한 항목만 남기세요. `build_manifest.py`는 **TSV가 없으면 중단**하고, TSV에 있지만 **WAV가 없는 행은 제외**합니다. 경로를 바꿨다면 `data.root`와 `data.manifest_dir`도 수정하고 전처리·학습·평가에 같은 `--config`를 넘기세요.

### 4.4 학습·검증·시험 목록 확인

[build_manifest.py](stt/build_manifest.py)는 전사의 유니코드와 공백을 정리한 뒤 빈 문장, 0.3~30초 범위를 벗어난 음성, 같은 파일명의 중복을 제외합니다. 원본 Training과 Validation에 같은 화자가 등장할 수 있어 화자 ID를 해시한 버킷으로 다시 나눕니다. 버킷 0~7은 학습, 8은 검증, 9는 시험입니다. 실제 발화 수의 비율은 화자별 녹음량에 따라 달라집니다.

| `~/data/aihub94/manifests/` | 용도 | 팀의 교통 데이터 집계 |
| --- | --- | --- |
| `train.jsonl` | 학습 | 30,199개 · 33.66시간 |
| `dev.jsonl` | 모델 선택과 검증 | 3,571개 · 4.21시간 |
| `test.jsonl` | 최종 비교 | 6,885개 · 7.64시간 |
| `stats.json` | 제외 사유, 분할별 시간과 화자 수, 화자 중복 | `speaker_overlap` 세 값 모두 0 |

JSONL은 한 줄에 한 발화의 `audio` 경로, `text` 정답, `speaker`, `duration`, `split` 등을 담습니다. 원천 ZIP의 일부만 받으면 `missing_wav`가 생깁니다. 세 분할이 비어 있지 않은지, 빠진 파일 수가 의도한 범위인지 확인하세요. 다른 컴퓨터로 옮기면 `audio`의 절대 경로도 맞춰야 합니다. 교통 데이터만 학습하려면 바로 [6절](#6-학습과-평가)로 이동하세요.

### 4.5 일반 단어를 장소로 오인하는 경우

선택적으로 학습 문장에서 자주 쓰인 일반 단어를 모아 `common_words.json`을 만들 수 있습니다. 시험 문장은 포함하지 않습니다. 현재 KB 빌더는 쉼표로 구분한 CSV를 읽으므로 위에서 만든 TSV를 그대로 넘기지 않고 학습 목록의 `text` 열만 CSV로 저장합니다.

<details>
<summary><strong>4.5 일반 단어 사전 만들기</strong></summary>

```bash
python - <<'PY'
import csv, json
from pathlib import Path

root = Path.home() / "data/aihub94"
with (root / "manifests/train.jsonl").open(encoding="utf-8") as src, \
     (root / "train_text.csv").open("w", encoding="utf-8", newline="") as dst:
    writer = csv.writer(dst)
    writer.writerow(["text"])
    for line in src:
        writer.writerow([json.loads(line)["text"]])
PY
```

[3.2절](#32-색인-생성과-확인)의 빌드 명령에 `--common-words-from "$HOME/data/aihub94/train_text.csv"`를 추가하고 새 출력 폴더를 지정합니다. `meta.json`의 `common_words`로 수록 단어 수를 확인한 뒤 STT 설정의 `rag.kb_dir`도 바꿉니다. 전사에서 만든 CSV와 사전 모두 로컬에 보관합니다.

</details>

## 5. 추가 음성 데이터

팀은 교통 발화에 방언, 숫자, 소음 속 발화와 일상 대화 등을 추가해 **학습 55,324개, 검증 5,452개**로 최종 목록을 구성했습니다. 기존 어댑터와 발화별 최종 선별 목록은 저장소에 포함되지 않습니다. 현재 스크립트의 기본값, 원천 ZIP 범위, 소음 필터용 모델에 따라 다시 만든 목록과 성능이 달라질 수 있습니다.

### 5.1 데이터별 준비 방법

`~/data/` 아래 표의 폴더에 원본 ZIP 이름을 유지해 저장합니다. 방언·보조 데이터는 Validation 묶음에서 발화를 골라 자체 분할합니다. 소음 대화는 Training 묶음을 사용합니다.

| AI Hub 출처 | 원본 폴더와 필요한 ZIP | 처리 방식 | 팀 학습량 |
| --- | --- | --- | --- |
| [강원·경상 71517](https://www.aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=120&dataSetSn=71517&topMenu=) · [충청·전라·제주 71558](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=115&dataSetSn=71558&topMenu=100) | `aihub_dialect/` 아래 지역별 `VL_*따라말하기*.zip`, `VS_*따라말하기*.zip` | 1인 발화의 `transcription.dialect`를 정답으로 사용합니다. 주석이 있는 발화와 16 kHz가 아닌 음성을 제외합니다. | 27.2시간 |
| [숫자가 포함된 패턴 발화 484](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=484) | `aihub_extra/number484/`의 `VS_4.교통정보` 텍스트·음성 ZIP | PCM을 WAV로 변환하고 읽는 형태의 정답을 연결합니다. 화자 정보 대신 녹음 ID로 나눕니다. | 4.0시간 |
| [명령어 인식을 위한 소음 환경 71405](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=&currMenu=115&dataSetSn=71405&topMenu=100) | `aihub_extra/noisecmd71405/`의 `VL_01`, `VS_01` 기차역 원거리·근거리 쌍 | 소음이 섞인 `-N.wav`만 사용합니다. | 4.0시간 |
| [자유대화 음성(노인남여) 107](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=107) | `aihub_extra/elder107/`의 `4.AI스피커` 라벨·음성 `VALIDATION` ZIP | 간투어 표시는 걷어 내고 실제 말한 부분을 남깁니다. | 4.0시간 |
| [주소 음성 71556](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=realm&currMenu=115&dataSetSn=71556&topMenu=100) | `aihub_extra/address71556/`의 `VL_01`, `VS_01` 서울특별시 쌍 | 두 사람의 짧은 대화를 순서대로 이어 한 문장으로 만듭니다. | 4.0시간 |
| [소음 환경 음성인식 568](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=511&dataSetSn=568&topMenu=100) | `aihub_extra/noise568/`의 `TL.zip`, 기차역대합실·버스터미널대합실·지하철안 `TS*.zip` | 2~20초 발화를 골라 경계 앞뒤 0.8초에서 조용한 지점을 찾아 자릅니다. | 8.1시간 |

```bash
source .venv/bin/activate
python stt/build_dialect_manifest.py
python stt/build_extra_manifest.py --sources number,noisecmd,elder,address
python stt/build_noise_manifest.py
```

방언은 지역별 `--train-hours` 기본값이 5시간입니다. 보조 자료는 확보한 종류만 `--sources number,elder`처럼 지정할 수 있습니다. 각 스크립트는 아래 폴더에 WAV와 `manifests/`를 만들며, 결과가 비어 있으면 ZIP의 이름과 라벨·음성 쌍부터 확인하세요.

| 출력 폴더 | 학습 목록 | 통계 파일 |
| --- | --- | --- |
| `~/data/aihub_dialect16k/manifests/` | `train_dialect.jsonl` | `stats_dialect.json` |
| `~/data/aihub_extra16k/manifests/` | `train_extra.jsonl` | `stats_extra.json` |
| `~/data/aihub_noise16k/manifests/` | `train_noise.jsonl` | `stats_noise.json` |

### 5.2 소음 대화 품질 검사와 목록 병합

위 세 종류를 모두 준비한 경우의 예시입니다. [소음 처리 코드](stt/build_noise_manifest.py)의 기준에 따라 학습·검증용 소음 대화만 먼저 받아쓰고, 잘못 잘렸거나 말이 겹쳤을 가능성이 있는 **발화별 글자 오류율(CER) 0.5 초과** 항목을 제외합니다. 시험용 음성에는 이 필터를 적용하지 않습니다.

<details>
<summary><strong>5.2 첫 단계 · 소음 대화의 발화별 오류율 계산</strong></summary>

```bash
N="$HOME/data/aihub_noise16k/manifests"
for split in train dev; do
  python stt/eval_baseline.py --model openai/whisper-large-v3-turbo \
    --split "$N/${split}_noise.jsonl" --tag "noise_$split" \
    --out-root "$HOME/data/noise_check"
done
```

</details>

학습 코드는 `data.manifest_dir` 아래의 `train.jsonl`과 `dev.jsonl`을 읽습니다. 다음 예시는 각 출처에서 **같은 분할끼리** 모으고 시험 목록을 출처별로 분리해 둡니다. 기존 `aihub94/manifests`는 그대로 유지합니다. 다시 만들려면 `mixed`를 새 폴더명으로 바꾸세요.

<details>
<summary><strong>5.2 두 번째 단계 · 학습·검증 목록 병합과 시험 목록 분리</strong></summary>

```bash
python - <<'PY'
import csv, json, yaml
from pathlib import Path

root = Path.home() / "data"
out = root / "mixed"
out.mkdir(exist_ok=False)
cfg = yaml.safe_load(Path("stt/config.yaml").read_text(encoding="utf-8"))
cfg["data"]["manifest_dir"] = str(out)
sources = [("aihub94", ""), ("aihub_dialect16k", "_dialect"),
           ("aihub_extra16k", "_extra"), ("aihub_noise16k", "_noise")]
seen = {}
for split in ("train", "dev", "test"):
    for folder, suffix in sources:
        src = root / folder / "manifests" / f"{split}{suffix}.jsonl"
        rows = [json.loads(s) for s in src.read_text(encoding="utf-8").splitlines() if s]
        if suffix == "_noise" and split != "test":
            pred = root / "noise_check" / f"noise_{split}" / "predictions.tsv"
            with pred.open(encoding="utf-8") as f:
                scores = {r["wav"]: float(r["cer"]) for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
            assert len(scores) == len(rows), "소음 평가 결과와 원본 개수를 확인하세요."
            rows = [r for r in rows if scores[Path(r["audio"]).name] <= 0.5]
        assert rows, f"빈 목록 {src}"
        name = src.name if split == "test" else f"{split}.jsonl"
        with (out / name).open("a", encoding="utf-8") as f:
            for row in rows:
                assert row["split"] == split
                assert seen.setdefault((folder, row["speaker"]), split) == split, "분할 간 화자 중복"
                assert Path(row["audio"]).is_file(), "WAV 경로를 확인하세요."
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(name, folder, len(rows))
(out / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
PY
```

</details>

이제 `~/data/mixed/test.jsonl`은 교통 시험용이고 `test_dialect.jsonl`, `test_extra.jsonl`, `test_noise.jsonl`은 각각의 추가 평가용입니다. 병합한 설정은 `~/data/mixed/config.yaml`입니다. 이 파일로 `build_manifest.py`를 다시 실행하면 병합 목록이 교통 목록으로 덮어써지므로 학습·평가에만 사용하세요.

## 6. 학습과 평가

### 6.1 LoRA 학습

저장소 루트에서 가상환경을 활성화합니다. 같은 GPU에서 STT 서버를 실행 중이라면 학습 전에 서버를 종료해 메모리를 확보하세요.

```bash
source .venv/bin/activate
CFG=stt/config.yaml
# 5절에서 병합했다면 아래 줄의 주석을 해제합니다.
# CFG="$HOME/data/mixed/config.yaml"

python stt/train_lora.py --config "$CFG" --smoke
```

`--smoke`는 학습 최대 300개, 검증 최대 50개로 1회 학습해 `~/senior-voice/runs/smoke/`에 저장합니다. 작은 실험이 끝나면 같은 터미널에서 전체 학습을 시작합니다.

```bash
python stt/train_lora.py --config "$CFG"
```

- [학습 코드](stt/train_lora.py)는 Whisper의 `q_proj`와 `v_proj`에 LoRA를 적용합니다. 기본값은 `r=32`, `alpha=64`, `dropout=0.05`, 학습률 `1e-4`, 3 epoch입니다.
- 기본 설정은 GPU당 배치 4, 기울기 누적 8입니다. 팀의 RTX A6000 실험은 배치 16, 누적 2로 두 경우 모두 GPU 한 장에서 실효 배치가 32입니다. 메모리가 부족하면 `train.per_device_batch_size`와 `train.eval_batch_size`를 낮추세요.
- `train.output_dir` 기본값은 `~/senior-voice/runs/lora-v1`입니다. 완료 후 `train_summary.json`과 `adapter/` 아래 `adapter_config.json`, 가중치 파일을 확인하세요. 새 실험은 `--output-dir`로 구분합니다.

### 6.2 같은 시험 목록으로 비교

```bash
MODEL=openai/whisper-large-v3-turbo
ADAPTER="$HOME/senior-voice/runs/lora-v1/adapter"
python stt/eval_baseline.py --config "$CFG" --split test --model "$MODEL" --tag traffic-base
python stt/eval_baseline.py --config "$CFG" --split test --model "$MODEL" \
  --adapter "$ADAPTER" --tag traffic-lora
```

기본 출력은 `~/senior-voice/runs/eval/<tag>/metrics.json`과 `predictions.tsv`입니다. `cer_nospace`는 구두점과 공백을 제거한 글자 오류율로 낮을수록 좋습니다. `sentence_acc`는 문장 전체가 일치한 비율이고 `rtf`는 처리 시간을 음성 길이로 나눈 값입니다. `--max-samples 50`을 붙여 먼저 일부만 평가할 수 있습니다.

팀의 [음성 인식 평가 결과](#음성-인식-평가-결과)와 비교할 때는 시험 분할과 정규화 기준을 맞추세요. 추가 자료는 `--split test_dialect`처럼 파일명에서 `.jsonl`을 뺀 값을 지정하고 결과 태그도 바꾸세요.

### 6.3 교통 고유명사 보정과 서버 연결

서울 KB를 만든 상태에서 [RAG 보정](stt/rag_correct.py)을 평가하면 장소 후보로 다시 인식하기 전후의 CER와 고유명사 정확도를 비교할 수 있습니다.

```bash
python stt/rag_correct.py --config "$CFG" --split test \
  --adapter "$ADAPTER" --max-samples 200
```

학습 결과를 적용하려면 [2.4절](#24-터미널-세-개에서-실행)의 터미널 B 명령을 아래처럼 바꿉니다. 기본 서울 KB를 사용합니다.

```bash
source .venv/bin/activate
STT_ADAPTER="$HOME/senior-voice/runs/lora-v1/adapter" \
  python -m uvicorn stt.api:app --host 127.0.0.1 --port 8001
```

`GET /api/v1/health`에서 **`data.stt.engine`이 `finetuned`**인지 확인합니다. `STT_ADAPTER`를 생략하면 서버는 `models.adapter`의 `~/senior-voice/adapters/senior-voice-lora`를 찾습니다. 이 경로는 기본 학습 출력 경로와 다릅니다. `adapter_config.json`을 찾지 못하면 기본 모델(`base`)로 시작하며 경고가 표시됩니다.

서버를 켠 뒤 다른 터미널에서 아래 명령을 실행하면 [저장소의 평가 문장](kb/data/destination_cases_holdout.csv)으로 목적지 후보 1순위와 상위 3개 적중률을 확인합니다. 이 검사는 `/resolve`에 텍스트를 보내므로 음성 파일이나 길찾기 키가 필요하지 않습니다.

```bash
source .venv/bin/activate
python stt/eval_destinations.py --cases kb/data/destination_cases_holdout.csv \
  --out "$HOME/senior-voice/runs/eval/destinations.json"
```

## 7. 테스트와 문제 해결

### 7.1 모델과 외부 키 없이 코드 검사

Python 테스트는 [CI 설정](.github/workflows/ci.yml)처럼 가벼운 패키지만 설치해도 됩니다. `.venv`가 없으면 2.1절의 `uv venv --python 3.11 .venv`부터 실행하세요.

```bash
source .venv/bin/activate
uv pip install -r requirements-dev.txt -r server/requirements.txt rapidfuzz jamo pyyaml httpx
ruff check kb stt server scripts tests
python -m pytest -q tests

cd frontend
npm ci
npm run lint
npm test -- --run
npm run build
npm run build:real
```

두 빌드 모두 `frontend/dist/`를 사용합니다. 마지막 명령이 실제 연동용 빌드를 남깁니다.

### 7.2 API를 따로 점검할 때

| 서버 | 요청 | 확인할 값 |
| --- | --- | --- |
| 음성 | `POST /api/v1/location` | 키오스크 출발지와 현재 위치 정보 |
| 음성 | `GET /api/v1/pois` | 터치로 고를 수 있는 주변 지하철역 목록 |
| 음성 | `POST /api/v1/stt` | 보정 전후의 전사와 보정 적용 여부 |
| 음성 | `POST /api/v1/resolve` | 목적지 후보와 사용자 확인 필요 여부 |
| 경로 | `GET /places/search` | 이름이 유사한 지하철역과 버스 정류장 |
| 경로 | `GET /routes/transit` | 어르신 맞춤 점수 순으로 정렬한 경로와 QR 안내 주소 |
| 경로 | `GET /routes/qr?route_id=…` | 선택한 경로의 모바일 안내 페이지 |

```bash
# 경로 서버의 내장 장소 검색
curl -fsSG http://127.0.0.1:8000/places/search --data-urlencode 'q=서울역'

# 직접 준비한 WAV 파일로 음성 인식 시험
curl -fsS http://127.0.0.1:8001/api/v1/stt \
  -F "audio=@$HOME/data/demo.wav;type=audio/wav" -F 'kiosk_id=KIOSK_JONGNO_01'

# 종로3가역에서 선릉역까지 실제 조회. 외부 길찾기 API 사용량이 발생합니다.
curl -fsS -iG http://127.0.0.1:8000/routes/transit \
  -d 'start_latitude=37.5704' -d 'start_longitude=126.9918' \
  -d 'end_latitude=37.504257' -d 'end_longitude=127.048174'
```

음성 응답의 `raw_text`와 `corrected_text`를 비교하면 보정 결과를 볼 수 있습니다. 경로 응답은 `X-Route-Provider` 헤더에서 제공자를, 각 경로의 `summary`, `instructions`, `landing_url`에서 안내 내용을 확인합니다. [경로 API 문서](http://127.0.0.1:8000/docs)에서도 시험할 수 있습니다.

### 7.3 자주 겪는 문제

| 증상 | 확인할 내용 |
| --- | --- |
| 실제 모드에서 예시 경로만 나옴 | `/#settings`의 서버 연동 상태를 확인합니다. 8001번 서버가 준비된 뒤 새로고침하고, 시연 모드가 실행 중이면 `npm run dev:real`로 바꿉니다. |
| `transit.db` 또는 `terms.jsonl`을 찾지 못함 | KB 빌더 기본 출력은 `~/data/kb`입니다. 실제로 지정한 `--out`과 STT 설정의 `rag.kb_dir`가 같은지 확인합니다. |
| `terms_uniq.json` 불일치 | 서로 다른 시점의 색인 파일이 섞였습니다. 새 폴더에 한 번에 빌드한 뒤 설정 경로를 변경합니다. |
| 마이크 버튼이 없거나 `UNSUPPORTED_AUDIO` 발생 | `localhost` 또는 HTTPS에서 마이크 권한, `ffmpeg -version`, `data.audio.ffmpeg`를 확인합니다. 서버는 음성을 최대 30초, 5 MiB까지 받습니다. |
| `KIOSK_NOT_FOUND` | [frontend/.env.real](frontend/.env.real)의 `VITE_KIOSK_ID`가 [설정](stt/config.yaml)의 `rag.kiosks`에 등록돼 있는지 확인합니다. |
| 경로 서버는 정상인데 조회 실패 | `/routes/status`, `--env-file .env`, 카카오맵 사용 설정과 API 사용량을 확인합니다. 직선거리 400m 미만은 화면이 경로 조회를 생략하고 도보를 안내합니다. |
| 휴대폰에서 QR이 열리지 않음 | `ROUTE_PUBLIC_BASE_URL`, `/routes/qr` 연결과 24시간 유효기간을 확인합니다. 주소를 수정했다면 경로 서버를 재시작하고 경로를 다시 조회합니다. |
| 음성 전처리 결과가 0건 | 라벨과 원천 ZIP의 종류·분할, `found in this archive`, 기준 번호, WAV 이름, `stats.json`의 `missing_wav`를 차례로 봅니다. |

### 7.4 비공개 데이터 관리

원본과 파생 데이터는 `~/data/`, 가중치와 평가 결과는 `~/senior-voice/runs/` 등 저장소 밖에서 관리합니다. TSV·JSONL·예측 결과·로그에도 원문이나 화자 정보가 남을 수 있습니다. 별도 수집한 평가용 녹음은 동의한 범위에서만 사용하고 학습 자료와 분리합니다.

[.gitignore](.gitignore)가 모든 CSV·JSON·녹음 확장자나 임의의 DB 경로를 막아 주지는 않습니다. 공유 전 `git status --short`와 `git diff --cached --name-only`로 **원본·가공본, 모델, 개인 녹음, QR 저장 DB, API 키**가 포함되지 않았는지 확인하세요.
