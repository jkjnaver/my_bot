"""6회차 점검: 일정 · 알람 알림 (시간 해석 · 알림 계획 · 가짜 슬랙에 예약/목록/취소 · @멘션 도구)
실제 슬랙 · Gemini 는 호출하지 않습니다. (키 없이 실행)

내 my_bot 폴더에서:  python check_06.py
"""
import json
import logging
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault("GEMINI_API_KEY", "test-key")
logging.disable(logging.CRITICAL)

from app import reminders as r  # noqa: E402

if hasattr(r, "HISTORY_FILE"):                        # 8회차 기록장이 있으면 → 내 진짜 기록 대신 임시 파일에 저장
    r.HISTORY_FILE = Path(tempfile.mkdtemp()) / "history_test.json"

KST = r.KST
NOW = datetime(2026, 12, 2, 14, 0, tzinfo=KST)        # 기준 시각: 2026-12-02(수) 14:00
results = []


def check(title, ok, hint=""):
    results.append(bool(ok))
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


def at(y, mo, d, h, mi):
    return datetime(y, mo, d, h, mi, tzinfo=KST)


class FakeSlack:
    """chat.scheduleMessage 등을 흉내 내는 가짜 슬랙 클라이언트."""

    def __init__(self):
        self.scheduled = []

    def chat_scheduleMessage(self, channel, post_at, text):
        item = {"id": f"Q{len(self.scheduled):04d}", "channel_id": channel, "post_at": post_at, "text": text}
        self.scheduled.append(item)
        return {"ok": True, "scheduled_message_id": item["id"]}

    def chat_scheduledMessages_list(self, channel):
        return {"scheduled_messages": [i for i in self.scheduled if i["channel_id"] == channel]}

    def chat_deleteScheduledMessage(self, channel, scheduled_message_id):
        self.scheduled = [i for i in self.scheduled if i["id"] != scheduled_message_id]
        return {"ok": True}


def mission_parse():
    print("── 1. 날짜 · 시간 해석 (기준: 12월 2일 14:00) ──")
    cases = [
        ("내일 18:30 강남역 저녁", at(2026, 12, 3, 18, 30), "강남역 저녁"),
        ("오늘 오후 6시 반 회식", at(2026, 12, 2, 18, 30), "회식"),
        ("12/24 19:00 파티", at(2026, 12, 24, 19, 0), "파티"),
        ("12월 5일 오전 9시 30분 치과", at(2026, 12, 5, 9, 30), "치과"),
        ("2027-01-10 07:00 여행 출발", at(2027, 1, 10, 7, 0), "여행 출발"),
        ("1/5 10:00 새해 모임", at(2027, 1, 5, 10, 0), "새해 모임"),
        ("07:30 기상", at(2026, 12, 3, 7, 30), "기상"),              # 이미 지난 시각 → 내일
        ("16:00 회의", at(2026, 12, 2, 16, 0), "회의"),
        ("30분 후 빨래", at(2026, 12, 2, 14, 30), "빨래"),
        ("2시간 뒤 약 먹기", at(2026, 12, 2, 16, 0), "약 먹기"),
    ]
    for text, want_when, want_title in cases:
        got = r.parse_when(text, NOW)
        check(f"'{text}' → {r.fmt(want_when)} / {want_title!r}", got == (want_when, want_title), f"지금: {got}")
    for bad in ("내일 저녁 약속", "25:00 이상한 시간", "13/40 10:00 없는 날짜", ""):
        check(f"'{bad}' → 해석 실패(None)", r.parse_when(bad, NOW) is None, f"지금: {r.parse_when(bad, NOW)}")


def mission_plan():
    print("\n── 2. 알림 계획 ──")
    plan = r.plan_schedule("U1", "저녁", at(2026, 12, 2, 19, 0), "abcd", NOW)
    times = [p[0] for p in plan]
    check("19:00 일정 → 17:00, 18:00, 18:30 알림 3개",
          times == [at(2026, 12, 2, 17, 0), at(2026, 12, 2, 18, 0), at(2026, 12, 2, 18, 30)], f"지금: {times}")
    check("알림 문구: @나 멘션 + '2시간 전' + 묶음 번호 `#abcd`",
          plan[0][1].startswith("<@U1>") and "2시간 전" in plan[0][1] and "`#abcd`" in plan[0][1], plan[0][1])
    plan = r.plan_schedule("U1", "회의", at(2026, 12, 2, 15, 0), "abcd", NOW)
    check("15:00 일정(1시간 뒤) → 이미 지난 2시간·1시간 전은 빼고 14:30 만",
          [p[0] for p in plan] == [at(2026, 12, 2, 14, 30)], f"지금: {[p[0] for p in plan]}")
    check("알람 → 그 시각에 1개", len(r.plan_alarm("U1", "기상", at(2026, 12, 3, 7, 0), "abcd", NOW)) == 1)


