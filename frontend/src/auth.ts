import { reactive } from 'vue'
import { api, ApiError, prepareCsrf, setCsrf } from './api'
import type { User } from './types'

export const auth = reactive<{ user: User | null }>({ user: null })
export function landingPage() {
  if (auth.user?.role === 'admin') return '/reports'
  if (auth.user?.role === 'trainer') return '/coach/sessions'
  return '/classes'
}

let initialized = false

export async function initializeAuth() {
  if (initialized) return
  await prepareCsrf()
  try {
    auth.user = await api<User>('/auth/me/')
  } catch (error) {
    if (!(error instanceof ApiError && error.code === 'not_authenticated')) throw error
  }
  initialized = true
}
export async function signIn(username: string, password: string) {
  await prepareCsrf()
  const result = await api<{ user: User; csrfToken: string }>('/auth/login/', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
  auth.user = result.user
  setCsrf(result.csrfToken)
  initialized = true
}
export async function signOut() {
  await api('/auth/logout/', { method: 'POST' })
  auth.user = null
  initialized = false
}
