"""5회차 점검: 가짜 AI 로 도구 설명서 · LLM 요청 · Function call 흐름 · @멘션을 검사합니다.
실제 Gemini · 슬랙 · Finnhub · 기상청은 호출하지 않습니다. (키 없이 실행)

내 my_bot 폴더에서:  python check_05.py
"""
import copy
import json
import logging
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault("GEMINI_API_KEY", "test-key")  # 점검용 (내 .env 값이 있으면 그 값을 씀)
logging.disable(logging.CRITICAL)
results = {}

WEATHER = {"min": 2.0, "max": 13.0, "pop": 70, "rain": "비", "umbrella": True}
QUOTE = {"symbol": "AAPL", "price": 230.0, "change": 1.5, "percent": 0.66}
SIG = {"google": {"thought_signature": "SIG-123"}}  # Gemini 3 가 붙여 보내는 서명 (그대로 돌려줘야 함)


def check(group, title, ok, hint=""):
    ok = bool(ok)
    results.setdefault(group, []).append(ok)
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


def safe(func, *a, **k):
    try:
        return func(*a, **k)
    except Exception as e:
        return f"{type(e).__name__}: {e}"


class FakeResponse:
    def __init__(self, status, data=None):
        self.status_code, self._data = status, data or {}
        self.text = json.dumps(self._data, ensure_ascii=False)

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise agent.requests.HTTPError(f"HTTP {self.status_code}")


def tool_call(name, args, call_id="call_1"):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function", "extra_content": SIG,
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


def scripted(replies):
    """call_llm 대신 정해진 답을 차례로 돌려주는 가짜 AI. 받은 messages 를 기록합니다."""
    seen = []

    def fake(messages, tools=None):
        seen.append(copy.deepcopy(messages))
        return copy.deepcopy(replies[min(len(seen), len(replies)) - 1])
    return fake, seen


def mission1():
    g = "미션 1. 도구 + 요청"
    print("── 실습 미션 ① TOOLS 설명서와 call_llm ──")
    tools = {t["function"]["name"]: t["function"] for t in getattr(agent, "TOOLS", [])}
    check(g, "도구 3개: get_weather + get_quote + get_fortune",
          set(tools) == {"get_weather", "get_quote", "get_fortune"}, f"지금: {sorted(tools)}")
    params = tools.get("get_quote", {}).get("parameters", {})
    check(g, "get_quote 에 symbol(string) 인자", params.get("properties", {}).get("symbol", {}).get("type") == "string",
          "TODO(1) properties 에 \"symbol\": {\"type\": \"string\", ...}")
    check(g, "get_quote 는 symbol 이 필수", params.get("required") == ["symbol"], "TODO(1) \"required\": [\"symbol\"]")

    calls = []

    def fake_post(result):
        def _post(url, **kw):
            calls.append((url, kw))
            if isinstance(result, Exception):
                raise result
            return result
        return _post

    ok_body = {"choices": [{"message": {"role": "assistant", "content": "안녕하세요"}}]}
    with patch.object(agent.requests, "post", fake_post(FakeResponse(200, ok_body))):
        msg = safe(agent.call_llm, [{"role": "user", "content": "안녕"}], agent.TOOLS)
    url, kw = calls[0] if calls else ("", {})

    check(g, "주소 …/chat/completions 로 POST", url.endswith("/chat/completions"), f"TODO(2) / 지금 주소: {url!r}")
    check(g, "헤더 Authorization: Bearer <키>", str(kw.get("headers", {}).get("Authorization", "")).startswith("Bearer "),
          f"TODO(2) headers=headers / 지금: {kw.get('headers')}")
    
    body = kw.get("json") or {}

    check(g, "본문에 model + messages + tools", {"model", "messages", "tools"} <= set(body),
          f"TODO(2) json=body / 지금 키: {sorted(body)}")
    check(g, "timeout 지정", kw.get("timeout"), "TODO(2) timeout=30")
    check(g, "성공 → AI 메시지(dict)", isinstance(msg, dict) and msg.get("content") == "안녕하세요", f"지금 결과: {msg!r}")

    bad_key = [{"error": {"code": 400, "message": "Please pass a valid API key", "status": "INVALID_ARGUMENT"}}]

    with patch.object(agent.requests, "post", fake_post(FakeResponse(400, bad_key))):
        msg = safe(agent.call_llm, [{"role": "user", "content": "안녕"}])
    check(g, "400 키 오류 → None (멈추지 않음)", msg is None, f"지금 결과: {msg!r}")

    with patch.object(agent.requests, "post", fake_post(FakeResponse(429))):
        msg = safe(agent.call_llm, [{"role": "user", "content": "안녕"}])
    check(g, "429 한도 초과 → None (멈추지 않음)", msg is None, f"지금 결과: {msg!r}")
    
    with patch.object(agent.requests, "post", fake_post(agent.requests.ConnectionError())):
        msg = safe(agent.call_llm, [{"role": "user", "content": "안녕"}])
    check(g, "인터넷 끊김 → None (멈추지 않음)", msg is None, f"지금 결과: {msg!r}")


