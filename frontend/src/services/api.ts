import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 30_000,
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg = err.response?.data?.message || err.message
    console.error('[API Error]', msg)
    return Promise.reject(err)
  },
)

export default api

// ── Portfolio ──────────────────────────────────────────────────────────────
export const portfolioApi = {
  list: () => api.get('/portfolios').then((r) => r.data),
  get: (id: string) => api.get(`/portfolios/${id}`).then((r) => r.data),
  create: (data: unknown) => api.post('/portfolios', data).then((r) => r.data),
  getPositions: (id: string) => api.get(`/portfolios/${id}/positions`).then((r) => r.data),
  getAllocation: (id: string) => api.get(`/portfolios/${id}/allocation`).then((r) => r.data),
  getTransactions: (id: string) => api.get(`/portfolios/${id}/transactions`).then((r) => r.data),
}

// ── Orders ────────────────────────────────────────────────────────────────
export const ordersApi = {
  list: (params?: Record<string, string | number>) => api.get('/orders', { params }).then((r) => r.data),
  place: (data: unknown) => api.post('/orders', data).then((r) => r.data),
  get: (id: string) => api.get(`/orders/${id}`).then((r) => r.data),
}

// ── Market Data ───────────────────────────────────────────────────────────
export const marketDataApi = {
  instruments: (params?: Record<string, string | boolean>) =>
    api.get('/market-data/instruments', { params }).then((r) => r.data),
  candles: (params: Record<string, string | number>) =>
    api.get('/market-data/candles', { params }).then((r) => r.data),
  stats: (symbol: string, exchange = 'NSE') =>
    api.get(`/market-data/stats/${symbol}`, { params: { exchange } }).then((r) => r.data),
  ingest: (data: unknown) => api.post('/market-data/ingest', data).then((r) => r.data),
}

// ── Strategies ────────────────────────────────────────────────────────────
export const strategiesApi = {
  list: () => api.get('/strategies').then((r) => r.data),
  create: (data: unknown) => api.post('/strategies', data).then((r) => r.data),
  update: (id: string, data: unknown) => api.patch(`/strategies/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/strategies/${id}`),
  getSignals: (id: string) => api.get(`/strategies/${id}/signals`).then((r) => r.data),
}

// ── Backtests ─────────────────────────────────────────────────────────────
export const backtestsApi = {
  list: () => api.get('/backtests').then((r) => r.data),
  create: (data: unknown) => api.post('/backtests', data).then((r) => r.data),
  get: (id: string) => api.get(`/backtests/${id}`).then((r) => r.data),
  getTrades: (id: string) => api.get(`/backtests/${id}/trades`).then((r) => r.data),
  getEquityCurve: (id: string) => api.get(`/backtests/${id}/equity-curve`).then((r) => r.data),
}

// ── Risk ──────────────────────────────────────────────────────────────────
export const riskApi = {
  getConfig: (portfolioId: string) =>
    api.get(`/risk/${portfolioId}/config`).then((r) => r.data),
  updateConfig: (portfolioId: string, data: unknown) =>
    api.patch(`/risk/${portfolioId}/config`, data).then((r) => r.data),
  toggleKillSwitch: (portfolioId: string, data: unknown) =>
    api.post(`/risk/${portfolioId}/kill-switch`, data).then((r) => r.data),
  getEvents: (portfolioId: string) =>
    api.get(`/risk/${portfolioId}/events`).then((r) => r.data),
  getSnapshot: (portfolioId: string) =>
    api.get(`/risk/${portfolioId}/snapshot`).then((r) => r.data),
}

// ── System ────────────────────────────────────────────────────────────────
export const systemApi = {
  health: () => api.get('/system/health').then((r) => r.data),
  logs: (params?: Record<string, string | number>) =>
    api.get('/system/logs', { params }).then((r) => r.data),
  alerts: () => api.get('/system/alerts').then((r) => r.data),
}
