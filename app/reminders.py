"""
[6회차] 일정 · 알람 알림 모듈 (슬랙 '예약 메시지' chat.scheduleMessage 사용)

핵심 아이디어:
    "그 시간이 되면 보내 줘" 를 내 PC 가 기억하는 게 아니라 '슬랙 서버'에 맡깁니다.
    → bot.py 를 끄거나 PC 를 꺼도, 예약해 둔 알림은 슬랙이 정해진 시각에 보내 줍니다.
    알림은 명령을 친 채널(예: #test1)에 "@나" 멘션과 함께 올라옵니다. (봇이 그 채널에 들어가 있어야 해요)

/schedule 내일 18:30 강남역 저녁 약속   → 2시간 전 · 1시간 전 · 30분 전 알림 3개 예약
/alarm 07:30 기상                      → 그 시각에 알림 1개 예약
/alarm 30분 후 빨래 꺼내기              → 지금부터 30분 뒤 알림
/schedule 목록                          → 예약된 알림 보기
/schedule 취소 a1b2                     → #a1b2 묶음의 알림 모두 취소
/schedule 기록                          → 지금까지 등록한 일정 · 알람 전체 (지난 것 · 취소한 것 포함)  ← 8회차

실행해 보기 (슬랙 없이 시간 해석만):  python -m app.reminders "내일 오후 6시 반 저녁 약속"
"""
import json
import logging
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))               # 한국 시간 (UTC+9). 슬랙은 '유닉스 시간(초)' 으로 받습니다.

SCHEDULE_OFFSETS = [120, 60, 30]                 # 일정 알림: 몇 분 전에 보낼지 (2시간, 1시간, 30분)
MIN_LEAD = timedelta(seconds=30)                 # 너무 임박한 알림은 예약하지 않음 (슬랙이 time_in_past 로 거절)
MAX_AHEAD = timedelta(days=120)                  # 슬랙 예약 메시지는 120일 뒤까지만 가능
WEEKDAYS = "월화수목금토일"
GROUP_ID = re.compile(r"`#([0-9a-f]{4})`")       # 알림 메시지 끝에 붙이는 묶음 번호  예) `#a1b2`
# 8회차: 등록한 일정 · 알람을 적어 두는 '기록장' 파일 (my_bot 폴더 바로 아래). 개인 일정이라 .gitignore 에 등록!
HISTORY_FILE = Path(__file__).resolve().parent.parent / "reminder_history.json"
HISTORY_LIMIT = 15                               # 기록 보기에서 '지난 것' 은 최근 15개까지만


# ─────────────────────────── 1. 글자 → 시각 (KST) ───────────────────────────
RELATIVE = re.compile(r"^(\d+)\s*(분|시간)\s*(후|뒤)?\s*")
DAY_WORD = re.compile(r"^(오늘|내일|모레)\s*")
FULL_DATE = re.compile(r"^(\d{4})[-./](\d{1,2})[-./](\d{1,2})\s*")
SHORT_DATE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})(?!\d)\s*")
KOREAN_DATE = re.compile(r"^(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*")
CLOCK = re.compile(r"^(오전|오후)?\s*(\d{1,2}):(\d{2})\s*")
KOREAN_CLOCK = re.compile(r"^(오전|오후)?\s*(\d{1,2})\s*시\s*(?:(\d{1,2})\s*분|(반))?\s*")


def now_kst() -> datetime:
    return datetime.now(KST)