def mission_slack():
    print("\n── 3. 가짜 슬랙(#test1)에 예약 · 목록 · 취소 ──")
    slack = FakeSlack()
    with patch.object(r, "now_kst", lambda: NOW):
        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", "내일 18:30 강남역 저녁 약속")
        check("/schedule 등록 → 예약 메시지 3개", len(slack.scheduled) == 3, f"지금 {len(slack.scheduled)}개 / {out}")
        check("명령을 친 채널(#test1)로 예약", all(i["channel_id"] == "C_TEST1" for i in slack.scheduled))
        check("post_at 은 유닉스 시간(초, 정수)",
              slack.scheduled[0]["post_at"] == int(at(2026, 12, 3, 16, 30).timestamp()),
              f"지금: {slack.scheduled[0]['post_at']}")
        gid = r.GROUP_ID.search(slack.scheduled[0]["text"]).group(1)
        check("등록 답장에 취소 번호 안내", gid in out and "취소" in out, out)

        r.handle_command(slack, "U1", "C_TEST1", "alarm", "30분 후 빨래 꺼내기")
        check("/alarm 등록 → 1개 더 (총 4개)", len(slack.scheduled) == 4)
        r.handle_command(slack, "U2", "C_TEST1", "alarm", "1시간 후 친구 알람")

        listing = r.handle_command(slack, "U1", "C_TEST1", "schedule", "목록")
        check("목록: 내 일정 · 알람 두 묶음만 (다른 사람 알람은 안 보임)",
              listing.count("`#") == 2 and "강남역" in listing and "빨래" in listing and "친구" not in listing, listing)

        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", f"취소 {gid}")
        check("취소: 그 일정 알림 3개만 삭제 (내 알람 1개 + 친구 알람 1개 남음)", len(slack.scheduled) == 2 and "3개" in out, out)
        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", "취소 zzzz")
        check("없는 번호 취소 → 안내", "찾지 못했" in out, out)

        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", "")
        check("빈 명령 → 사용법", "사용법" in out, out)
        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", "내일 저녁")
        check("시간 없음 → 알아듣지 못했어요", "알아듣지" in out, out)
        out = r.handle_command(slack, "U1", "C_TEST1", "schedule", "2027-06-01 10:00 너무 먼 일정")
        check("120일 넘음 → 거절", "120일" in out, out)


def mission_agent():
    print("\n── 4. @멘션 AI 가 일정 등록 도구 사용 ──")
    from app import agent
    slack = FakeSlack()
    replies = [
        {"role": "assistant", "content": None, "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "add_schedule",
                         "arguments": json.dumps({"datetime": "2026-12-03 19:00", "title": "저녁 약속"})}}]},
        {"role": "assistant", "content": "내일 19시 저녁 약속을 등록했어요."},
    ]
    seen_tools = []

    def fake_llm(messages, tools=None):
        seen_tools.append([t["function"]["name"] for t in tools or []])
        return replies[len(seen_tools) - 1]

    with patch.object(agent, "call_llm", fake_llm), patch.object(r, "now_kst", lambda: NOW):
        answer = agent.ask("내일 저녁 7시 저녁 약속 잡아줘", slack=(slack, "U1", "C_TEST1"))
    check("slack 을 주면 add_schedule · add_alarm 도구도 AI 에게 전달",
          seen_tools and {"add_schedule", "add_alarm"} <= set(seen_tools[0]), f"지금: {seen_tools}")
    check("AI 가 고른 add_schedule → 그 채널에 예약 3개",
          len(slack.scheduled) == 3 and slack.scheduled[0]["channel_id"] == "C_TEST1", f"지금 {slack.scheduled}")
    check("최종 답장", "등록" in answer, answer)

    seen_tools.clear()
    with patch.object(agent, "call_llm", lambda m, tools=None: seen_tools.append(tools) or {"content": "안녕"}):
        agent.ask("안녕")
    check("slack 없이 부르면 기존 도구 3개만 (5회차 그대로)", len(seen_tools[0]) == 3, f"지금: {seen_tools}")


if __name__ == "__main__":
    mission_parse()
    mission_plan()
    mission_slack()
    mission_agent()
    print(f"\n결과: {sum(results)}/{len(results)} 통과")
    sys.exit(0 if all(results) else 1)
