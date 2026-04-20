const API_KEY = localStorage.getItem('rag_api_key') || ''

async function request(path: string, options: RequestInit = {}) {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  }
  if (API_KEY) headers['Authorization'] = `Bearer ${API_KEY}`
  const res = await fetch(path, { ...options, headers })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

export const api = {
  // conversations
  getConversations: (limit = 50, offset = 0, search = '') =>
    request(`/api/admin/conversations?limit=${limit}&offset=${offset}&search=${encodeURIComponent(search)}`),
  getConversation: (id: string) => request(`/api/admin/conversations/${id}`),
  deleteConversation: (id: string) => request(`/api/admin/conversations/${id}`, { method: 'DELETE' }),
  clearAllConversations: () => request('/api/admin/conversations/all', { method: 'DELETE' }),

  // memories
  getMemories: (limit = 100, offset = 0, search = '') =>
    request(`/api/admin/memories?limit=${limit}&offset=${offset}&search=${encodeURIComponent(search)}`),
  addMemory: (content: string, category = 'manual') =>
    request('/api/admin/memories', { method: 'POST', body: JSON.stringify({ content, category }) }),
  deleteMemory: (id: string) => request(`/api/admin/memories/${id}`, { method: 'DELETE' }),
  clearAllMemories: () => request('/api/admin/memories/all', { method: 'DELETE' }),

  // config
  getConfig: () => request('/api/admin/config'),
  updateRAGConfig: (data: Record<string, unknown>) =>
    request('/api/admin/config/rag', { method: 'PUT', body: JSON.stringify(data) }),

  // stats
  getStats: () => request('/api/admin/stats'),

  // knowledge
  uploadDocument: async (file: File) => {
    const form = new FormData()
    form.append('file', file)
    const headers: Record<string, string> = {}
    if (API_KEY) headers['Authorization'] = `Bearer ${API_KEY}`
    const res = await fetch('/api/admin/knowledge/upload', { method: 'POST', headers, body: form })
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
    return res.json()
  },
  getDocuments: (limit = 50, offset = 0) =>
    request(`/api/admin/knowledge/documents?limit=${limit}&offset=${offset}`),
  getDocument: (id: string) => request(`/api/admin/knowledge/documents/${id}`),
  deleteDocument: (id: string) => request(`/api/admin/knowledge/documents/${id}`, { method: 'DELETE' }),
  clearAllDocuments: () => request('/api/admin/knowledge/documents/all', { method: 'DELETE' }),
}

export function chatStream(
  messages: { role: string; content: string }[],
  model: string,
  onChunk: (text: string) => void,
  onDone: () => void,
) {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (API_KEY) headers['Authorization'] = `Bearer ${API_KEY}`

  fetch('/v1/chat/completions', {
    method: 'POST',
    headers,
    body: JSON.stringify({ model, messages, stream: true }),
  }).then(async (res) => {
    const reader = res.body!.getReader()
    const decoder = new TextDecoder()
    let buf = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buf += decoder.decode(value, { stream: true })
      const lines = buf.split('\n')
      buf = lines.pop() || ''
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed.startsWith('data:')) continue
        const data = trimmed.slice(5).trim()
        if (data === '[DONE]') { onDone(); return }
        try {
          const parsed = JSON.parse(data)
          const content = parsed.choices?.[0]?.delta?.content
          if (content) onChunk(content)
        } catch {}
      }
    }
    onDone()
  })
}

export function setApiKey(key: string) {
  localStorage.setItem('rag_api_key', key)
  window.location.reload()
}
