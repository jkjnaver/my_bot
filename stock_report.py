"""1회차 실습: 관심 종목 여러 개를 한 번에 출력하기.  실행: python stock_report.py"""
from app.stock import format_quote, get_quote

MY_SYMBOLS = ["TSLA", "AAPL", "NVDA"]  # 내 관심 종목으로 바꿔 보세요


def build_report(symbols: list[str]) -> str:
    # TODO(1): 컴프리헨션으로 종목마다 format_quote(get_quote(s)) 를 만든 리스트
    lines = []
    # TODO(2): "\n".join(...) 으로 여러 줄 메시지 만들기
    return ""


def rising_only(symbols: list[str]) -> str:
    """도전: 상승한(change > 0) 종목만 출력하기"""
    # TODO(도전): get_quote 결과가 None 이 아니고 change > 0 인 것만 골라 format_quote
    return "도전 과제를 풀어 보세요"


if __name__ == "__main__":
    print("== 관심 종목 ==")
    print(build_report(MY_SYMBOLS))
    print("\n== 상승 종목만 ==")
    print(rising_only(MY_SYMBOLS))
