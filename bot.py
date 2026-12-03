"""5회차 실습: @멘션 자유 질문을 추가합니다. TODO(1)(2) 를 채우세요.  (/stock · /briefing 은 4회차 정답 그대로)

/stock · /briefing 명령 + @멘션 자유 질문에 답하는 슬랙 봇 (Socket Mode).

/stock TSLA                    → 2회차 주가 답장 (그대로)
/briefing                      → 4회차 출근길 브리핑 (그대로)
@봇 오늘 우산 필요해?           → 5회차 AI 답장 (스레드로)
/schedule 내일 18:30 저녁 약속  → 6회차 일정 등록: 2시간·1시간·30분 전에 그 채널로 알림
/alarm 07:30 기상               → 6회차 알람: 그 시각에 그 채널로 알림
/route 강남역 → 판교역           → 7회차 대중교통 길찾기 (그 채널에 답장)
/bus 146                        → 7회차 서울 버스 실시간 위치
/subway 2호선  ·  /subway 강남   → 7회차 지하철 실시간 위치 · 역 도착 정보
"""
import re
import sys

from app.agent import ask

from app.briefing import build_briefing
from app.config import get_env
from app.reminders import handle_command
from app.stock import format_quote, get_quote
from app.transit import handle_command as handle_transit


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


def schedule_command(ack, respond, command, client):
    """/schedule : 일정 등록 · 목록 · 취소.  client 는 Bolt 가 넣어 주는 슬랙 API 도구입니다."""
    ack()  # 1. 3초 안에 수신 확인
    try:
        respond(handle_command(client, command["user_id"], command["channel_id"], "schedule", command.get("text")))
    except Exception as e:  # noqa: BLE001 - 슬랙 오류(스코프 누락 등)를 사용자에게 알려 줍니다
        respond(f"일정 처리 중 오류가 났어요: {slack_error(e)}")


def alarm_command(ack, respond, command, client):
    """/alarm : 알람 등록 · 목록 · 취소."""
    ack()
    try:
        respond(handle_command(client, command["user_id"], command["channel_id"], "alarm", command.get("text")))
    except Exception as e:  # noqa: BLE001
        respond(f"알람 처리 중 오류가 났어요: {slack_error(e)}")


def transit_command(ack, respond, command):
    """/route · /bus · /subway : 길찾기와 실시간 위치. 명령 이름으로 어떤 기능인지 구분합니다. (7회차)"""
    ack()  # 1. 3초 안에 수신 확인 (API 를 여러 번 불러서 3초보다 오래 걸릴 수 있어요)
    kind = TRANSIT_KINDS.get(command.get("command"), "route")
    try:
        text = handle_transit(kind, command.get("text"))
    except Exception as e:  # noqa: BLE001 - 어떤 오류든 슬랙에 알려 줍니다
        text = f"조회 중 오류가 났어요: {e}"
    # 2. in_channel → 명령을 친 채널(#test1)에 모두가 보이게 답장 (기본값은 나만 보이는 메시지)
    respond(text=text, response_type="in_channel")


TRANSIT_KINDS = {"/route": "route", "/bus": "bus", "/subway": "subway"}   # main() 에서 .env 이름으로 다시 채움


def slack_error(e: Exception) -> str:
    """SlackApiError 면 'not_in_channel' 같은 오류 이름만 꺼내고, 고치는 방법을 덧붙입니다."""
    response = getattr(e, "response", None)
    error = response.get("error", str(e)) if response is not None else str(e)
    if error in ("not_in_channel", "channel_not_found"):
        error += " → 봇이 이 채널에 없어요. 채널에서 /invite @봇이름 으로 초대해 주세요."
    return error


MENTION = re.compile(r"<@[A-Z0-9]+>\s*")  # 슬랙은 @봇 을 <@U0123ABC> 로 보냅니다


def clean_question(text: str | None) -> str:
    """'<@U0123ABC> 오늘 우산 필요해?' → '오늘 우산 필요해?'"""
    return MENTION.sub("", text or "").strip()


def mention_event(event, say, client=None):
    """@봇 으로 부르면 AI 가 답합니다. (이벤트는 Bolt 가 ack 를 대신 해 줍니다)
    6회차: client 가 있으면 AI 가 일정 · 알람 등록 도구도 쓸 수 있어요. (@봇 내일 7시 저녁 약속 잡아줘)"""
    # TODO(1): clean_question 으로 멘션 표시를 지운 질문을 만드세요.
    question = clean_question(event.get("text"))
    thread = event.get("thread_ts") or event.get("ts")   # 질문한 메시지의 스레드에 답장
    if not question:
        say(text="무엇이 궁금하세요? 예) @봇 오늘 우산 필요해?", thread_ts=thread)
        return
    # TODO(2): ask(question) 의 답을 say(text=..., thread_ts=thread) 로 한 번 답장하세요.
    if client is None:
        say(text=ask(question), thread_ts=thread)
    else:
        say(text=ask(question, slack=(client, event.get("user"), event.get("channel"))), thread_ts=thread)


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
        schedule_name = get_env("SLACK_SCHEDULE_COMMAND", "/schedule").strip()
        alarm_name = get_env("SLACK_ALARM_COMMAND", "/alarm").strip()
        route_name = get_env("SLACK_ROUTE_COMMAND", "/route").strip()
        bus_name = get_env("SLACK_BUS_COMMAND", "/bus").strip()
        subway_name = get_env("SLACK_SUBWAY_COMMAND", "/subway").strip()
        if not bot_token.startswith("xoxb-") or not app_token.startswith("xapp-"):
            raise RuntimeError("두 Slack 토큰의 이름과 접두사(xoxb-, xapp-)를 확인하세요.")
        for name in (stock_name, briefing_name, schedule_name, alarm_name, route_name, bus_name, subway_name):
            if not name.startswith("/") or len(name) < 2 or any(c.isspace() for c in name):
                raise RuntimeError("명령어에는 /stock, /briefing 처럼 공백 없는 이름을 넣으세요.")
        app = App(token=bot_token)
        app.command(stock_name)(stock_command)
        app.command(briefing_name)(briefing_command)
        app.command(schedule_name)(schedule_command)
        app.command(alarm_name)(alarm_command)
        TRANSIT_KINDS.clear()
        TRANSIT_KINDS.update({route_name: "route", bus_name: "bus", subway_name: "subway"})
        for name in TRANSIT_KINDS:
            app.command(name)(transit_command)
        app.event("app_mention")(mention_event)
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
