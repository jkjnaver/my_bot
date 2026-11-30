"""
[1회차] Finnhub API 로 실시간 주가를 받아 오고, 실패해도 멈추지 않게 만듭니다.

흐름:  get_quote("TSLA")  →  dict 또는 None  →  format_quote(...)  →  사람이 읽는 문장
실행해 보기:  python -m app.stock
"""
import logging

import requests

from app.config import get_env

log = logging.getLogger(__name__)
QUOTE_URL = "https://finnhub.io/api/v1/quote"


def get_quote(symbol: str = "TSLA") -> dict | None:
    """주가 정보를 dict 로 돌려줍니다. 어떤 이유로든 실패하면 None 을 돌려줍니다."""
    try:
        res = requests.get(
            QUOTE_URL,
            params={"symbol": symbol.upper()},                        # ?symbol=TSLA
            headers={"X-Finnhub-Token": get_env("FINNHUB_API_KEY")},  # 키는 헤더에
            timeout=5,                                                # 5초 넘으면 포기
        )
        # ① 상태 코드 확인
        if res.status_code == 401:
            log.error("API 키가 잘못되었습니다 (401)")
            return None
        if res.status_code == 429:
            log.warning("요청이 너무 많습니다 (429). 잠시 후 다시 시도하세요")
            return None
        res.raise_for_status()  # 그 밖의 4xx/5xx 는 여기서 예외로 바뀝니다
        # ② 본문(JSON) 확인
        data = res.json()
    except requests.exceptions.Timeout:
        log.error("응답 시간 초과")
        return None
    except requests.exceptions.RequestException as e:  # 인터넷 끊김, 5xx 등
        log.error("접속 실패: %s", e)
        return None
    except RuntimeError as e:  # .env 에 키가 없음
        log.error(e)
        return None

    # ③ 값 검증: 없는 종목이면 200 인데도 c(현재가)가 0 으로 옵니다
    if not data or data.get("c") in (None, 0):
        log.warning("%s 종목 데이터가 없습니다", symbol)
        return None
    return {"symbol": symbol.upper(), "price": data["c"],
            "change": data["d"], "percent": data["dp"]}


def format_quote(q: dict | None) -> str:
    """get_quote 결과를 한 줄 메시지로 바꿉니다.  예) TSLA $412.30 ▼ -3.21 (-0.77%)"""
    if q is None:
        return "주가 정보를 가져오지 못했어요. 잠시 후 다시 시도해 주세요."
    arrow = "▲" if q["change"] >= 0 else "▼"
    return f"{q['symbol']} ${q['price']:,.2f} {arrow} {q['change']:+.2f} ({q['percent']:+.2f}%)"


if __name__ == "__main__":
    print(format_quote(get_quote("TSLA")))
