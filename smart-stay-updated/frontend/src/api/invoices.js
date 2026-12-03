import api, { apiAssetUrl } from './axios'

export async function openInvoice(tenantId, month, download = false) {
  // Open synchronously so Safari and other mobile browsers allow the new tab.
  const tab = download ? null : window.open('about:blank', '_blank')
  if (tab) tab.opener = null
  try {
    const { data } = await api.get(`/invoice/token/${tenantId}`, { params: { month_year: month } })
    const query = new URLSearchParams({ token: data.token, expires: data.expires })
    const action = download ? 'download' : 'view'
    const url = apiAssetUrl(`/api/invoice/${action}/${data.hostel_id}/${tenantId}/${month}?${query}`)
    if (tab) tab.location.replace(url)
    else window.location.assign(url)
  } catch (error) {
    tab?.close()
    throw error
  }
}