def parse_when(text: str, now: datetime | None = None) -> tuple[datetime, str] | None:
    """'내일 18:30 강남역 저녁' → (2026-12-03 18:30 KST, '강남역 저녁').  못 알아들으면 None.

    순서: [상대시간] 또는 [날짜(생략 가능)] + [시각] + 나머지는 '내용'
    """
    now = now or now_kst()
    text = (text or "").strip()

    m = RELATIVE.match(text)                     # 30분 후 / 2시간 뒤
    if m:
        amount = int(m.group(1))
        delta = timedelta(minutes=amount) if m.group(2) == "분" else timedelta(hours=amount)
        return (now + delta).replace(second=0, microsecond=0), text[m.end():].strip()

    # 1) 날짜 (없으면 None)
    day, rest, year_given = None, text, False
    if m := DAY_WORD.match(rest):
        day = (now + timedelta(days=["오늘", "내일", "모레"].index(m.group(1)))).date()
    elif m := FULL_DATE.match(rest):
        y, mo, d = map(int, m.groups())
        day, year_given = _safe_date(y, mo, d), True
    elif (m := KOREAN_DATE.match(rest)) or (m := SHORT_DATE.match(rest)):
        mo, d = map(int, m.groups())
        day = _safe_date(now.year, mo, d)
    if m and day is None:                        # 13월 40일 같은 날짜
        return None
    if day is not None:
        rest = rest[m.end():]

    # 2) 시각 (꼭 있어야 함)
    if m := CLOCK.match(rest):
        ampm, hour, minute = m.group(1), int(m.group(2)), int(m.group(3))
    elif m := KOREAN_CLOCK.match(rest):
        ampm, hour = m.group(1), int(m.group(2))
        minute = 30 if m.group(4) else int(m.group(3) or 0)
    else:
        return None
    if ampm == "오후" and hour < 12:
        hour += 12
    elif ampm == "오전" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    rest = rest[m.end():].strip()

    # 3) 날짜 + 시각 합치기 (날짜를 안 쓰면 '오늘', 이미 지났으면 '내일')
    when = datetime.combine(day or now.date(), datetime.min.time(), KST).replace(hour=hour, minute=minute)
    if when <= now:
        if day is None:
            when += timedelta(days=1)            # /alarm 07:00 을 저녁에 치면 → 내일 아침 7시
        elif not year_given and when.date() < now.date():
            when = when.replace(year=when.year + 1)  # 1/5 를 12월에 치면 → 내년 1월 5일
    return when, rest


def _safe_date(y: int, mo: int, d: int):
    try:
        return datetime(y, mo, d).date()
    except ValueError:
        return None


def fmt(when: datetime) -> str:
    """2026-12-05 18:30 → '12월 5일(토) 18:30'"""
    when = when.astimezone(KST)
    return f"{when.month}월 {when.day}일({WEEKDAYS[when.weekday()]}) {when:%H:%M}"


def offset_label(minutes: int) -> str:
    """120 → '2시간 전',  30 → '30분 전'"""
    return f"{minutes // 60}시간 전" if minutes % 60 == 0 else f"{minutes}분 전"


# ─────────────────────────── 2. 어떤 알림을 언제 보낼지 (계획) ───────────────────────────
def plan_schedule(user_id: str, title: str, when: datetime, gid: str,
                  now: datetime | None = None) -> list[tuple[datetime, str]]:
    """일정 하나 → [(보낼 시각, 메시지), ...]  이미 지난 알림(예: 1시간 뒤 약속의 2시간 전)은 빼요.
    메시지 맨 앞의 <@U123> 은 슬랙에서 '@내이름' 멘션이 되어 휴대폰 알림이 울려요."""
    now = now or now_kst()
    plan = []
    for minutes in SCHEDULE_OFFSETS:
        post_at = when - timedelta(minutes=minutes)
        if post_at - now >= MIN_LEAD:
            text = f"<@{user_id}> 📅 *일정 {offset_label(minutes)}* 알림\n> {title}\n> {fmt(when)}  `#{gid}`"
            plan.append((post_at, text))
    return plan


def plan_alarm(user_id: str, memo: str, when: datetime, gid: str,
               now: datetime | None = None) -> list[tuple[datetime, str]]:
    now = now or now_kst()
    if when - now < MIN_LEAD:
        return []
    memo = memo or "설정한 알람 시간이에요!"
    return [(when, f"<@{user_id}> ⏰ *알람* {when:%H:%M}\n> {memo}\n> {fmt(when)}  `#{gid}`")]


