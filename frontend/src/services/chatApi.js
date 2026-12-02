import axios from 'axios'
import { API_BASE_URL, ensureCsrfToken } from './http'

const chatApi = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
})

chatApi.interceptors.request.use(async (config) => {
  if (!['get', 'head', 'options'].includes(config.method?.toLowerCase())) {
    config.headers['X-CSRFToken'] = await ensureCsrfToken()
  }
  return config
})

chatApi.interceptors.response.use(
  (response) => response.data,
  (error) => {
    console.error('API 请求错误详情:', error)
    if (error.response?.status === 401) {
      localStorage.removeItem('isAuthenticated')
      localStorage.removeItem('user')
      window.location.replace('/login')
      return Promise.reject(error)
    }
    const url = error.config?.url || ''
    if (error.response && !url.includes('/accounts/') && error.response.data?.code !== 'busy') {
      alert(`请求失败 [${error.response.status}]：${error.response.data?.error || '服务器内部错误'}`)
    }
    return Promise.reject(error)
  }
)

export async function exportChatFile(payload) {
  const csrfToken = await ensureCsrfToken()
  return axios.post(`${API_BASE_URL}/export-chat/`, payload, {
    responseType: 'blob',
    withCredentials: true,
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken
    }
  })
}

export function getSourceFileUrl({ file_id, name }) {
  const params = new URLSearchParams()
  if (file_id) {
    params.set('file_id', file_id)
  } else if (name) {
    params.set('file_name', name)
  } else {
    return ''
  }

  return `${API_BASE_URL}/view-source-file/?${params.toString()}`
}

export default chatApi
