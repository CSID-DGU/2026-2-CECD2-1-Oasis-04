"""어르신 맞춤 경로 점수(server/route_rank.py)와 /routes/transit 정렬 테스트. 카카오맵·ODsay 를 부르지 않는다."""
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "server"))
import route_rank as rank
from kakao_transit import FINAL_WALK_GUIDANCE, TransitRoute, TransitStep


def ride(kind, minutes, *names):
    return TransitStep(kind, "", minutes * 60, 1000, ["가", "나"], list(names))


def walk(meters, seconds=0, guidance=""):
    return TransitStep("WALKING", guidance, seconds, meters, [], [])


def route(steps, minutes, transfers=0, kind="BUS"):
    return TransitRoute(type=kind, duration_seconds=minutes * 60, distance_meters=5000, transfers=transfers, steps=steps)


def test_bus_only_route_is_ride_time():
    assert rank.elder_score(route([ride("BUS", 20, "101")], 20)) == 20


@pytest.mark.parametrize(("meters", "cost"), [(0, 0), (100, 2), (300, 6), (400, 10), (800, 26), (-5, 0)])
def test_walk_cost_doubles_after_300m(meters, cost):
    assert rank.walk_cost(meters) == pytest.approx(cost)


def test_long_walk_is_counted_per_segment():
    split = route([walk(300), ride("BUS", 10, "1"), walk(300)], 10)
    joined = route([ride("BUS", 10, "1"), walk(600)], 10)
    assert rank.elder_score(split) == pytest.approx(10 + 12)
    assert rank.elder_score(joined) == pytest.approx(10 + 18)


def test_original_walk_time_is_replaced_but_final_walk_is_not_subtracted():
    # 원래 응답의 도보 5분은 전체 시간 30분에 들어 있고, 서버가 붙인 마지막 도보 3분은 들어 있지 않다
    r = route([walk(200, 300), ride("BUS", 25, "1"), walk(100, 180, FINAL_WALK_GUIDANCE)], 30)
    assert rank.ride_minutes(r) == pytest.approx(25)
    assert rank.elder_score(r) == pytest.approx(25 + 4 + 2)


def test_transfer_mode_change_and_subway_legs():
    r = route([ride("BUS", 10, "1"), walk(0), ride("SUBWAY", 10, "2호선"), ride("SUBWAY", 10, "6호선")], 30, transfers=2, kind="BUS_AND_SUBWAY")
    assert rank.bus_subway_transfers(r) == 1
    # 30 + 환승 2번 20 + 버스↔지하철 3 + 지하철 2구간 4
    assert rank.elder_score(r) == pytest.approx(57)


def test_alternative_buses_skip_timed_and_duplicates_and_are_capped():
    assert rank.alternative_buses(route([ride("BUS", 10, "101", "101", "N37(심야)", "8101(출근)", "새벽A160", "N37")], 10)) == 0
    assert rank.alternative_buses(route([ride("BUS", 10, "101", "102", "N002")], 10)) == 2
    many = route([ride("BUS", 10, *[str(n) for n in range(100, 106)])], 10)
    assert rank.elder_score(many) == pytest.approx(10 - 3)


@pytest.mark.parametrize(("name", "timed"), [
    ("N37(심야)", True), ("N37", True), ("N002", False), ("8761(퇴근)", True), ("9401(평일)", True),
    ("새벽A160", True), ("101", False), ("7016(임시)", False),
])
def test_timed_bus_matches_frontend_rules(name, timed):
    assert rank.is_timed_bus(name) is timed


def test_rank_prefers_fast_subway_over_many_slow_direct_buses():
    # 충무로역 → 홍대입구 사례: 환승 없는 버스 46~60분보다 지하철 24분·환승 1번이 앞에 와야 한다
    buses = [route([ride("BUS", m, "N1"), walk(400, 0, FINAL_WALK_GUIDANCE)], m) for m in (46, 50, 60)]
    subway = route([ride("SUBWAY", 10, "4호선"), walk(200, 180), ride("SUBWAY", 11, "2호선"), walk(150, 0, FINAL_WALK_GUIDANCE)],
                   24, transfers=1, kind="SUBWAY")
    ranked = rank.rank_routes([*buses, subway])
    assert ranked[0][0] is subway
    assert [score for _, score in ranked] == pytest.approx([42, 56, 60, 70])
    assert [r.duration_seconds // 60 for r, _ in ranked[1:]] == [46, 50, 60]


def test_ties_fall_back_to_transfers_then_duration_then_input_order():
    a = route([ride("BUS", 30, "1")], 30)
    b = route([ride("BUS", 30, "2")], 30)
    assert [r for r, _ in rank.rank_routes([a, b])] == [a, b]


def test_endpoint_sorts_by_elder_score(monkeypatch):
    from fastapi.testclient import TestClient

    import app as server

    slow_direct = route([ride("BUS", 50, "1")], 50)
    fast_transfer = route([ride("BUS", 10, "2"), walk(100, 60), ride("BUS", 10, "3")], 21, transfers=1)
    monkeypatch.setattr(server, "find_routes", lambda *args, **kwargs: ([slow_direct, fast_transfer], "KAKAO"))
    monkeypatch.setattr(server, "save_landings", lambda entries: None)
    response = TestClient(server.app).get("/routes/transit", params=dict(
        start_latitude=37.5, start_longitude=127.0, end_latitude=37.6, end_longitude=127.1))
    assert response.status_code == 200
    body = response.json()
    assert [r["duration_seconds"] for r in body] == [21 * 60, 50 * 60]
    assert [r["elder_score"] for r in body] == [32.0, 50.0]
