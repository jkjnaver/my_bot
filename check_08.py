"""8회차 점검: 지난 일정 · 알람 기록 보기 (기록장 JSON 저장 · /schedule 기록 · @멘션 도구)
실제 슬랙 · Gemini 는 호출하지 않습니다. (키 없이 실행)
내 진짜 기록장(reminder_history.json)은 건드리지 않고, 임시 파일에서만 시험해요.

내 my_bot 폴더에서:  python check_08.py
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

KST = r.KST
NOW = datetime(2026, 12, 2, 14, 0, tzinfo=KST)        # 기준 시각: 2026-12-02(수) 14:00
LATER = datetime(2026, 12, 2, 15, 0, tzinfo=KST)      # 한 시간 뒤 (30분 후 알람은 이미 지남)
results = []


def check(title, ok, hint=""):
    results.append(bool(ok))
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


class FakeSlack:
    """chat.scheduleMessage 등을 흉내 내는 가짜 슬랙 클라이언트 (check_06 과 같음)."""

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


def mission_ready():
    print("── 0. 준비물 ──")
    for name in ("HISTORY_FILE", "load_history", "save_history", "mark_canceled", "history_text"):
        check(f"app/reminders.py 에 {name} 이 있음", hasattr(r, name),
              "8회차 '4. 기록장' 코드를 reminders.py 에 붙여 넣었는지 확인하세요")
    gi = Path(".gitignore").read_text(encoding="utf-8") if Path(".gitignore").exists() else ""
    check(".gitignore 에 reminder_history.json 등록 (개인 일정이 GitHub 에 안 올라가게)",
          "reminder_history.json" in gi.split(), ".gitignore 맨 아래에 reminder_history.json 한 줄 추가")


def mission_history(tmp: Path):
    print("\n── 1. 등록하면 기록장에 저장 ──")
    slack = FakeSlack()
    with patch.object(r, "HISTORY_FILE", tmp), patch.object(r, "now_kst", lambda: NOW):
        check("처음엔 기록이 없다는 안내", "없어요" in r.handle_command(slack, "U1", "C1", "schedule", "기록"))

        r.handle_command(slack, "U1", "C1", "schedule", "내일 18:30 강남역 저녁 약속")
        r.handle_command(slack, "U1", "C1", "alarm", "30분 후 빨래 꺼내기")
        r.handle_command(slack, "U1", "C1", "alarm", "16:00 치과 가기")
        r.handle_command(slack, "U2", "C1", "alarm", "1시간 후 친구 알람")
        records = r.load_history()
        check("등록 4번 → 기록 4줄", len(records) == 4, f"지금 {len(records)}줄")
        first = records[0] if records else {}
        check("기록 한 줄에 id · kind · user · channel · title · when",
              {"id", "kind", "user", "channel", "title", "when"} <= set(first)
              and first.get("kind") == "schedule" and first.get("title") == "강남역 저녁 약속", f"지금: {first}")
        check("한글이 그대로 저장됨 (ensure_ascii=False)", "강남역" in tmp.read_text(encoding="utf-8"))

        print("\n── 2. 취소해도 기록은 남고 '취소' 표시 ──")
        dentist = next(x["id"] for x in records if x["title"] == "치과 가기")
        r.handle_command(slack, "U1", "C1", "schedule", f"취소 {dentist}")
        records = r.load_history()
        check("취소 후에도 기록 4줄 그대로", len(records) == 4, f"지금 {len(records)}줄")
        check("치과 알람에 canceled=True", any(x["id"] == dentist and x.get("canceled") for x in records))
        listing = r.handle_command(slack, "U1", "C1", "schedule", "목록")
        check("/schedule 목록(슬랙 예약)에는 취소한 치과가 안 보임", "치과" not in listing, listing)

    print("\n── 3. /schedule 기록 → 지난 것 · 취소한 것까지 ──")
    with patch.object(r, "HISTORY_FILE", tmp), patch.object(r, "now_kst", lambda: LATER):
        out = r.handle_command(slack, "U1", "C1", "schedule", "기록")
        check("내 기록 3개 모두 보임", all(w in out for w in ("강남역", "빨래", "치과")), out)
        check("다른 사람(U2) 기록은 안 보임", "친구" not in out, out)
        up, _, past = out.partition("*지난 것")
        check("강남역 약속은 '다가오는 것'", "강남역" in up and "예정" in up, out)
        check("30분 후 빨래 알람은 시간이 지나서 '지난 것'", "빨래" in past and "지남" in past, out)
        check("치과는 '취소함' 표시", "치과" in past and "취소" in past, out)
        out = r.handle_command(slack, "U1", "C1", "alarm", "기록 지난")
        check("/alarm 기록 지난 → 지난 것만", "빨래" in out and "강남역" not in out, out)
        out = r.handle_command(slack, "U1", "C1", "schedule", "기록 예정")
        check("/schedule 기록 예정 → 다가오는 것만", "강남역" in out and "빨래" not in out, out)
        check("사용법에 '기록' 안내", "기록" in r.handle_command(slack, "U1", "C1", "schedule", ""))

        tmp.write_text("{ 깨진 파일", encoding="utf-8")
        out = r.handle_command(slack, "U1", "C1", "schedule", "기록")
        check("기록 파일이 깨져도 봇이 멈추지 않음", "없어요" in out, out)


def mission_agent(tmp: Path):
    print("\n── 4. @봇 내 일정 알려줘 → AI 가 get_reminder_history 도구 사용 ──")
    from app import agent
    tmp.write_text("[]", encoding="utf-8")
    slack = FakeSlack()
    replies = [
        {"role": "assistant", "content": None, "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "get_reminder_history", "arguments": json.dumps({"period": "전체"})}}]},
        {"role": "assistant", "content": "지금까지 강남역 저녁 약속을 등록하셨어요."},
    ]
    seen_tools, tool_msgs = [], []

    def fake_llm(messages, tools=None):
        seen_tools.append([t["function"]["name"] for t in tools or []])
        tool_msgs.extend(m for m in messages if m.get("role") == "tool")
        return replies[len(seen_tools) - 1]

    with patch.object(r, "HISTORY_FILE", tmp), patch.object(r, "now_kst", lambda: NOW):
        r.handle_command(slack, "U1", "C1", "schedule", "내일 18:30 강남역 저녁 약속")
        with patch.object(agent, "call_llm", fake_llm):
            answer = agent.ask("내가 전에 등록한 일정 알려줘", slack=(slack, "U1", "C1"))
    check("slack 을 주면 get_reminder_history 도구도 AI 에게 전달",
          seen_tools and "get_reminder_history" in seen_tools[0], f"지금: {seen_tools}")
    check("도구 결과에 내 기록(강남역)이 들어감", any("강남역" in m["content"] for m in tool_msgs), f"지금: {tool_msgs}")
    check("최종 답장", "강남역" in answer, answer)


if __name__ == "__main__":
    mission_ready()
    if all(results):
        with tempfile.TemporaryDirectory() as d:
            tmp_file = Path(d) / "history_test.json"
            mission_history(tmp_file)
            mission_agent(tmp_file)
    print(f"\n결과: {sum(results)}/{len(results)} 통과")
    sys.exit(0 if all(results) else 1)
