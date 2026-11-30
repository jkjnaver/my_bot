"""1회차 점검: 키 없이도 '성공 · 키 오류 · 한도 초과 · 시간 초과 · 없는 종목'을 흉내 내서 검사합니다.

내 my_bot 폴더에서:  python check_01.py
"""
import json
import logging
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault("FINNHUB_API_KEY", "test-key")  # 키가 없어도 검사할 수 있게
logging.disable(logging.CRITICAL)                      # 검사 중 로그는 숨기기

from app import stock  # noqa: E402

SAMPLE = json.loads(Path("samples/quote_TSLA.json").read_text(encoding="utf-8"))
results = []


def check(title, ok, hint=""):
    ok = bool(ok)
    results.append(ok)
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


class FakeResponse:
    """requests.get 이 돌려주는 응답을 흉내 낸 가짜 객체"""
    def __init__(self, status, data=None):
        self.status_code, self._data = status, data

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code} Error")


def fake_get(result):
    def _get(*args, **kwargs):
        if isinstance(result, Exception):
            raise result
        _get.kwargs = kwargs
        return result
    return _get


def run(result, symbol="tsla"):
    stock.requests.get = fake_get(result)
    try:
        return stock.get_quote(symbol), None
    except Exception as e:
        return None, e


real_get = requests.get

q, err = run(FakeResponse(200, SAMPLE))
check("성공(200) → dict 반환", isinstance(q, dict) and q.get("price") == 412.3,
      f"TODO(1) requests.get 호출 확인 / 오류: {err!r}")
kw = getattr(stock.requests.get, "kwargs", {})
check("요청에 params · headers · timeout 포함",
      kw.get("params") == {"symbol": "TSLA"} and "X-Finnhub-Token" in kw.get("headers", {})
      and kw.get("timeout"), "TODO(1) 힌트의 세 가지를 모두 넣었는지 확인")
check("종목 이름 대문자로", isinstance(q, dict) and q.get("symbol") == "TSLA",
      "symbol.upper() 를 쓰고 있는지 확인")

for title, result, hint in [
    ("키 오류(401) → None", FakeResponse(401, {"error": "Invalid API key"}), "TODO(2) 401 처리"),
    ("한도 초과(429) → None", FakeResponse(429, {"error": "limit"}), "TODO(2) 429 처리"),
    ("서버 오류(500) → None", FakeResponse(500, {}), "raise_for_status + except RequestException"),
    ("없는 종목(c=0) → None", FakeResponse(200, {"c": 0, "d": None, "dp": None}), "TODO(3) 값 검증"),
    ("시간 초과 → None", requests.exceptions.Timeout(), "except requests.exceptions.Timeout"),
    ("인터넷 끊김 → None", requests.exceptions.ConnectionError(), "except RequestException"),
]:
    q, err = run(result)
    check(title + " (멈추지 않음)", q is None and err is None,
          f"{hint} / 지금 결과: {q!r} {err!r}")

stock.requests.get = real_get
sample_q = {"symbol": "TSLA", "price": 412.3, "change": -3.21, "percent": -0.7726}
check("format_quote 하락 → TSLA $412.30 ▼ -3.21 (-0.77%)",
      stock.format_quote(sample_q) == "TSLA $412.30 ▼ -3.21 (-0.77%)",
      f"TODO(4) 지금 결과: {stock.format_quote(sample_q)!r}")
up = {"symbol": "NVDA", "price": 1234.5, "change": 5.0, "percent": 0.41}
check("format_quote 상승 → NVDA $1,234.50 ▲ +5.00 (+0.41%)",
      stock.format_quote(up) == "NVDA $1,234.50 ▲ +5.00 (+0.41%)",
      f"TODO(4) 지금 결과: {stock.format_quote(up)!r}")
check("format_quote(None) → 안내 문구", isinstance(stock.format_quote(None), str))

print(f"\n결과: {sum(results)}/{len(results)} 통과")
if all(results):
    print("이제 진짜로 실행해 보세요:  python -m app.stock")
