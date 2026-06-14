import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '',
  timeout: 30000,
})

/** POST /api/session/create */
export async function createSession(data) {
  const res = await api.post('/api/session/create', data)
  return res.data
}

/** POST /api/session/{id}/build */
export async function buildSession(sessionId) {
  const res = await api.post(`/api/session/${sessionId}/build`)
  return res.data
}

/** GET /api/session/{id} */
export async function getSession(sessionId) {
  const res = await api.get(`/api/session/${sessionId}`)
  return res.data
}

/** GET /api/board/{id} */
export async function getBoard(sessionId) {
  const res = await api.get(`/api/board/${sessionId}`)
  return res.data
}

/** POST /api/poll/{id} */
export async function pollSession(sessionId) {
  const res = await api.post(`/api/poll/${sessionId}`)
  return res.data
}

/** GET /api/result/{id} */
export async function getResult(sessionId) {
  const res = await api.get(`/api/result/${sessionId}`)
  return res.data
}

export default api
