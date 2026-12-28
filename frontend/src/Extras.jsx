import { useEffect, useRef, useState } from 'react'
import { Headphones, Languages, ListChecks } from 'lucide-react'
import { authClient, base } from './api'

function useOperation() {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  async function run(fn) {
    setError('')
    setLoading(true)
    try { await fn() }
    catch (err) { setError(err.name === 'TimeoutError' ? 'Timed out. Check Sarvam before retrying.' : err.message) }
    finally { setLoading(false) }
  }
  return { run, loading, clear: () => setError(''), error: error && <p role="alert">{error}</p> }
}

function Dubbing({ request, languages, Player }) {
  const [clip, setClip] = useState(null)
  const [source, setSource] = useState('en-IN')
  const [target, setTarget] = useState('hi-IN')
  const [job, setJob] = useState(() => sessionStorage.getItem('dubTicket'))
  const [status, setStatus] = useState('')
  const [audio, setAudio] = useState(null)
  const { run, loading, error, clear } = useOperation()
  function check() {
    run(async () => {
      if (!job) {
        const form = new FormData()
        form.append('file', clip)
        form.append('source', source)
        form.append('target', target)
        const result = await request('dubs', form)
        sessionStorage.setItem('dubTicket', result.ticket)
        setJob(result.ticket)
        setStatus('Submitted. Check progress in a few seconds.')
        return
      }
      const result = await request('dubs/' + job)
      if (result instanceof Blob) {
        setAudio(result)
        setStatus('Audio ready. Listen before sharing.')
      } else setStatus(result.status.replaceAll('_', ' ') + (result.progress == null ? '' : ' · ' + result.progress + '%'))
    })
  }
  const options = Object.entries(languages).map(([id, locale]) => <option key={id} value={id}>{locale.label}</option>)
  return <section>
    <h2><Languages/>Announcement dubbing</h2>
    <p>Content Studio · One speaker, 1–10 seconds. Preset voice, no cloning. About ₹0.67 per source second before tax.</p>
    {!job && <>
      <div className="row">
        <label>From <select disabled={loading} value={source} onChange={e => setSource(e.target.value)}>{options}</select></label>
        <label>To <select disabled={loading} value={target} onChange={e => setTarget(e.target.value)}>{options}</select></label>
      </div>
      <label>Announcement · WAV, MP3 or M4A
        <input type="file" disabled={loading} accept=".wav,.mp3,.m4a" onChange={e => setClip(e.target.files[0])}/>
      </label>
      {source === target && <p>Choose a different target language.</p>}
      {clip?.size > 10485760 && <p role="alert">Maximum file size is 10 MiB.</p>}
    </>}
    {clip && <Player clip={clip}/>}
    {error}
    {!error && <p role="status">{status || (job ? 'Previous job available for review.' : 'Choose a clip to preview.')}</p>}
    {audio && <Player clip={audio}/>}
    <div className="row">
      {!audio && <button disabled={loading || (!job && (!clip?.size || clip.size > 10485760 || source === target || !languages[target]))}
        onClick={check}>{loading ? 'Contacting Content Studio…' : job ? 'Check dub status' : 'Start paid dub'}</button>}
      {job && <button disabled={loading} onClick={() => {
        sessionStorage.removeItem('dubTicket')
        clear(); setJob(null); setStatus(''); setClip(null); setAudio(null)
      }}>Dismiss job</button>}
    </div>
  </section>
}

function Brief({ request }) {
  const [info, setInfo] = useState(null)
  const [text, setText] = useState('')
  const { run, loading, error } = useOperation()
  return <section>
    <h2><ListChecks/>Daily tasks</h2>
    <p className="hint">Blocked pending live Cowork verification.</p>
    <p>Cowork · Send pending product totals and shortages only. Review and edit the list here.</p>
    <button disabled={loading} onClick={() => run(async () => {
      if (!info?.ready) setInfo(await request('cowork/access'))
      else {
        const result = await request('cowork/tasks', {})
        setText(result.text)
        setInfo({ ready: true, message: result.message || 'Draft ready. Edits stay on this page.' })
      }
    })}>{loading ? 'Checking with Cowork…' : info?.ready ? 'Draft daily tasks' : 'Check Cowork access'}</button>
    {error}
    <p role="status">{info?.message}</p>
    {info?.ready && <textarea rows={8} value={text} aria-label="Editable tasks" onChange={e => setText(e.target.value)}/>}
  </section>
}

function Voice({ request, onIntake }) {
  const [config, setConfig] = useState(null)
  const [lines, setLines] = useState([])
  const [state, setState] = useState('')
  const { run, loading, error } = useOperation()
  const current = useRef(null)
  function stop() {
    const session = current.current
    if (!session) return
    current.current = null
    clearTimeout(session.timer)
    session.agent?.stop().catch(() => {})
    setState('Ended')
  }
  useEffect(() => () => { stop() }, [])
  async function begin() {
    const session = {}
    current.current = session
    setState('Connecting…')
    setLines([])
    try {
      const { ConversationAgent, BrowserAudioInterface, InteractionType } = await import('@sarvam/voice-agents-sdk/browser')
      const { data } = await (await authClient()).auth.getSession()
      if (session !== current.current) return
      session.agent = new ConversationAgent({
        apiKey: '', baseUrl: base + '/api/ai/voice/',
        customHeaders: { Authorization: 'Bearer ' + data.session.access_token },
        config: { org_id: 'bakery', workspace_id: 'owner', app_id: 'intake',
          interaction_type: InteractionType.CALL, version: config.version },
        audioInterface: new BrowserAudioInterface(),
        transcriptCallback: async msg => {
          if (session === current.current && typeof msg.content === 'string')
            setLines(old => [...old, { user: msg.role === 'user', text: msg.content }])
        },
        endCallback: async () => { if (current.current === session) stop() },
      })
      session.timer = setTimeout(stop, 50000)
      await session.agent.start()
      if (session === current.current) setState('Listening…')
      else await session.agent.stop()
    } catch {
      if (session === current.current) stop()
      throw new Error('Voice connection failed. Check microphone permission and the committed agent version.')
    }
  }
  const answers = lines.filter(line => line.user).map(line => line.text).join('\n')
  const active = state === 'Connecting…' || state === 'Listening…'
  return <section>
    <h2><Headphones/>Customer conversation</h2>
    <p className="hint">Blocked pending live Voice Agents verification.</p>
    <p>Voice Agents · Owner-assisted intake. Get consent before starting the microphone. Up to 50 seconds, ₹3.50 per started minute on pay as you go.</p>
    {active ? <button onClick={stop}>End conversation</button>
      : <button disabled={loading} onClick={() => run(config ? begin : async () => setConfig(await request('voice/config')))}>
        {loading ? 'Checking…' : config ? 'Start paid conversation' : 'Check voice setup'}</button>}
    {error}
    <p role="status">{state || (config ? 'Configured. Live access checked when starting.' : 'No active call.')}</p>
    {lines.map((line, i) => <div className="ingredient" key={i}>{line.user ? 'Customer' : 'Agent'} · {line.text}</div>)}
    {answers.length > 2000 && <p>Too long to import. Enter a shorter summary in New order.</p>}
    {!active && answers && answers.length <= 2000 && <button onClick={() => onIntake(answers)}>Use customer replies in New order</button>}
  </section>
}

export default function Extras(props) {
  return <>
    <Voice {...props}/>
    <div className="columns"><Dubbing {...props}/><Brief {...props}/></div>
  </>
}
