"""my_bot에서 python check_02.py. 실제 Slack과 Finnhub는 호출하지 않습니다."""
from unittest.mock import patch

SAMPLE = {
    "TSLA": {"symbol": "TSLA", "price": 412.3, "change": -3.21, "percent": -0.77},
    "AAPL": {"symbol": "AAPL", "price": 230.0, "change": 1.5, "percent": 0.66},
}
NO_QUOTE = "주가 정보를 가져오지 못했어요. 잠시 후 다시 시도해 주세요."


def run_command(bot, payload):
    calls = []

    def fake_get_quote(symbol):
        calls.append(("quote", symbol))
        return SAMPLE.get(symbol)

    with patch.object(bot, "get_quote", fake_get_quote):
        bot.stock_command(
            lambda: calls.append(("ack", None)),
            lambda message: calls.append(("respond", message)),
            payload,
        )
    return calls


def replies(calls):
    return [value for event, value in calls if event == "respond"]


def main():
    try:
        import bot
    except (ImportError, SyntaxError) as exc:
        print(f"[실패] bot.py 또는 1회차 모듈을 불러오지 못했어요: {exc}")
        print("my_bot에 bot.py와 app/이 있는지, 가상환경에서 라이브러리를 설치했는지 확인하세요.")
        return 1

    def run(payload):
        try:
            return run_command(bot, payload)
        except Exception as exc:
            print(f"  함수 실행 오류: {type(exc).__name__}: {exc}")
            return []

    tsla = run({"text": "tsla"})
    unknown = run({"text": "XXXX"})
    checks = [
        ("조회보다 먼저 ack()를 한 번 호출", tsla[:1] == [("ack", None)] and
         tsla.count(("ack", None)) == 1, "TODO(1): ack()를 함수 첫 줄로"),
        ("소문자 tsla → TSLA 조회", ("quote", "TSLA") in tsla, "TODO(2): command.get('text') 확인"),
        ("TSLA 주가를 한 번만 답장", len(replies(tsla)) == 1 and
         "TSLA $412.30" in replies(tsla)[0], "TODO(3): get_quote → format_quote → respond"),
        ("빈 문자열·공백·text 누락 → TSLA", all(
            ("quote", "TSLA") in events and len(replies(events)) == 1 and
            "TSLA $412.30" in replies(events)[0]
            for events in [run({"text": ""}), run({"text": "   "}), run({})]
        ), "parse_symbols의 기본값과 command.get 확인"),
        ("XXXX → 안내 문구", replies(unknown) == [NO_QUOTE], "format_quote(None)의 반환값을 확인"),
    ]
    passed = 0
    for title, ok, hint in checks:
        print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f" → {hint}"))
        passed += int(ok)
    print(f"필수 결과: {passed}/{len(checks)} 통과")
    if passed == len(checks):
        print("다음: Slack 설치가 끝났다면 python bot.py로 연결하세요.")
    multi = replies(run({"text": "tsla aapl"}))
    both = len(multi) == 1 and ["TSLA", "AAPL"] == [line.split()[0] for line in multi[0].splitlines() if line]
    print("[도전 통과] TSLA와 AAPL을 한 메시지에 답장" if both else "[선택 도전] 여러 종목 답장")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
