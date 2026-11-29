// 키오스크 시계 (2026-11-27): 실제 시각과의 차이를 저장하고 읽는지, 그 차이만큼 옮긴 시각을 주는지, 입력 값과 Date 를 오가는지.
import { describe, it, expect } from 'vitest'
import {
  KIOSK_CLOCK_KEY,
  MAX_OFFSET_MS,
  fromInputValue,
  kioskNow,
  offsetFor,
  offsetText,
  readClockOffset,
  toInputValue,
  writeClockOffset,
} from '../kioskClock.js'

function fakeStorage(initial = {}) {
  const data = new Map(Object.entries(initial))
  return { getItem: (k) => (data.has(k) ? data.get(k) : null), setItem: (k, v) => data.set(k, String(v)), removeItem: (k) => data.delete(k), data }
}
const HOUR = 60 * 60 * 1000

describe('키오스크 시계', () => {
  it('저장된 것이 없으면 차이는 0 이고 실제 시각을 준다', () => {
    const storage = fakeStorage()
    expect(readClockOffset(storage)).toBe(0)
    const real = new Date('2026-11-27T14:30:00').getTime()
    expect(kioskNow({ storage, realNow: real }).getTime()).toBe(real)
  })

  it('차이를 저장하면 그만큼 옮긴 시각을 주고, 실제 시각이 흐르면 같이 흐른다', () => {
    const storage = fakeStorage()
    const real = new Date('2026-11-27T14:30:00').getTime()
    expect(writeClockOffset(offsetFor(new Date('2026-11-28T02:10:00'), real), storage)).toBe(true)
    expect(kioskNow({ storage, realNow: real })).toEqual(new Date('2026-11-28T02:10:00'))
    expect(kioskNow({ storage, realNow: real + 5 * 60 * 1000 })).toEqual(new Date('2026-11-28T02:15:00'))
  })

  it('앞선 시각으로도 맞출 수 있다', () => {
    const storage = fakeStorage()
    writeClockOffset(-3 * HOUR, storage)
    expect(storage.data.get(KIOSK_CLOCK_KEY)).toBe(String(-3 * HOUR))
    expect(readClockOffset(storage)).toBe(-3 * HOUR)
  })

  it('차이 0 을 저장하면 저장된 값을 지운다 (실제 시각으로 되돌림)', () => {
    const storage = fakeStorage({ [KIOSK_CLOCK_KEY]: String(2 * HOUR) })
    expect(writeClockOffset(0, storage)).toBe(true)
    expect(storage.data.has(KIOSK_CLOCK_KEY)).toBe(false)
  })

  it('잘못 저장된 값이나 너무 먼 값은 실제 시각으로 본다', () => {
    for (const bad of ['내일', 'NaN', String(MAX_OFFSET_MS + 1), '']) {
      expect(readClockOffset(fakeStorage({ [KIOSK_CLOCK_KEY]: bad }))).toBe(0)
    }
    expect(writeClockOffset(MAX_OFFSET_MS + 1, fakeStorage())).toBe(false)
    expect(writeClockOffset(Number.NaN, fakeStorage())).toBe(false)
  })

  it('저장소를 쓸 수 없으면 실제 시각을 주고 저장은 실패로 알린다', () => {
    const broken = {
      getItem: () => {
        throw new Error('blocked')
      },
      setItem: () => {
        throw new Error('blocked')
      },
      removeItem: () => {},
    }
    expect(readClockOffset(broken)).toBe(0)
    expect(writeClockOffset(HOUR, broken)).toBe(false)
    expect(writeClockOffset(HOUR, null)).toBe(false)
  })

  it('입력 칸의 값과 Date 를 오간다', () => {
    const d = new Date(2026, 10, 27, 23, 5, 42)
    expect(toInputValue(d)).toBe('2026-11-27T23:05')
    expect(fromInputValue('2026-11-27T23:05')).toEqual(new Date(2026, 10, 27, 23, 5, 0))
    expect(fromInputValue('2026-11-27T23:05:30')).toEqual(new Date(2026, 10, 27, 23, 5, 0))
  })

  it('읽을 수 없는 값과 없는 날짜는 받지 않는다', () => {
    for (const bad of ['', null, undefined, '2026-11-27', '내일 저녁', '2026-13-01T10:00', '2026-02-30T10:00', '2026-11-27T25:00']) {
      expect(fromInputValue(bad)).toBeNull()
    }
  })

  it('실제 시각과의 차이를 글로 적는다', () => {
    expect(offsetText(0)).toBe('실제 시각과 같음')
    expect(offsetText(20 * 1000)).toBe('실제 시각과 같음')
    expect(offsetText(3 * HOUR + 20 * 60 * 1000)).toBe('실제보다 3시간 20분 뒤')
    expect(offsetText(-(2 * 24 + 5) * HOUR)).toBe('실제보다 2일 5시간 앞')
    expect(offsetText(45 * 60 * 1000)).toBe('실제보다 45분 뒤')
  })
})
