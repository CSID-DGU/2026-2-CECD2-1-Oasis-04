import { afterEach, expect, it, vi } from 'vitest'
import { createM5 } from '../m5.js'
import { STATES } from '../../state/states.js'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function setup() {
  const frames = []
  const reports = []
  vi.stubGlobal('requestAnimationFrame', (fn) => frames.push(fn))
  vi.stubGlobal('cancelAnimationFrame', (id) => { frames[id - 1] = () => {} })
  vi.spyOn(performance, 'now').mockReturnValue(10000)
  const meter = createM5((r) => reports.push(r))
  return { meter, reports, frames }
}

it('경로가 표시된 뒤에만 기록하고 확인 대기 시간을 포함한다', () => {
  const { meter, reports, frames } = setup()
  meter.begin(4300)
  meter.enter(STATES.CONFIRMING)
  meter.enter(STATES.ROUTING)
  meter.afterRender(true)
  frames.shift()()
  expect(reports).toHaveLength(0)
  frames.shift()()
  expect(reports[0]).toMatchObject({ ms: 5700, asked: true, confirmed: 1, within5s: 0 })
})

it('무발화·실패·취소와 정상 표시를 구분하고 이전 요청의 콜백을 무시한다', () => {
  const { meter, reports, frames } = setup()
  meter.begin(null)
  meter.begin(2000)
  meter.enter(STATES.UNAVAILABLE)
  meter.begin(2000)
  const cancel = meter.afterRender(true)
  cancel()
  meter.enter(STATES.IDLE)
  frames.shift()()
  expect(reports.map((r) => r.outcome)).toEqual(['noVoiceTimestamp', 'UNAVAILABLE', 'IDLE'])
  expect(reports[2]).toMatchObject({ attempts: 3, displayed: 0, p90Ms: null })
})

it('100건의 P90은 오름차순 90번째다', () => {
  const { meter, reports, frames } = setup()
  for (let i = 100; i > 0; --i) {
    meter.begin(10000 - 60 * i)
    meter.afterRender(true)
    frames.shift()()
    frames.shift()()
  }
  expect(reports.at(-1)).toMatchObject({ attempts: 100, displayed: 100, p90Ms: 5400, within5s: 83 })
})
