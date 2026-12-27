import { useEffect, useRef, useState } from 'react'
import OrderReview from './OrderReview'
import Extras from './Extras'
import OwnerTools from './OwnerTools'
import OrderLanguage from './OrderLanguage'
import { summary } from './summary'
import { AudioLines, Braces, Mic, Square, Upload, Volume2, WandSparkles } from 'lucide-react'

import { base, ownerFetch } from './api'

async function request(path, data) {
  const upload = data instanceof FormData
  const response = await ownerFetch(base + '/api/ai/' + path, {
    method: data === undefined ? 'GET' : 'POST',
    headers: upload ? {} : { 'Content-Type': 'application/json' },
    body: upload ? data : JSON.stringify(data),
    signal: AbortSignal.timeout(60000),
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    throw new Error(typeof detail === 'string' ? detail : 'Check your input and try again.')
  }
  return response.headers.get('content-type')?.startsWith('audio/') ? response.blob() : response.json()
}

function Player({ clip }) {
  const player = useRef(null)
  useEffect(() => {
    const src = URL.createObjectURL(clip)
    player.current.src = src
    return () => URL.revokeObjectURL(src)
  }, [clip])
  return <audio controls ref={player} />
}


export default function OrderStudio({ tools, openOrder, onSaved }) {
  const [status, setStatus] = useState('Checking backend…')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [file, setFile] = useState(null)
  const [transcript, setTranscript] = useState(null)
  const [text, setText] = useState('')
  const [order, setOrder] = useState(null)
  const [languages, setLanguages] = useState({})
  const [selection, setSelection] = useState(() => localStorage.getItem('orderLanguage') || '')
  const language = selection === 'tanglish' ? 'ta-IN' : selection || 'en-IN'
  const locale = languages[language]
  const [message, setMessage] = useState('')
  const [voice, setVoice] = useState(null)
  const recorder = useRef(null)
  const upload = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    ownerFetch(base + '/api/ai/languages', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error()
        return response.json()
      })
      .then(setLanguages)
      .catch(() => { if (!controller.signal.aborted) setError('Could not load order languages. Refresh to retry.') })
    fetch(base + '/health', { signal: controller.signal })
      .then(response => response.json())
      .then(data => setStatus(data.status === 'ok' ? 'Backend connected' : 'Backend unavailable'))
      .catch(() => { if (!controller.signal.aborted) setStatus('Backend unavailable') })
    return () => {
      controller.abort()
      recorder.current?.stream.getTracks().forEach(track => track.stop())
    }
  }, [])

  function edit(value) {
    setText(value)
    setOrder(null)
    setMessage('')
    setVoice(null)
    setError('')
  }

  function selectFile(next) {
    if (!next || !next.size || next.size > 10 * 1024 * 1024) {
      setError('Select a non-empty audio file up to 10 MiB.')
      return
    }
    setFile(next)
    setTranscript(null)
    edit('')
  }

  async function record(onClip, mode) {
    if (busy === mode) {
      recorder.current.stop()
      setBusy('finishing')
      return
    }
    setError('')
    setBusy('permission')
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mic = new MediaRecorder(stream)
      recorder.current = mic
      const chunks = []
      mic.ondataavailable = event => chunks.push(event.data)
      const timer = setTimeout(() => {
        if (mic.state === 'recording') mic.stop()
      }, 29000)
      mic.onstop = () => {
        clearTimeout(timer)
        stream.getTracks().forEach(track => track.stop())
        const ext = mic.mimeType.includes('mp4') ? 'mp4' : mic.mimeType.includes('ogg') ? 'ogg' : 'webm'
        onClip(new File(chunks, 'recording.' + ext, { type: mic.mimeType }))
        setBusy('')
      }
      mic.start()
      setBusy(mode)
    } catch {
      stream?.getTracks().forEach(track => track.stop())
      setBusy('')
      setError('Microphone unavailable. Check browser permission or upload a recording.')
    }
  }

  async function run(action) {
    setError('')
    setBusy(action)
    try {
      if (action === 'transcribe') {
        const body = new FormData()
        body.append('file', file)
        if (selection && selection !== 'tanglish') body.append('language_code', language)
        const result = await request(action, body)
        setTranscript(result)
        edit(result.transcript)
        if (!result.transcript) setError('No speech detected. Try a clearer clip.')
      } else if (action === 'parse-order') {
        const result = await request(action, { text, language_code: selection ? language : null })
        setOrder(result)
        setMessage(summary(result, locale))
        setVoice(null)
      } else {
        setVoice(await request(action, { text: message, language_code: language }))
      }
    } catch (err) {
      setError(err.name === 'TimeoutError' ? 'Request timed out.' : err.message)
    } finally {
      setBusy('')
    }
  }

  const locked = Boolean(busy)
  const recording = busy === 'recording'
  return <div>
    <p className="hint">{status} · {tools ? 'Tools create drafts only.' : 'Enter an order, review the draft, then confirm to save.'}</p>
    <OrderLanguage languages={languages} value={selection} disabled={locked} onChange={next => {
      const nextLocale = languages[next === 'tanglish' ? 'ta-IN' : next || 'en-IN']
      if (order && message === summary(order, locale)) setMessage(summary(order, nextLocale))
      localStorage.setItem('orderLanguage', next)
      setSelection(next)
      setVoice(null)
      setTranscript(null)
    }} />
    {error && <p role="alert">{error}</p>}
    {tools ? <>
      <Extras {...{ request, languages, Player }} onIntake={answers => {
        setFile(null)
        setTranscript(null)
        edit(answers)
        openOrder()
      }}/>
      <label htmlFor="tool-text">Order text for translation and priority</label>
      <textarea id="tool-text" rows={3} maxLength={2000} value={text} disabled={locked}
        onChange={event => edit(event.target.value)}/>
      <OwnerTools {...{ request, text, languages, selection, busy, setBusy, record }} />
    </> : <>
    <div className="columns">
      <section>
        <h2><AudioLines /> Order input</h2>
        <div className="row">
          <button disabled={locked && !recording} onClick={() => record(selectFile, 'recording')}>
            {recording ? <Square /> : <Mic />} {recording ? 'Stop recording' : 'Record audio'}
          </button>
          <button disabled={locked} onClick={() => upload.current.click()}><Upload /> Upload file</button>
          <input hidden type="file" ref={upload} accept="audio/*,.webm,.mp4" onChange={event => {
            if (event.target.files.length) selectFile(event.target.files[0])
            event.target.value = ''
          }} />
        </div>
        <p className="hint">{recording ? 'Recording… stops automatically after 29 seconds.' : 'Up to 30 seconds · 10 MiB maximum'}</p>
        {file && <>
          <small>{file.name}</small><Player clip={file} />
          <button disabled={locked || Boolean(transcript)} onClick={() => run('transcribe')}>
            {busy === 'transcribe' ? 'Transcribing…' : 'Transcribe audio'}
          </button>
        </>}
        {transcript && <p>Transcript ({transcript.language_code || 'undetected'}) · {transcript.transcript}</p>}
        <label htmlFor="order">Order text</label>
        <textarea id="order" disabled={locked} maxLength={2000} rows={5} value={text}
          placeholder="Type an order or transcribe a recording…" onChange={event => edit(event.target.value)} />
        <div className="row examples">Try an example
          {locale && <button disabled={locked} onClick={() => edit(selection === 'tanglish'
            ? 'Enakku rendu chocolate cake venum, innum konjam buns.' : locale.example)}>
            {selection === 'tanglish' ? 'Tanglish' : locale.label}
          </button>}
        </div>
        <button className="primary" disabled={locked || !locale || !text.trim() || Boolean(order)} onClick={() => run('parse-order')}>
          <WandSparkles /> {busy === 'parse-order' ? 'Parsing…' : 'Parse order'}
        </button>
      </section>
      <section>
        <h2><Braces /> Order details</h2>
        {order ? <>
          {order.needs_clarification && <aside><b>Needs clarification</b>
            <ul>{order.clarification_questions.map(q => <li key={q}>{q}</li>)}</ul></aside>}
          <details><summary>View structured JSON</summary><pre>{JSON.stringify(order, null, 2)}</pre></details>
          <OrderReview onSaved={onSaved} base={base} order={order} busy={busy} setBusy={setBusy} />
        </> : <p className="empty">Parse an order to review its JSON and any questions.</p>}
      </section>
    </div>
    <section>
      <div className="row spread"><h2><Volume2 /> Voice preview</h2>
        <span>{locale?.label}</span>
      </div>
      <textarea aria-label="Confirmation text" disabled={locked} value={message} rows={2} maxLength={1000}
        placeholder="Enter a confirmation in the selected language or parse an order above."
        onChange={event => { setMessage(event.target.value); setVoice(null) }} />
      {message.length > 1000 && <p>Shorten the preview to 1,000 characters.</p>}
      <button disabled={locked || !message.trim() || message.length > 1000 || Boolean(voice)} onClick={() => run('speak')}>
        {busy === 'speak' ? 'Generating…' : 'Generate audio'}
      </button>
      {voice && <Player clip={voice} />}
    </section>
    </>}
  </div>
}
