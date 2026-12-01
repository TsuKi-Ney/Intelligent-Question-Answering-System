import axios from 'axios'
import { ACCOUNTS_API_URL, ensureCsrfToken } from './http'

const api = axios.create({
  baseURL: `${ACCOUNTS_API_URL}/`,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  }
})

api.interceptors.request.use(async (config) => {
  if (!['get', 'head', 'options'].includes(config.method?.toLowerCase())) {
    config.headers['X-CSRFToken'] = await ensureCsrfToken()
  }
  return config
})

export default {
  login(credentials) {
    return api.post('login/', credentials)
  },
  register(userData) {
    return api.post('register/', userData)
  },
  resetPassword(payload) {
    return api.post('reset-password/', payload)
  },
  logout() {
    return api.post('logout/')
  },
  getUserInfo() {
    return api.get('user/')
  }
}

