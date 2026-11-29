// @vitest-environment jsdom
//
// 설정 페이지의 '시각' 탭 테스트 (2026-11-27): 실제 시각과 키오스크 시각이 보이는지, 직접 맞추고 저장하면 차이가 브라우저에 적히는지,
// 실제 시각으로 되돌리면 지워지는지, 띠의 시계가 맞춘 시각을 쓰는지.

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import ClockTab from '../ClockTab.jsx'
import SettingsPage from '../SettingsPage.jsx'
import Clock from '../../components/Clock.jsx'
import { KIOSK_CLOCK_KEY } from '../kioskClock.js'

globalThis.IS_REACT_ACT_ENVIRONMENT = true

function fakeStorage(initial = {}) {
  const data = new Map(Object.entries(initial))
  return { getItem: (k) => (data.has(k) ? data.get(k) : null), setItem: (k, v) => data.set(k, String(v)), removeItem: (k) => data.delete(k), data }
}

const REAL = new Date(2026, 10, 27, 14, 30, 0).getTime() // 2026-11-27 금요일 오후 2:30
const HOUR = 60 * 60 * 1000

let container
let root

async function open({ storage = fakeStorage(), onDone = vi.fn(), clock = () => REAL } = {}) {
  await act(async () => {
    root.render(<ClockTab storage={storage} onDone={onDone} clock={clock} />)
  })
  return { storage, onDone }
}
const radio = (value) => container.querySelector(`input[name="kiosk-clock"][value="${value}"]`)
const input = () => container.querySelector('#settings-clock-input')
const button = (text) => [...container.querySelectorAll('button')].find((b) => b.textContent.includes(text))
const statusRows = () => [...container.querySelectorAll('.settings-status dt')].map((dt) => [dt.textContent, dt.nextElementSibling.textContent])
const click = (el) => act(async () => el.click())
/** React 가 알아채도록 입력 칸의 값을 바꾼다 */
const type = (el, value) =>
  act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, value)
    el.dispatchEvent(new Event('input', { bubbles: true }))
  })

describe('설정 페이지: 시각 탭', () => {
  beforeEach(() => {
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })
  afterEach(() => {
    act(() => root.unmount())
    container.remove()
    vi.useRealTimers()
    globalThis.localStorage?.removeItem(KIOSK_CLOCK_KEY)
  })

  it('처음에는 실제 시각을 쓰고, 두 시각이 같다고 보인다', async () => {
    await open()
    expect(radio('real').checked).toBe(true)
    expect(input().disabled).toBe(true)
    expect(input().value).toBe('2026-11-27T14:30')
    expect(statusRows()).toEqual([
      ['실제 시각', '11월 27일 금요일 오후 2:30'],
      ['키오스크 시각', '11월 27일 금요일 오후 2:30 (실제 시각과 같음)'],
    ])
    expect(container.querySelector('dd.is-off')).toBeNull()
  })

  it('직접 맞추고 저장하면 실제 시각과의 차이를 적고 화면을 닫는다', async () => {
    const { storage, onDone } = await open()
    await click(radio('custom'))
    expect(input().disabled).toBe(false)
    await type(input(), '2026-11-28T02:10')
    expect(container.querySelector('.settings-result').textContent).toBe('저장하면 키오스크 시각이 11월 28일 토요일 오전 2:10부터 갑니다 (실제보다 11시간 40분 뒤)')
    await click(button('저장하고'))
    expect(storage.data.get(KIOSK_CLOCK_KEY)).toBe(String(11 * HOUR + 40 * 60 * 1000))
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('맞춰 둔 시각이 있으면 그 시각을 붉게 보이고, 입력 칸에도 그 시각이 들어 있다', async () => {
    await open({ storage: fakeStorage({ [KIOSK_CLOCK_KEY]: String(-3 * HOUR) }) })
    expect(radio('custom').checked).toBe(true)
    expect(input().value).toBe('2026-11-27T11:30')
    expect(statusRows()[1]).toEqual(['키오스크 시각', '11월 27일 금요일 오전 11:30 (실제보다 3시간 앞)'])
    expect(container.querySelector('dd.is-off')).not.toBeNull()
  })

  it('실제 시각 쓰기로 저장하면 맞춰 둔 것을 지운다', async () => {
    const { storage, onDone } = await open({ storage: fakeStorage({ [KIOSK_CLOCK_KEY]: String(5 * HOUR) }) })
    await click(radio('real'))
    await click(button('저장하고'))
    expect(storage.data.has(KIOSK_CLOCK_KEY)).toBe(false)
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('날짜를 비우고 저장하면 알리고 닫지 않는다', async () => {
    const { storage, onDone } = await open()
    await click(radio('custom'))
    await type(input(), '')
    await click(button('저장하고'))
    expect(container.querySelector('[role="alert"]').textContent).toBe('날짜와 시각을 넣어 주세요.')
    expect(storage.data.has(KIOSK_CLOCK_KEY)).toBe(false)
    expect(onDone).not.toHaveBeenCalled()
  })

  it('저장하지 않고 돌아가면 아무것도 적지 않는다', async () => {
    const { storage, onDone } = await open()
    await click(radio('custom'))
    await type(input(), '2026-12-25T09:00')
    await click(button('저장하지 않고'))
    expect(storage.data.has(KIOSK_CLOCK_KEY)).toBe(false)
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it("설정 페이지에 '시각' 탭이 있고 누르면 열린다", async () => {
    await act(async () => {
      root.render(<SettingsPage storage={fakeStorage()} probe={async () => ({ reachable: false })} onDone={() => {}} />)
    })
    const tab = [...container.querySelectorAll('[role="tab"]')].find((t) => t.textContent === '시각')
    expect(tab).toBeTruthy()
    await click(tab)
    expect(container.querySelector('#settings-clock-title')).not.toBeNull()
  })

  it('띠의 시계는 맞춰 둔 시각을 보인다', async () => {
    vi.useFakeTimers({ now: REAL })
    globalThis.localStorage.setItem(KIOSK_CLOCK_KEY, String(11 * HOUR + 40 * 60 * 1000))
    await act(async () => {
      root.render(<Clock />)
    })
    expect(container.textContent).toBe('11월 28일 토요일 오전 2:10')
    // 실제 시각이 흐르면 같이 흐른다 (10초마다 다시 본다)
    await act(async () => {
      vi.advanceTimersByTime(60 * 1000)
    })
    expect(container.textContent).toBe('11월 28일 토요일 오전 2:11')
  })
})
