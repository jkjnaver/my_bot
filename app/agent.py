"""
[5회차] 자유 질문에 답하는 AI 에이전트 (LLM + Function call)

흐름:  ask("오늘 우산 필요해?")
        → 1. 질문 + 도구 설명서(TOOLS) 를 AI 에게 보냄
        → 2. AI 가 "get_weather 를 불러 줘" (tool_calls) 라고 답함
        → 3. 실행은 내 코드가: run_tool() 이 1~3회차 함수를 호출
        → 4. 결과를 role "tool" 메시지로 돌려줌
        → 5. AI 가 결과를 읽고 문장으로 답함
실행해 보기:  python -m app.agent "오늘 우산 필요해?"
"""
import json
import logging
import sys
from datetime import datetime, timedelta, timezone

import requests

from app.config import get_env
from app.fortune import get_fortune
from app.reminders import KST as _KST, add_reminders, history_text
from app.stock import get_quote
from app.transit import bus_location, find_route, subway_location
from app.weather import get_weather

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-3.5-flash-lite"

# ── 도구 설명서: AI 는 이 설명(description)만 보고 어떤 함수를 부를지 고릅니다 ──
TOOLS = [
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "사용자 동네의 오늘 날씨 요약. 최저/최고 기온(°C), 최대 강수확률(%), 강수 형태, 우산 필요 여부를 돌려준다.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_quote",
        "description": "미국 주식의 현재가와 전일 대비 등락. 회사 이름이 나오면 티커로 바꿔서 부른다 (테슬라 → TSLA).",
        # TODO(1)
        "parameters": {
            "type": "object",
            "properties": {"symbol": {"type": "string", "description": "주식 티커, 예: TSLA, AAPL, NVDA"}},
            "required": ["symbol"],
        },
    }},
    {"type": "function", "function": {
        "name": "get_fortune",
        "description": "사용자 별자리의 오늘의 운세 (문구, 점수, 행운의 색).",
        "parameters": {"type": "object", "properties": {}},
    }},
]

# ── 6회차: 일정 · 알람 도구 (슬랙 @멘션에서만 씀. 누구에게 · 어느 채널로 보낼지 알아야 해서 slack=(client, user_id, channel) 필요) ──
REMINDER_TOOLS = [
    {"type": "function", "function": {
        "name": "add_schedule",
        "description": "사용자의 약속 · 일정을 등록한다. 일정 2시간 전, 1시간 전, 30분 전에 지금 대화 중인 슬랙 채널로 알림이 간다.",
        "parameters": {
            "type": "object",
            "properties": {
                "datetime": {"type": "string", "description": "일정 시각 (한국 시간) 'YYYY-MM-DD HH:MM' 24시간제. 예: 2026-12-05 18:30"},
                "title": {"type": "string", "description": "일정 내용. 예: 강남역 저녁 약속"},
            },
            "required": ["datetime", "title"],
        },
    }},
    {"type": "function", "function": {
        "name": "add_alarm",
        "description": "정해진 시각에 지금 대화 중인 슬랙 채널로 알람 한 번을 보낸다. '30분 뒤에 알려줘' 같은 요청에 쓴다.",
        "parameters": {
            "type": "object",
            "properties": {
                "datetime": {"type": "string", "description": "알람 시각 (한국 시간) 'YYYY-MM-DD HH:MM' 24시간제"},
                "memo": {"type": "string", "description": "알람 메모. 예: 빨래 꺼내기"},
            },
            "required": ["datetime"],
        },
    }},
    # 8회차: 지금까지 등록한 일정 · 알람 기록 보기
    {"type": "function", "function": {
        "name": "get_reminder_history",
        "description": "사용자가 지금까지 등록했던 일정 · 알람 기록을 돌려준다. 이미 지난 것, 취소한 것, 다가오는 것을 모두 포함한다. "
                       "'내 일정 알려줘', '전에 무슨 알람 맞췄었지?' 같은 질문에 쓴다.",
        "parameters": {
            "type": "object",
            "properties": {
                "period": {"type": "string", "enum": ["전체", "예정", "지난"],
                           "description": "전체: 모두, 예정: 다가오는 것만, 지난: 이미 지났거나 취소한 것만"},
            },
        },
    }},
]


