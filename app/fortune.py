"""
[3회차] 생일로 별자리를 구하고, 날짜를 '씨앗(seed)'으로 오늘의 운세를 만듭니다.

같은 날 + 같은 별자리 → 항상 같은 운세 (여러 번 실행해도 그대로)
흐름:  get_fortune() → zodiac_sign() → daily_fortune() → format_fortune()
실행해 보기:  python -m app.fortune
"""
import logging
import random
from datetime import date, datetime, timedelta, timezone

from app.config import get_env

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))  # 서버(UTC)에서도 '한국 날짜' 기준으로 운세가 바뀌도록

# (끝나는 월, 끝나는 일, 별자리): 그 날짜까지가 해당 별자리
ZODIAC = [(1, 19, "염소자리"), (2, 18, "물병자리"), (3, 20, "물고기자리"),
          (4, 19, "양자리"), (5, 20, "황소자리"), (6, 21, "쌍둥이자리"),
          (7, 22, "게자리"), (8, 22, "사자자리"), (9, 22, "처녀자리"),
          (10, 22, "천칭자리"), (11, 21, "전갈자리"), (12, 21, "사수자리"),
          (12, 31, "염소자리")]

MESSAGES = ["작은 친절이 큰 기회로 돌아오는 날", "미뤄 둔 일을 끝내기 좋은 날",
            "새로운 사람과의 대화에서 힌트를 얻는 날", "계획보다 직감을 믿어도 좋은 날",
            "꼼꼼한 확인이 실수를 막아 주는 날", "가벼운 산책이 아이디어를 주는 날",
            "오래된 친구에게 연락하기 좋은 날", "배운 것을 바로 써먹으면 좋은 날",
            # ↓ 3회차 실습에서 추가한 나만의 문구 5개 (자유롭게 바꾸세요)
            "질문 하나가 막힌 문제를 푸는 날", "에러 메시지를 끝까지 읽으면 답이 보이는 날",
            "커밋을 자주 하면 마음이 편해지는 날", "점심 메뉴 선택이 유난히 잘 맞는 날",
            "오늘 배운 한 줄이 내일의 무기가 되는 날"]
LUCKY = ["파랑", "노랑", "초록", "보라", "주황", "하양"]


def zodiac_sign(month: int, day: int) -> str:
    """생일(월, 일) → 별자리 이름"""
    for m, d, name in ZODIAC:
        if (month, day) <= (m, d):  # 튜플 비교: 월을 먼저, 같으면 일을 비교
            return name
    return "염소자리"


def daily_fortune(sign: str, today: date | None = None) -> dict:
    """같은 날 + 같은 별자리 → 같은 운세 dict"""
    today = today or datetime.now(KST).date()
    rng = random.Random(f"{today.isoformat()}-{sign}")  # 씨앗이 같으면 결과도 같음
    return {"sign": sign, "message": rng.choice(MESSAGES),
            "score": rng.randint(60, 100), "color": rng.choice(LUCKY)}


def get_fortune(today: date | None = None) -> dict:
    """.env 의 MY_BIRTHDAY(MM-DD)로 오늘의 운세. 4회차 브리핑에서 이 함수를 씁니다."""
    birthday = get_env("MY_BIRTHDAY", "03-21")
    try:
        month, day = (int(x) for x in birthday.split("-"))
    except ValueError:
        log.warning("MY_BIRTHDAY 는 MM-DD 형식으로 적어 주세요 (지금 값: %s)", birthday)
        month, day = 3, 21
    return daily_fortune(zodiac_sign(month, day), today)


def format_fortune(f: dict) -> str:
    """운세 dict 를 한 줄 메시지로.  예) 양자리 · 미뤄 둔 일을 끝내기 좋은 날 (운세 점수 87점, 행운의 색 초록)"""
    return f"{f['sign']} · {f['message']} (운세 점수 {f['score']}점, 행운의 색 {f['color']})"


if __name__ == "__main__":
    print(format_fortune(get_fortune()))
