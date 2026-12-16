// npm run dev:real로 실행하고 ?m5=1을 붙인 탭에서만 동작한다.
// 마지막 음성 감지 시점부터 경로 카드가 그려질 때까지 측정한다. 무음 대기와 확인 시간도 포함한다.
// 화면 표시 시점은 두 번째 애니메이션 프레임으로 근사한다. 음성·전사·위치 정보는 기록하지 않는다.
import { STATES } from '../state/states.js'

export function createM5(report) {
  let current = null
  let attempts = 0
  let confirmed = 0
  const elapsed = []

  function finish(outcome) {
    if (!current) return
    const { start, asked } = current
    current = null
    const ms = outcome === 'displayed' ? Math.round(performance.now() - start) : null
    attempts += 1
    if (asked) confirmed += 1
    if (ms !== null) elapsed.push(ms)
    const sorted = [...elapsed].sort((a, b) => a - b)
    report({
      attempts, outcome, asked, ms, confirmed, displayed: sorted.length,
      p90Ms: sorted[Math.ceil(0.9 * sorted.length) - 1] ?? null,
      within5s: sorted.filter((v) => v <= 5000).length,
    })
  }

  return {
    begin(start) {
      finish('restarted')
      current = { start, asked: false }
      if (!Number.isFinite(start)) finish('noVoiceTimestamp')
    },
    enter(state) {
      if (!current) return
      if (state === STATES.CONFIRMING) current.asked = true
      if ([STATES.LISTENING, STATES.IDLE, STATES.FAIL_COUNT_CHECK, STATES.UNAVAILABLE,
        STATES.MANUAL_SELECT, STATES.STARTUP_CHECK, STATES.QR_HANDOFF].includes(state)) finish(state)
    },
    afterRender(hasRoute) {
      if (!current) return
      if (!hasRoute) return finish('noRoute')
      const trial = current
      let frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => {
          if (current === trial) finish('displayed')
        })
      })
      return () => cancelAnimationFrame(frame)
    },
  }
}

export const m5 = import.meta.env.DEV && typeof window !== 'undefined'
  && new URLSearchParams(window.location.search).get('m5') === '1'
  ? createM5((result) => console.info('[M5]', JSON.stringify(result)))
  : null
