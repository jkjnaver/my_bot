"""
[1회차] 설정 모듈: .env 읽기 + 로그 설정을 한곳에서 담당합니다.

다른 파일에서는 이렇게만 쓰면 됩니다.
    from app.config import get_env
    key = get_env("FINNHUB_API_KEY")

실행해 보기:  python -m app.config
"""
import logging
import os

from dotenv import load_dotenv

# dotenv() => .env 파일의 내용을 '환경 변수'로 읽어 옵니다. (.env 가 없으면 조용히 넘어갑니다)
load_dotenv()

# print 도 디버깅용으로 사용하지만, 대신 logging 을 쓰면 [시간] [심각도] [위치] 가 함께 남습니다.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def get_env(name: str, default: str | None = None) -> str:
    """환경 변수 값을 돌려줍니다. 값이 비어 있으면 바로 알려 줍니다(RuntimeError)."""
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(f"환경 변수 {name} 가 비어 있습니다. .env 파일을 확인하세요.")
    return value


if __name__ == "__main__":
    log = logging.getLogger("app.config")
    log.info("설정 모듈이 잘 동작합니다")
    log.warning("이건 경고 로그 예시입니다")
    log.error("이건 에러 로그 예시입니다")
