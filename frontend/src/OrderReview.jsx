import { ownerFetch } from './api'
import Draft from './Draft'
import { useState } from 'react'

export default function OrderReview({ onSaved, base, order, busy, setBusy }) {
  const [review, setReview] = useState(null)
  const [confirmed, setConfirmed] = useState(false)
  const [saved, setSaved] = useState(null)
  const [error, setError] = useState('')

  async function submit(saving) {
    if (saving && (!confirmed || !review)) return
    setBusy(saving ? 'saving' : 'reviewing')
    setError('')
    try {
      const body = saving ? {
        confirmed,
        request_id: review.request_id,
        product_ids: review.lines.map(line => line.product_id),
        draft: review.draft,
      } : order
      const response = await ownerFetch(base + (saving ? '/api/orders' : '/api/orders/review'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(30000),
      })
      const data = await response.json()
      if (!response.ok) {
        if (response.status === 409 || response.status === 422) {
          setReview(null)
          setConfirmed(false)
        }
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the draft details.')
      }
      if (saving) { setSaved(data); onSaved(data) }
      else setReview(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  if (saved) return <p role="status">Saved order · {saved.id}</p>
  if (order.needs_clarification) return <p>Unsaved draft. Edit the order text and parse again to resolve the questions.</p>
  return <>
    <h3>Unsaved draft</h3><Draft draft={order} />
    {error && <p role="alert">{error}</p>}
    {review ? <>
      <ul>{review.lines.map((line, index) =>
        <li key={index}>{line.name} · {line.quantity} {line.unit}</li>)}</ul>
      <h3>Ingredients for this order</h3>
      <p className="hint">Saving leaves stock available. Production checks stock again before use.</p>
      {review.inventory.map(item => <div className="ingredient" key={item.id}>
        <b>{item.name} · {item.required} {item.unit} needed</b>
        {item.calculations.map((term, index) => <div key={index}>
          {term.product} · {term.quantity} {term.sales_unit} × {term.per_unit} {item.unit}/{term.sales_unit} = {term.amount} {item.unit}
        </div>)}
        <div>Available · {item.available} {item.unit}</div>
        {item.shortage > 0 ? <strong>Short by {item.shortage} {item.unit}</strong>
          : item.low_after_use && <strong>{item.low_stock ? 'Low stock' : 'Low after production'}</strong>}
      </div>)}
      <label>
        <input type="checkbox" checked={confirmed} disabled={Boolean(busy)}
          onChange={event => setConfirmed(event.target.checked)} />
        I reviewed the items and order details.
      </label>
      <button disabled={Boolean(busy) || !confirmed} onClick={() => submit(true)}>
        {busy === 'saving' ? 'Saving…' : 'Confirm and save order'}
      </button>
    </> : <button disabled={Boolean(busy)} onClick={() => submit(false)}>
      {busy === 'reviewing' ? 'Reviewing…' : 'Review against catalog'}
    </button>}
  </>
}
