import { useEffect, useState } from 'react'
import { ChefHat, ClipboardList, LayoutGrid, LogOut, Package, Plus, RefreshCw, Sparkles, ChevronRight, ArrowLeft, Wheat, History, TriangleAlert } from 'lucide-react'
import OrderStudio from './OrderStudio'
import Draft from './Draft'
import { api } from './api'

const tabs = { Overview: LayoutGrid, Orders: ClipboardList, Stock: Package, 'Owner tools': Sparkles }
const date = value => new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
const amount = n => Number(n).toLocaleString('en-IN', { maximumFractionDigits: 6 })

function Panel({ title, icon: Icon, path, empty, children }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    api(path, undefined, AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]))
      .then(setResult)
      .catch(err => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [path])
  return <section>
    <h2><Icon/>{title}</h2>
    {error ? <p role="alert">{error}</p> : !result ? <p role="status">Loading…</p>
      : result.length === 0 ? <p>{empty}</p> : children(result)}
  </section>
}

function Production({ order, refresh }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const path = 'inventory/orders/' + order.id
  async function produce(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await api(path + '/produce', { confirmed: true, reason: 'Production for order ' + order.id })
      refresh(result.already_produced ? 'Already produced. No further deduction.' : 'Production recorded and stock deducted.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return <Panel title="Production requirements" icon={ChefHat} path={path + '/requirements'}>
    {({ issued, requirements }) => issued.length ? <p>Produced {date(issued[0].created_at)} · Ingredients already deducted.</p> : <>
      {requirements.map(row => <div className="ingredient" key={row.id}>
        <b>{row.name} · {amount(row.required)} {row.unit}</b>
        {row.calculations.map((c, i) => <div key={i}>{c.product} · {c.quantity} {c.sales_unit} × {amount(c.per_unit)} {row.unit} = {amount(c.amount)} {row.unit}</div>)}
        Available · {amount(row.available)} {row.unit}
        {row.shortage > 0 && <strong>Short by {amount(row.shortage)} {row.unit}</strong>}
      </div>)}
      {error && <p role="alert">{error}</p>}
      {!requirements.length || requirements.some(r => r.shortage > 0)
        ? <p>Production blocked. Check recipes and ingredient stock.</p>
        : <form onSubmit={produce}>
          <label><input type="checkbox" required/> I reviewed the recipe and used these ingredients.</label>
          <button className="primary" disabled={busy}>{busy ? 'Recording…' : 'Record production and deduct stock'}</button>
        </form>}
    </>}
  </Panel>
}

function Receipt({ stock, refresh }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [id, setId] = useState(() => crypto.randomUUID())
  async function receive(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      await api('inventory/receive', { ...data, request_id: id, confirmed: true,
        unit: stock.find(i => i.id === data.ingredient_id).unit })
      refresh('Stock receipt recorded.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return <details><summary>Record stock received</summary>
    <form onSubmit={receive} onChange={() => setId(crypto.randomUUID())}>
      <fieldset disabled={busy}>
        <label>Ingredient<select name="ingredient_id">{stock.map(i =>
          <option key={i.id} value={i.id}>{i.name} ({i.unit})</option>)}</select></label>
        <label>Quantity<input name="quantity" type="number" required min="0.000001" step="0.000001"/></label>
        <label>Reference<input name="reason" required maxLength={250}/></label>
        <button disabled={busy}>{busy ? 'Recording…' : 'Confirm receipt and add stock'}</button>
      </fieldset>
      {error && <p role="alert">{error}</p>}
    </form>
  </details>
}

export default function Dashboard({ brand, logout }) {
  const [page, setPage] = useState('Overview')
  const [selected, setSelected] = useState(null)
  const [revision, setRevision] = useState(0)
  const [notice, setNotice] = useState('')
  const overview = page === 'Overview'
  const tools = page === 'Owner tools'
  const studio = tools || page === 'New order'
  function refresh(message = '') {
    setRevision(v => v + 1)
    setNotice(message)
  }
  function go(tab, order = null) {
    setPage(tab)
    setSelected(order)
    refresh()
    window.scrollTo(0, 0)
  }
  return <main>
    <header>{brand}
      <nav>{Object.entries(tabs).map(([tab, Icon]) =>
        <button key={tab} aria-current={page === tab ? 'page' : undefined} onClick={() => go(tab)}><Icon/>{tab}</button>)}</nav>
      <button onClick={logout}><LogOut/>Sign out</button>
    </header>
    <div className="row spread heading">
      <h1>{selected ? 'Order details' : overview ? 'Bakery overview' : page === 'Stock' ? 'Ingredient stock' : page}</h1>
      {(!studio || tools) && <div className="row">
        <button aria-label="Refresh data" onClick={() => refresh()}><RefreshCw/></button>
        <button className="primary" onClick={() => go('New order')}><Plus/>New order</button>
      </div>}
    </div>
    {notice && <p className="success" role="status">{notice}</p>}
    {studio ? <OrderStudio tools={tools} openOrder={() => go('New order')} onSaved={order => { go('Orders', order); setNotice('Order saved. Stock is unchanged.') }}/>
    : selected ? <>
      <button onClick={() => go('Orders')}><ArrowLeft/>All orders</button>
      <div className="columns detail">
        <section><h2><ClipboardList/>Saved order</h2>
          <small>{date(selected.created_at)} · {selected.id}</small>
          <Draft draft={selected.draft}/>
        </section>
        <Production key={revision} order={selected} refresh={refresh}/>
      </div>
    </> : <div key={revision} className={overview ? 'columns' : ''}>
      {(overview || page === 'Orders') && <Panel title={overview ? 'Recent orders' : 'Latest 100 orders'} icon={ClipboardList}
        path={'orders?limit=' + (overview ? 5 : 100)} empty="No saved orders yet. Start with New order.">
        {orders => orders.map(o => <button className="entry" key={o.id} onClick={() => go('Orders', o)}>
          <span><b>{o.draft.customer.name || 'Order ' + o.id.slice(0, 8)}</b>
            <small>{o.draft.items.map(i => [i.quantity, i.unit, i.product_name].filter(Boolean).join(' ')).join(', ')}</small>
            <small>{date(o.created_at)}</small></span><ChevronRight/>
        </button>)}
      </Panel>}
      {(overview || page === 'Stock') && <>
        <Panel title="Shortages" icon={TriangleAlert} path="inventory/shortages" empty="No shortages for pending orders.">
          {rows => rows.map(i => <div className="entry" key={i.id}>
            <span>{i.name}<small>Need {amount(i.required)} {i.unit}</small></span>
            <mark>Short {amount(i.shortage)} {i.unit}</mark></div>)}
        </Panel>
        <Panel title="On hand" icon={Wheat} path="inventory/stock" empty="No ingredients in the catalog.">
          {rows => <>{rows.map(i => <div className="entry" key={i.id}>
            <span>{i.name} {i.low_stock && <mark>Low</mark>}</span><b>{amount(i.available)} {i.unit}</b>
          </div>)}<Receipt stock={rows} refresh={refresh}/></>}
        </Panel>
        <Panel title="Recent movements" icon={History} path={'inventory/movements?limit=' + (overview ? 6 : 50)} empty="No receipts or production recorded yet.">
          {rows => rows.map(i => <div className="entry" key={i.id}>
            <span>{i.name}<small>{date(i.created_at)} · {i.reason}</small></span>
            <b>{i.quantity_delta > 0 ? '+' : ''}{amount(i.quantity_delta)} {i.unit}</b>
          </div>)}
        </Panel>
      </>}
    </div>}
  </main>
}
