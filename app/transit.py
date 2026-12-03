"""
[7회차] 길찾기 · 버스 · 지하철 실시간 위치 모듈

/route 강남역 → 판교역      → 카카오맵 '대중교통 경로 조회' 로 가는 방법 3개
/bus 146                   → 서울 버스 146번이 지금 어느 정류소에 있는지
/subway 2호선               → 2호선 열차들이 지금 어느 역에 있는지
/subway 강남                → 강남역에 곧 도착하는 열차 (몇 분 후 · 전역 출발 등)

필요한 키 (.env)
    KAKAO_REST_API_KEY   : 카카오 디벨로퍼스 'REST API 키'   (장소 검색 + 대중교통 경로)
    SEOUL_BUS_KEY        : 공공데이터포털 인증키(Decoding)   (비워 두면 KMA_SERVICE_KEY 를 대신 씀)
    SEOUL_SUBWAY_KEY     : 서울 열린데이터광장 인증키          (실시간 지하철)

실행해 보기 (슬랙 없이):
    python -m app.transit route "강남역 → 판교역"
    python -m app.transit bus 146
    python -m app.transit subway 2호선
"""
import logging
import os
import re
import sys
from urllib.parse import quote

import requests

from app.config import get_env

log = logging.getLogger(__name__)

KAKAO_KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
KAKAO_TRANSIT_URL = "https://dapi.kakao.com/v2/routing/publictraffic"
BUS_ROUTE_LIST_URL = "http://ws.bus.go.kr/api/rest/busRouteInfo/getBusRouteList"
BUS_STATIONS_URL = "http://ws.bus.go.kr/api/rest/busRouteInfo/getStaionByRoute"   # (Staion 은 원래 철자 그대로)
BUS_POSITION_URL = "http://ws.bus.go.kr/api/rest/buspos/getBusPosByRtid"
SUBWAY_URL = "http://swopenapi.seoul.go.kr/api/subway/{key}/json/{service}/0/{end}/{name}"


# ═══════════════════════════ 공통: 오류 메시지 ═══════════════════════════
class TransitError(Exception):
    """사용자에게 그대로 보여 줄 오류 문장을 담는 예외."""


def kakao_headers() -> dict:
    return {"Authorization": f"KakaoAK {get_env('KAKAO_REST_API_KEY')}"}


def kakao_get(url: str, params: dict) -> dict:
    """카카오 API 호출. 실패하면 이유를 TransitError 로 알려 줍니다."""
    try:
        res = requests.get(url, headers=kakao_headers(), params=params, timeout=10)
    except requests.RequestException as e:
        raise TransitError(f"카카오 서버에 연결하지 못했어요 ({type(e).__name__}).") from e
    if res.status_code == 401:
        raise TransitError("카카오 REST API 키가 틀렸어요. .env 의 KAKAO_REST_API_KEY 를 확인하세요.")
    if res.status_code == 403:
        raise TransitError("카카오맵 API 가 꺼져 있어요. 카카오 디벨로퍼스 > 내 앱 > 카카오맵 > [사용 설정] 을 ON 으로 해 주세요.")
    if res.status_code == 429 or (res.status_code == 400 and "-10" in res.text):
        raise TransitError("카카오 API 오늘 무료 사용량을 다 썼어요. 내일 다시 시도해 주세요.")
    if res.status_code >= 400:
        raise TransitError(f"카카오 API 오류 ({res.status_code}): {res.text[:150]}")
    try:
        return res.json()
    except ValueError as e:
        raise TransitError("카카오 응답을 읽지 못했어요.") from e


# ═══════════════════════════ 1. 길찾기 (카카오맵) ═══════════════════════════
ARROW = re.compile(r"\s*(?:→|->|=>|>|~|에서)\s*")
TAIL = re.compile(r"(?:\s*(?:까지|가는\s*(?:길|방법|경로|법)|길찾기|\s경로|\s방법|좀|알려\s*줘|알려\s*주세요|[?？!.]))+\s*$")


def parse_route(text: str | None) -> tuple[str, str] | None:
    """'강남역 → 판교역' · '강남역에서 판교역까지' · '강남역 판교역' → ('강남역', '판교역'). 못 알아들으면 None."""
    text = TAIL.sub("", (text or "").strip())
    parts = [p.strip() for p in ARROW.split(text, maxsplit=1)]
    if len(parts) != 2:
        parts = text.split()
    if len(parts) != 2 or not all(parts):
        return None
    return parts[0], parts[1]


