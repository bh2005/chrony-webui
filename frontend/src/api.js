import axios from 'axios'

const TOKEN_KEY  = 'chrony_auth_token'
const API_KEY_STORAGE = 'chrony_api_key'

export function getToken()  { return localStorage.getItem(TOKEN_KEY) || '' }
export function setToken(t) { localStorage.setItem(TOKEN_KEY, t) }
export function clearToken(){ localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY) }

const USER_KEY = 'chrony_user'
export function setUser(u) { localStorage.setItem(USER_KEY, JSON.stringify(u || {})) }
export function getUser()  { try { return JSON.parse(localStorage.getItem(USER_KEY) || '{}') } catch { return {} } }
export function isAdmin()  { return getUser().role === 'admin' }
export function isLoggedIn(){ return !!getToken() }

export function getApiKey()  { return localStorage.getItem(API_KEY_STORAGE) || '' }
export function setApiKey(k) { localStorage.setItem(API_KEY_STORAGE, k) }

const http = axios.create({ baseURL: '' })

http.interceptors.response.use(r => r, err => {
  const url = err.config?.url || ''
  if (err.response?.status === 401 && getToken() && !url.includes('/auth/login') && !url.includes('/auth/change-password')) {
    clearToken()
    if (location.pathname !== '/login') location.href = '/login'
  }
  return Promise.reject(err)
})

http.interceptors.request.use(cfg => {
  const token = getToken()
  if (token) cfg.headers['X-Auth-Token'] = token
  const key = getApiKey()
  if (key) cfg.headers['X-API-Key'] = key
  return cfg
})

export const api = {
  // Auth
  login:      (username, password) => http.post('/auth/login', { username, password }).then(r => r.data),
  logout:     ()                   => http.post('/auth/logout').then(r => r.data),
  me:         ()                   => http.get('/auth/me').then(r => r.data),

  // NTP (public)
  status:     () => http.get('/api/status').then(r => r.data),
  sources:    () => http.get('/api/sources').then(r => r.data),
  history:    (minutes) => http.get('/api/history', { params: minutes ? { minutes } : {} }).then(r => r.data),

  // Config (auth)
  getConfig:  ()     => http.get('/api/config').then(r => r.data),
  putConfig:  (body) => http.put('/api/config', body).then(r => r.data),
  getRawConf: ()     => http.get('/api/chrony-conf').then(r => r.data),
  putRawConf: (content) => http.put('/api/chrony-conf', { content }).then(r => r.data),

  // Service (auth)
  serviceStatus:  () => http.get('/api/service/status').then(r => r.data),
  serviceRestart: () => http.post('/api/service/restart').then(r => r.data),

  // Zertifikat / ACME (auth)
  certStatus: ()     => http.get('/api/cert/status').then(r => r.data),
  certIssue:  (body) => http.post('/api/cert/issue', body).then(r => r.data),
  certRenew:  ()     => http.post('/api/cert/renew').then(r => r.data),

  // Zugriffe (auth)
  clients:   () => http.get('/api/clients').then(r => r.data),
  accessLog: () => http.get('/api/access-log').then(r => r.data),

  changePassword: (current_password, new_password) =>
    http.post('/auth/change-password', { current_password, new_password }).then(r => r.data),

  // Benachrichtigungen
  notifySettings:    ()     => http.get('/api/notify/settings').then(r => r.data),
  putNotifySettings: (body) => http.put('/api/notify/settings', body).then(r => r.data),
  notifyTest:        (channel) => http.post('/api/notify/test', { channel }).then(r => r.data),
  notifyEvents:      ()     => http.get('/api/notify/events').then(r => r.data),
  notifyStatus:      ()     => http.get('/api/notify/status').then(r => r.data),

  // Benutzerverwaltung (Admin)
  users:         ()          => http.get('/api/users').then(r => r.data),
  createUser:    (body)      => http.post('/api/users', body).then(r => r.data),
  updateUser:    (id, body)  => http.put(`/api/users/${id}`, body).then(r => r.data),
  deleteUser:    (id)        => http.delete(`/api/users/${id}`).then(r => r.data),
  resetPassword: (id, new_password) => http.post(`/api/users/${id}/reset-password`, { new_password }).then(r => r.data),
  revokeSessions:(id)        => http.post(`/api/users/${id}/revoke-sessions`).then(r => r.data),
  ldapSettings:  ()          => http.get('/api/ldap/settings').then(r => r.data),
  putLdapSettings:(body)     => http.put('/api/ldap/settings', body).then(r => r.data),
  ldapTest:      (username, password) => http.post('/api/ldap/test', { username, password }).then(r => r.data),

  health: () => http.get('/health').then(r => r.data),
}
