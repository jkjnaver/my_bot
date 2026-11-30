"""[4회차 실습] TODO(1)~(3) 을 채우세요.  점검: python check_04.py

[4회차] 주가 + 날씨 + 운세를 출근길 브리핑 메시지 한 통으로 합칩니다.

흐름:  build_briefing()  →  세 기능 함수 호출  →  섹션마다 한 줄  →  "\n".join(...)
원칙:  하나가 실패해도 나머지는 보낸다 (각 기능은 실패하면 None → format_* 이 안내 문구로)
실행해 보기:  python -m app.briefing
"""
import logging
import os
from datetime import date, datetime, timedelta, timezone

from app.fortune import format_fortune, get_fortune
from app.stock import format_quote, get_quote
from app.weather import format_weather, get_weather

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))  # GitHub Actions 서버는 UTC → 한국 날짜로 제목을 만들기
WEEKDAYS = "월화수목금토일"          # date.weekday(): 월요일 0 ~ 일요일 6


def briefing_title(today: date) -> str:
    """예) ☀️ 11월 30일(월) 출근길 브리핑"""
    # TODO(1): 요일 글자를 WEEKDAYS[today.weekday()] 로 꺼내 제목을 완성하세요.
    #          목표: "☀️ 11월 30일(월) 출근길 브리핑"
    day = WEEKDAYS[today.weekday()]
    return f"☀️ {today.month}월 {today.day}일({day}) 출근길 브리핑"


def my_symbols() -> list[str]:
    """.env 의 MY_SYMBOLS(쉼표 구분, 예: TSLA,AAPL) → ["TSLA", "AAPL"]. 없으면 TSLA."""
    raw = os.getenv("MY_SYMBOLS") or "TSLA"
    return [s.strip().upper() for s in raw.split(",") if s.strip()] or ["TSLA"]


def safe(make, fallback: str) -> str:
    """make() 가 예상 못 한 예외를 내도 브리핑 전체가 멈추지 않도록 함."""
    try:
        return make()
    except Exception:  # noqa: BLE001 - 한 섹션의 버그가 아침 메시지 전체를 막지 않도록
        log.exception("브리핑 섹션 실패")
        return fallback


def build_briefing(symbols: list[str] | None = None, today: date | None = None) -> str:
    """출근길 브리핑 메시지(여러 줄 문자열)를 만든다"""
    today = today or datetime.now(KST).date()
    symbols = symbols or my_symbols()
    # TODO(2): symbols 의 종목마다 한 줄씩 만드는 리스트 컴프리헨션 (1회차 stock_report.py 와 같은 모양)
    #   한 줄 = safe(lambda s=s: format_quote(get_quote(s)), f"{s} 조회 실패")
    stock_lines = [safe(lambda s=s: format_quote(get_quote(s)),f"{s} 조회 실패") for s in symbols]
    lines = [
        briefing_title(today),
        "",
        "*🌦 날씨*",
        safe(lambda: format_weather(get_weather()), "날씨 정보를 가져오지 못했어요."),
        "",
        "*📈 주가*",
        *stock_lines,
        "",
        "*🔮 오늘의 운세*",
        safe(lambda: format_fortune(get_fortune(today)), "운세를 만들지 못했어요."),
    ]
    # TODO(3): lines 를 줄바꿈("\n")으로 합친 문자열 하나를 돌려주세요.  (3회차 한 줄 코드 8번)
    return "\n".join(lines)


if __name__ == "__main__":
    print(build_briefing())
