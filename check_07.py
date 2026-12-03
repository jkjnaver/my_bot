"""7회차 점검: 길찾기 · 버스 · 지하철 (가짜 응답으로 해석 · 메시지 · 슬래시 명령 · @멘션 도구 검사)
실제 카카오 · 서울시 · 슬랙 · Gemini 는 호출하지 않습니다. (키 없이 실행)

내 my_bot 폴더에서:  python check_07.py
"""
import json
import logging
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
for k in ("GEMINI_API_KEY", "KAKAO_REST_API_KEY", "SEOUL_BUS_KEY", "SEOUL_SUBWAY_KEY"):
    os.environ.setdefault(k, "test-key")
logging.disable(logging.CRITICAL)

from app import transit as t  # noqa: E402

results = []


def check(title, ok, hint=""):
    results.append(bool(ok))
    print(f"[{'통과' if ok else '실패'}] {title}" + ("" if ok else f"\n        → {hint}"))


class FakeResponse:
    def __init__(self, data, status=200):
        self.status_code, self._data = status, data
        self.text = json.dumps(data, ensure_ascii=False)

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise t.requests.HTTPError(f"HTTP {self.status_code}")


# ── 가짜 서버 응답 (실제 API 문서의 필드 이름 그대로) ──
PLACES = {"강남역": {"place_name": "강남역 신분당선", "x": "127.0283", "y": "37.4979", "road_address_name": "서울 강남구 강남대로 지하396"},
          "판교역": {"place_name": "판교역 신분당선", "x": "127.1112", "y": "37.3947", "road_address_name": "경기 성남시 분당구 판교역로 지하160"}}
ROUTE = {"status": "OK", "properties": {"total": 1, "landingURL": "https://map.kakao.com/link/x"},
         "routes": [{"properties": {"type": "SUBWAY", "totalDistance": 14000, "totalTime": 1500, "transfers": 0,
                                    "fare": {"value": 2050, "min": 2050, "max": 2050}},
                     "steps": [
                         {"properties": {"type": "WALKING", "time": 180, "distance": 150}},
                         {"properties": {"type": "SUBWAY", "time": 960, "distance": 13500,
                                         "vehicles": [{"name": "신분당선", "type": "일반"}],
                                         "stops": [{"name": "강남"}, {"name": "양재"}, {"name": "양재시민의숲"},
                                                   {"name": "청계산입구"}, {"name": "판교"}]}},
                         {"properties": {"type": "WALKING", "time": 120, "distance": 100}}]}]}
BUS_ROUTES = [{"busRouteId": "100100022", "busRouteNm": "146", "routeType": "3", "stStationNm": "상계주공7단지",
               "edStationNm": "강남역"},
              {"busRouteId": "999", "busRouteNm": "1460", "routeType": "4"}]
BUS_STATIONS = [{"seq": "1", "station": "S1", "stationNm": "상계주공7단지", "direction": "강남역"},
                {"seq": "2", "station": "S2", "stationNm": "노원역", "direction": "강남역"},
                {"seq": "3", "station": "S3", "stationNm": "강남역", "direction": "상계주공7단지"}]
BUS_POS = [{"vehId": "V2", "plainNo": "서울74사1234", "sectOrd": "3", "lastStnId": "S3", "stopFlag": "1"},
           {"vehId": "V1", "plainNo": "서울74사5678", "sectOrd": "2", "lastStnId": "S2", "stopFlag": "0"}]
POSITIONS = {"errorMessage": {"status": 200, "code": "INFO-000", "message": "정상 처리되었습니다."},
             "realtimePositionList": [
                 {"subwayNm": "2호선", "statnNm": "강남", "statnTnm": "성수", "updnLine": "0", "trainSttus": "1",
                  "directAt": "0", "lstcarAt": "0"},
                 {"subwayNm": "2호선", "statnNm": "역삼", "statnTnm": "신도림", "updnLine": "1", "trainSttus": "2",
                  "directAt": "0", "lstcarAt": "1"}]}
ARRIVALS = {"errorMessage": {"status": 200, "code": "INFO-000"},
            "realtimeArrivalList": [
                {"subwayId": "1002", "trainLineNm": "성수행 - 역삼방면", "arvlMsg2": "3분 후 (선릉)", "arvlMsg3": "선릉"},
                {"subwayId": "1077", "trainLineNm": "광교행 - 양재방면", "arvlMsg2": "강남 도착", "arvlMsg3": "강남"}]}
calls = []


