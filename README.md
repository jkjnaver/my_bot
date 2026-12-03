# [ROKEY 12기] Project 1: 출근길 브리핑 봇

> **요구사항(한 문장)**
> 평일 아침 6시 30분에 날씨 · 주가 · 운세를 슬랙으로 자동 브리핑하고, 슬랙에서 명령어(`/stock`, `/briefing`, `/schedule`, `/alarm`, `/route`, `/bus`, `/subway`)나 `@봇` 질문으로 주가 · 일정 알림과 지난 기록 · 대중교통 정보를 바로 알려 주는 슬랙 봇입니다.

| 항목 | 내용 |
|---|---|
| 개발자 | [@jkjnaver](https://github.com/jkjnaver) (1인 개발) |
| 과정 | ROKEY 12기 파이썬 심화 보충반 프로젝트 |
| 개발 기간 | 2026.11.30 ~ 2026.12.04 (GitHub 커밋 기록 기준) |
| 성격 | 학습용 프로젝트 |
| 저장소 | https://github.com/jkjnaver/my_bot |

---

## 목차

0. [실행 화면](#0-실행-화면)
1. [프로젝트 소개](#1-프로젝트-소개)
2. [주요 기능](#2-주요-기능)
3. [동작 구조](#3-동작-구조)
4. [폴더 · 파일 구조](#4-폴더--파일-구조)
5. [기술 스택](#5-기술-스택)
6. [준비물: API 키 발급](#6-준비물-api-키-발급)
7. [환경 변수 (.env)](#7-환경-변수-env)
8. [슬랙 앱 설정](#8-슬랙-앱-설정)
9. [설치 방법](#9-설치-방법)
10. [실행 방법](#10-실행-방법)
11. [GitHub Actions 아침 자동 브리핑](#11-github-actions-아침-자동-브리핑)
12. [사용 예시](#12-사용-예시)
13. [점검 스크립트 (check_01 ~ check_08)](#13-점검-스크립트-check_01--check_08)
14. [알려진 제한 사항](#14-알려진-제한-사항)
15. [문제 해결 (자주 나는 오류)](#15-문제-해결-자주-나는-오류)
16. [회차별 개발 기록](#16-회차별-개발-기록)
17. [배운 점 · 어려웠던 점](#17-배운-점--어려웠던-점)
18. [향후 개선 계획](#18-향후-개선-계획)
19. [참고 자료](#19-참고-자료)
20. [라이선스](#20-라이선스)

---

## 0. 실행 화면

실제 슬랙에서 동작한 화면입니다.

| 아침 자동 브리핑 (GitHub Actions) | `@봇` AI 질문 (스레드 답장) |
|---|---|
| ![아침 자동 브리핑](docs/briefing.png) | ![AI 질문](docs/mention.png) |

| `/schedule` 일정 등록 (2시간·1시간·30분 전 알림) | `/alarm` 알람 등록 |
|---|---|
| ![일정 등록](docs/schedule.png) | ![알람 등록](docs/alarm.png) |

| `/route` 대중교통 길찾기 |
|---|
| ![길찾기](docs/route.png) |

---

## 1. 프로젝트 소개

출근 준비하면서 여러 앱을 열어 볼 필요 없이, **슬랙 하나로** 아침에 필요한 정보를 받아 보는 봇입니다.

- **아침 자동 브리핑**: 평일(월~금) 오전 06:30(한국 시간)에 GitHub Actions 가 브리핑을 만들어 슬랙 채널로 보냅니다. 내 PC 가 꺼져 있어도 동작합니다.
- **대화형 봇**: 내 PC 에서 `python bot.py` 를 실행해 두면, 슬랙에서 명령어나 `@봇` 멘션으로 원하는 정보를 바로 물어볼 수 있습니다.
- **AI 에이전트**: `@봇` 으로 자유롭게 질문하면 Gemini(LLM)가 질문을 이해하고, 날씨 · 주가 · 운세 · 일정 등록 · 길찾기 같은 **도구(Function call)** 를 직접 골라 실행한 뒤 답합니다.

---

## 2. 주요 기능

| 기능 | 사용 방법 | 설명 | 관련 파일 |
|---|---|---|---|
| 아침 자동 브리핑 | (자동) 평일 06:30 | 날씨 + 주가 + 운세를 한 메시지로 슬랙 웹훅에 전송 | `send_briefing.py`, `app/briefing.py`, `.github/workflows/briefing.yml` |
| 주가 조회 | `/stock TSLA AAPL` | Finnhub 실시간 주가 (최대 3종목, 비우면 TSLA) | `app/stock.py` |
| 브리핑 바로 받기 | `/briefing` 또는 `/briefing AAPL NVDA` | 아침 브리핑과 같은 내용을 지금 바로 받기 (종목 최대 3개 지정 가능) | `app/briefing.py` |
| AI 자유 질문 | `@봇 오늘 우산 필요해?` | Gemini 가 도구를 골라 실행하고 스레드로 답장 | `app/agent.py` |
| 일정 알림 | `/schedule 내일 18:30 저녁 약속` | 일정 **2시간 전 · 1시간 전 · 30분 전**에 그 채널로 알림 3개 예약 | `app/reminders.py` |
| 알람 | `/alarm 07:30 기상`, `/alarm 30분 후 빨래` | 정한 시각에 그 채널로 알림 1개 예약 | `app/reminders.py` |
| 일정 · 알람 기록 | `/schedule 기록`, `/alarm 기록` | 지금까지 등록한 일정 · 알람 전체 (다가오는 것 · 지난 것 · 취소한 것) | `app/reminders.py` |
| 대중교통 길찾기 | `/route 강남역 → 판교역` | 카카오맵 대중교통 경로 최대 3개 (시간 · 요금 · 환승) | `app/transit.py` |
| 서울 버스 위치 | `/bus 146` | 서울 시내버스 노선의 실시간 차량 위치 | `app/transit.py` |
| 서울 지하철 | `/subway 2호선`, `/subway 강남` | 호선별 열차 위치 또는 역 도착 예정 정보 | `app/transit.py` |

### 2-1. 아침 브리핑 내용

`app/briefing.py` 의 `build_briefing()` 이 아래 세 섹션을 한 메시지로 합칩니다.
섹션 하나가 실패해도 나머지는 그대로 보냅니다 (`safe()` 함수가 예외를 잡아 안내 문구로 바꿈).

```
☀️ 12월 3일(목) 출근길 브리핑

*🌦 날씨*
기온 2~13°C · 강수확률 최대 70% · 강수 비 → 우산 꼭 챙기세요 ☔

*📈 주가*
TSLA $412.30 ▼ -3.21 (-0.77%)

*🔮 오늘의 운세*
양자리 · 미뤄 둔 일을 끝내기 좋은 날 (운세 점수 87점, 행운의 색 초록)
```
(위 숫자는 형식을 보여 주는 예시입니다.)

- **날씨** (`app/weather.py`): 기상청 단기예보(`getVilageFcst`)에서 가장 최근 발표분을 받아 **오늘 날짜만** 골라 최저/최고 기온, 최대 강수확률, 강수 형태를 요약합니다. 강수확률 60% 이상이거나 비/눈 예보가 있으면 우산을 챙기라고 알려 줍니다. 위치는 `.env` 의 격자 좌표 `NX`, `NY` 로 정합니다.
- **주가** (`app/stock.py`): Finnhub `quote` API 로 현재가와 전일 대비 등락을 가져옵니다. 키 오류(401), 호출 한도(429), 시간 초과, 없는 종목(현재가 0)을 모두 처리합니다. 브리핑 종목은 `MY_SYMBOLS`(쉼표 구분, 기본 `TSLA`)로 정합니다.
- **운세** (`app/fortune.py`): `MY_BIRTHDAY`(MM-DD)로 별자리를 구하고, "날짜 + 별자리"를 씨앗(seed)으로 써서 **같은 날에는 항상 같은 운세**가 나오게 만듭니다. (외부 API 없음)

### 2-2. AI 에이전트 (`@봇` 멘션)

`app/agent.py` 의 `ask()` 가 Function call 방식으로 동작합니다.

1. 질문 + 도구 설명서(`TOOLS`)를 Gemini 에게 보냄
2. Gemini 가 "이 도구를 불러 줘"(`tool_calls`)라고 답함
3. 내 코드(`run_tool()`)가 실제 파이썬 함수를 실행
4. 결과를 `role: "tool"` 메시지로 돌려줌
5. Gemini 가 결과를 읽고 한국어 문장으로 답함 (무한 반복을 막기 위해 최대 3단계)

AI 가 쓸 수 있는 도구:

| 도구 이름 | 하는 일 | 언제 쓸 수 있나 |
|---|---|---|
| `get_weather` | 오늘 날씨 요약 | 항상 |
| `get_quote` | 미국 주식 시세 (회사 이름 → 티커 변환은 AI 가 함) | 항상 |
| `get_fortune` | 오늘의 운세 | 항상 |
| `add_schedule` | 일정 등록 (2시간·1시간·30분 전 알림) | 슬랙 `@멘션`에서만 |
| `add_alarm` | 알람 등록 | 슬랙 `@멘션`에서만 |
| `get_reminder_history` | 지금까지 등록한 일정 · 알람 기록 (`전체` / `예정` / `지난`) | 슬랙 `@멘션`에서만 |
| `find_route` | 대중교통 길찾기 | 슬랙 `@멘션`에서만 |
| `get_bus_location` | 서울 버스 실시간 위치 | 슬랙 `@멘션`에서만 |
| `get_subway_location` | 서울 지하철 위치 · 도착 | 슬랙 `@멘션`에서만 |

- 시스템 프롬프트에 **오늘 날짜와 현재 시각(한국 시간)** 을 넣어 주기 때문에 "내일 저녁 7시" 같은 말을 정확한 날짜로 바꿀 수 있습니다.
- "도구 결과에 없는 숫자는 지어내지 말 것" 규칙을 넣어 두었습니다.
- 터미널에서 `python -m app.agent "질문"` 으로 실행하면 슬랙 정보가 없으므로 기본 도구 3개(날씨 · 주가 · 운세)만 씁니다.
- Gemini 는 OpenAI 호환 주소(`.../v1beta/openai/chat/completions`)로 `requests` 를 써서 직접 호출합니다. 별도 SDK 는 쓰지 않습니다.

### 2-3. 일정 · 알람 (`/schedule`, `/alarm`)

`app/reminders.py` 는 **슬랙의 예약 메시지 기능(`chat.scheduleMessage`)** 을 사용합니다.
"그 시간이 되면 보내 줘"를 내 PC 가 기억하는 게 아니라 슬랙 서버에 맡기기 때문에, **예약을 해 둔 뒤에는 `bot.py` 를 끄거나 PC 를 꺼도 알림이 갑니다.**

- 알림은 명령을 입력한 **그 채널**에 `@나` 멘션과 함께 올라옵니다 (휴대폰 알림이 울림).
- 알아듣는 시간 표현:
  - 상대 시간: `30분 후`, `2시간 뒤`
  - 날짜: `오늘`, `내일`, `모레`, `2026-12-31`, `12/24`, `12월 24일` (날짜를 안 쓰면 오늘)
  - 시각: `18:30`, `오후 6:30`, `오후 6시`, `6시 반`, `오전 9시 10분`
  - 시각만 쓰고 이미 지났으면 → 내일 같은 시각 / 연도 없이 쓴 날짜가 이미 지났으면 → 내년
- 명령마다 `#a1b2` 같은 4글자 **묶음 번호**가 붙고, 이 번호로 목록 확인 · 취소를 합니다.
- `/schedule 목록`, `/schedule 취소 a1b2` (`/alarm 목록`, `/alarm 취소 a1b2` 도 같음)
- 목록 · 취소는 **이 채널에서 내가 예약한 알림만** 대상으로 합니다 (다른 사람 예약은 건드리지 않음).
- 아무것도 안 쓰거나 `도움말`/`help` 를 쓰면 사용법을 보여 줍니다.

#### 일정 · 알람 기록 (`/schedule 기록`, 8회차)

슬랙의 예약 목록(`chat.scheduledMessages.list`)은 **아직 보내지 않은** 알림만 알려 줍니다. 이미 보낸 알림이나 취소한 알림은 목록에서 사라지기 때문에, 봇이 등록할 때마다 직접 **기록장 파일**에 적어 둡니다.

- 기록장: `my_bot/reminder_history.json` (`bot.py` 를 실행하는 PC 에 생김. 개인 일정이라 `.gitignore` 에 등록되어 GitHub 에 올라가지 않음)
- 등록할 때마다 한 건씩 저장: 묶음 번호, 종류(일정/알람), 등록한 사람, 채널, 내용, 시각, 등록 시각, 취소 여부
- 취소하면 기록을 지우지 않고 `취소` 표시만 남깁니다.
- 보기:
  - `/schedule 기록` (또는 `/alarm 기록`, `history`) → 다가오는 것 + 지난 것 · 취소한 것
  - `/schedule 기록 예정` → 다가오는 것만 (가까운 순)
  - `/schedule 기록 지난` → 지난 것 · 취소한 것만 (최근 순, 최대 15개)
- **내가 등록한 기록만** 보여 주고, 각 줄에 `⏳ 예정` / `✔️ 지남` / `🗑️ 취소함` 상태와 등록한 채널을 표시합니다.
- `@봇 전에 무슨 알람 맞췄었지?` 처럼 물어보면 AI 가 `get_reminder_history` 도구로 같은 기록을 찾아 답합니다.
- 기록장 파일을 읽거나 쓰다 실패해도 알림 예약 자체는 멈추지 않습니다.

### 2-4. 길찾기 · 버스 · 지하철 (`/route`, `/bus`, `/subway`)

`app/transit.py` 가 처리하며, 답장은 **채널의 모든 사람이 볼 수 있게**(`in_channel`) 보냅니다.

- **`/route 출발지 → 도착지`**: 카카오 "키워드로 장소 검색"으로 두 장소의 좌표를 찾은 뒤 카카오 대중교통 경로를 조회해, 경로 최대 3개를 `소요 시간 · 요금 · 환승 횟수 · 구간(도보/버스/지하철)` 으로 보여 주고 카카오맵 링크를 붙입니다.
  - 입력 형식: `강남역 → 판교역`, `강남역 -> 판교역`, `강남역에서 판교역까지`, `강남역 판교역`
- **`/bus 146`**: 서울시 버스 API 세 개(노선 검색 → 노선 정류소 목록 → 차량 위치)를 차례로 불러, 운행 중인 차량이 지금 어느 정류소에 있는지(도착/출발, 방면, 차량번호 끝 4자리) 최대 15대까지 보여 줍니다. **서울 시내버스만** 됩니다.
- **`/subway 2호선`**: 그 호선에서 달리는 열차들의 현재 위치를 상행/내선 · 하행/외선으로 나눠 보여 줍니다 (급행 · 막차 표시).
- **`/subway 강남`** 또는 **`/subway 강남 2호선`**: 그 역에 곧 도착하는 열차 정보(몇 분 후, 전역 출발 등)를 보여 줍니다. 호선을 같이 쓰면 그 호선만 거릅니다.
  - 지원 호선: 1~9호선, 경의중앙선, 공항철도, 경춘선, 수인분당선, 신분당선, 우이신설선, 서해선, 경강선, GTX-A (`2`, `분당선`, `공항` 같은 줄임말도 인식)

---

## 3. 동작 구조

```
 ┌───────────── 자동 (내 PC 꺼져 있어도 OK) ─────────────┐
 │ GitHub Actions (평일 06:30 KST)                         │
 │   └─ python send_briefing.py                            │
 │        └─ build_briefing() ── 기상청 · Finnhub · 운세    │
 │        └─ 슬랙 Incoming Webhook 으로 POST ──▶ #채널      │
 └─────────────────────────────────────────────────────────┘

 ┌───────────── 대화형 (내 PC 에서 bot.py 실행 중일 때) ─────┐
 │ 슬랙 ◀──── Socket Mode (xapp- 토큰) ────▶ bot.py          │
 │   /stock, /briefing        → app/stock.py, app/briefing.py │
 │   /schedule, /alarm        → app/reminders.py ─▶ 슬랙 예약 메시지 │
 │   /route, /bus, /subway    → app/transit.py ─▶ 카카오 · 서울시 API │
 │   @봇 질문                 → app/agent.py ─▶ Gemini + 도구들 │
 └─────────────────────────────────────────────────────────┘
```

- **Socket Mode**: 내 PC 가 슬랙에 먼저 연결하는 방식이라 공개 서버나 Request URL 이 필요 없습니다.
- 슬래시 명령은 3초 안에 `ack()` 로 먼저 "받았다"고 알리고, 시간이 걸리는 조회는 그다음에 `respond()` 로 답합니다.

---

## 4. 폴더 · 파일 구조

```
my_bot/
├── bot.py                    # ★ 슬랙 봇 본체 (Socket Mode). 명령어 7개 + @멘션 등록
├── send_briefing.py          # ★ 아침 브리핑을 슬랙 웹훅으로 전송 (GitHub Actions 가 실행)
├── stock_report.py           # 1회차 실습: 관심 종목 여러 개 출력
├── requirements.txt          # 설치할 파이썬 라이브러리 목록
├── .env.example              # 환경 변수 이름 목록 (값 없음). 복사해서 .env 로 사용
├── .gitignore                # GitHub 에 올리지 않을 파일 (.env, 가상환경 등)
│
├── app/                      # 기능별 모듈
│   ├── __init__.py
│   ├── config.py             # .env 읽기(get_env) + 로그 설정
│   ├── stock.py              # Finnhub 주가 조회 · 포맷
│   ├── weather.py            # 기상청 단기예보 조회 · 요약
│   ├── fortune.py            # 별자리 · 오늘의 운세
│   ├── briefing.py           # 날씨 + 주가 + 운세 → 브리핑 메시지
│   ├── agent.py              # Gemini AI 에이전트 (Function call, 도구 9개)
│   ├── reminders.py          # 일정 · 알람 (슬랙 예약 메시지) + 기록장
│   ├── transit.py            # 길찾기 · 서울 버스 · 서울 지하철
│   ├── agent_backup.py       # (이전 회차 백업, 실행에 쓰이지 않음)
│   ├── agent_backup2.py      # (이전 회차 백업, 실행에 쓰이지 않음)
│   └── agent_backup3.py      # (이전 회차 백업, 실행에 쓰이지 않음)
│
├── reminder_history.json     # 일정 · 알람 기록장 (bot.py 실행 중 자동 생성, GitHub 에는 안 올라감)
│
├── .github/workflows/
│   └── briefing.yml          # GitHub Actions: 평일 06:30 자동 브리핑
│
├── docs/                     # README 실행 화면 캡처 (briefing, mention, schedule, alarm, route)
│
├── samples/                  # 점검 스크립트가 쓰는 샘플 응답 (API 키 없이 테스트)
│   ├── quote_TSLA.json
│   ├── forecast_20261127.json
│   └── my_forecast_20261127_1700.json
│
├── check_01.py               # 1회차 점검 (check_01_뼈대.py + check_01_주가.py 실행)
├── check_01_뼈대.py          #   파이썬 버전 · 가상환경 · 라이브러리 · .env 점검
├── check_01_주가.py          #   주가 조회 성공/오류 처리 점검
├── check_02.py               # 2회차 점검: /stock
├── check_03.py               # 3회차 점검: 날씨 · 운세
├── check_04.py               # 4회차 점검: 브리핑 · 웹훅 · /briefing · Git · Actions
├── check_05.py               # 5회차 점검: AI 에이전트 · @멘션
├── check_06.py               # 6회차 점검: 일정 · 알람
├── check_07.py               # 7회차 점검: 길찾기 · 버스 · 지하철
├── check_08.py               # 8회차 점검: 일정 · 알람 기록
│
└── bot_backup.py ~ bot_backup4.py   # 회차별 bot.py 백업 (2·4·5·6회차 단계, 실행에 쓰이지 않음)
```

---

## 5. 기술 스택

| 구분 | 사용 기술 |
|---|---|
| 언어 | Python 3.10 이상 (코드에 `str \| None`, `:=` 문법 사용. GitHub Actions 는 3.12) |
| 슬랙 | `slack_bolt` (Bolt for Python, Socket Mode), Incoming Webhook |
| HTTP | `requests` |
| 설정 | `python-dotenv` (`.env` 파일 읽기) |
| AI | Google Gemini (OpenAI 호환 Chat Completions API, Function calling) |
| 자동화 | GitHub Actions (cron 스케줄 + 수동 실행 `workflow_dispatch`) |
| 외부 API | Finnhub(주가), 기상청 단기예보(공공데이터포털), 카카오 로컬 · 대중교통 길찾기, 서울시 버스 API(공공데이터포털), 서울 열린데이터광장 실시간 지하철 |

---

## 6. 준비물: API 키 발급

| 키 | 어디서 | 쓰이는 곳 |
|---|---|---|
| Finnhub API 키 | finnhub.io (무료 가입) | 주가 (`/stock`, 브리핑, AI) |
| 공공데이터포털 인증키 **(Decoding)** | data.go.kr → "기상청_단기예보 조회서비스" 활용신청 | 날씨 |
| 슬랙 봇 토큰 `xoxb-` | api.slack.com → 내 앱 → OAuth & Permissions | `bot.py` |
| 슬랙 앱 레벨 토큰 `xapp-` | api.slack.com → 내 앱 → Basic Information → App-Level Tokens | `bot.py` (Socket Mode) |
| 슬랙 Incoming Webhook URL | api.slack.com → 내 앱 → Incoming Webhooks | 아침 자동 브리핑 |
| Gemini API 키 | Google AI Studio (무료 발급) | `@봇` AI 답변 |
| 카카오 REST API 키 | 카카오 디벨로퍼스 → 내 애플리케이션 → 앱 키 (**카카오맵 [사용 설정] ON 필수**) | `/route` |
| 서울 버스 인증키 | 공공데이터포털 → "서울특별시_노선정보조회 서비스" + "서울특별시_버스위치정보조회 서비스" **둘 다** 활용신청 | `/bus` |
| 서울 지하철 인증키 | 서울 열린데이터광장 → 실시간 지하철 인증키 | `/subway` |

> 서울 버스 키는 공공데이터포털 계정 키라서, 기상청 키와 같은 계정이면 `SEOUL_BUS_KEY` 를 비워 둬도 코드가 `KMA_SERVICE_KEY` 를 대신 씁니다. 단, 버스 API 두 개의 **활용신청은 따로** 해야 합니다.

---

## 7. 환경 변수 (.env)

`.env.example` 을 복사해 이름을 `.env` 로 바꾸고 값을 채웁니다.

```bash
# Windows (PowerShell)
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

> ⚠️ **`.env` 는 절대 GitHub 에 올리지 않습니다.** (`.gitignore` 에 등록되어 있음) 실수로 올렸다면 키를 바로 재발급하세요.

| 변수 이름 | 필수 | 설명 | 기본값 (코드 기준) |
|---|---|---|---|
| `FINNHUB_API_KEY` | ✅ | Finnhub 키 | – |
| `SLACK_BOT_TOKEN` | ✅ (bot.py) | `xoxb-` 로 시작하는 봇 토큰 | – |
| `SLACK_APP_TOKEN` | ✅ (bot.py) | `xapp-` 로 시작하는 앱 레벨 토큰 | – |
| `KMA_SERVICE_KEY` | ✅ | 공공데이터포털 인증키 (Decoding) | – |
| `NX`, `NY` | | 날씨 격자 좌표 | `60`, `127` (서울 종로구) |
| `MY_BIRTHDAY` | | 운세용 생일 `MM-DD` | `03-21` |
| `MY_SYMBOLS` | | 브리핑 종목, 쉼표 구분 (예: `TSLA,AAPL`) | `TSLA` |
| `SLACK_WEBHOOK_URL` | ✅ (send_briefing.py) | 슬랙 Incoming Webhook 주소 | – |
| `GEMINI_API_KEY` | ✅ (@봇) | Gemini API 키 | – |
| `LLM_BASE_URL` | | LLM API 주소 | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `LLM_MODEL` | | 사용할 모델 이름 | `gemini-3.5-flash-lite` |
| `KAKAO_REST_API_KEY` | ✅ (/route) | 카카오 REST API 키 | – |
| `SEOUL_BUS_KEY` | | 서울 버스 인증키 (비우면 `KMA_SERVICE_KEY` 사용) | – |
| `SEOUL_SUBWAY_KEY` | ✅ (/subway) | 서울 열린데이터광장 인증키 | – |
| `SLACK_STOCK_COMMAND` 외 6개 | | 슬래시 명령 이름을 바꾸고 싶을 때만 (아래 참고) | `/stock` 등 |

명령 이름 변경용 변수 (비워 두면 기본 이름 사용):
`SLACK_STOCK_COMMAND`(`/stock`), `SLACK_BRIEFING_COMMAND`(`/briefing`), `SLACK_SCHEDULE_COMMAND`(`/schedule`), `SLACK_ALARM_COMMAND`(`/alarm`), `SLACK_ROUTE_COMMAND`(`/route`), `SLACK_BUS_COMMAND`(`/bus`), `SLACK_SUBWAY_COMMAND`(`/subway`)

> 수업 워크스페이스처럼 여러 사람이 같은 이름의 명령을 쓸 수 없을 때, 슬랙 앱에 다른 이름(예: `/stock_kj`)으로 등록하고 이 변수에 같은 이름을 적으면 됩니다.

---

## 8. 슬랙 앱 설정

api.slack.com/apps 에서 앱을 만든 뒤 아래를 설정합니다. **권한(scope)을 추가하거나 바꾼 뒤에는 반드시 앱을 워크스페이스에 다시 설치(Reinstall)** 해야 합니다.

### 8-1. Socket Mode
- **Socket Mode → Enable** 을 켭니다.
- App-Level Token 을 만들면 `xapp-` 토큰이 나옵니다 → `.env` 의 `SLACK_APP_TOKEN`.

### 8-2. Bot Token Scopes (OAuth & Permissions)

| Scope | 이유 |
|---|---|
| `commands` | 슬래시 명령 받기 |
| `chat:write` | 봇 이름으로 메시지 쓰기 (`@멘션` 답장, 일정 · 알람 예약 메시지) |
| `app_mentions:read` | `@봇` 멘션 이벤트 받기 |

설치 후 나오는 `xoxb-` 토큰 → `.env` 의 `SLACK_BOT_TOKEN`.

### 8-3. Event Subscriptions
- **Enable Events** 를 켭니다. (Socket Mode 라서 Request URL 은 필요 없습니다.)
- **Subscribe to bot events** 에 `app_mention` 을 추가합니다.

### 8-4. Slash Commands
**Create New Command** 로 아래 7개를 만듭니다. (이름을 바꿨다면 `.env` 의 `SLACK_*_COMMAND` 도 같게)

| 명령 | 설명(예시) | 사용 힌트(예시) |
|---|---|---|
| `/stock` | 주가 조회 | `TSLA AAPL` |
| `/briefing` | 출근길 브리핑 | `AAPL NVDA` |
| `/schedule` | 일정 알림 등록 · 목록 · 취소 | `내일 18:30 저녁 약속` |
| `/alarm` | 알람 등록 · 목록 · 취소 | `07:30 기상` |
| `/route` | 대중교통 길찾기 | `강남역 → 판교역` |
| `/bus` | 서울 버스 실시간 위치 | `146` |
| `/subway` | 서울 지하철 위치 · 도착 | `2호선` 또는 `강남` |

### 8-5. Incoming Webhooks (아침 자동 브리핑용)
- **Incoming Webhooks** 를 켜고, 브리핑을 받을 채널을 골라 Webhook URL 을 만듭니다 → `SLACK_WEBHOOK_URL`.

### 8-6. 채널에 봇 초대
- 일정 · 알람과 `@멘션` 답장은 봇이 그 채널에 있어야 합니다. 채널에서 `/invite @봇이름` 으로 초대하세요. (없으면 `not_in_channel` 오류)

---

## 9. 설치 방법

```bash
# 1) 저장소 받기
git clone https://github.com/jkjnaver/my_bot.git
cd my_bot

# 2) 가상환경 만들기 (수업에서 쓴 이름: .py12_venv — .gitignore 에 등록되어 있음)
python -m venv .py12_venv

# 3) 가상환경 켜기
.py12_venv\Scripts\activate        # Windows
source .py12_venv/bin/activate     # macOS / Linux

# 4) 라이브러리 설치
pip install -r requirements.txt

# 5) 환경 변수 파일 만들기 → 값 채우기 (7장 참고)
copy .env.example .env             # Windows   (macOS/Linux: cp .env.example .env)
```

`requirements.txt`

```
requests
python-dotenv
slack_bolt
```

---

## 10. 실행 방법

### 10-1. 슬랙 봇 실행 (대화형 기능)

```bash
python bot.py
```

- 터미널이 켜져 있는 동안 슬랙에서 `/stock`, `/briefing`, `/schedule`, `/alarm`, `/route`, `/bus`, `/subway`, `@봇` 이 동작합니다.
- 끄려면 `Ctrl + C`.
- 토큰이 비었거나 접두사(`xoxb-`, `xapp-`)가 틀리면 토큰 값은 출력하지 않고 오류 문구만 보여 준 뒤 종료합니다.

### 10-2. 브리핑 미리보기 / 수동 전송

```bash
python send_briefing.py --dry-run   # 슬랙으로 보내지 않고 터미널에 미리보기
python send_briefing.py             # 실제 전송 (SLACK_WEBHOOK_URL)
```
성공하면 종료 코드 0, 실패하면 1 (GitHub Actions 에서 빨간 X 로 표시됨).

### 10-3. 기능별로 따로 실행해 보기 (슬랙 없이)

```bash
python -m app.config                              # 설정 · 로그 동작 확인
python -m app.stock                               # TSLA 주가
python -m app.weather                             # 오늘 날씨
python -m app.fortune                             # 오늘의 운세
python -m app.briefing                            # 브리핑 전체
python -m app.agent "오늘 우산 필요해?"            # AI 에이전트 (도구 3개)
python -m app.reminders "내일 오후 6시 반 저녁 약속" # 시간 해석 + 알림 계획만 (예약은 안 함)
python -m app.transit route "강남역 → 판교역"
python -m app.transit bus 146
python -m app.transit subway 2호선
```

---

## 11. GitHub Actions 아침 자동 브리핑

파일: `.github/workflows/briefing.yml` (워크플로 이름: `morning-briefing`)

- **언제**: `cron: "30 6 * * 1-5"` + `timezone: "Asia/Seoul"` → 한국 시간 월~금 06:30
- **무엇을**: 저장소 받기 → Python 3.12 설치 → `pip install requests python-dotenv` → `python send_briefing.py`
- **수동 실행**: GitHub 저장소 → **Actions** 탭 → `morning-briefing` → **Run workflow**

### 11-1. Secrets 등록 (필수)
GitHub 저장소 → **Settings → Secrets and variables → Actions → Secrets** 탭 → **New repository secret**

| Secret 이름 | 값 |
|---|---|
| `FINNHUB_API_KEY` | Finnhub 키 |
| `KMA_SERVICE_KEY` | 공공데이터포털 인증키 (Decoding) |
| `SLACK_WEBHOOK_URL` | 슬랙 Incoming Webhook URL |

### 11-2. Variables 등록 (선택)
같은 화면의 **Variables** 탭. 등록하지 않으면 워크플로에 적힌 기본값을 씁니다.

| Variable 이름 | 워크플로 기본값 |
|---|---|
| `NX` | `58` |
| `NY` | `125` |
| `MY_BIRTHDAY` | `03-28` |
| `MY_SYMBOLS` | `TSLA` |

> 키 원문을 yml 파일에 직접 쓰지 말고 반드시 `${{ secrets.이름 }}` 으로 넣습니다.
> 참고: GitHub 의 예약 실행은 서버 사정에 따라 몇 분 늦게 시작될 수 있습니다.

---

## 12. 사용 예시

### 주가
```
/stock                 → TSLA $412.30 ▼ -3.21 (-0.77%)
/stock tsla aapl nvda  → 세 종목을 한 메시지로 (소문자도 OK, 최대 3개)
```

### 브리핑
```
/briefing              → MY_SYMBOLS 종목으로 브리핑
/briefing AAPL NVDA    → 지정한 종목으로 브리핑
```

### AI 질문 (`@봇`, 답은 스레드로)
```
@봇 오늘 우산 필요해?
@봇 테슬라 주가 어때?
@봇 내일 저녁 7시에 강남역 저녁 약속 잡아줘     → add_schedule 도구로 알림 3개 예약
@봇 30분 뒤에 빨래 꺼내라고 알려줘              → add_alarm 도구
@봇 전에 무슨 알람 맞췄었지?                 → get_reminder_history 도구
@봇 서울역에서 코엑스 어떻게 가?               → find_route 도구
@봇 146번 버스 지금 어디야?                   → get_bus_location 도구
@봇 강남역에 2호선 언제 와?                   → get_subway_location 도구
```

### 일정 · 알람
```
/schedule 내일 18:30 강남역 저녁 약속
  → ✅ 일정 등록 완료 `#a1b2`
    > 강남역 저녁 약속
    > 12월 4일(금) 18:30
    알림 3개를 이 채널에 보낼게요: 16:30, 17:30, 18:00
    취소: `/schedule 취소 a1b2`

/schedule 12/24 오후 7시 크리스마스 파티
/schedule 2026-12-31 23:00 카운트다운
/alarm 07:30 기상
/alarm 30분 후 빨래 꺼내기
/alarm 내일 오전 9시 회의 자료 보내기
/schedule 목록
/schedule 취소 a1b2
/schedule 기록           → 지금까지 등록한 일정 · 알람 전체
/schedule 기록 예정      → 다가오는 것만
/alarm 기록 지난         → 지난 것 · 취소한 것만
```

### 길찾기 · 버스 · 지하철
```
/route 강남역 → 판교역
/route 서울역에서 코엑스
/bus 146
/subway 2호선
/subway 강남
/subway 강남 2호선
```

---

## 13. 점검 스크립트 (check_01 ~ check_08)

각 회차 기능을 **실제 API · 슬랙을 호출하지 않고**(가짜 응답 · 샘플 파일 사용) 검사합니다. `my_bot` 폴더에서 실행합니다.

```bash
python check_01.py   # 파이썬 버전 · 가상환경 · 라이브러리 · .env, 주가 성공/오류 처리
python check_02.py   # /stock 명령 (ack → 조회 → 답장 순서, 최대 3종목)
python check_03.py   # 날씨 요약(샘플 예보) · 운세
python check_04.py   # 브리핑 · 웹훅 전송 · /briefing · .gitignore · GitHub Actions 설정
python check_05.py   # AI 도구 설명서 · LLM 요청 · Function call 흐름 · @멘션
python check_06.py   # 일정 · 알람 시간 해석 · 알림 계획 · 가짜 슬랙 예약/목록/취소 · AI 도구
python check_07.py   # 길찾기 · 버스 · 지하철 응답 해석 · 슬래시 명령 · AI 도구
python check_08.py   # 일정 · 알람 기록장 저장 · /schedule 기록 · 취소 표시 · AI 도구
```

> `check_06.py`, `check_08.py` 는 내 진짜 기록장(`reminder_history.json`)을 건드리지 않고 임시 파일에서만 시험합니다.

현재 저장소(main) 코드로 실행한 결과:

| 스크립트 | 결과 |
|---|---|
| `check_02.py` | 필수 5/5 통과 (+ 도전 통과) |
| `check_03.py` | 필수 20/20 통과 |
| `check_04.py` | 필수 23/23 통과 |
| `check_05.py` | 필수 24/24 통과 |
| `check_06.py` | 33/33 통과 |
| `check_07.py` | 41/41 통과 |
| `check_08.py` | 25/25 통과 |

합계 171개 검사 모두 통과.

> `check_01_뼈대.py` 는 내 PC 의 가상환경 · `.env` 상태를 보는 점검이라 각자 PC 에서 실행해야 의미가 있습니다.

---

## 14. 알려진 제한 사항

- **대화형 기능은 내 PC 에서 `bot.py` 가 켜져 있을 때만 동작합니다.** (`/stock`, `/briefing`, `/schedule`, `/alarm`, `/route`, `/bus`, `/subway`, `@봇`) PC 를 끄거나 터미널을 닫으면 응답하지 않습니다.
  - 반면 **아침 자동 브리핑**은 GitHub Actions 에서 돌기 때문에 PC 와 상관없이 갑니다.
  - **이미 예약해 둔 일정 · 알람**도 슬랙 서버가 보내므로 PC 가 꺼져 있어도 갑니다. (새로 등록 · 목록 · 취소는 bot.py 필요)
- **일정 · 알람**
  - 슬랙 예약 메시지는 **120일 뒤까지만** 가능합니다.
  - 지금부터 30초 이내의 알림은 예약하지 않습니다. 1시간 뒤 약속이면 "2시간 전" 알림은 건너뜁니다.
  - 1분 안에 보내질 알림은 슬랙이 취소를 거절할 수 있습니다.
  - 봇이 채널에 초대되어 있어야 합니다.
  - **기록(`/schedule 기록`)** 은 `bot.py` 를 실행하는 PC 의 `reminder_history.json` 에만 남습니다. 다른 PC 에서 봇을 켜면 기록이 보이지 않고, 8회차 기능을 넣기 전에 등록한 일정은 기록에 없습니다. 이 파일을 지우면 기록도 사라집니다.
- **서울 버스(`/bus`)**: 서울 시내버스만 지원합니다. 공공데이터포털에서 버스 API 두 개를 **활용신청**해야 하고, 승인 직후에는 1~2시간 뒤부터 동작할 수 있습니다. 개발계정은 하루 호출 한도(1,000건)가 있습니다.
- **서울 지하철(`/subway`)**: 호선별 **실시간 열차 위치**(`realtimePosition`) 서비스는 운영 상태에 따라 데이터가 비어 있거나 중단되었을 수 있습니다. 이 경우 "위치 정보가 있는 열차가 없어요" 라고 답하며, 역 이름으로 조회하는 **도착 정보**(`/subway 강남`)를 쓰면 됩니다.
- **길찾기(`/route`)**: 카카오 앱에서 카카오맵 사용 설정이 꺼져 있으면 403 오류가 납니다. 무료 사용량을 넘기면 다음 날까지 쓸 수 없습니다. 너무 가깝거나 먼 거리는 경로가 안 나올 수 있습니다.
- **AI(`@봇`)**: Gemini 무료 한도를 넘으면(429) 잠시 후 다시 물어봐야 합니다. 한 질문에 도구 호출은 최대 3단계까지입니다.
- **주가**: Finnhub 무료 키 기준 미국 주식 티커 위주입니다. 없는 종목은 "주가 정보를 가져오지 못했어요" 로 답합니다.
- **날씨**: `NX`, `NY` 격자 좌표 한 곳의 날씨만 봅니다. 기상청 발표 직후 약 10분은 데이터가 없어 이전 발표분을 씁니다.

---

## 15. 문제 해결 (자주 나는 오류)

| 증상 | 원인 · 해결 |
|---|---|
| `환경 변수 ○○ 가 비어 있습니다` | `.env` 에 그 키가 없거나 비어 있음. `.env` 파일 이름과 위치(my_bot 폴더 바로 아래) 확인 |
| `두 Slack 토큰의 이름과 접두사(xoxb-, xapp-)를 확인하세요` | `SLACK_BOT_TOKEN`/`SLACK_APP_TOKEN` 을 서로 바꿔 넣었거나 비어 있음 |
| `missing_scope` | 8-2 의 scope 추가 → **앱 재설치** → 새 `xoxb-` 토큰으로 교체 |
| `not_in_channel` / `channel_not_found` | 채널에서 `/invite @봇이름` |
| `/명령` 을 쳤는데 반응 없음 | `bot.py` 가 실행 중인지, Slash Command 이름과 `.env` 의 `SLACK_*_COMMAND` 가 같은지 확인 |
| `@봇` 에 반응 없음 | Event Subscriptions 에 `app_mention` 추가 · `app_mentions:read` scope · 재설치 확인 |
| `AI 응답을 받지 못했어요` | `GEMINI_API_KEY` 확인, 429(한도 초과)면 1분쯤 뒤 다시 |
| 날씨 정보를 가져오지 못했어요 | 공공데이터포털 키를 **Decoding** 값으로 넣었는지, 기상청 API 활용신청이 됐는지 확인 |
| 버스 조회 실패: 활용신청… | 공공데이터포털에서 버스 API 두 개 활용신청 · 승인 확인 (승인 직후면 1~2시간 대기) |
| 길찾기 실패: 카카오맵 API 가 꺼져 있어요 | 카카오 디벨로퍼스 → 내 앱 → 카카오맵 → 사용 설정 ON |
| GitHub Actions 빨간 X | Actions 로그 확인. Secrets 이름 오타(`FINNHUB_API_KEY`, `KMA_SERVICE_KEY`, `SLACK_WEBHOOK_URL`) 확인 |

---

## 16. 회차별 개발 기록

| 회차 | 추가한 것 | 주요 파일 |
|---|---|---|
| 1회차 | API 이해, Finnhub 주가 조회 · 오류 처리, `.env` 설정 | `app/config.py`, `app/stock.py`, `stock_report.py` |
| 2회차 | 슬랙 봇 `/stock` (Socket Mode) | `bot.py` |
| 3회차 | 기상청 날씨 요약, 별자리 운세 (데이터 처리 4단계) | `app/weather.py`, `app/fortune.py` |
| 4회차 | 출근길 브리핑, 슬랙 웹훅 전송, `/briefing`, GitHub Actions 자동 발송 | `app/briefing.py`, `send_briefing.py`, `.github/workflows/briefing.yml` |
| 5회차 | Gemini AI 에이전트, Function call, `@멘션` 답장 | `app/agent.py` |
| 6회차 | 일정 · 알람 알림 (`/schedule`, `/alarm`, AI 도구) | `app/reminders.py` |
| 7회차 | 대중교통 길찾기 · 서울 버스 · 서울 지하철 (`/route`, `/bus`, `/subway`, AI 도구) | `app/transit.py` |
| 8회차 | 지난 일정 · 알람 기록 보기 (`/schedule 기록`, `/alarm 기록`, AI 도구 `get_reminder_history`) | `app/reminders.py`, `app/agent.py`, `check_08.py` |

---

## 17. 배운 점 · 어려웠던 점

<!-- TODO: 직접 겪은 내용으로 채워 주세요. 아래는 쓸 거리 예시입니다. -->

- **배운 점**: (예: API 요청 4요소, Socket Mode 와 웹훅의 차이, Function call 흐름, GitHub Actions 로 자동화하기)
- **어려웠던 점과 해결**: (예: 어떤 오류가 났고, 무엇을 확인해서 어떻게 고쳤는지)
- **결과**: 8회차까지 기능 구현, 점검 스크립트 171개 통과, 평일 아침 자동 브리핑 배포

---

## 18. 향후 개선 계획

14장의 제한 사항을 바탕으로 정리한 개선 방향입니다.

- **봇을 서버에서 상시 실행**: 지금은 내 PC 에서 `bot.py` 가 켜져 있어야 대화형 기능이 동작합니다. 클라우드 서버에 올려 24시간 동작하게 만들기.
- **기록장을 데이터베이스로 옮기기**: `reminder_history.json` 은 실행하는 PC 에만 남으므로, 어디서 실행해도 같은 기록이 보이도록 DB(예: SQLite)로 바꾸기.
- **지역 확대**: 버스 위치는 서울 시내버스만 지원. 경기도 등 다른 지역 버스 API 추가.
- **지하철 위치 API 대안**: 실시간 열차 위치 데이터가 비어 있을 때 역 도착 정보로 자동 대체하기.
- **개인별 설정**: 지금은 `.env` 하나로 동네(`NX`, `NY`) · 생일 · 관심 종목이 정해짐. 슬랙 사용자마다 따로 저장하기.
- **저장소 정리**: `bot_backup*.py`, `app/agent_backup*.py` 같은 회차별 백업 파일 정리.

---

## 19. 참고 자료

- 수업 자료: ROKEY 12기 파이썬 심화 보충반 1~5회차 강의 자료 (API 이해와 활용, 슬랙봇, 데이터 처리, 브리핑봇 제작과 배포 · GitHub Actions, AI · LLM API 활용, 슬랙봇 멘션 기능, 슬랙봇 설정방법, 기상청 오픈API 가져오기)
- Slack API · Bolt for Python: https://api.slack.com
- Finnhub API: https://finnhub.io/docs/api
- 공공데이터포털 (기상청 단기예보, 서울 버스): https://www.data.go.kr
- 서울 열린데이터광장 (실시간 지하철): https://data.seoul.go.kr
- 카카오 디벨로퍼스 (로컬 · 길찾기): https://developers.kakao.com
- Google Gemini API: https://ai.google.dev
- GitHub Actions 문서: https://docs.github.com/actions

---

## 20. 라이선스

학습용 프로젝트입니다. 별도의 오픈소스 라이선스는 지정하지 않았습니다.