# ─────────────────────────── 3. 슬랙에 예약 / 조회 / 취소 ───────────────────────────
def new_group_id() -> str:
    return secrets.token_hex(2)                  # 'a1b2' 처럼 4글자. 취소할 때 이 번호를 씁니다.


def add_reminders(client, user_id: str, channel: str, kind: str, when: datetime, title: str) -> str:
    """kind: 'schedule' 또는 'alarm'.  channel(명령을 친 채널)에 알림을 예약하고, 결과 문장을 돌려줍니다."""
    now = now_kst()
    label = "일정" if kind == "schedule" else "알람"
    if when - now > MAX_AHEAD:
        return f"슬랙 예약 알림은 120일 뒤까지만 가능해요. ({fmt(when)})"
    if kind == "schedule" and not title:
        return "일정 내용을 적어 주세요. 예) /schedule 내일 18:30 강남역 저녁 약속"

    gid = new_group_id()
    plan = (plan_schedule if kind == "schedule" else plan_alarm)(user_id, title, when, gid, now)
    if not plan:
        return f"{fmt(when)} 은(는) 이미 지났거나 너무 가까워서 보낼 {label} 알림이 없어요."

    done = []
    for post_at, text in plan:
        client.chat_scheduleMessage(channel=channel, post_at=int(post_at.timestamp()), text=text)
        done.append(f"{post_at:%H:%M}")
    log.info("%s 예약: #%s %s (%d개)", label, gid, fmt(when), len(done))
    save_history(user_id, channel, kind, gid, when, title)   # 8회차: 기록장에도 적어 둠

    head = f"✅ {label} 등록 완료 `#{gid}`\n> {title or '(메모 없음)'}\n> {fmt(when)}\n"
    if kind == "schedule":
        skipped = len(SCHEDULE_OFFSETS) - len(done)
        tail = f"알림 {len(done)}개를 이 채널에 보낼게요: {', '.join(done)}"
        if skipped:
            tail += f"  (이미 지난 알림 {skipped}개는 건너뜀)"
    else:
        tail = f"{done[0]} 에 이 채널로 알려 드릴게요."
    return head + tail + f"\n취소: `/schedule 취소 {gid}`"


def my_scheduled(client, user_id: str, channel: str) -> list[dict]:
    """이 채널에 예약된 메시지 중 '나(@user_id)' 에게 갈 알림만 골라요. (다른 사람 예약은 건드리지 않게)"""
    items = client.chat_scheduledMessages_list(channel=channel).get("scheduled_messages", [])
    return [i for i in items if i.get("text", "").startswith(f"<@{user_id}>")]


def list_reminders(client, user_id: str, channel: str) -> str:
    """이 채널에 예약된 내 알림을 #묶음 별로 정리해서 보여 줍니다."""
    items = my_scheduled(client, user_id, channel)
    groups: dict[str, dict] = {}
    for item in sorted(items, key=lambda x: x["post_at"]):
        text = item.get("text", "")
        m = GROUP_ID.search(text)
        gid = m.group(1) if m else item["id"][-4:]
        lines = text.split("\n")
        g = groups.setdefault(gid, {"title": lines[1].lstrip("> ") if len(lines) > 1 else text,
                                    "when": lines[2].lstrip("> ").split("  `")[0] if len(lines) > 2 else "",
                                    "kind": "⏰" if "⏰" in lines[0] else "📅", "times": []})
        g["times"].append(datetime.fromtimestamp(item["post_at"], KST).strftime("%m/%d %H:%M"))
    if not groups:
        return "이 채널에 예약된 내 일정 · 알람이 없어요."
    rows = [f"{g['kind']} `#{gid}` *{g['title']}* ({g['when']}) → 알림 {', '.join(g['times'])}"
            for gid, g in groups.items()]
    return "예약된 알림 목록\n" + "\n".join(rows) + "\n취소: `/schedule 취소 번호`"


