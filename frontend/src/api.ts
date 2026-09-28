let csrfToken = ''

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public status: number,
  ) {
    super(message)
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (options.method && !['GET', 'HEAD'].includes(options.method))
    headers.set('X-CSRFToken', csrfToken)
  let response: Response
  try {
    response = await fetch(`/api${path}`, { ...options, headers, credentials: 'same-origin' })
  } catch {
    throw new ApiError('network_error', '无法连接服务，请检查网络后重试。', 0)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (data?.error?.code === 'not_authenticated') window.dispatchEvent(new Event('auth-expired'))
    throw new ApiError(
      data?.error?.code ?? 'server_error',
      data?.error?.message ?? '服务暂时不可用，请稍后重试。',
      response.status,
    )
  }
  return data as T
}

export function setCsrf(token: string) {
  csrfToken = token
}
export async function prepareCsrf() {
  setCsrf((await api<{ csrfToken: string }>('/auth/csrf/')).csrfToken)
}
export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : '操作失败，请重试。'
