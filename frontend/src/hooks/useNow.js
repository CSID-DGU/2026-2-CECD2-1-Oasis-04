// 지금 시각을 돌려주고, 정한 간격마다 다시 그리게 한다 (Clock, 나중에 경로의 도착 시각).
// 시안(design/mockups/shared/v3.js 의 tick)과 같이 10초마다 본다: 분이 바뀐 뒤 늦어도 10초 안에 띠 시각이 바뀐다.
// 시각은 키오스크 시계에서 읽는다. 설정의 '시각' 탭에서 맞춰 두었으면 그 시각이다 (settings/kioskClock.js, 2026-11-27)

import { useEffect, useState } from 'react'
import { kioskNow } from '../settings/kioskClock.js'

export function useNow(intervalMs = 10_000) {
  const [now, setNow] = useState(() => kioskNow())
  useEffect(() => {
    const id = setInterval(() => setNow(kioskNow()), intervalMs)
    return () => clearInterval(id)
  }, [intervalMs])
  return now
}