def cancel_reminders(client, user_id: str, channel: str, gid: str) -> str:
    gid = gid.strip().lstrip("#").lower()
    targets = [i for i in my_scheduled(client, user_id, channel) if f"`#{gid}`" in i.get("text", "")]
    if not gid or not targets:
        return f"`#{gid}` 번호의 예약을 찾지 못했어요. `/schedule 목록` 으로 번호를 확인하세요."
    deleted = 0
    for item in targets:
        try:
            client.chat_deleteScheduledMessage(channel=channel, scheduled_message_id=item["id"])
            deleted += 1
        except Exception as e:  # noqa: BLE001 - 1분 안에 보내질 알림은 슬랙이 취소를 거절합니다
            log.warning("취소 실패 %s: %s", item["id"], e)
    if deleted:
        mark_canceled(user_id, gid)              # 8회차: 기록장에 '취소' 표시 (기록은 지우지 않음)
    msg = f"🗑️ `#{gid}` 알림 {deleted}개를 취소했어요."
    if deleted < len(targets):
        msg += f" ({len(targets) - deleted}개는 1분 안에 보내질 예정이라 취소하지 못했어요)"
    return msg


# ─────────────── 4. [8회차] 기록장: 등록한 일정 · 알람을 JSON 파일에 남기고 다시 보기 ───────────────
# 왜 필요할까?  슬랙의 '예약 목록'(chat.scheduledMessages.list)은 '아직 안 보낸' 알림만 알려 줘요.
#              이미 보낸 알림 · 취소한 알림은 슬랙 목록에서 사라지므로, 봇이 직접 적어 둬야 나중에 볼 수 있어요.
def load_history() -> list[dict]:
    """기록장 파일을 읽어서 리스트로 돌려줘요. 파일이 없거나 깨져 있으면 빈 리스트."""
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (ValueError, OSError) as e:
        log.warning("기록 파일을 읽지 못했어요 (%s): %s", HISTORY_FILE, e)
        return []


def write_history(records: list[dict]) -> None:
    # ensure_ascii=False → 한글이 \uXXXX 대신 그대로 저장돼서 메모장으로 열어도 읽을 수 있어요
    HISTORY_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def save_history(user_id: str, channel: str, kind: str, gid: str, when: datetime, title: str) -> None:
    """일정 · 알람을 하나 등록할 때마다 한 줄(dict) 추가."""
    records = load_history()
    records.append({
        "id": gid,                                # 묶음 번호 (예: a1b2)
        "kind": kind,                             # 'schedule' 또는 'alarm'
        "user": user_id,                          # 누가 등록했는지 (내 기록만 보여 주려고)
        "channel": channel,                       # 어느 채널에서 등록했는지
        "title": title,
        "when": when.isoformat(),                 # 일정 · 알람 시각 '2026-12-04T18:30:00+09:00'
        "created": now_kst().isoformat(timespec="seconds"),
        "canceled": False,
    })
    try:
        write_history(records)
    except OSError as e:                          # 기록을 못 남겨도 알림 예약은 이미 됐으니 멈추지 않아요
        log.warning("기록 저장 실패: %s", e)


def mark_canceled(user_id: str, gid: str) -> None:
    records = load_history()
    for rec in records:
        if rec.get("id") == gid and rec.get("user") == user_id:
            rec["canceled"] = True
    try:
        write_history(records)
    except OSError as e:
        log.warning("기록 저장 실패: %s", e)


