"""
[3회차] 기상청 단기예보(getVilageFcst)로 오늘 날씨를 요약합니다.

흐름:  latest_base() → fetch_forecast() → summarize() → format_weather()
         발표 시각       원본 데이터 받기     4단계 처리      한 줄 메시지
실행해 보기:  python -m app.weather
"""
import logging
from datetime import datetime, timedelta, timezone

import requests

from app.config import get_env

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))  # 4회차 GitHub Actions 서버는 UTC 라서 한국 시간을 직접 지정
URL = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
BASE_HOURS = [2, 5, 8, 11, 14, 17, 20, 23]  # 하루 8번 발표
PTY_TEXT = {"0": "없음", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}


def latest_base(now: datetime | None = None) -> tuple[str, str]:
    """가장 최근 발표 시각 (base_date, base_time). 발표 후 약 10분 뒤부터 조회됩니다."""
    now = (now or datetime.now(KST)) - timedelta(minutes=10)  # 발표 후 10분은 아직 데이터 없음
    hours = [h for h in BASE_HOURS if h <= now.hour]
    if not hours:  # 00:00 ~ 02:10 → 전날 23시 발표를 써야 함
        now -= timedelta(days=1)
        return now.strftime("%Y%m%d"), "2300"
    return now.strftime("%Y%m%d"), f"{hours[-1]:02d}00"


def fetch_forecast(nx: int, ny: int) -> list[dict]:
    """기상청 API 를 호출해 예보 항목 목록을 돌려줍니다. 실패하면 빈 리스트."""
    base_date, base_time = latest_base()
    try:
        params = {"serviceKey": get_env("KMA_SERVICE_KEY"), "pageNo": 1, "numOfRows": 1000,
                  "dataType": "JSON", "base_date": base_date, "base_time": base_time,
                  "nx": nx, "ny": ny}
        res = requests.get(URL, params=params, timeout=10)   # ① 상태 코드
        res.raise_for_status()
        body = res.json()["response"]                         # ② 본문
        if body["header"]["resultCode"] != "00":              # ③ 결과 코드: 200 이어도 "00" 이 아니면 실패
            log.error("기상청 오류: %s", body["header"]["resultMsg"])
            return []
        return body["body"]["items"]["item"]
    except (requests.RequestException, KeyError, ValueError, RuntimeError) as e:
        log.error("날씨 조회 실패: %s", e)  # 키 오류 때는 JSON 대신 XML 이 와서 ValueError
        return []


def summarize(items: list[dict], today: str | None = None) -> dict | None:
    """데이터 처리 4단계: 1) 고르기 2) 바꾸기 3) 검증 4) 요약"""
    today = today or datetime.now(KST).strftime("%Y%m%d")
    temps, pops, ptys = [], [], set()
    for it in items:
        if it["fcstDate"] != today:                 # 1) 오늘 예보만 고르기
            continue
        cat, val = it["category"], it["fcstValue"]
        if cat == "TMP":
            t = float(val)                          # 2) 문자열 → 숫자
            if -50 <= t <= 50:                      # 3) 이상값(예: 104도) 제외
                temps.append(t)
        elif cat == "POP":
            pops.append(int(val))
        elif cat == "PTY" and val != "0":
            ptys.add(PTY_TEXT.get(val, "강수"))     # set: 중복 없이 모으기
    if not temps:
        return None
    max_pop = max(pops, default=0)                  # 4) 요약
    return {"min": min(temps), "max": max(temps), "pop": max_pop,
            "rain": ", ".join(sorted(ptys)) or "없음",
            "umbrella": max_pop >= 60 or bool(ptys)}


def get_weather() -> dict | None:
    """내 동네(.env 의 NX, NY) 오늘 날씨 요약. 4회차 브리핑 · 5회차 AI 도구로도 쓰입니다."""
    return summarize(fetch_forecast(int(get_env("NX", "60")), int(get_env("NY", "127"))))


def format_weather(w: dict | None) -> str:
    """summarize 결과를 한 줄 메시지로.  예) 기온 2~13°C · 강수확률 최대 70% · 강수 비 → 우산 꼭 챙기세요 ☔"""
    if w is None:
        return "날씨 정보를 가져오지 못했어요."
    tip = "우산 꼭 챙기세요 ☔" if w["umbrella"] else "우산은 필요 없어요"
    return (f"기온 {w['min']:.0f}~{w['max']:.0f}°C · 강수확률 최대 {w['pop']}% "
            f"· 강수 {w['rain']} → {tip}")


if __name__ == "__main__":
    print(format_weather(get_weather()))
