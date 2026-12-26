import { useEffect, useRef, useState } from 'react'
import OrderReview from './OrderReview'
import { AudioLines, Braces, Croissant, Mic, Square, Upload, Volume2, WandSparkles } from 'lucide-react'

const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const samples = {
  English: 'Two chocolate cakes for Maya. Pickup tomorrow at 5 PM.',
  Tamil: 'மூன்று வெண்ணிலா கேக்குகள் வேண்டும். முட்டை வேண்டாம்.',
  Tanglish: 'Enakku rendu chocolate cake venum, innum konjam buns.',
}

async function request(path, data) {
  const upload = data instanceof FormData
  const response = await fetch(base + '/api/ai/' + path, {
    method: 'POST',
    headers: upload ? {} : { 'Content-Type': 'application/json' },
    body: upload ? data : JSON.stringify(data),
    signal: AbortSignal.timeout(60000),
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    throw new Error(typeof detail === 'string' ? detail : 'Check your input and try again.')
  }
  return path === 'speak' ? response.blob() : response.json()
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

function summary(order, language) {
  const tamil = language === 'ta-IN'
  const items = order.items.map(item =>
    [item.quantity, item.unit, item.product_name, item.instructions].filter(Boolean).join(' ')
  ).join(', ')
  const { method, address, date, time, instructions } = order.delivery
  const service = tamil && method ? (method === 'pickup' ? 'நேரில் பெறுதல்' : 'டெலிவரி') : method
  const details = [items, ...order.special_instructions, service, address, date, time, instructions].filter(Boolean)
  const prompt = order.needs_clarification
    ? (tamil ? 'விவரங்களைத் தெளிவுபடுத்தவும்.' : 'Please clarify the missing details.')
    : (tamil ? 'இந்த விவரங்கள் சரியா?' : 'Are these details correct?')
  return [...details, prompt].join('. ')
}

export default function App() {
  const [status, setStatus] = useState('Checking backend…')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [file, setFile] = useState(null)
  const [transcript, setTranscript] = useState(null)
  const [text, setText] = useState('')
  const [order, setOrder] = useState(null)
  const [language, setLanguage] = useState('en-IN')
  const [message, setMessage] = useState('')
  const [voice, setVoice] = useState(null)
  const recorder = useRef(null)
  const upload = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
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

  async function record() {
    if (busy === 'recording') {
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
        selectFile(new File(chunks, 'recording.' + ext, { type: mic.mimeType }))
        setBusy('')
      }
      mic.start()
      setBusy('recording')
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
        const result = await request(action, body)
        setTranscript(result)
        edit(result.transcript)
        if (!result.transcript) setError('No speech detected. Try a clearer clip.')
      } else if (action === 'parse-order') {
        const result = await request(action, { text })
        setOrder(result)
        setMessage(summary(result, language))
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
  return <main>
    <header><strong><Croissant size={29} /> OrderMind AI</strong><small role="status">{status}</small></header>
    <h1>Order testing</h1>
    <p>Test Tamil, English or Tanglish with Sarvam AI. Review the draft before confirming a save.</p>
    {error && <p role="alert">{error}</p>}
    <div className="columns">
      <section>
        <h2><AudioLines /> Order input</h2>
        <div className="row">
          <button disabled={locked && !recording} onClick={record}>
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
          {Object.entries(samples).map(([name, sample]) =>
            <button key={name} disabled={locked} onClick={() => edit(sample)}>{name}</button>)}
        </div>
        <button className="primary" disabled={locked || !text.trim() || Boolean(order)} onClick={() => run('parse-order')}>
          <WandSparkles /> {busy === 'parse-order' ? 'Parsing…' : 'Parse order'}
        </button>
      </section>
      <section>
        <h2><Braces /> Structured order</h2>
        {order ? <>
          {order.needs_clarification && <aside><b>Needs clarification</b>
            <ul>{order.clarification_questions.map(q => <li key={q}>{q}</li>)}</ul></aside>}
          <pre>{JSON.stringify(order, null, 2)}</pre>
          <OrderReview base={base} order={order} busy={busy} setBusy={setBusy} />
        </> : <p className="empty">Parse an order to review its JSON and any questions.</p>}
      </section>
    </div>
    <section>
      <div className="row spread"><h2><Volume2 /> Voice preview</h2>
        <select aria-label="Voice language" disabled={locked} value={language} onChange={event => {
          const next = event.target.value
          if (order && message === summary(order, language)) setMessage(summary(order, next))
          setLanguage(next)
          setVoice(null)
        }}><option value="en-IN">English</option><option value="ta-IN">தமிழ்</option></select>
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
  </main>
}