def find_place(name: str) -> dict:
    """장소 이름 → {'name', 'address', 'x'(경도), 'y'(위도)}. 카카오 '키워드로 장소 검색' 1등 결과."""
    data = kakao_get(KAKAO_KEYWORD_URL, {"query": name, "size": 1})
    docs = data.get("documents") or []
    if not docs:
        raise TransitError(f"'{name}' 을(를) 지도에서 찾지 못했어요. 더 정확한 이름(예: 강남역 2호선)으로 써 주세요.")
    d = docs[0]
    return {"name": d.get("place_name", name), "address": d.get("road_address_name") or d.get("address_name", ""),
            "x": d["x"], "y": d["y"]}


STATUS_TEXT = {
    "STARTNODES_NULL": "출발지 근처에 대중교통 정류장/역이 없어요.",
    "ENDNODES_NULL": "도착지 근처에 대중교통 정류장/역이 없어요.",
    "EQUAL_POINTS": "출발지와 도착지가 같아요.",
    "NO_RESULTS": "대중교통 경로를 찾지 못했어요. (너무 가깝거나 너무 먼 거리일 수 있어요)",
    "INVALID_REQUEST": "요청 값이 잘못됐어요.",
}
STEP_ICON = {"WALKING": "🚶", "BUS": "🚌", "SUBWAY": "🚇"}


def minutes(seconds) -> int:
    return max(1, round((seconds or 0) / 60))


def format_step(step: dict) -> str:
    """경로의 한 구간 → '🚇 신분당선 강남 → 판교 (2개 역, 13분)'"""
    p = step.get("properties", {})
    kind, time = p.get("type", ""), minutes(p.get("time"))
    if kind == "WALKING":
        return f"🚶 도보 {time}분"
    vehicles = ", ".join(v.get("name", "") for v in p.get("vehicles") or [] if v.get("name"))
    stops = [s.get("name", "") for s in p.get("stops") or []]
    where = f" {stops[0]} → {stops[-1]}" if len(stops) >= 2 else ""
    count = f"{len(stops) - 1}개 {'역' if kind == 'SUBWAY' else '정류장'}, " if len(stops) >= 2 else ""
    return f"{STEP_ICON.get(kind, '•')} {vehicles or p.get('guidance', kind)}{where} ({count}{time}분)"


def format_routes(start: dict, end: dict, data: dict, limit: int = 3) -> str:
    """카카오 응답 → 슬랙 메시지. 경로는 최대 limit 개."""
    status = data.get("status")
    head = f"🗺️ *{start['name']} → {end['name']}* 대중교통 길찾기"
    if status != "OK":
        return f"{head}\n{STATUS_TEXT.get(status, f'경로를 찾지 못했어요. ({status})')}"
    lines = [head]
    for i, route in enumerate((data.get("routes") or [])[:limit], 1):
        p = route.get("properties", {})
        fare = (p.get("fare") or {}).get("value")
        fare_text = f" · {fare:,}원" if isinstance(fare, int) else ""
        steps = [s for s in route.get("steps") or []
                 if not (s.get("properties", {}).get("type") == "WALKING" and minutes(s["properties"].get("time")) < 1)]
        lines.append(f"\n*{i}) {minutes(p.get('totalTime'))}분*{fare_text} · 환승 {p.get('transfers', 0)}회")
        lines.append("   " + "  →  ".join(format_step(s) for s in steps))
    url = (data.get("properties") or {}).get("landingURL")
    if url:
        lines.append(f"\n<{url}|카카오맵에서 지도로 보기>")
    lines.append(f"_출발: {start['address']} / 도착: {end['address']}_")
    return "\n".join(lines)


def find_route(origin: str, destination: str) -> str:
    """출발지 · 도착지 이름 → 사람이 읽는 길찾기 결과 문장."""
    try:
        start, end = find_place(origin), find_place(destination)
        data = kakao_get(KAKAO_TRANSIT_URL, {
            "start_x": start["x"], "start_y": start["y"], "end_x": end["x"], "end_y": end["y"],
            "s_name": start["name"], "e_name": end["name"]})
        return format_routes(start, end, data)
    except TransitError as e:
        return f"길찾기 실패: {e}"
    except RuntimeError as e:          # get_env: .env 에 키가 없을 때
        return f"길찾기 실패: {e}"


