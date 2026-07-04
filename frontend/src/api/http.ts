/**
 * Axios HTTP client with JWT injection + 401 auto-redirect.
 */
import axios, { type AxiosInstance } from 'axios'

declare const __API_BASE__: string

const API_BASE: string = (typeof __API_BASE__ !== 'undefined' ? __API_BASE__ : '/api/v1')

const http: AxiosInstance = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('personal-hub:token')
  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => resp,
  (err) => {
    if (err?.response?.status === 401) {
      const path = window.location.pathname
      if (!path.startsWith('/login')) {
        localStorage.removeItem('personal-hub:token')
        localStorage.removeItem('personal-hub:refresh')
        window.location.href = '/login?expired=1'
      }
    }
    return Promise.reject(err)
  },
)

export default http
export { API_BASE }