# ── 7회차: 길찾기 · 버스 · 지하철 도구 (슬랙 @멘션에서 씀) ──
TRANSIT_TOOLS = [
    {"type": "function", "function": {
        "name": "find_route",
        "description": "출발지에서 도착지까지 대중교통(버스·지하철) 길찾기. 소요 시간, 요금, 환승, 타는 노선을 돌려준다.",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "출발지 이름. 예: 강남역, 서울시청, 코엑스"},
                "destination": {"type": "string", "description": "도착지 이름. 예: 판교역, 인천공항 제1터미널"},
            },
            "required": ["origin", "destination"],
        },
    }},
    {"type": "function", "function": {
        "name": "get_bus_location",
        "description": "서울 시내버스 한 노선의 실시간 차량 위치(지금 어느 정류소에 있는지). 서울 버스만 된다.",
        "parameters": {
            "type": "object",
            "properties": {"bus_number": {"type": "string", "description": "버스 번호. 예: 146, 472, 7016"}},
            "required": ["bus_number"],
        },
    }},
    {"type": "function", "function": {
        "name": "get_subway_location",
        "description": "서울 지하철 실시간 정보. 호선을 주면 열차들이 지금 어느 역에 있는지, "
                       "역 이름을 주면 그 역에 몇 분 뒤 열차가 오는지 알려준다.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string",
                                     "description": "호선 또는 역 이름. 예: '2호선', '강남', '강남 2호선'"}},
            "required": ["query"],
        },
    }},
]
TRANSIT_FUNCS = {
    "find_route": lambda args: {"result": find_route(str(args.get("origin", "")), str(args.get("destination", "")))},
    "get_bus_location": lambda args: {"result": bus_location(str(args.get("bus_number", "")))},
    "get_subway_location": lambda args: {"result": subway_location(str(args.get("query", "")))},
}


def reminder_funcs(slack) -> dict:
    """slack=(client, user_id, channel) 을 기억하는 일정 · 알람 도구 함수들."""
    client, user_id, channel = slack

    def when(args):
        return datetime.strptime(str(args.get("datetime", "")), "%Y-%m-%d %H:%M").replace(tzinfo=_KST)

    return {
        "add_schedule": lambda args: {"result": add_reminders(client, user_id, channel, "schedule", when(args),
                                                              str(args.get("title", "")))},
        "add_alarm": lambda args: {"result": add_reminders(client, user_id, channel, "alarm", when(args),
                                                           str(args.get("memo", "")))},
        "get_reminder_history": lambda args: {"result": history_text(user_id, str(args.get("period") or "전체"))},
    }


# 도구 이름 → 실제 파이썬 함수 (args 는 AI 가 정한 인자 dict)
TOOL_FUNCS = {
    "get_weather": lambda args: get_weather(),
    "get_quote": lambda args: get_quote(str(args.get("symbol", "TSLA")).upper()),
    "get_fortune": lambda args: get_fortune(),
}


def system_prompt() -> str:
    """AI 에게 주는 규칙. 오늘 날짜와 지금 시각은 AI 가 모르므로 직접 알려 줍니다."""
    now = datetime.now(KST)
    today = now.strftime("%Y년 %m월 %d일") + " " + "월화수목금토일"[now.weekday()] + "요일"
    return ("너는 슬랙의 출근길 브리핑 봇이야. 오늘은 " + today + "이고 지금은 " + now.strftime("%H:%M") + " (한국 시간)이야.\n"
            "날씨 · 주가 · 운세 질문은 반드시 도구를 불러서 확인한 뒤 답해.\n"
            "약속 · 일정 등록은 add_schedule, 알람 · '몇 분 뒤 알려줘' 는 add_alarm 도구를 써. "
            "'내일 저녁 7시' 처럼 말하면 위 날짜 기준으로 YYYY-MM-DD HH:MM 으로 바꿔서 넘겨. "
            "전에 등록한 일정 · 알람이 뭐였는지 물으면 get_reminder_history 도구를 써.\n"
            "길찾기는 find_route, 버스 위치는 get_bus_location, 지하철 위치 · 도착은 get_subway_location 도구를 써. "
            "이 도구들의 결과(result)는 이미 슬랙용으로 다듬어진 글이니 줄이지 말고 그대로 보여 준 뒤 한 줄만 덧붙여.\n"
            "도구 결과에 없는 숫자는 절대 지어내지 마. 도구가 실패하면 모른다고 말해.\n"
            "답은 한국어로 2~3문장, 핵심 숫자를 포함해서 친절하게.")