def fake_get(url, params=None, headers=None, timeout=None):
    calls.append({"url": url, "params": params or {}, "headers": headers or {}, "timeout": timeout})
    params = params or {}
    if "keyword" in url:
        doc = PLACES.get(params.get("query"))
        return FakeResponse({"documents": [doc] if doc else []})
    if "routing/publictraffic" in url:
        return FakeResponse(ROUTE)
    if "getBusRouteList" in url:
        items = [r for r in BUS_ROUTES if params.get("strSrch") in r["busRouteNm"]]
        return FakeResponse({"msgHeader": {"headerCd": "0" if items else "4"}, "msgBody": {"itemList": items or None}})
    if "getStaionByRoute" in url:
        return FakeResponse({"msgHeader": {"headerCd": "0"}, "msgBody": {"itemList": BUS_STATIONS}})
    if "getBusPosByRtid" in url:
        return FakeResponse({"msgHeader": {"headerCd": "0"}, "msgBody": {"itemList": BUS_POS}})
    if "realtimePosition" in url:
        return FakeResponse(POSITIONS)
    if "realtimeStationArrival" in url:
        return FakeResponse(ARRIVALS)
    return FakeResponse({}, 404)


def mission_parse():
    print("── 1. 출발지 · 도착지 알아듣기 ──")
    cases = {"강남역 → 판교역": ("강남역", "판교역"), "강남역 -> 판교역": ("강남역", "판교역"),
             "서울역에서 코엑스까지 가는 길 알려줘": ("서울역", "코엑스"), "서울역 코엑스": ("서울역", "코엑스"),
             "가로수길 > 판교역": ("가로수길", "판교역")}
    for text, want in cases.items():
        check(f"'{text}' → {want}", t.parse_route(text) == want, f"지금: {t.parse_route(text)}")
    for bad in ("강남역", "", "강남역 판교역 서울역"):
        check(f"'{bad}' → 못 알아들음(None)", t.parse_route(bad) is None, f"지금: {t.parse_route(bad)}")
    check("'2' · '분당선' → 호선 이름", t.normalize_line("2") == "2호선" and t.normalize_line("분당선") == "수인분당선")
    check("'강남' 은 호선이 아님(None → 역 이름)", t.normalize_line("강남") is None)


def mission_route():
    print("\n── 2. 길찾기 (가짜 카카오) ──")
    calls.clear()
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("route", "강남역 → 판교역")
    kakao = [c for c in calls if "kakao" in c["url"]]
    check("카카오 호출에 Authorization: KakaoAK <키> 헤더",
          kakao and all(c["headers"].get("Authorization", "").startswith("KakaoAK ") for c in kakao), kakao)
    route_call = next((c for c in calls if "publictraffic" in c["url"]), {})
    check("경로 요청: start_x=경도, start_y=위도 (장소 검색 결과 좌표)",
          route_call.get("params", {}).get("start_x") == "127.0283" and route_call["params"].get("end_y") == "37.3947",
          route_call)
    check("모든 호출에 timeout", all(c["timeout"] for c in calls))
    check("결과: 25분 · 2,050원 · 환승 0회", "25분" in out and "2,050원" in out and "환승 0회" in out, out)
    check("결과: 🚇 신분당선 강남 → 판교 (4개 역)", "신분당선 강남 → 판교 (4개 역" in out, out)
    check("결과: 카카오맵 링크", "map.kakao.com" in out, out)
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("route", "강남역 → 없는장소")
    check("없는 장소 → '찾지 못했어요' 안내", "찾지 못했" in out and "없는장소" in out, out)
    with patch.object(t.requests, "get", lambda *a, **k: FakeResponse({"msg": "unauthorized"}, 401)):
        out = t.handle_command("route", "강남역 → 판교역")
    check("키 틀림(401) → 멈추지 않고 키 확인 안내", "KAKAO_REST_API_KEY" in out, out)
    with patch.object(t.requests, "get", lambda *a, **k: FakeResponse({"msg": "disabled"}, 403)):
        out = t.handle_command("route", "강남역 → 판교역")
    check("카카오맵 꺼짐(403) → [사용 설정] 안내", "사용 설정" in out, out)
    check("사용법 안내", "사용법" in t.handle_command("route", "강남역"))


def mission_bus():
    print("\n── 3. 서울 버스 실시간 위치 (가짜 서울시) ──")
    calls.clear()
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("bus", "146번")
    check("'146번' → 146 노선(1460 아님)", "*146번*" in out and "간선" in out, out)
    check("JSON 으로 요청 (resultType=json) + serviceKey",
          all(c["params"].get("resultType") == "json" and c["params"].get("serviceKey") for c in calls), calls)
    check("차량 2대 위치: 노원역 출발 · 강남역 도착",
          "운행 중 2대" in out and "노원역 출발" in out and "강남역 도착" in out, out)
    check("앞쪽 정류소 차량부터 (노원역 → 강남역 순서)", out.find("노원역") < out.find("강남역 도착"), out)
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("bus", "9999")
    check("없는 버스 → 안내", "찾지 못했" in out, out)
    with patch.object(t.requests, "get", lambda *a, **k: FakeResponse({"msgHeader": {"headerCd": "7",
                                                                                     "headerMsg": "인증 실패"}})):
        out = t.handle_command("bus", "146")
    check("키 오류 → 멈추지 않고 안내", "인증 실패" in out, out)
    xml = ("<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg>"
           "<returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg></cmmMsgHeader></OpenAPI_ServiceResponse>")

    class XmlResponse(FakeResponse):
        def __init__(self):
            super().__init__({}, 401)
            self.text = xml

        def json(self):
            raise ValueError("not json")

    with patch.object(t.requests, "get", lambda *a, **k: XmlResponse()):
        out = t.handle_command("bus", "146")
    check("HTTP 401 + 키 미등록(XML) → 활용신청 안내", "활용신청" in out and "NOT_REGISTERED" in out, out)


