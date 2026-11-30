"""4회차 점검: 브리핑 · 웹훅 전송 · /briefing · Git · GitHub Actions 설정을 검사합니다.
실제 슬랙 · Finnhub · 기상청은 호출하지 않습니다.

내 my_bot 폴더에서:  python check_04.py
"""
import io
import logging
import os
import re
import subprocess
import sys
import traceback
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
logging.disable(logging.CRITICAL)
results = {}

WEATHER = {"min": 2.0, "max": 13.0, "pop": 70, "rain": "비", "umbrella": True}
QUOTES = {"TSLA": {"symbol": "TSLA", "price": 412.3, "change": -3.21, "percent": -0.77},
          "AAPL": {"symbol": "AAPL", "price": 230.0, "change": 1.5, "percent": 0.66}}
FORTUNE = {"sign": "양자리", "message": "미뤄 둔 일을 끝내기 좋은 날", "score": 87, "color": "초록"}
TITLE = "☀️ 11월 30일(월) 출근길 브리핑"


def check(group, title, ok, hint=""):
    ok = bool(ok)
    results.setdefault(group, []).append(ok)
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


def safe(func, *a, **k):
    try:
        return func(*a, **k)
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def import_hint(e, copy_hint):
    """불러오기 실패 원인을 파일:줄 과 함께 알려 줍니다."""
    where = ""
    for fr in reversed(traceback.extract_tb(e.__traceback__)):
        if Path(fr.filename).resolve().is_relative_to(Path.cwd().resolve()):
            where = f" ({Path(fr.filename).name} {fr.lineno}번째 줄: {(fr.line or '').strip()})"
            break
    msg = f"{type(e).__name__}: {e}{where}"
    if "my_bot" in str(e):
        return msg + "\n        → 'from my_bot.app…' 을 'from app.…' 으로 고치세요 (VS Code 자동 import 가 넣는 경우가 많아요)"
    return msg + f"\n        → {copy_hint}"


def fake_fortune():
    """내 fortune.py 의 daily_fortune 결과 모양 그대로 가짜 운세를 만듭니다 (dict 키가 달라도 OK)."""
    try:
        from app import fortune
        f = fortune.daily_fortune("양자리", date(2026, 11, 30))
        if isinstance(f, dict):
            return lambda today=None: f
    except Exception:
        pass
    return lambda today=None: FORTUNE


def fortune_line(text):
    lines = text.splitlines() if isinstance(text, str) else []
    idx = [i for i, ln in enumerate(lines) if "운세" in ln and ln.startswith("*")]
    return lines[idx[0] + 1] if idx and idx[0] + 1 < len(lines) else "(운세 줄 없음)"


class FakeResponse:
    def __init__(self, status, text):
        self.status_code, self.text = status, text


def run_briefing(briefing, weather=WEATHER, quote_error=False):
    def fake_quote(symbol):
        if quote_error and symbol == "TSLA":
            raise ValueError("테스트용 예외")
        return QUOTES.get(symbol)
    with patch.object(briefing, "get_weather", lambda: weather), \
         patch.object(briefing, "get_quote", fake_quote), \
         patch.object(briefing, "get_fortune", fake_fortune()):
        return safe(briefing.build_briefing, ["TSLA", "AAPL"], date(2026, 11, 30))


def mission1():
    g = "미션 ① 브리핑"
    print("── 실습 미션 ① app/briefing.py: 세 기능을 한 통으로 ──")
    try:
        from app import briefing
    except Exception as e:
        check(g, "app/briefing.py 불러오기", False,
              import_hint(e, "3회차 weather.py · fortune.py(get_fortune 포함)가 app/ 에 있는지 확인"))
        return
    if not hasattr(briefing, "build_briefing"):
        check(g, "app/briefing.py 복사", False, "04차시_브리핑봇/exercise/app/briefing.py 를 my_bot/app/ 에 복사")
        return
    got = safe(briefing.briefing_title, date(2026, 11, 30))
    check(g, f"제목 → {TITLE}", got == TITLE, f"TODO(1) / 지금 결과: {got!r}")
    text = run_briefing(briefing)
    lines = text.splitlines() if isinstance(text, str) else []
    check(g, "결과가 여러 줄 문자열", len(lines) >= 8, f"TODO(3) \"\\n\".join(lines) / 지금 결과: {text!r}"[:200])
    check(g, "날씨 한 줄 포함", any("2~13°C" in ln for ln in lines), "format_weather(get_weather()) 확인")
    stocks = [ln.split()[0] for ln in lines if ln.startswith(("TSLA", "AAPL"))]
    check(g, "주가 TSLA · AAPL 순서대로 두 줄", stocks == ["TSLA", "AAPL"], f"TODO(2) 컴프리헨션 / 지금: {stocks}")
    check(g, "운세 한 줄 포함", "양자리" in fortune_line(text),
          f"지금 운세 줄: {fortune_line(text)!r} / '만들지 못했어요' 면 3회차 fortune.py 의 format_fortune 확인")
    t2 = run_briefing(briefing, weather=None)
    check(g, "날씨 실패(None)여도 주가 · 운세는 그대로", isinstance(t2, str) and "가져오지 못했어요" in t2
          and "AAPL" in t2 and "양자리" in fortune_line(t2),
          f"날씨 줄: format_weather(None) 안내 문구 / 운세 줄: {fortune_line(t2)!r}")
    t3 = run_briefing(briefing, quote_error=True)
    check(g, "TSLA 에서 예외가 나도 멈추지 않음", isinstance(t3, str) and "TSLA 조회 실패" in t3 and "AAPL" in t3,
          "TODO(2) 에서 safe(...) 로 감쌌는지 확인")


