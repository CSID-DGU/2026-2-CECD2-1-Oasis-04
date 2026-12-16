"""정류장 이름 전체와 번호 읽기. 외부 데이터 없이 CI 표본에 가상 정류장 몇 곳만 추가한다."""
import shutil

import pytest

from bus_stop import BusStopIndex, partial_place, stop_requested
from destination import apply_context, usable_place
from normalize import normalize_name
from search import TransitKB

XY = (127.0, 37.5)


@pytest.fixture(scope="module")
def stops(kb_dir, tmp_path_factory):
    copy = tmp_path_factory.mktemp("bus_stop") / "kb"
    shutil.copytree(kb_dir, copy)
    kb = TransitKB(str(copy), use_embedding=False)
    names = [
        "203동앞", "선릉역2번출구", "선릉역4번출구", "푸른마을13단지", "푸른마을3단지",
        "봄빛2동주민센터", "봄빛2동주민센터", "봄빛2동주민센터(미정차)", "새길.푸른마을1차아파트",
        "은빛마을105동앞", "가람초등학교정문", "서울대공원", "대전시청", "당고개", "한신대학교",
    ]
    for i, name in enumerate(names):
        kb.con.execute("INSERT INTO transit_poi(poi_id, name, name_norm, poi_type, x, y) VALUES (?, ?, ?, 'BUS_STOP', ?, ?)",
                       (f"test{i}", name, normalize_name(name), 127.0 + (7 - i) * 0.001, 37.5))
    for i, lon in enumerate([127.001, 127.002, 127.05, 127.06, 127.1]):
        kb.con.execute("INSERT INTO transit_poi(poi_id,name,name_norm,poi_type,x,y,ars_id) "
                       "VALUES (?, '새빛아파트', '새빛아파트', 'BUS_STOP', ?, 37.5, ?)",
                       (f"same{i}", lon, str(12345 + i)))
    # '한양대'처럼 축약형으로 이미 찾을 수 있는 곳을 발음이 비슷한 다른 대학으로 바꾸지 않는다.
    kb.term_to_pois["한양대"] = {"test13"}
    yield BusStopIndex(kb)
    kb.con.close()


@pytest.mark.parametrize("spoken, name", [
    ("이백 삼 동 앞까지 어떻게 가요?", "203동앞"),
    ("은빛 마을 백 오 동 앞 정류소", "은빛마을105동앞"),
    ("선릉역 두 번 출구로 가 주세요", "선릉역2번출구"),
    ("선릉역 내 번 출구 가려면", "선릉역4번출구"),
    ("푸른 마을 열 세 단지 정류장", "푸른마을13단지"),
    ("저기요 여기서 푸른 마을 열 세 단지까지 안내해 주세요", "푸른마을13단지"),
    ("푸른마을 열쇠 단지까지 가려면", "푸른마을13단지"),
    ("새길 푸른 마을 한 차 아파트 가는 길", "새길.푸른마을1차아파트"),
    ("잠실역 잠실 대교 남단까지", "잠실역.잠실대교남단(중)"),
])
def test_full_spoken_stop(stops, spoken, name):
    got = stops.candidates(spoken, None, XY)
    assert got[0]["name"] == name
    assert got[0]["confirm_stop"]


def test_number_in_original_transcript_survives_correction(stops):
    got = stops.candidates("선릉역2번출구까지", "선릉역 네 번 출구까지", XY)
    assert got[0]["name"] == "선릉역4번출구" and got[0]["confirm_stop"]


def test_control_response_cannot_be_replaced_by_raw_stop(stops):
    assert not stops.candidates("취소", "선릉역2번출구", XY)


def test_closest_boarding_stop(stops):
    got = stops.candidates("봄빛2동주민센터", None, XY)
    assert got[0]["poi_id"] == "test6" and not got[0]["confirm_stop"]


def test_similar_sound_needs_confirmation(stops):
    got = stops.candidates("가람 초등학교 정문 가려면", None, XY)
    assert not got[0]["confirm_stop"]
    got = stops.candidates("가람 초등학교 정뭉 가려면", None, XY)
    assert got[0]["name"] == "가람초등학교정문" and got[0]["confirm_stop"]


@pytest.mark.parametrize("spoken", [
    "선릉역 가려면", "당고개", "종로까지", "대전시청", "서울대 공원 가려는데요", "버스 정류장", "취소", "한양대학교 가려는데요",
    "선릉역 말고 잠실역", "선릉역에서 봄빛2동주민센터까지", "선릉역 세 번 출구까지", "은빛마을106동앞 정류장",
])
def test_leave_other_requests_to_resolver(stops, spoken):
    assert stops.candidates(spoken, None, XY) == []


def test_explicit_stop_even_if_station_has_same_name(stops):
    assert stops.candidates("선릉역 정류장 가는 버스", None, XY)[0]["poi_type"] == "BUS_STOP"


def test_distant_namesakes_need_a_distinct_choice(stops):
    rows = stops.candidates("새빛아파트 정류장 가려면", None, XY)
    assert [r["poi_id"] for r in rows] == ["same0", "same2", "same3"]
    assert all(r["confirm_stop"] and r["ars_id"] in r["stop_hint"] for r in rows)
    assert len({r["stop_hint"] for r in rows}) == 3


def test_number_question_only_accepts_a_short_reply():
    context = {"type": "NUMBER", "stem": "종로", "numbers": [1, 3, 5]}
    assert apply_context("삼 가요.", context) == "종로3가"
    for phrase in ["삼가아파트", "삼가 말고 잠실역", "4가", "이백삼동 앞까지"]:
        assert apply_context(phrase, context) == phrase


def test_partial_matches_and_explicit_stops():
    station = {"name": "서울", "poi_type": "SUBWAY_STATION", "matched": "서울"}
    assert partial_place("독섬 서울 속 정류장 가는 버스", station)
    assert partial_place("서울역 2번 출구까지", station)
    assert not partial_place("서울역 가려면", station)
    assert stop_requested("선릉역 버스 정류장까지")
    assert not stop_requested("선릉역 정류장에서 서울역까지")
    assert not usable_place({"poi_type": "BUS_STOP", "name": "서울역(미정차)"})


def test_station_alias_has_a_bus_alternative(stops):
    top = {"poi_type": "SUBWAY_STATION", "name": "가람", "score": 1}
    choices = stops.alternatives("새빛아파트 가려면", top, XY)
    assert choices[0] == top and len(choices) == 3 and choices[1]["confirm_stop"]
    assert not stops.alternatives("가람역", top, XY)
