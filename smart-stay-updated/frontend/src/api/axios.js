import axios from 'axios'

const configuredApiUrl = import.meta.env.VITE_API_URL?.replace(/\/+$/, '')

export const API_ORIGIN = configuredApiUrl || window.location.origin

export function apiAssetUrl(path) {
  if (!path) return null
  if (/^https?:\/\//i.test(path)) return path
  const cleanPath = path.replace(/^\/+/, '')
  return `${API_ORIGIN}/${cleanPath}`
}

const api = axios.create({
  baseURL: configuredApiUrl || '',
  timeout: 20000,
})

export function clearSession() {
  for (const key of ['token', 'hostel_id', 'hostel_name']) localStorage.removeItem(key)
}

api.interceptors.request.use(cfg => {
  const token = localStorage.getItem('token')
  if (token) {
    cfg.headers.Authorization = `Bearer ${token}`
  }

  const url = cfg.url || ''
  if (!/^https?:\/\//i.test(url) && !url.startsWith('/auth') && !url.startsWith('/api')) {
    cfg.url = `/api${url.startsWith('/') ? '' : '/'}${url}`
  }

  return cfg
}, err => Promise.reject(err))

api.interceptors.response.use(
  r => r,
  err => {
    const token = localStorage.getItem('token')
    if (err.response?.status === 401 && token && err.config?.url?.startsWith('/api/')
      && !window.location.pathname.startsWith('/pay/')
      && err.config.headers.Authorization === `Bearer ${token}`) {
      clearSession()
      window.location.replace('/login')
    }
    return Promise.reject(err)
  }
)

export default api
