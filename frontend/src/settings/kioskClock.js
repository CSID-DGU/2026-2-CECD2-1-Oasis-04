// 키오스크가 '지금' 으로 쓰는 시각. 설정 페이지의 '시각' 탭(ClockTab.jsx)에서 임의로 맞출 수 있다 (2026-11-27).
//
// 실제와 다른 때의 화면을 보려고 둔다. 예: 낮에 심야버스 경로가 나오는지, 출근 시간대에만 다니는 버스가 걸러지는지, 시연 때 보일 시각.
// 맞춘 시각에 멈춰 있지 않고 거기서부터 흐른다. 저장하는 것은 실제 시각과의 차이(ms)이고, 화면을 새로 열어도 그 차이는 그대로다.
//
// 이 시각을 쓰는 곳
//   띠의 날짜·시각과 경로 카드의 도착 시각 (hooks/useNow.js → Clock, RouteArrive)
//   운행 시간 밖의 버스 경로 거르기 (api/real/route.js → timedBus.js)
// 쓰지 않는 곳: 무입력·무발화 같은 타이머. 실제로 흐른 시간을 재야 하기 때문이다.

export const KIOSK_CLOCK_KEY = 'oasis.kioskClock'

/** 맞출 수 있는 차이의 한도 (앞뒤 10년). 잘못 저장된 값을 걸러 낸다 */
export const MAX_OFFSET_MS = 10 * 366 * 24 * 60 * 60 * 1000

const defaultStorage = () => {
  try {
    return globalThis.localStorage ?? null
  } catch {
    return null // 저장소를 막아 둔 브라우저
  }
}

const validOffset = (n) => Number.isFinite(n) && Math.abs(n) <= MAX_OFFSET_MS

/** 저장된 차이(ms). 없거나 잘못된 값이면 0 = 실제 시각 */
export function readClockOffset(storage = defaultStorage()) {
  try {
    const raw = storage?.getItem(KIOSK_CLOCK_KEY)
    if (raw === null || raw === undefined || raw === '') return 0
    const n = Number(raw)
    return validOffset(n) ? Math.round(n) : 0
  } catch {
    return 0
  }
}

/** 차이를 저장한다. 0 이면 저장된 값을 지운다 (실제 시각으로). 저장하지 못하면 false */
export function writeClockOffset(offsetMs, storage = defaultStorage()) {
  try {
    if (!validOffset(offsetMs)) return false
    if (Math.round(offsetMs) === 0) storage?.removeItem(KIOSK_CLOCK_KEY)
    else storage?.setItem(KIOSK_CLOCK_KEY, String(Math.round(offsetMs)))
    return Boolean(storage)
  } catch {
    return false
  }
}

/** 키오스크의 지금 시각 = 실제 시각 + 저장된 차이 */
export function kioskNow({ storage = defaultStorage(), realNow = Date.now() } = {}) {
  return new Date(realNow + readClockOffset(storage))
}

/** date 가 지금이 되게 하는 차이(ms) */
export function offsetFor(date, realNow = Date.now()) {
  return date.getTime() - realNow
}

const two = (n) => String(n).padStart(2, '0')

/** Date → <input type="datetime-local"> 의 값 ("2026-11-27T23:40", 이 기기의 시간대) */
export function toInputValue(date) {
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}T${two(date.getHours())}:${two(date.getMinutes())}`
}

/** <input type="datetime-local"> 의 값 → Date (그 분의 0초). 읽을 수 없으면 null */
export function fromInputValue(value) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(value ?? ''))
  if (!m) return null
  const [y, mo, d, h, mi] = m.slice(1).map(Number)
  const date = new Date(y, mo - 1, d, h, mi, 0, 0)
  // 13월, 32일처럼 없는 날은 Date 가 다른 날로 넘겨 버린다. 넣은 값 그대로일 때만 받는다
  const same = date.getFullYear() === y && date.getMonth() === mo - 1 && date.getDate() === d && date.getHours() === h && date.getMinutes() === mi
  return same ? date : null
}

/** 실제 시각과의 차이를 글로: "실제 시각과 같음", "실제보다 3시간 20분 뒤", "실제보다 2일 5시간 앞" (1분 미만은 같음으로 본다) */
export function offsetText(offsetMs) {
  const minutes = Math.round(Math.abs(offsetMs) / 60000)
  if (minutes === 0) return '실제 시각과 같음'
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  const mins = minutes % 60
  const parts = [days ? `${days}일` : '', hours ? `${hours}시간` : '', mins ? `${mins}분` : ''].filter(Boolean)
  return `실제보다 ${parts.join(' ')} ${offsetMs > 0 ? '뒤' : '앞'}`
}