def mission_subway():
    print("\n── 4. 지하철 실시간 위치 · 도착 (가짜 서울시) ──")
    calls.clear()
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("subway", "2호선")
    check("주소: …/json/realtimePosition/…/2호선(URL 인코딩)",
          calls and "/json/realtimePosition/" in calls[0]["url"] and "%ED%98%B8%EC%84%A0" in calls[0]["url"], calls)
    check("상행 · 하행 나눠서 위치", "상행" in out and "하행" in out and "강남역 도착" in out and "역삼역 출발" in out, out)
    check("막차 표시", "막차" in out, out)
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("subway", "강남역")
    check("역 이름 → 도착 정보 (역 글자 떼고 요청)", "realtimeStationArrival" in calls[-1]["url"]
          and calls[-1]["url"].endswith("/" + t.quote("강남")) and "3분 후" in out, out)
    with patch.object(t.requests, "get", fake_get):
        out = t.handle_command("subway", "강남 2호선")
    check("'강남 2호선' → 2호선만", "2호선" in out and "신분당선" not in out, out)
    with patch.object(t.requests, "get", lambda *a, **k: FakeResponse({"status": 500, "code": "INFO-200",
                                                                       "message": "해당하는 데이터가 없습니다."})):
        out = t.handle_command("subway", "2호선")
    check("데이터 없음(INFO-200) → 안내", "없어요" in out, out)
    with patch.object(t.requests, "get", lambda *a, **k: FakeResponse({"status": 500, "code": "INFO-100"})):
        out = t.handle_command("subway", "2호선")
    check("키 틀림(INFO-100) → SEOUL_SUBWAY_KEY 안내", "SEOUL_SUBWAY_KEY" in out, out)


def mission_slack():
    print("\n── 5. 슬래시 명령 · @멘션 도구 ──")
    try:
        import bot
    except Exception as e:  # noqa: BLE001
        check("bot.py 불러오기", False, f"{type(e).__name__}: {e}")
        return
    check("bot.py 에 transit_command", hasattr(bot, "transit_command"), "7회차 bot.py 로 교체")
    if not hasattr(bot, "transit_command"):
        return
    acked, said = [], []
    with patch.object(t.requests, "get", fake_get):
        bot.transit_command(lambda: acked.append(1), lambda **kw: said.append(kw),
                            {"command": "/bus", "text": "146", "channel_id": "C_TEST1"})
    check("ack() 먼저 · 답장 1번", acked and len(said) == 1, said)
    check("답장은 채널 모두에게 보이게 (response_type=in_channel)",
          said and said[0].get("response_type") == "in_channel", said)
    check("/bus → 버스 기능", said and "146번" in said[0].get("text", ""), said)

    from app import agent
    replies = [
        {"role": "assistant", "content": None, "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "find_route", "arguments": json.dumps({"origin": "강남역", "destination": "판교역"})}}]},
        {"role": "assistant", "content": "신분당선으로 25분 걸려요."},
    ]
    seen = []

    def fake_llm(messages, tools=None):
        seen.append((messages[:], [x["function"]["name"] for x in tools or []]))
        return replies[len(seen) - 1]

    with patch.object(agent, "call_llm", fake_llm), patch.object(t.requests, "get", fake_get):
        answer = agent.ask("강남역에서 판교역 어떻게 가?", slack=(object(), "U1", "C_TEST1"))
    names = set(seen[0][1]) if seen else set()
    check("@멘션(slack 있음) → find_route · get_bus_location · get_subway_location 도구 전달",
          {"find_route", "get_bus_location", "get_subway_location"} <= names, names)
    tool_msg = [m for m in seen[1][0] if m.get("role") == "tool"] if len(seen) > 1 else []
    check("AI 가 고른 find_route 실행 결과가 AI 에게 전달됨", tool_msg and "신분당선" in tool_msg[0]["content"], tool_msg)
    check("최종 답장", "25분" in answer, answer)
    check("slack 없이 부르면 기존 도구 3개만 (5회차 그대로)", len(agent.TOOLS) == 3)


if __name__ == "__main__":
    mission_parse()
    mission_route()
    mission_bus()
    mission_subway()
    mission_slack()
    print(f"\n결과: {sum(results)}/{len(results)} 통과")
    sys.exit(0 if all(results) else 1)
