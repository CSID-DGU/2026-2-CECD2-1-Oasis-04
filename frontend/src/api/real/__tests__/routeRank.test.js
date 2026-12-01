// 경로 순서 (2026-11-27): 걸리는 시간 + 환승 1번당 10분 + 걷는 거리 100m당 2분 점수로 줄 세우는지.
import { describe, it, expect } from 'vitest'
import { elderScore, rankRoutes, rankedByServer, walkMeters } from '../routeRank.js'

const walk = (m) => ({ type: 'WALKING', distance_meters: m, duration_seconds: Math.round(m * 0.9) })
const ride = (type) => ({ type, distance_meters: 5000, duration_seconds: 900 })
const route = (name, minutes, transfers, steps) => ({ name, duration_seconds: minutes * 60, transfers, steps })

describe('경로 순서: 어르신 맞춤 점수', () => {
  it('걷는 거리는 도보 구간만 더한다', () => {
    expect(walkMeters(route('a', 30, 1, [ride('SUBWAY'), walk(120), ride('SUBWAY'), walk(80)]))).toBe(200)
    expect(walkMeters(route('b', 30, 0, [ride('BUS')]))).toBe(0)
    expect(walkMeters({})).toBe(0)
  })

  it('점수는 걸리는 시간 + 환승 1번당 10분 + 걷는 거리 100m당 2분', () => {
    expect(elderScore(route('a', 24, 1, [ride('SUBWAY'), walk(500), ride('SUBWAY')]))).toBe(24 + 10 + 10)
    expect(elderScore(route('b', 49, 0, [ride('BUS'), walk(400)]))).toBe(49 + 8)
    expect(elderScore({ transfers: 0, steps: [] })).toBe(Number.POSITIVE_INFINITY)
  })

  it('환승이 없어도 훨씬 오래 걸리는 버스보다 환승 1번인 지하철이 앞에 온다 (충무로역 → 홍대입구)', () => {
    // 경로 서버가 준 순서: 환승 없는 버스들이 먼저, 지하철은 그 뒤
    const list = [
      route('버스 604', 49, 0, [ride('BUS'), walk(387)]),
      route('버스 7011', 50, 0, [ride('BUS'), walk(810)]),
      route('버스 7101', 53, 0, [ride('BUS'), walk(387)]),
      route('3호선 → 2호선', 24, 1, [ride('SUBWAY'), walk(250), ride('SUBWAY'), walk(252)]),
      route('4호선 → 경의중앙선', 31, 1, [ride('SUBWAY'), walk(60), ride('SUBWAY'), walk(32)]),
    ]
    expect(rankRoutes(list).map((r) => r.name)).toEqual(['4호선 → 경의중앙선', '3호선 → 2호선', '버스 604', '버스 7101', '버스 7011'])
  })

  it('시간 차이가 10분보다 작으면 환승 없는 쪽이 앞이다', () => {
    const list = [route('환승 1번 22분', 22, 1, [ride('SUBWAY'), ride('SUBWAY')]), route('환승 없이 30분', 30, 0, [ride('BUS')])]
    expect(rankRoutes(list).map((r) => r.name)).toEqual(['환승 없이 30분', '환승 1번 22분'])
  })

  it('점수가 같으면 서버가 준 순서를 지키고, 받은 배열은 바꾸지 않는다', () => {
    const list = [route('먼저', 30, 0, [ride('BUS')]), route('나중', 20, 1, [ride('SUBWAY'), ride('SUBWAY')]), route('가장 빠름', 10, 0, [ride('SUBWAY')])]
    const ranked = rankRoutes(list)
    expect(ranked.map((r) => r.name)).toEqual(['가장 빠름', '먼저', '나중'])
    expect(list.map((r) => r.name)).toEqual(['먼저', '나중', '가장 빠름'])
    expect(rankRoutes(null)).toEqual([])
  })

  it('걸리는 시간을 모르는 경로는 맨 뒤로 간다', () => {
    const list = [{ name: '모름', transfers: 0, steps: [] }, route('앎', 90, 2, [ride('BUS'), ride('BUS'), ride('BUS')])]
    expect(rankRoutes(list).map((r) => r.name)).toEqual(['앎', '모름'])
  })

  it('경로마다 서버의 elder_score 가 있을 때만 서버가 줄 세운 것으로 본다 (2026-12-01)', () => {
    const scored = (name, score) => ({ ...route(name, 30, 0, [ride('BUS')]), elder_score: score })
    expect(rankedByServer([scored('a', 34), scored('b', 40.7)])).toBe(true)
    expect(rankedByServer([scored('a', 34), route('b', 30, 0, [ride('BUS')])])).toBe(false)   // 하나라도 없으면 화면이 줄 세운다
    expect(rankedByServer([scored('a', null)])).toBe(false)
    expect(rankedByServer([])).toBe(false)
    expect(rankedByServer(null)).toBe(false)
  })
})
