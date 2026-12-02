"""4회차 정답: /stock + /briefing 두 명령에 답하는 슬랙 봇 (Socket Mode).

/stock TSLA  → 2회차 주가 답장 (그대로)
/briefing    → 오늘의 출근길 브리핑 (4회차 추가)
"""
import sys

from app.briefing import build_briefing
from app.config import get_env
from app.stock import format_quote, get_quote


def parse_symbols(text: str | None) -> list[str]:
    """입력이 비거나 공백뿐이면 TSLA, 아니면 첫 세 단어를 대문자로."""
    words = (text or "").upper().split()
    return words[:3] or ["TSLA"]


def stock_command(ack, respond, command):
    ack()  # 1. 주가를 조회하기 전에 먼저 명령 받았음을 알립니다.
    symbols = parse_symbols(command.get("text"))  # 2. 조회할 종목을 정합니다.
    lines = []
    for symbol in symbols:
        quote = get_quote(symbol)  # 1회차에서 만든 함수: dict 또는 None
        lines.append(format_quote(quote))
    respond("\n".join(lines))  # 3. 메시지를 한 번에 답장합니다.


def briefing_command(ack, respond, command):
    ack()  # 1. 3초 안에 수신 확인 (브리핑은 API 를 여러 번 불러서 3초보다 오래 걸릴 수 있어요)
    symbols = (command.get("text") or "").upper().split()[:3] or None  # /briefing AAPL NVDA 처럼 종목 지정 가능
    respond(build_briefing(symbols))  # 2. 아침 자동 발송과 같은 함수로 답장


def main() -> int:
    """직접 실행할 때만 Slack에 연결합니다. 로컬 점검은 이 함수를 호출하지 않습니다."""
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    from slack_sdk.errors import SlackApiError, SlackClientError

    try:
        bot_token = get_env("SLACK_BOT_TOKEN").strip()
        app_token = get_env("SLACK_APP_TOKEN").strip()
        stock_name = get_env("SLACK_STOCK_COMMAND", "/stock").strip()
        briefing_name = get_env("SLACK_BRIEFING_COMMAND", "/briefing").strip()
        if not bot_token.startswith("xoxb-") or not app_token.startswith("xapp-"):
            raise RuntimeError("두 Slack 토큰의 이름과 접두사(xoxb-, xapp-)를 확인하세요.")
        for name in (stock_name, briefing_name):
            if not name.startswith("/") or len(name) < 2 or any(c.isspace() for c in name):
                raise RuntimeError("명령어에는 /stock, /briefing 처럼 공백 없는 이름을 넣으세요.")
        app = App(token=bot_token)
        app.command(stock_name)(stock_command)
        app.command(briefing_name)(briefing_command)
        SocketModeHandler(app, app_token).start()
    except RuntimeError as exc:
        # 오류 문구만 출력하고 토큰 값은 출력하지 않습니다.
        print(exc, file=sys.stderr)
        return 1
    except SlackApiError as exc:
        print(f"Slack 연결 실패: {exc.response.get('error', 'unknown_error')}", file=sys.stderr)
        return 1
    except (SlackClientError, OSError):
        print("Slack 연결 실패: 인터넷 연결과 앱 설정을 확인하세요.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n봇을 종료합니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