def mission2():
    g = "미션 2. Function call"
    print("\n── 실습 미션 2. ask: Function call 흐름 ──")
    with patch.dict(agent.TOOL_FUNCS, {"get_quote": lambda args: dict(QUOTE, symbol=args.get("symbol")),
                                       "get_weather": lambda args: None}):
        out = safe(agent.run_tool, "get_quote", '{"symbol": "AAPL"}')
        check(g, "run_tool: AI 가 준 인자로 실행 → JSON", isinstance(out, str) and '"AAPL"' in out, f"지금: {out!r}")
        out = safe(agent.run_tool, "get_weather", "{}")
        check(g, "run_tool: 조회 실패 → error JSON", isinstance(out, str) and "error" in out, f"지금: {out!r}")
    out = safe(agent.run_tool, "rm_rf", "{}")
    check(g, "run_tool: 없는 도구 → error JSON", isinstance(out, str) and "error" in out, f"지금: {out!r}")

    fake, seen = scripted([{"role": "assistant", "content": "  안녕하세요!  "}])
    with patch.object(agent, "call_llm", fake):
        ans = safe(agent.ask, "안녕")
    check(g, "도구가 필요 없으면 바로 답", ans == "안녕하세요!" and len(seen) == 1, f"TODO(3) / 지금: {ans!r}")

    first = tool_call("get_weather", {})
    fake, seen = scripted([first, {"role": "assistant", "content": "네, 강수확률 70%라 우산을 챙기세요."}])
    with patch.object(agent, "call_llm", fake), patch.dict(agent.TOOL_FUNCS, {"get_weather": lambda args: WEATHER}):
        ans = safe(agent.ask, "오늘 우산 필요해?")
    second = seen[1] if len(seen) > 1 else []
    check(g, "도구 결과를 읽고 최종 답", ans == "네, 강수확률 70%라 우산을 챙기세요.", f"TODO(3)(4) / 지금: {ans!r}")
    check(g, "AI 메시지를 받은 그대로 다시 보냄 (서명 포함)", first in second,
          "TODO(4-1) messages.append(msg)  ← 새로 만들지 말고 그대로")
    tool_msgs = [m for m in second if m.get("role") == "tool"]
    check(g, "role tool · tool_call_id 짝 맞추기",
          len(tool_msgs) == 1 and tool_msgs[0].get("tool_call_id") == "call_1", f"TODO(4-2) / 지금: {tool_msgs}")
    check(g, "tool 결과에 날씨 숫자 포함", bool(tool_msgs) and "70" in str(tool_msgs[0].get("content")),
          "content=run_tool(...) 결과")

    fake, seen = scripted([None])
    with patch.object(agent, "call_llm", fake):
        ans = safe(agent.ask, "안녕")
    check(g, "AI 응답 실패 → 안내 문구", isinstance(ans, str) and "받지 못했어요" in ans, f"지금: {ans!r}")
    fake, seen = scripted([tool_call("get_fortune", {})])
    with patch.object(agent, "call_llm", fake), patch.dict(agent.TOOL_FUNCS, {"get_fortune": lambda args: {"sign": "양자리"}}):
        ans = safe(agent.ask, "운세", max_steps=3)
    check(g, "도구만 계속 부르면 3번에서 멈춤", len(seen) == 3 and isinstance(ans, str) and "끝내지 못했어요" in ans,
          f"max_steps 확인 / 호출 {len(seen)}번, 답: {ans!r}")


def mission2_bot():
    g = "미션 2. @멘션"
    print("\n── 실습 미션 2. bot.py: @멘션 ──")
    try:
        import bot
    except Exception as e:
        check(g, "bot.py 불러오기", False, f"{type(e).__name__}: {e} / exercise/bot.py 를 my_bot/ 에 복사")
        return
    if not hasattr(bot, "mention_event"):
        check(g, "bot.py 에 mention_event 있음", False, "exercise/bot.py 로 교체 (기존 파일은 백업)")
        return
    asked, said = [], []
    with patch.object(bot, "ask", lambda q: asked.append(q) or f"답:{q}"):
        safe(bot.mention_event, {"text": "<@U0123ABC> 오늘 우산 필요해?", "ts": "111.1"},
             lambda **kw: said.append(kw))
    check(g, "멘션 표시 지우고 질문만 전달", asked == ["오늘 우산 필요해?"], f"TODO(1) / AI 에 간 질문: {asked}")
    check(g, "스레드로 한 번 답장", said == [{"text": "답:오늘 우산 필요해?", "thread_ts": "111.1"}],
          f"TODO(2) / 지금 답장: {said}")
    asked, said = [], []
    with patch.object(bot, "ask", lambda q: asked.append(q) or "답"):
        safe(bot.mention_event, {"text": "<@U0123ABC>", "ts": "222.2"}, lambda **kw: said.append(kw))
    check(g, "빈 멘션 → AI 호출 없이 안내", not asked and len(said) == 1 and "궁금" in said[0].get("text", ""),
          f"TODO(1) clean_question 사용 / AI 에 간 질문: {asked}")


def main():
    global agent
    try:
        from app import agent  # noqa: F401
    except Exception as e:
        print(f"[실패] app/agent.py 를 불러오지 못했어요: {type(e).__name__}: {e}")
        print("        → 3·4회차 weather.py · fortune.py 가 app/ 에 있는지, my_bot 에서 실행했는지 확인")
        return 1
    if not hasattr(agent, "ask"):
        print("[실패] app/agent.py 가 아직 1회차의 빈 파일입니다.")
        print("        → 05차시_AI봇/exercise/app/agent.py 를 my_bot/app/ 에 복사하세요.")
        return 1
    mission1()
    mission2()
    mission2_bot()
    print()
    for group, oks in results.items():
        print(f"{group}: {sum(oks)}/{len(oks)} 통과")
    total = [ok for oks in results.values() for ok in oks]
    print(f"필수 결과: {sum(total)}/{len(total)} 통과")
    if all(total):
        print('다음: python -m app.agent "오늘 우산 필요해?"  →  python bot.py 후 슬랙에서 @봇')
    return 0 if all(total) else 1


if __name__ == "__main__":
    raise SystemExit(main())