def mission1_send():
    g = "미션 ① 전송"
    print("\n── 실습 미션 ① send_briefing.py: 웹훅으로 보내기 ──")
    if not Path("send_briefing.py").exists():
        check(g, "send_briefing.py 복사", False, "exercise/send_briefing.py 를 my_bot/ 에 복사")
        return
    try:
        import send_briefing as sb
    except Exception as e:
        check(g, "send_briefing.py 불러오기", False, import_hint(e, "exercise/send_briefing.py 를 my_bot/ 에 복사"))
        return
    calls = []

    def fake_post(result):
        def _post(url, **kw):
            calls.append((url, kw))
            if isinstance(result, Exception):
                raise result
            return result
        return _post

    with patch.object(sb.requests, "post", fake_post(FakeResponse(200, "ok"))):
        ok = safe(sb.send_to_slack, "테스트", "https://hooks.slack.com/services/T/B/X")
    kw = calls[0][1] if calls else {}
    check(g, "200 ok → True", ok is True, f"TODO(1)(2) / 지금 결과: {ok!r}")
    check(g, "json={'text': ...} · timeout 포함", kw.get("json") == {"text": "테스트"} and kw.get("timeout"),
          f"TODO(1) / 지금 인자: {kw}")
    with patch.object(sb.requests, "post", fake_post(FakeResponse(404, "no_service"))):
        ok = safe(sb.send_to_slack, "테스트", "https://hooks.slack.com/services/T/B/X")
    check(g, "404 → False (멈추지 않음)", ok is False, f"TODO(2) / 지금 결과: {ok!r}")
    with patch.object(sb.requests, "post", fake_post(sb.requests.ConnectionError())):
        ok = safe(sb.send_to_slack, "테스트", "https://hooks.slack.com/services/T/B/X")
    check(g, "인터넷 끊김 → False (멈추지 않음)", ok is False, f"지금 결과: {ok!r}")
    out = io.StringIO()
    with patch.object(sb, "build_briefing", lambda: TITLE), redirect_stdout(out):
        code = safe(sb.main, ["--dry-run"])
    check(g, "--dry-run → 전송 없이 미리보기 (0)", code == 0 and TITLE in out.getvalue(), f"지금 결과: {code!r}")


def mission1_bot():
    g = "미션 ① /briefing"
    print("\n── 실습 미션 ① bot.py: /briefing 명령 ──")
    try:
        import bot
    except Exception as e:
        check(g, "bot.py 불러오기", False, import_hint(e, "exercise/bot.py 를 my_bot/ 에 복사"))
        return
    if not hasattr(bot, "briefing_command"):
        check(g, "bot.py 에 briefing_command 있음", False, "exercise/bot.py 로 교체 (기존 파일은 백업)")
        return
    events = []
    with patch.object(bot, "build_briefing", lambda symbols=None: f"브리핑:{symbols}"):
        safe(bot.briefing_command, lambda: events.append(("ack", None)),
             lambda m: events.append(("respond", m)), {"text": ""})
    check(g, "ack() 를 먼저 한 번", events[:1] == [("ack", None)] and events.count(("ack", None)) == 1,
          "TODO(1): ack() 를 함수 첫 줄로")
    replies = [m for e, m in events if e == "respond"]
    check(g, "브리핑으로 한 번 답장", replies == ["브리핑:None"], f"TODO(2) / 지금 답장: {replies}")


