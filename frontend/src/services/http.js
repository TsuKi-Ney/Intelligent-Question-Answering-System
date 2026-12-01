import axios from 'axios'

const RAW_API_BASE_URL = process.env.VUE_APP_API_BASE_URL || '/api'

export const API_BASE_URL = RAW_API_BASE_URL.replace(/\/+$/, '')
export const ACCOUNTS_API_URL = `${API_BASE_URL}/accounts`

export function getCsrfToken() {
  return document.cookie
    .split('; ')
    .find((row) => row.startsWith('csrftoken='))
    ?.split('=')[1] || ''
}

export async function ensureCsrfToken() {
  const cookieToken = getCsrfToken()
  if (cookieToken) return cookieToken

  const response = await axios.get(`${ACCOUNTS_API_URL}/csrf/`, { withCredentials: true })
  return getCsrfToken() || response.data.csrfToken
}