# ═══════════════════════════ 2. 서울 버스 실시간 위치 ═══════════════════════════
def bus_key() -> str:
    """버스 키가 따로 없으면 3회차 기상청 키(같은 공공데이터포털 계정 키)를 씁니다."""
    return os.getenv("SEOUL_BUS_KEY") or get_env("KMA_SERVICE_KEY")


BUS_AUTH_ERRORS = {   # 공공데이터포털이 키 문제일 때 보내는 오류 이름 → 쉬운 설명
    "SERVICE_KEY_IS_NOT_REGISTERED_ERROR": "이 API 에 키가 아직 등록되지 않았어요. 공공데이터포털에서 "
                                           "'서울특별시_노선정보조회 서비스'와 '서울특별시_버스위치정보조회 서비스' 를 "
                                           "둘 다 활용신청했는지 확인하세요. 신청 직후라면 1~2시간 뒤에 다시 해 보세요.",
    "SERVICE_ACCESS_DENIED_ERROR": "이 API 를 쓸 권한이 없어요. 두 버스 API 활용신청 상태(승인)를 확인하세요.",
    "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR": "오늘 호출 한도(개발계정 하루 1,000건)를 넘었어요. 내일 다시 해 보세요.",
    "NO_OPENAPI_SERVICE_ERROR": "주소(URL)가 없는 API 라고 해요. app/transit.py 의 BUS_..._URL 을 확인하세요.",
}
BUS_ERROR_TAG = re.compile(r"<(?:returnAuthMsg|errMsg|headerMsg)>([^<]+)<")


def bus_error_reason(res) -> str:
    """버스 API 오류 응답에서 이유를 꺼냅니다. (오류는 JSON 이 아니라 XML 로 오는 경우가 많아요)"""
    text = res.text or ""
    for name, help_text in BUS_AUTH_ERRORS.items():
        if name in text:
            return f"{help_text} ({name})"
    if "등록되지 않은 서비스키" in text:      # 서울 버스 서버가 JSON 으로 보내는 키 미등록 오류
        return BUS_AUTH_ERRORS["SERVICE_KEY_IS_NOT_REGISTERED_ERROR"] + " (등록되지 않은 서비스키)"
    found = BUS_ERROR_TAG.findall(text)
    detail = " / ".join(dict.fromkeys(f.strip() for f in found)) or text.strip()[:120] or "내용 없음"
    return f"HTTP {res.status_code}: {detail}"


def bus_get(url: str, params: dict) -> list[dict]:
    """서울 버스 API 호출 → itemList (없으면 빈 리스트)."""
    try:
        res = requests.get(url, params={"serviceKey": bus_key(), "resultType": "json", **params}, timeout=10)
    except requests.RequestException as e:
        raise TransitError(f"서울 버스 서버에 연결하지 못했어요 ({type(e).__name__}: {e}).") from e
    log.info("버스 API %s → HTTP %s", url.rsplit("/", 1)[-1], res.status_code)
    if res.status_code >= 400:         # 4xx · 5xx: 이유를 응답 본문에서 꺼내 보여 줍니다
        raise TransitError(bus_error_reason(res))
    try:
        data = res.json()
    except ValueError as e:            # 키 오류 · 미신청이면 JSON 대신 XML 이 옵니다
        raise TransitError(bus_error_reason(res)) from e
    header = data.get("msgHeader") or {}
    code = str(header.get("headerCd", ""))
    if code not in ("0", "4"):         # 0 정상, 4 결과 없음
        raise TransitError(f"버스 API 오류 {code}: {header.get('headerMsg', '')} "
                           "(활용신청 직후라면 1~2시간 뒤에 다시 해 보세요)")
    return (data.get("msgBody") or {}).get("itemList") or []


ROUTE_TYPE = {"1": "공항", "2": "마을", "3": "간선", "4": "지선", "5": "순환", "6": "광역", "7": "인천", "8": "경기",
              "0": "공용"}


def find_bus_route(number: str) -> dict:
    """버스 번호 '146' → 노선 정보 dict (busRouteId 등). 정확히 같은 번호를 우선."""
    items = bus_get(BUS_ROUTE_LIST_URL, {"strSrch": number})
    if not items:
        raise TransitError(f"서울 버스 '{number}' 번을 찾지 못했어요. (서울시 버스만 지원해요)")
    exact = [i for i in items if i.get("busRouteNm") == number]
    return (exact or items)[0]