def mission2():
    g = "미션 ② 배포"
    print("\n── 실습 미션 ② Git · GitHub Actions ──")
    if not Path(".github").exists() and not Path(".git").exists():
        print("(아직 시작 전: .github 폴더와 git init 이 없어 건너뜁니다 → 실습 미션 ② 에서 다시 실행)")
        return
    gi = Path(".gitignore")
    words = gi.read_text(encoding="utf-8").split() if gi.exists() else []
    check(g, ".gitignore 에 .env", ".env" in words, ".gitignore 에 .env 한 줄")
    check(g, ".gitignore 에 .py12_venv/", any(w.rstrip("/") == ".py12_venv" for w in words),
          ".gitignore 에 .py12_venv/ 한 줄 (1회차 파일에는 .venv/ 만 있었어요)")
    try:
        tracked = subprocess.run(["git", "ls-files", ".env", ".py12_venv"], capture_output=True, text=True)
        in_repo = tracked.returncode == 0
        check(g, "git 저장소 만들기 (git init)", in_repo, "my_bot 에서 git init")
        check(g, ".env · 가상환경이 Git 기록에 없음", in_repo and tracked.stdout.strip() == "",
              "git rm -r --cached .env .py12_venv → 커밋 → 키 재발급!")
    except FileNotFoundError:
        check(g, "git 명령 찾기", False,
              "git 이 없거나 PATH 에 없어요 → git-scm.com 설치 후 VS Code 를 완전히 껐다 켜기 (새 터미널만으로는 부족)")
        check(g, ".env · 가상환경이 Git 기록에 없음", False, "git 설치 후 다시 확인")

    wf = Path(".github/workflows/briefing.yml")
    check(g, ".github/workflows/briefing.yml 위치", wf.exists(),
          "exercise/.github 폴더째 my_bot/ 에 복사 (숨김 폴더 주의)")
    raw = wf.read_text(encoding="utf-8") if wf.exists() else ""
    text = "\n".join(line.split("#")[0] for line in raw.splitlines())  # 주석(#) 은 빼고 검사
    m = re.search(r'cron:\s*["\']([^"\']+)["\']', text)
    tz = re.search(r'timezone:\s*["\']?Asia/Seoul', text)
    cron_ok, why = False, "cron 줄을 찾지 못했어요"
    if m:
        parts = m.group(1).split()
        if len(parts) == 5 and parts[0].isdigit() and parts[1].isdigit():
            hour = int(parts[1])
            if tz:
                cron_ok = hour < 9 and parts[4] == "1-5"
                why = f"한국 시간 기준 9시 전 · 요일 1-5 인지 / 지금: {m.group(1)}"
            else:
                cron_ok = hour in (21, 22, 23) and parts[4] == "0-4"
                why = (f"timezone: \"Asia/Seoul\" 을 넣거나, UTC 로 바꿔 쓰기(KST-9시간, 요일 0-4)"
                       f" / 지금: {m.group(1)}")
    check(g, "cron: 평일 아침 9시 전 (한국 시간)", cron_ok, f"TODO(1) {why}")
    check(g, "workflow_dispatch (수동 실행 버튼)", "workflow_dispatch" in text, "on: 아래 workflow_dispatch: 한 줄")
    need = ["FINNHUB_API_KEY", "KMA_SERVICE_KEY", "SLACK_WEBHOOK_URL"]
    missing = [n for n in need if f"secrets.{n}" not in text]
    check(g, "Secrets 세 개 연결", not missing, f"TODO(2) 빠진 것: {missing}")
    leaked = re.search(r"hooks\.slack\.com/services/|xox[bp]-|xapp-", raw)
    check(g, "워크플로 파일에 키 · URL 원문 없음", wf.exists() and not leaked,
          "키 원문은 지우고 ${{ secrets.이름 }} 으로! (이미 push 했다면 재발급)")


def main():
    mission1()
    mission1_send()
    mission1_bot()
    mission2()
    print()
    for group, oks in results.items():
        print(f"{group}: {sum(oks)}/{len(oks)} 통과")
    total = [ok for oks in results.values() for ok in oks]
    print(f"필수 결과: {sum(total)}/{len(total)} 통과")
    if "미션 ② 배포" not in results:
        print("미션 ① 이 모두 통과했다면 다음은 Git · GitHub Actions (실습 미션 ②)" if all(total) else "")
    elif all(total):
        print("다음: GitHub Actions 탭 → morning-briefing → Run workflow 로 슬랙 도착 확인")
    return 0 if all(total) else 1


if __name__ == "__main__":
    raise SystemExit(main())
