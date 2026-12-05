import { useCallback, useEffect, useState } from 'react'
import { CircleX, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '../api/axios'
import { apiErrorMessage } from '../api/errors'

const dateText = value => value ? new Date(value.endsWith('Z') ? value : `${value}Z`).toLocaleString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'

/** For the SaaS owner only (emails in PLATFORM_ADMIN_EMAILS): approve plan payments, see all hostels. */
export default function PlatformAdmin() {
  const [payments, setPayments] = useState([])
  const [hostels, setHostels] = useState([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api.get('/platform/subscription-payments').then(r => setPayments(r.data))
      .catch(err => setError(apiErrorMessage(err, 'Not allowed')))
    api.get('/platform/hostels').then(r => setHostels(r.data)).catch(() => {})
  }, [])
  useEffect(() => { load() }, [load])

  const review = async (row, status) => {
    let reason
    if (status === 'REJECTED') {
      reason = window.prompt('Reason for rejection', 'Payment not found in account')
      if (reason === null) return
    }
    try {
      await api.patch(`/platform/subscription-payments/${row.sub_payment_id}`, { status, reason })
      toast.success(status === 'APPROVED' ? `${row.hostel_name} is now on ${row.plan_name}` : 'Rejected')
      load()
    } catch (err) { toast.error(apiErrorMessage(err, 'Could not update')) }
  }

  const setPlan = async (hostel, plan) => {
    if (!window.confirm(`Set ${hostel.name} to ${plan} for 1 year?`)) return
    try {
      await api.patch(`/platform/hostels/${hostel.hostel_id}/plan`, { plan, days: 365 })
      toast.success(`${hostel.name} → ${plan}`); load()
    } catch (err) { toast.error(apiErrorMessage(err, 'Could not change plan')) }
  }

  if (error) return <div className="page-shell"><div className="card p-6 text-sm text-slate-600">{error}</div></div>
  const pending = payments.filter(p => p.status === 'PENDING')

  return (
    <div className="page-shell">
      <div>
        <p className="mb-2 text-[10px] font-extrabold uppercase tracking-[0.16em] text-indigo-500">Platform owner</p>
        <h1 className="page-title">Subscriptions</h1>
        <p className="page-subtitle">{hostels.length} hostels · {pending.length} payments to verify</p>
      </div>

      <div className="card overflow-hidden">
        <p className="border-b border-slate-100 px-5 py-3 font-bold">Subscription payments</p>
        {payments.length === 0 ? <p className="p-8 text-center text-sm text-slate-400">No payments yet.</p> : (
          <div className="divide-y divide-slate-100">
            {payments.map(p => (
              <div key={p.sub_payment_id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:px-5">
                <div className="min-w-0 flex-1 text-sm">
                  <p className="font-bold text-slate-900">{p.hostel_name} <span className="font-normal text-slate-500">· {p.hostel_email}</span></p>
                  <p className="text-slate-600">{p.plan_name} · {p.months} month(s) · <strong className="text-money">₹{p.amount}</strong></p>
                  <p className="text-xs text-slate-500">UTR <span className="font-mono font-bold text-slate-800 select-all">{p.reference}</span> · {dateText(p.created_at)}</p>
                </div>
                {p.status === 'PENDING' ? (
                  <div className="grid grid-cols-2 gap-2 sm:flex">
                    <button onClick={() => review(p, 'APPROVED')} className="btn-success btn-sm"><ShieldCheck size={14}/> Approve</button>
                    <button onClick={() => review(p, 'REJECTED')} className="btn-danger btn-sm"><CircleX size={14}/> Reject</button>
                  </div>
                ) : <span className="badge bg-slate-100 text-slate-600">{p.status}</span>}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card overflow-hidden">
        <p className="border-b border-slate-100 px-5 py-3 font-bold">Hostels</p>
        <div className="table-scroll">
          <table className="data-table min-w-[720px]">
            <thead><tr><th>Hostel</th><th>Email</th><th>Plan</th><th>Expires</th><th className="text-right">Rooms</th><th className="text-right">Tenants</th></tr></thead>
            <tbody>
              {hostels.map(h => (
                <tr key={h.hostel_id}>
                  <td className="font-semibold">{h.name}</td><td className="text-xs">{h.email}</td>
                  <td>
                    <select value={h.plan} onChange={e => setPlan(h, e.target.value)} className="input !w-auto !py-1 text-xs">
                      {['free', 'basic', 'pro', 'business', 'unlimited'].map(k => <option key={k} value={k}>{k}</option>)}
                    </select>
                  </td>
                  <td className="text-xs">{h.plan === 'free' ? '—' : dateText(h.expires_at)}</td>
                  <td className="text-right">{h.rooms}</td><td className="text-right">{h.tenants}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
