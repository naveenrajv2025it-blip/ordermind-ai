import { createClient } from '@supabase/supabase-js'

if (import.meta.env.PROD && !/^https:\/\/[a-z0-9.-]+\/?$/i.test(import.meta.env.VITE_API_BASE_URL || '')) {
  throw new Error('Production requires an HTTPS API origin.')
}

export const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
let client

export async function authClient() {
  if (!client) {
    const response = await fetch(base + '/api/auth/config', { signal: AbortSignal.timeout(10000) })
    if (!response.ok) throw new Error('Owner access is unavailable. Check Supabase settings on the backend.')
    const { url, publishableKey } = await response.json()
    client ??= createClient(url, publishableKey, { auth: { detectSessionInUrl: false, storage: sessionStorage } })
  }
  return client
}

export async function ownerFetch(url, options = {}) {
  const { data: { session } } = await client.auth.getSession()
  if (!session) throw new Error('Please sign in again.')
  const response = await fetch(url, {
    ...options, cache: 'no-store',
    headers: { ...options.headers, Authorization: 'Bearer ' + session.access_token },
  })
  if (response.status === 401 || response.status === 403) {
    window.dispatchEvent(new CustomEvent('access-denied', { detail: response.status }))
  }
  return response
}

export async function api(path, body, signal = AbortSignal.timeout(30000)) {
  const response = await ownerFetch(base + '/api/' + path, {
    signal, method: body ? 'POST' : 'GET',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: JSON.stringify(body),
  })
  const result = await response.json()
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Check your input and retry.')
  return result
}
