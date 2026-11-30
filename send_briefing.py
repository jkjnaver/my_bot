"""
[4회차] 출근길 브리핑을 슬랙 웹훅으로 보냅니다. GitHub Actions 가 매일 아침 이 파일을 실행합니다.

    python send_briefing.py --dry-run   # 전송 없이 터미널에 미리보기
    python send_briefing.py             # 실제 전송 (.env 의 SLACK_WEBHOOK_URL)

종료 코드: 성공 0, 실패 1  →  1 이면 GitHub Actions 화면에 빨간 X 로 표시됩니다.
"""
import argparse
import logging
import sys

import requests

from app.briefing import build_briefing
from app.config import get_env

log = logging.getLogger("send_briefing")


def send_to_slack(text: str, url: str) -> bool:
    """웹훅 URL 로 JSON {"text": ...} 를 POST 합니다. 슬랙이 200 + "ok" 로 답하면 성공."""
    try:
        res = requests.post(url, json={"text": text}, timeout=10)
    except requests.RequestException as e:
        log.error("슬랙 전송 실패: %s", e)
        return False
    if res.status_code == 200 and res.text.strip() == "ok":
        log.info("슬랙 전송 완료")
        return True
    log.error("슬랙 응답 오류: HTTP %s %s", res.status_code, res.text[:100])
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="출근길 브리핑 보내기")
    parser.add_argument("--dry-run", action="store_true", help="전송하지 않고 미리보기만")
    args = parser.parse_args(argv)

    text = build_briefing()
    if args.dry_run:
        print(text)
        return 0
    try:
        url = get_env("SLACK_WEBHOOK_URL")
    except RuntimeError as e:
        log.error(e)
        return 1
    return 0 if send_to_slack(text, url) else 1


if __name__ == "__main__":
    sys.exit(main())