def bus_location(number: str, limit: int = 15) -> str:
    """버스 번호 → 지금 달리는 차량들이 어느 정류소에 있는지."""
    number = (number or "").strip().replace("번", "")
    if not number:
        return "버스 번호를 써 주세요. 예) /bus 146"
    try:
        route = find_bus_route(number)
        rid = route["busRouteId"]
        stations = bus_get(BUS_STATIONS_URL, {"busRouteId": rid})
        buses = bus_get(BUS_POSITION_URL, {"busRouteId": rid})
    except TransitError as e:
        return f"버스 조회 실패: {e}"
    except (RuntimeError, KeyError) as e:
        return f"버스 조회 실패: {e}"

    by_id = {str(s.get("station")): s for s in stations}
    by_seq = {str(s.get("seq")): s for s in stations}
    kind = ROUTE_TYPE.get(str(route.get("routeType")), "")
    head = (f"🚌 *{route.get('busRouteNm', number)}번* {kind} "
            f"({route.get('stStationNm', '?')} ↔ {route.get('edStationNm', '?')}) 운행 중 {len(buses)}대")
    if not buses:
        return head + "\n지금 운행 중인 차량이 없어요. (첫차 전 · 막차 후일 수 있어요)"
    lines = [head]
    buses.sort(key=lambda b: int(b.get("sectOrd") or 0))
    for b in buses[:limit]:
        st = by_id.get(str(b.get("lastStnId"))) or by_seq.get(str(b.get("sectOrd"))) or {}
        name = st.get("stationNm", "알 수 없는 정류소")
        toward = f" ({st['direction']} 방면)" if st.get("direction") else ""
        state = "도착" if str(b.get("stopFlag")) == "1" else "출발"
        plate = str(b.get("plainNo", ""))[-4:]
        lines.append(f"• {name} {state}{toward}  `{plate}`")
    if len(buses) > limit:
        lines.append(f"…외 {len(buses) - limit}대")
    return "\n".join(lines)


# ═══════════════════════════ 3. 서울 지하철 실시간 위치 · 도착 ═══════════════════════════
LINE_NAMES = ["1호선", "2호선", "3호선", "4호선", "5호선", "6호선", "7호선", "8호선", "9호선",
              "경의중앙선", "공항철도", "경춘선", "수인분당선", "신분당선", "우이신설선", "서해선", "경강선", "GTX-A"]
LINE_ALIAS = {"경의선": "경의중앙선", "중앙선": "경의중앙선", "분당선": "수인분당선", "수인선": "수인분당선",
              "공항": "공항철도", "우이선": "우이신설선", "gtx": "GTX-A", "gtxa": "GTX-A", "gtx-a": "GTX-A"}
SUBWAY_ID = {"1001": "1호선", "1002": "2호선", "1003": "3호선", "1004": "4호선", "1005": "5호선", "1006": "6호선",
             "1007": "7호선", "1008": "8호선", "1009": "9호선", "1061": "중앙선", "1063": "경의중앙선",
             "1065": "공항철도", "1067": "경춘선", "1075": "수인분당선", "1077": "신분당선",
             "1092": "우이신설선", "1093": "서해선", "1081": "경강선", "1032": "GTX-A"}
TRAIN_STATE = {"0": "진입", "1": "도착", "2": "출발", "3": "전역 출발"}


def normalize_line(text: str) -> str | None:
    """'2' · '2호선' · '분당선' → 공식 호선 이름. 호선이 아니면 None (→ 역 이름으로 봄)."""
    t = (text or "").strip().replace(" ", "")
    if re.fullmatch(r"[1-9]", t):
        t += "호선"
    t = LINE_ALIAS.get(t.lower(), t)
    return t if t in LINE_NAMES else None


def subway_get(service: str, name: str, end: int) -> list[dict]:
    """서울 실시간 지하철 API 호출 → 목록. service: realtimePosition(호선) / realtimeStationArrival(역)."""
    url = SUBWAY_URL.format(key=get_env("SEOUL_SUBWAY_KEY"), service=service, end=end, name=quote(name))
    try:
        res = requests.get(url, timeout=10)
        res.raise_for_status()
        data = res.json()
    except requests.RequestException as e:
        raise TransitError(f"서울 지하철 서버에 연결하지 못했어요 ({type(e).__name__}).") from e
    except ValueError as e:
        raise TransitError("지하철 응답을 읽지 못했어요.") from e
    err = data.get("errorMessage") or data            # 성공 시 errorMessage 안에, 실패 시 맨 위에 code 가 옵니다
    code = str(err.get("code", ""))
    if code == "INFO-200":                            # 해당하는 데이터가 없습니다
        return []
    if code and code != "INFO-000":
        if code == "INFO-100":
            raise TransitError("서울 지하철 인증키가 틀렸어요. .env 의 SEOUL_SUBWAY_KEY 를 확인하세요.")
        raise TransitError(f"지하철 API 오류 {code}: {err.get('message', '')}")
    return data.get("realtimePositionList") or data.get("realtimeArrivalList") or []