def error_message(res) -> str:
    """오류 응답에서 사람이 읽을 메시지만 꺼냅니다. (Gemini 는 [ {...} ] 리스트로 보내기도 해요)"""
    try:
        data = res.json()
        data = data[0] if isinstance(data, list) and data else data
        return data.get("error", {}).get("message", "") or res.text[:200]
    except (ValueError, AttributeError):
        return res.text[:200]


def call_llm(messages: list[dict], tools: list[dict] | None = None) -> dict | None:
    """LLM 에 한 번 요청하고 AI 의 답 메시지(dict)를 돌려줍니다. 실패하면 None.

    1회차 요청 4요소 그대로:  1. 주소 …/chat/completions  2. 방법 POST
                               3. 파라미터(본문) model + messages + tools  4. 헤더 Authorization
    """
    try:
        url = get_env("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {get_env('GEMINI_API_KEY')}"}
        body = {"model": get_env("LLM_MODEL", DEFAULT_MODEL), "messages": messages}
        if tools:
            body["tools"] = tools
        # TODO(2)
        res = requests.post(url, headers=headers, json=body, timeout=30)  # LLM 은 느려서 30초
        if res.status_code == 429:
            log.warning("AI 호출 한도 초과 (429): 1분쯤 쉬었다가 다시 시도하세요")
            return None
        if res.status_code >= 400:                     # 키가 틀리면 400 "Please pass a valid API key"
            log.error("AI 오류 (%s): %s", res.status_code, error_message(res))
            return None
        return res.json()["choices"][0]["message"]
    except (requests.RequestException, KeyError, IndexError, ValueError, RuntimeError) as e:
        log.error("AI 호출 실패: %s", e)
        return None


def run_tool(name: str, arguments: str | None, funcs: dict | None = None) -> str:
    """AI 가 고른 도구를 실제로 실행하고, 결과를 JSON 문자열로 돌려줍니다."""
    func = (funcs or TOOL_FUNCS).get(name)
    if func is None:
        return json.dumps({"error": f"없는 도구: {name}"}, ensure_ascii=False)
    try:
        args = json.loads(arguments or "{}")       # AI 가 보낸 인자는 JSON '문자열'
    except ValueError:
        args = {}
    try:
        result = func(args)
    except Exception as e:  # noqa: BLE001 - 도구 하나의 버그가 대화 전체를 멈추지 않게
        log.exception("도구 실행 실패: %s", name)
        result = None
    if result is None:
        return json.dumps({"error": "조회 실패"}, ensure_ascii=False)
    log.info("도구 실행: %s(%s)", name, args)
    return json.dumps(result, ensure_ascii=False)


def ask(question: str, max_steps: int = 3, slack=None) -> str:
    """자유 질문 하나에 답합니다. 필요하면 도구를 여러 번 부를 수 있어요.
    slack=(client, user_id, channel) 을 넘기면 일정 · 알람 도구(6회차)와 길찾기 · 버스 · 지하철 도구(7회차)도 쓸 수 있어요."""
    tools, funcs = TOOLS, TOOL_FUNCS
    if slack is not None:
        tools = TOOLS + REMINDER_TOOLS + TRANSIT_TOOLS                      # 7회차: 길찾기 · 버스 · 지하철 추가
        funcs = {**TOOL_FUNCS, **reminder_funcs(slack), **TRANSIT_FUNCS}
    messages = [{"role": "system", "content": system_prompt()},
                {"role": "user", "content": question}]
    for _ in range(max_steps):                         # 무한 반복 방지
        msg = call_llm(messages, tools)
        if msg is None:
            return "AI 응답을 받지 못했어요. 잠시 후 다시 물어봐 주세요."
        tool_calls = msg.get("tool_calls")
        # TODO(3)
        if tool_calls is None:                             # 도구가 필요 없으면 → 최종 답
            return (msg.get("content") or "").strip()
        messages.append(msg)                           # TODO(4-1) AI 메시지는 받은 그대로! (thought_signature 보존)
        for tc in tool_calls:
            # TODO(4-2)
            messages.append({"role": "tool", "tool_call_id": tc["id"],
                             "content": run_tool(tc["function"]["name"], tc["function"].get("arguments"), funcs)})
    return "질문이 복잡해서 답을 끝내지 못했어요. 조금 더 짧게 물어봐 주세요."


if __name__ == "__main__":
    print(ask(" ".join(sys.argv[1:]) or "오늘 우산 필요해?"))
