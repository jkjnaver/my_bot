"""3회차 점검: 샘플 데이터로 날씨 · 운세 함수를 검사합니다. 실제 기상청 API 는 호출하지 않습니다.

내 my_bot 폴더에서:  python check_03.py
"""
import json
import logging
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ["MY_BIRTHDAY"] = "03-21"  # 점검용 생일 (내 .env 값은 바꾸지 않습니다)
logging.disable(logging.CRITICAL)    # 검사 중 로그는 숨기기

KST = timezone(timedelta(hours=9))
SAMPLE = Path("samples/forecast_20261127.json")
results = {}  # 미션 이름 → [True/False ...]


def check(group, title, ok, hint="", optional=False):
    ok = bool(ok)
    if not optional:
        results.setdefault(group, []).append(ok)
    label = "통과" if ok else ("도전" if optional else "실패")
    print(f"[{label}] {title}" + ("" if ok else f"\n        → {hint}"))


def safe(func, *a, **k):
    try:
        return func(*a, **k)
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def main():
    try:
        from app import fortune, weather
    except Exception as e:
        print(f"[실패] app/weather.py, app/fortune.py 를 불러오지 못했어요: {type(e).__name__}: {e}")
        print("my_bot 에서 실행했는지, app/ 안에 config.py 가 있는지 확인하세요.")
        return 1
    if not hasattr(weather, "latest_base"):
        print("[실패] app/weather.py 가 아직 1회차의 빈 파일입니다.")
        print("        → 03차시_데이터처리/exercise/app/weather.py 를 my_bot/app/ 에 복사하세요.")
        return 1

    print("── 실습 미션 ① latest_base: 가장 최근 발표 시각 ──")
    m1 = "미션 ①"
    for (h, m), expect in [((8, 5), ("20261127", "0500")), ((8, 15), ("20261127", "0800")),
                           ((1, 0), ("20261126", "2300")), ((23, 30), ("20261127", "2300"))]:
        got = safe(weather.latest_base, datetime(2026, 11, 27, h, m, tzinfo=KST))
        check(m1, f"{h:02d}:{m:02d} 실행 → {expect}", got == expect, f"TODO(1)(2) / 지금 결과: {got}")

    print("\n── 실습 미션 ② summarize · format_weather: 데이터 처리 4단계 ──")
    m2 = "미션 ② 날씨"
    if not SAMPLE.exists():
        check(m2, "samples/forecast_20261127.json 있음", False,
              "exercise/samples/ 의 json 파일을 my_bot/samples/ 에 복사하세요")
        w = None
    else:
        data = json.loads(SAMPLE.read_text(encoding="utf-8"))
        items = data["response"]["body"]["items"]["item"]
        w = safe(weather.summarize, items, today="20261127")
    ok = isinstance(w, dict)
    if SAMPLE.exists():
        check(m2, "결과가 dict", ok, f"TODO(3-1)~(3-3) 확인 / 지금 결과: {w}")
    v = w if ok else {}  # summarize 가 실패해도 항목 수는 그대로 세기
    check(m2, "내일(25도) 예보는 빼고 오늘만 → 최고 13도", v.get("max") == 13,
          f"TODO(3-1) 고르기 / max={v.get('max')}")
    check(m2, "이상값 104도 제외 → 최저 2도", v.get("min") == 2, f"TODO(3-2)(3-3) 바꾸기 · 검증 / min={v.get('min')}")
    check(m2, "최대 강수확률 70", v.get("pop") == 70, f"pop={v.get('pop')}")
    check(m2, "강수 형태 '비', 우산 필요", v.get("rain") == "비" and v.get("umbrella") is True,
          f"rain={v.get('rain')}, umbrella={v.get('umbrella')}")
    check(m2, "빈 리스트 → None (멈추지 않음)", safe(weather.summarize, [], today="20261127") is None,
          "if not temps: return None 확인")
    msg = safe(weather.format_weather, w) if ok else ""
    check(m2, "format_weather 한 줄 메시지", isinstance(msg, str) and "2~13°C" in msg and "우산 꼭" in msg,
          f"TODO(4) / 지금 결과: {msg!r}")
    none_msg = safe(weather.format_weather, None)
    check(m2, "format_weather(None) → 안내 문구", isinstance(none_msg, str) and "못했어요" in none_msg)

    print("\n── 실습 미션 ② 운세: 별자리 · 씨앗(seed) ──")
    m3 = "미션 ② 운세"
    if not hasattr(fortune, "zodiac_sign"):
        check(m3, "app/fortune.py 복사", False,
              "03차시_데이터처리/exercise/app/fortune.py 를 my_bot/app/ 에 복사하세요")
    else:
        for (mo, d), expect in [((3, 20), "물고기자리"), ((3, 21), "양자리"), ((12, 25), "염소자리"),
                                ((1, 1), "염소자리"), ((8, 23), "처녀자리")]:
            got = safe(fortune.zodiac_sign, mo, d)
            check(m3, f"{mo}월 {d}일 → {expect}", got == expect, f"TODO(1) / 지금 결과: {got}")
        a = safe(fortune.daily_fortune, "양자리", date(2026, 11, 27))
        b = safe(fortune.daily_fortune, "양자리", date(2026, 11, 27))
        check(m3, "같은 날 · 같은 별자리 → 같은 운세", isinstance(a, dict) and a == b, "TODO(2) 씨앗(seed) 사용")
        days = {safe(fortune.daily_fortune, "양자리", date(2026, 11, d)).get("message", "")
                for d in range(1, 15)} if isinstance(a, dict) else set()
        check(m3, "날짜가 바뀌면 운세도 바뀜", len(days) > 1, "씨앗에 날짜를 넣었는지 확인")
        g = safe(fortune.get_fortune, date(2026, 11, 27))
        check(m3, "get_fortune: MY_BIRTHDAY 03-21 → 양자리", isinstance(g, dict) and g.get("sign") == "양자리",
              f"TODO(1) 확인 / 지금 결과: {g}")
        check(m3, "나만의 운세 문구 5개 추가 (13개 이상)", len(getattr(fortune, "MESSAGES", [])) >= 13,
              f"TODO(3) 지금 {len(getattr(fortune, 'MESSAGES', []))}개", optional=True)

    print()
    for group, oks in results.items():
        print(f"{group}: {sum(oks)}/{len(oks)} 통과")
    total = [ok for oks in results.values() for ok in oks]
    print(f"필수 결과: {sum(total)}/{len(total)} 통과")
    if all(total):
        print("다음: 실제 데이터로  python -m app.weather  /  python -m app.fortune")
    return 0 if all(total) else 1


if __name__ == "__main__":
    raise SystemExit(main())
