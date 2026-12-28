import { useEffect, useState } from 'react'
import { ArrowRight, Croissant, Wheat, ChefHat, CakeSlice, Utensils } from 'lucide-react'
import { api, authClient } from './api'
import Dashboard from './Dashboard'
import './dashboard.css'

function Brand() {
  return <strong className="brand"><Croissant size={30}/>OrderMind AI</strong>
}

export default function App() {
  const [owner, setOwner] = useState(null)
  const [busy, setBusy] = useState('Checking session…')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    let subscription
    function denied(event) {
      setOwner(null)
      setError(event.detail === 403 ? 'Only the designated bakery owner can access this workspace.' : 'Session expired. Sign in again.')
    }
    window.addEventListener('access-denied', denied)
    async function start() {
      try {
        const client = await authClient()
        if (!active) return
        subscription = client.auth.onAuthStateChange((event) => {
          if (event === 'SIGNED_OUT') setOwner(null)
        }).data.subscription
        if ((await client.auth.getSession()).data.session) {
          const account = await api('auth/owner')
          if (active) setOwner(account)
        }
      } catch (err) {
        if (active) setError(err.message)
      } finally {
        if (active) setBusy('')
      }
    }
    start()
    return () => {
      active = false
      subscription?.unsubscribe()
      window.removeEventListener('access-denied', denied)
    }
  }, [])

  async function login(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy('Signing in…')
    setError('')
    try {
      const client = await authClient()
      const { error } = await client.auth.signInWithPassword({
        email: form.get('email').trim(), password: form.get('password'),
      })
      if (error) throw new Error(error.message)
      setOwner(await api('auth/owner'))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  async function logout() {
    sessionStorage.removeItem('invoiceTicket')
    sessionStorage.removeItem('dubTicket')
    setOwner(null)
    setBusy('Signing out…')
    try {
      const { error } = await (await authClient()).auth.signOut({ scope: 'local' })
      if (error) throw error
    } catch {
      setError('Sign-out could not be verified. Close this tab to clear the session.')
    } finally {
      setBusy('')
    }
  }

  if (owner) return <Dashboard brand={<Brand/>} logout={logout}/>
  return <div className="signin">
    <div className="poster" aria-hidden="true">
      <div className="seal"><Wheat size={45}/><Croissant size={155} strokeWidth={1.2}/><Wheat size={45}/></div>
      <h1>From first order<br/>to fresh bake.</h1>
      <div className="row"><CakeSlice/><span>✦</span><ChefHat/><span>✦</span><Utensils/></div>
    </div>
    <form onSubmit={login}>
      <Brand/>
      <h1>Owner sign in</h1>
      <p>Manage orders and stock for your bakery.</p>
      <label htmlFor="email">Email address</label>
      <input id="email" type="email" name="email" autoComplete="username" required/>
      <label htmlFor="password">Password</label>
      <input id="password" name="password" type="password" autoComplete="current-password" required/>
      {error && <p role="alert">{error}</p>}
      <button disabled={!!busy} className="primary">{busy || 'Sign in'} <ArrowRight/></button>
    </form>
  </div>
}