def subway_positions(line: str, limit: int = 12) -> str:
    """호선 → 지금 달리는 열차들의 위치 (상행/하행 나눠서)."""
    trains = subway_get("realtimePosition", line, 200)
    if not trains:
        return f"🚇 *{line}* 지금 위치 정보가 있는 열차가 없어요. (운행 시간이 아니거나 서비스 점검 중일 수 있어요)"
    lines = [f"🚇 *{line}* 운행 중 {len(trains)}대 (실시간)"]
    for updn, title in (("0", "상행/내선"), ("1", "하행/외선")):
        group = [t for t in trains if str(t.get("updnLine")) == updn]
        if not group:
            continue
        lines.append(f"\n*{title}* {len(group)}대")
        for t in group[:limit]:
            express = " (급행)" if str(t.get("directAt")) in ("1", "7") else ""
            last = " 🔚막차" if str(t.get("lstcarAt")) == "1" else ""
            state = TRAIN_STATE.get(str(t.get("trainSttus")), "")
            lines.append(f"• {t.get('statnNm', '?')}역 {state} → {t.get('statnTnm', '?')}행{express}{last}")
        if len(group) > limit:
            lines.append(f"…외 {len(group) - limit}대")
    return "\n".join(lines)


def subway_arrivals(station: str, line: str | None = None, limit: int = 8) -> str:
    """역 이름 → 그 역에 곧 도착하는 열차들 (몇 분 후 · 전역 출발 등)."""
    station = re.sub(r"역$", "", station.strip()) or station
    items = subway_get("realtimeStationArrival", station, 30)
    if line:
        items = [i for i in items if SUBWAY_ID.get(str(i.get("subwayId"))) == line]
    if not items:
        return f"🚉 *{station}역* 도착 예정 열차 정보가 없어요. (역 이름을 확인하거나 운행 시간인지 확인해 주세요)"
    lines = [f"🚉 *{station}역* 도착 정보 (실시간)"]
    for i in items[:limit]:
        name = SUBWAY_ID.get(str(i.get("subwayId")), "")
        msg = i.get("arvlMsg2") or ""
        now_at = i.get("arvlMsg3")
        where = f" (지금 {now_at})" if now_at and now_at not in msg else ""
        lines.append(f"• {name} {i.get('trainLineNm', '')}: *{msg}*{where}")
    return "\n".join(lines)


def subway_location(text: str) -> str:
    """'/subway 2호선' → 열차 위치,  '/subway 강남' 또는 '/subway 강남 2호선' → 역 도착 정보."""
    words = (text or "").split()
    if not words:
        return "호선이나 역 이름을 써 주세요. 예) /subway 2호선   /subway 강남   /subway 강남 2호선"
    try:
        line = normalize_line(words[0])
        if line and len(words) == 1:
            return subway_positions(line)
        station = words[1] if line else words[0]
        other = normalize_line(words[1]) if not line and len(words) > 1 else line
        return subway_arrivals(station, other)
    except TransitError as e:
        return f"지하철 조회 실패: {e}"
    except RuntimeError as e:
        return f"지하철 조회 실패: {e}"


# ═══════════════════════════ 4. 슬래시 명령 한곳에서 처리 ═══════════════════════════
ROUTE_HELP = "사용법: /route 출발지 → 도착지   예) /route 강남역 → 판교역,  /route 서울역에서 코엑스"


def handle_command(kind: str, text: str | None) -> str:
    """kind: 'route' · 'bus' · 'subway'.  슬랙에 보낼 답 문장을 돌려줍니다."""
    if kind == "route":
        pair = parse_route(text)
        return find_route(*pair) if pair else ROUTE_HELP
    if kind == "bus":
        return bus_location(text or "")
    if kind == "subway":
        return subway_location(text or "")
    return "알 수 없는 명령이에요."


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
    else:
        print(handle_command(sys.argv[1], " ".join(sys.argv[2:])))