def history_text(user_id: str, period: str = "전체", now: datetime | None = None) -> str:
    """내가 등록했던 일정 · 알람을 '다가오는 것' 과 '지난 것' 으로 나눠 보여 줘요.
    period: '전체' / '예정'(다가오는 것만) / '지난'(지난 것 · 취소한 것만)"""
    now = now or now_kst()
    mine = [r for r in load_history() if r.get("user") == user_id]
    if not mine:
        return "아직 기록된 일정 · 알람이 없어요. (`/schedule` · `/alarm` 으로 등록한 것부터 기록돼요)"

    upcoming, past = [], []
    for rec in mine:
        when = datetime.fromisoformat(rec["when"])
        if rec.get("canceled"):
            state = "🗑️ 취소함"
        elif when > now:
            state = "⏳ 예정"
        else:
            state = "✔️ 지남"
        icon = "📅" if rec.get("kind") == "schedule" else "⏰"
        line = f"{icon} `#{rec['id']}` *{rec.get('title') or '(메모 없음)'}*  {fmt(when)}  {state}  <#{rec['channel']}>"
        (upcoming if state == "⏳ 예정" else past).append((when, line))

    upcoming.sort()                               # 다가오는 것: 가까운 순
    past.sort(reverse=True)                       # 지난 것: 최근 순
    parts = [f"📒 내가 등록한 일정 · 알람 기록 (모두 {len(mine)}개)"]
    if period in ("전체", "예정"):
        parts.append("*다가오는 것*")
        parts += [line for _, line in upcoming] or ["(없음)"]
    if period in ("전체", "지난"):
        parts.append(f"*지난 것 · 취소한 것* (최근 {HISTORY_LIMIT}개까지)")
        parts += [line for _, line in past[:HISTORY_LIMIT]] or ["(없음)"]
    return "\n".join(parts)


# ─────────────────────────── 5. 슬래시 명령 한 줄 처리 ───────────────────────────
HELP = {
    "schedule": ("사용법\n"
                 "• `/schedule 내일 18:30 강남역 저녁 약속` → 2시간·1시간·30분 전에 이 채널로 알림\n"
                 "• `/schedule 12/24 오후 7시 크리스마스 파티`  • `/schedule 2026-12-31 23:00 카운트다운`\n"
                 "• `/schedule 목록`   • `/schedule 취소 a1b2`\n"
                 "• `/schedule 기록` → 지난 것 · 취소한 것까지 모두 (`기록 지난`, `기록 예정` 도 돼요)"),
    "alarm": ("사용법\n"
              "• `/alarm 07:30 기상` → 그 시각에 이 채널로 알림 (지난 시각이면 내일)\n"
              "• `/alarm 30분 후 빨래 꺼내기`   • `/alarm 내일 오전 9시 회의 자료 보내기`\n"
              "• `/alarm 목록`   • `/alarm 취소 a1b2`   • `/alarm 기록`"),
}


def handle_command(client, user_id: str, channel: str, kind: str, text: str | None) -> str:
    """/schedule · /alarm 에 들어온 글자를 보고 등록 / 목록 / 취소 / 기록 중 하나를 실행합니다."""
    text = (text or "").strip()
    first, _, rest = text.partition(" ")
    if first in ("", "도움말", "help"):
        return HELP[kind]
    if first in ("목록", "list"):
        return list_reminders(client, user_id, channel)
    if first in ("취소", "cancel"):
        return cancel_reminders(client, user_id, channel, rest)
    if first in ("기록", "history"):              # 8회차: /schedule 기록  ·  /schedule 기록 지난
        period = rest.strip() if rest.strip() in ("예정", "지난") else "전체"
        return history_text(user_id, period)
    parsed = parse_when(text)
    if parsed is None:
        return "날짜 · 시간을 알아듣지 못했어요.\n" + HELP[kind]
    when, title = parsed
    return add_reminders(client, user_id, channel, kind, when, title)


if __name__ == "__main__":
    sample = " ".join(sys.argv[1:]) or "내일 오후 6시 반 강남역 저녁 약속"
    result = parse_when(sample)
    if result is None:
        print("해석 실패:", sample)
    else:
        when, title = result
        print(f"시각: {fmt(when)}  /  내용: {title!r}")
        for post_at, text in plan_schedule("U_ME", title, when, "test"):
            print(f"  - {fmt(post_at)} 에 보낼 알림: {text.splitlines()[0]}")
