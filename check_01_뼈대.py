"""1회차 점검 스크립트.  내 my_bot 폴더에서:  python check_01.py"""
import importlib
import io
import logging
import sys
from pathlib import Path

results = []


def check(title, ok, hint=""):
    ok = bool(ok)
    results.append(ok)
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


check("파이썬 3.10 이상", sys.version_info >= (3, 10),
      f"지금 버전 {sys.version.split()[0]}. python.org 에서 3.10 이상 설치")
check("가상환경(.venv) 켜짐", sys.prefix != sys.base_prefix,
      ".venv\\Scripts\\activate (Windows) / source .venv/bin/activate (macOS)")
for pkg, mod in [("requests", "requests"), ("python-dotenv", "dotenv")]:
    try:
        importlib.import_module(mod)
        check(f"{pkg} 설치됨", True)
    except ImportError:
        check(f"{pkg} 설치됨", False, f"pip install {pkg}")

req = Path("requirements.txt")
check("requirements.txt 에 requests 있음",
      req.exists() and "requests" in req.read_text(encoding="utf-8"),
      "pip freeze > requirements.txt 또는 직접 적기")
gi = Path(".gitignore")
check(".gitignore 에 .env 있음",
      gi.exists() and ".env" in gi.read_text(encoding="utf-8").split(),
      ".gitignore 파일에 .env 한 줄 추가")
check(".env 파일 있음", Path(".env").exists(), ".env.example 을 복사해 이름을 .env 로")
check("app/ 폴더 구조", all(Path("app", f).exists() for f in
      ["__init__.py", "config.py", "stock.py", "weather.py", "fortune.py", "briefing.py", "agent.py"]),
      "exercise/app 폴더를 통째로 복사")

# config.py 동작 확인
try:
    sys.path.insert(0, str(Path.cwd()))
    config = importlib.import_module("app.config")
    try:
        config.get_env("__NO_SUCH_KEY__")
        check("get_env: 빈 값이면 RuntimeError", False, "TODO(3): raise RuntimeError(...)")
    except RuntimeError:
        check("get_env: 빈 값이면 RuntimeError", True)
    check("get_env: 기본값 사용", config.get_env("__NO_SUCH_KEY__", "abc") == "abc")
    root = logging.getLogger()
    check("logging 설정됨 (INFO)", root.level == logging.INFO and root.handlers,
          "TODO(2): logging.basicConfig(level=logging.INFO, format=...)")
except Exception as e:
    check("app/config.py 불러오기", False, f"{type(e).__name__}: {e}")

print(f"\n결과: {sum(results)}/{len(results)} 통과")
