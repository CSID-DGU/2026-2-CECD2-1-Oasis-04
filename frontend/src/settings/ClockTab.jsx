// 설정 페이지의 '시각' 탭. 키오스크가 '지금' 으로 쓰는 시각을 임의로 맞춘다 (settings/kioskClock.js, 2026-11-27).
//
// 실제 시각을 쓰거나(처음 값), 날짜와 시각을 직접 넣는다. 저장하는 순간 넣은 시각이 '지금' 이 되고 거기서부터 시계가 간다.
// 이 시각은 띠의 날짜·시각, 경로 카드의 도착 시각, 운행 시간 밖의 버스 경로 거르기에 쓰인다. 타이머에는 쓰이지 않는다.

import { useEffect, useState } from 'react'
import { formatDate, formatTime } from '../components/Clock.jsx'
import { fromInputValue, offsetFor, offsetText, readClockOffset, toInputValue, writeClockOffset } from './kioskClock.js'

const MODE_TEXT = Object.freeze({
  real: { label: '실제 시각 쓰기', help: '이 기기의 시각을 그대로 씁니다. 처음 값입니다.' },
  custom: { label: '직접 맞추기', help: '아래에 넣은 날짜와 시각을 지금으로 씁니다. 저장한 때부터 시계가 갑니다.' },
})
const MODES = Object.freeze(['real', 'custom'])

const dateTimeText = (d) => `${formatDate(d)} ${formatTime(d)}`

export default function ClockTab({ storage, onDone, clock = Date.now }) {
  const [saved] = useState(() => readClockOffset(storage))
  const [mode, setMode] = useState(() => (saved === 0 ? 'real' : 'custom'))
  const [real, setReal] = useState(() => clock())
  // 처음에는 지금 키오스크가 쓰는 시각을 넣어 둔다 (맞춰 둔 것이 있으면 그 시각, 없으면 실제 시각)
  const [value, setValue] = useState(() => toInputValue(new Date(clock() + saved)))
  const [error, setError] = useState('')

  useEffect(() => {
    const id = setInterval(() => setReal(clock()), 1000)
    return () => clearInterval(id)
  }, [clock])

  const picked = fromInputValue(value)
  const save = () => {
    if (mode === 'custom' && !picked) {
      setError('날짜와 시각을 넣어 주세요.')
      return
    }
    const offset = mode === 'custom' ? offsetFor(picked, clock()) : 0
    if (writeClockOffset(offset, storage)) onDone()
    else setError('설정을 저장하지 못했습니다. 브라우저가 저장소를 막고 있는지, 날짜가 너무 멀지 않은지 확인해 주세요.')
  }

  return (
    <section className="settings-section" aria-labelledby="settings-clock-title">
      <h2 id="settings-clock-title">시각 (키오스크가 쓰는 지금 시각)</h2>
      <p className="settings-note">
        띠의 날짜와 시각, 경로의 도착 시각, 심야·출근 버스처럼 정해진 시간에만 다니는 버스를 거를 때 쓰는 시각입니다. 실제와 다른 때의 화면을
        확인하거나 시연할 때 맞춥니다.
      </p>

      <dl className="settings-status">
        <dt>실제 시각</dt>
        <dd>{dateTimeText(new Date(real))}</dd>
        <dt>키오스크 시각</dt>
        <dd className={saved !== 0 ? 'is-off' : undefined}>
          {dateTimeText(new Date(real + saved))} ({offsetText(saved)})
        </dd>
      </dl>

      <fieldset className="settings-choices">
        <legend>쓸 시각</legend>
        {MODES.map((m) => (
          <label key={m} className="settings-choice">
            <input type="radio" name="kiosk-clock" value={m} checked={mode === m} onChange={() => setMode(m)} />
            <span>
              <strong>{MODE_TEXT[m].label}</strong>
              <small>{MODE_TEXT[m].help}</small>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="settings-search">
        <label htmlFor="settings-clock-input">맞출 날짜와 시각</label>
        <div className="settings-search-row">
          <input
            id="settings-clock-input"
            type="datetime-local"
            value={value}
            disabled={mode !== 'custom'}
            onChange={(e) => {
              setValue(e.target.value)
              setError('')
            }}
          />
        </div>
      </div>
      {mode === 'custom' && picked && (
        <p className="settings-result" role="status">
          저장하면 키오스크 시각이 <strong>{dateTimeText(picked)}</strong>부터 갑니다 ({offsetText(offsetFor(picked, real))})
        </p>
      )}

      {error && (
        <p className="settings-error" role="alert">
          {error}
        </p>
      )}

      <div className="settings-actions">
        <button type="button" className="settings-button is-primary" onClick={save}>
          저장하고 키오스크 화면 열기
        </button>
        <button type="button" className="settings-button" onClick={onDone}>
          저장하지 않고 돌아가기
        </button>
      </div>
    </section>
  )
}
