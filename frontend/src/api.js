export function friendlyError(status, data) {
  if (status === 0) return 'Can’t reach the server. Check your connection and that the NepNLP services are running, then try again in a minute.'
  if (status === 503) return 'The ML service isn’t reachable right now. It may be waking up. Please retry in ~30 seconds.'
  if (status === 502) return 'The ML service returned an error. Please try again.'
  if (status === 408) return 'The request took too long. The server may be waking up. Please retry.'
  if (status === 400 || status === 422) return data?.message || data?.detail || 'That input was not accepted.'
  if (status === 403) return 'Access token missing or wrong.'
  if (status === 404) return data?.message === 'No such endpoint' ? 'This feature is not enabled on this server.' : (data?.message || 'Not found.')
  return data?.message || data?.detail || `Request failed (${status})`
}

async function send(path, options) {
  let res
  try {
    res = await fetch(`/api${path}`, options)
  } catch {
    throw new Error(friendlyError(0))
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(friendlyError(res.status, data))
  return data
}

async function post(path, body, headers = {}) {
  return send(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify(body),
  })
}

async function get(path, headers = {}) {
  return send(path, { headers })
}

export const api = {
  news: (text) => post('/news', { text }),
  sentiment: (text) => post('/sentiment', { text }),
  spellcheck: (text) => post('/spellcheck', { text }),
  translate: (text, source, target) => post('/translate', { text, source, target }),
  mlInfo: () => get('/ml-info'),
  feedback: (recordId, correctLabel, modelWasCorrect) =>
    post('/feedback', { recordId, correctLabel, modelWasCorrect }),
  transliterate: (text) => post('/transliterate', { text }),
  analyze: (text, { task = 'sentiment', disable = [], normalize = true } = {}) =>
    post('/analyze', { text, task, disable, normalize }),
}

const tokenHeader = (token) => (token ? { 'X-Annotation-Token': token } : {})
export const annotationApi = {
  next: (annotator, token) => get(`/annotation/next?annotator=${encodeURIComponent(annotator)}`, tokenHeader(token)),
  label: (body, token) => post('/annotation/labels', body, tokenHeader(token)),
  progress: (token) => get('/annotation/progress', tokenHeader(token)),
  disagreements: (token) => get('/annotation/disagreements', tokenHeader(token)),
  adjudicate: (body, token) => post('/annotation/adjudications', body, tokenHeader(token)),
}

export async function fetchResults() {
  const res = await fetch(`${import.meta.env.BASE_URL}results/index.json`, { cache: 'no-store' })
  if (!res.ok) return { files: [] }
  const index = await res.json().catch(() => ({ files: [] }))
  const files = await Promise.all((index.files || []).map(async (f) => {
    const r = await fetch(`${import.meta.env.BASE_URL}results/${f.file}`, { cache: 'no-store' })
    return r.ok ? { ...f, data: await r.json() } : null
  }))
  return { ...index, files: files.filter(Boolean) }
}
