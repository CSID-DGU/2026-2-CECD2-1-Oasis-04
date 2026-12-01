// 경로 서버가 준 경로를 어르신에게 맞는 순서로 다시 줄 세운다 (2026-11-27).
//
// 경로 서버는 환승이 적은 순, 같으면 빨리 가는 순으로 준다. 화면은 앞의 3개만 보이므로, 환승 없는 버스가 여러 대 있으면
// 훨씬 빠른 지하철 경로가 밀려 보이지 않았다 (예: 충무로역 → 홍대입구. 환승 없는 버스 46~60분 7개 뒤에 지하철 24분·환승 1번).
// 계획서의 어르신 맞춤 점수로 줄을 세운다. 점수가 낮을수록 앞이다.
//
//   점수(분) = 걸리는 시간 + 환승 1번당 10분 + 걷는 거리 100m당 2분
//
// 걷는 거리는 응답의 도보 구간(갈아탈 때와 내려서 목적지까지)을 더한 값이다.
// 출발지에서 첫 정류장·역까지 걷는 거리는 응답에 구간으로 오지 않아 들어가지 않는다.
// 서버 순서는 건드리지 않는다. 점수가 같으면 서버가 준 순서를 지킨다.
//
// 2026-12-01: 경로 서버가 같은 일을 더 자세한 점수로 한다 (server/route_rank.py, 응답의 elder_score).
// 경로마다 elder_score 가 있으면 서버 순서를 그대로 쓰고(rankedByServer), 이 파일의 줄 세우기는 점수가 없는 예전 서버 응답에만 쓴다.

export const TRANSFER_PENALTY_MIN = 10
export const WALK_PENALTY_MIN_PER_100M = 2

const finite = (v) => (Number.isFinite(v) ? v : 0)

/** 경로의 도보 구간 거리 합(m) */
export function walkMeters(route) {
  return (route?.steps ?? []).reduce((sum, s) => (s?.type === 'WALKING' ? sum + finite(s.distance_meters) : sum), 0)
}

/** 어르신 맞춤 점수(분). 걸리는 시간을 모르면 맨 뒤로 가도록 Infinity */
export function elderScore(route) {
  if (!Number.isFinite(route?.duration_seconds)) return Number.POSITIVE_INFINITY
  return route.duration_seconds / 60 + TRANSFER_PENALTY_MIN * finite(route.transfers) + (WALK_PENALTY_MIN_PER_100M * walkMeters(route)) / 100
}

/** 경로 서버가 어르신 맞춤 점수로 줄 세워 준 목록인가: 경로마다 숫자 elder_score 가 있다 (빈 목록은 아님) */
export function rankedByServer(list) {
  return Array.isArray(list) && list.length > 0 && list.every((route) => Number.isFinite(route?.elder_score))
}

/** 점수가 낮은 순으로 줄 세운 새 배열. 점수가 같으면 받은 순서 그대로 */
export function rankRoutes(list) {
  return (list ?? [])
    .map((route, index) => ({ route, index, score: elderScore(route) }))
    .sort((a, b) => (a.score === b.score ? a.index - b.index : a.score < b.score ? -1 : 1))
    .map((item) => item.route)
}
