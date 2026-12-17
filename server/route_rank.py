"""어르신 맞춤 경로 점수 (2026-11-29).

경로마다 어르신이 느끼는 부담을 "분" 단위로 더한다. 점수가 낮을수록 앞에 온다.

  점수 = 탑승시간
       + Σ(도보 구간마다) [ 2·m/100 + 2·max(0, m−300)/100 ]
       + 10 · 환승 수
       +  3 · 버스↔지하철 환승 수
       +  2 · 지하철 탑승 구간 수
       −  min(3, Σ(버스 구간마다) (늘 다니는 버스 수 − 1))

  탑승시간      경로 전체 시간에서 원래 응답의 도보 시간을 뺀 값 (기다리는 시간이 어디에 들어 있든 빠지지 않게).
               서버가 붙인 "목적지까지 도보" 구간은 전체 시간에 들어 있지 않으므로 빼지 않는다
  도보          일반인 속도로 잰 도보 시간 대신 거리로 다시 매긴다. 한 구간에서 300m 를 넘게 걸으면 넘은 만큼 두 배.
               구간마다 따로 세서, 탈것을 타는 동안 쉬는 것을 인정한다.
               카카오맵 응답에는 출발지에서 첫 정류장·역까지 걷는 구간이 없어 들어가지 않는다 (ODsay 에는 있다)
  버스↔지하철  도보를 건너뛴 탑승 구간 순서에서 버스와 지하철이 바뀐 횟수 (지상과 승강장 사이를 오르내린다)
  지하철 구간   역에 들어가고 나오는 계단·개찰구
  대안 버스     한 구간을 여러 번호 중 아무거나 타도 되면 덜 기다린다. 특정 시간대에만 다니는 버스
               (화면의 frontend/src/api/real/timedBus.js 가 가리는 "(심야)", "(출근)" 등과 "새벽…")는 세지 않는다.
               서버는 키오스크 시각을 몰라서, 지금 다니는지와 상관없이 늘 다니는 버스만 센다

가중치는 아래 상수로 바꾼다.
"""
import re

from kakao_transit import FINAL_WALK_GUIDANCE, TransitRoute

WALK_MIN_PER_100M = 2.0
LONG_WALK_FROM_M = 300
LONG_WALK_EXTRA_MIN_PER_100M = 2.0
TRANSFER_MIN = 10.0
BUS_SUBWAY_TRANSFER_MIN = 3.0
SUBWAY_LEG_MIN = 2.0
ALTERNATIVE_BUS_MIN = 1.0
ALTERNATIVE_BUS_MAX_MIN = 3.0

# timedBus.js 와 같은 규칙: 괄호 표시, 이름에 표시가 없는 심야버스 번호, "새벽" 으로 시작하는 이름
TIMED_TAGS = {"심야", "출근", "퇴근", "출퇴근", "평일", "공휴일제외"}
NIGHT_BUS_NUMBERS = {"N13", "N15", "N16", "N26", "N30", "N31", "N37", "N51", "N61", "N62", "N64", "N72", "N73", "N75"}
TAG = re.compile(r"\(([^)]*)\)")

RIDE_TYPES = ("BUS", "SUBWAY")


def is_timed_bus(name: str) -> bool:
    """특정 시간대·요일에만 다니는 버스인가 (timedBus.js 의 isTimedBus 와 같은 판단)."""
    name = (name or "").strip()
    tags = {tag.strip() for tag in TAG.findall(name)}
    number = TAG.sub("", name).strip()
    return bool(tags & TIMED_TAGS) or number in NIGHT_BUS_NUMBERS or name.startswith("새벽")


def walk_cost(meters: int) -> float:
    meters = max(0, meters)
    long_part = max(0, meters - LONG_WALK_FROM_M)
    return WALK_MIN_PER_100M * meters / 100 + LONG_WALK_EXTRA_MIN_PER_100M * long_part / 100


def ride_minutes(route: TransitRoute) -> float:
    original_walk = sum(s.duration_seconds for s in route.steps if s.type == "WALKING" and s.guidance != FINAL_WALK_GUIDANCE)
    return max(0, route.duration_seconds - original_walk) / 60


def bus_subway_transfers(route: TransitRoute) -> int:
    rides = [s.type for s in route.steps if s.type in RIDE_TYPES]
    return sum(1 for a, b in zip(rides, rides[1:]) if a != b)


def alternative_buses(route: TransitRoute) -> int:
    total = 0
    for step in route.steps:
        if step.type == "BUS":
            regular = {name.strip() for name in step.vehicle_names if name.strip() and not is_timed_bus(name)}
            total += max(0, len(regular) - 1)
    return total


def elder_score(route: TransitRoute) -> float:
    """어르신 맞춤 점수(분). 낮을수록 좋다."""
    walking = sum(walk_cost(s.distance_meters) for s in route.steps if s.type == "WALKING")
    subway_legs = sum(1 for s in route.steps if s.type == "SUBWAY")
    bonus = min(ALTERNATIVE_BUS_MAX_MIN, ALTERNATIVE_BUS_MIN * alternative_buses(route))
    return (
        ride_minutes(route)
        + walking
        + TRANSFER_MIN * max(0, route.transfers)
        + BUS_SUBWAY_TRANSFER_MIN * bus_subway_transfers(route)
        + SUBWAY_LEG_MIN * subway_legs
        - bonus
    )


def rank_routes(routes: list[TransitRoute]) -> list[tuple[TransitRoute, float]]:
    """(경로, 점수)를 점수가 낮은 순으로. 같으면 환승이 적은 순, 빠른 순, 받은 순서."""
    scored = [(route, elder_score(route)) for route in routes]
    scored.sort(key=lambda item: (round(item[1], 6), item[0].transfers, item[0].duration_seconds))
    return scored
