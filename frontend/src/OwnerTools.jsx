import { useState } from 'react'

export default function OwnerTools({ request, text, languages, selection, busy, setBusy, record }) {
  const [target, setTarget] = useState('en-IN')
  const [translation, setTranslation] = useState(null)
  const [priority, setPriority] = useState(null)
  const [clip, setClip] = useState(null)
  const [note, setNote] = useState('')
  const [raw, setRaw] = useState(false)
  const [invoice, setInvoice] = useState(null)
  const [ticket, setTicket] = useState(() => sessionStorage.getItem('invoiceTicket') || '')
  const [items, setItems] = useState(null)
  const [list, setList] = useState(null)
  const [error, setError] = useState('')
  const locked = Boolean(busy)
  const source = selection && selection !== 'tanglish' ? selection : null
  const recording = busy === 'note-recording'

  async function run(name, operation) {
    setBusy(name)
    setError('')
    try {
      await operation()
    } catch (err) {
      setError(err.name === 'TimeoutError' ? 'Request timed out.' : err.message)
    } finally {
      setBusy('')
    }
  }

  async function dictate() {
    const body = new FormData()
    body.append('file', clip)
    if (source) body.append('language_code', source)
    const result = await request('dictate', body)
    setNote(result.text)
    setRaw(result.raw)
  }

  async function extract() {
    let id = ticket
    if (!id) {
      const body = new FormData()
      body.append('file', invoice)
      id = (await request('invoice', body)).ticket
      sessionStorage.setItem('invoiceTicket', id)
      setTicket(id)
    }
    for (let attempt = 0; attempt < 10; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 3000))
      const result = await request('invoice/' + id)
      if (result.status === 'draft') {
        setItems(result.items)
        return
      }
    }
  }

  return <>

    {error && <p role="alert">{error}</p>}
    <section>
      <h2>Order translation and priority</h2>
      <div className="row">
        <select aria-label="Translate into" value={target} disabled={locked}
          onChange={event => setTarget(event.target.value)}>
          {Object.entries(languages).map(([code, locale]) =>
            <option key={code} value={code}>{locale.label}</option>)}
        </select>
        <button disabled={locked || !text.trim() || source === target} onClick={() => run('translate', async () => {
          const result = await request('translate', { text, target, source })
          setTranslation({ text, target, source, value: result.translation })
        })}>{busy === 'translate' ? 'Translating…' : 'Translate order'}</button>
        <button disabled={locked || !text.trim()} onClick={() => run('priority', async () =>
          setPriority({ text, ...await request('priority', { text }) })
        )}>{busy === 'priority' ? 'Checking…' : 'Suggest priority'}</button>
      </div>
      {text && <div className="columns">
        <div><b>Original</b><p>{text}</p></div>
        {translation?.text === text && translation.target === target && translation.source === source &&
          <div><b>{languages[target]?.label}</b><p lang={target}>{translation.value}</p></div>}
      </div>}
      {priority?.text === text && <aside>Prism advice · {priority.advice} ({Math.round(priority.probability * 100)}%)</aside>}
    </section>
    <div className="columns">
      <section>
        <h2>Shift note</h2>
        <div className="row">
          <button disabled={locked && !recording} onClick={() => record(setClip, 'note-recording')}>
            {recording ? 'Stop note' : 'Record shift note'}
          </button>
          <input aria-label="Shift audio" type="file" accept="audio/*" disabled={locked}
            onChange={event => setClip(event.target.files[0])} />
        </div>
        <p className="hint">{clip?.name} · 30 seconds maximum · Uses the order language</p>
        <button disabled={locked || !clip} onClick={() => run('dictate', dictate)}>
          {busy === 'dictate' ? 'Cleaning…' : note ? 'Replace note from audio' : 'Clean up note'}
        </button>
        {raw && <aside>Cleanup unavailable. Review the raw transcript.</aside>}
        <label htmlFor="note">Editable note</label>
        <textarea id="note" rows={4} value={note} disabled={locked} onChange={event => setNote(event.target.value)} />
      </section>
      <section>
        <h2>Supplier invoice</h2>
        <input aria-label="Invoice" type="file" accept=".pdf,.jpg,.jpeg,.png" disabled={locked}
          onChange={event => {
            setInvoice(event.target.files[0])
            sessionStorage.removeItem('invoiceTicket')
            setTicket('')
            setItems(null)
            setError('')
          }} />
        <p className="hint">One PDF page or image · 5 MiB maximum · Review only</p>
        <button disabled={locked || (!invoice && !ticket) || Boolean(items)} onClick={() => run('invoice', extract)}>
          {busy === 'invoice' ? 'Extracting…' : ticket ? 'Check extraction' : 'Extract invoice draft'}
        </button>
        {items && <>
          <p>Compare each draft line with the invoice. Stock changes require a separate receipt.</p>
          {items.map((row, index) => <fieldset key={index}>
            <legend>Line {index + 1}</legend>
            {Object.entries(row).map(([field, value]) => <label key={field}>
              {field.replace('_', ' ')}
              <input value={value ?? ''} placeholder="Check original" onChange={event =>
                setItems(items.map((item, i) => i === index ? { ...item, [field]: event.target.value } : item))} />
            </label>)}
          </fieldset>)}
        </>}
      </section>
    </div>
    <section>
      <h2>Purchase draft</h2>
      <button disabled={locked} onClick={() => run('purchase', async () => {
        setList(null)
        setList((await request('purchase-list', {})).items)
      })}>{busy === 'purchase' ? 'Preparing…' : 'Draft from current shortages'}</button>
      {list?.length === 0 && <p>No shortages for pending orders.</p>}
      {list?.length > 0 && <ul>{list.map(item =>
        <li key={item.ingredient}>{item.section} · {item.ingredient} · {item.quantity} {item.unit}</li>)}</ul>}
    </section>
  </>
}
