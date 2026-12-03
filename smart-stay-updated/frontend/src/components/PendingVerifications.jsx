import { useCallback, useEffect, useState } from 'react'
import { BellRing, CircleX, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '../api/axios'
import { apiErrorMessage } from '../api/errors'

const fmt = value => Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const day = value => value ? new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '—'
const stamp = value => value ? new Date(value.endsWith('Z') ? value : `${value}Z`).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—'

/** Tenant payments waiting for admin verification, across all months. Polls every 30s. */
export default function PendingVerifications({ onChange, compact = false }) {
  const [rows, setRows] = useState([])
  const [busy, setBusy] = useState(null)

  const load = useCallback(() => {
    api.get('/payments/pending-verifications')
      .then(r => setRows(r.data)).catch(() => setRows([]))
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(load, 30000)
    return () => clearInterval(timer)
  }, [load])

  const review = async (row, status) => {
    let failure_reason
    if (status === 'FAILED') {
      failure_reason = window.prompt(`Why is ${row.tenant_name}'s payment rejected?`, 'Amount not received in account')
      if (failure_reason === null) return
    }
    setBusy(row.request_id)
    try {
      await api.patch(`/payments/payment-requests/${row.request_id}/review`, { status, failure_reason })
      toast.success(status === 'VERIFIED' ? `₹${fmt(row.amount)} from ${row.tenant_name} recorded · receipt ready` : 'Marked as not received')
      load(); onChange?.()
    } catch (err) { toast.error(apiErrorMessage(err, 'Could not update payment')) }
    finally { setBusy(null) }
  }

  if (rows.length === 0) return null
  return (
    <section className="card overflow-hidden border-amber-200 ring-1 ring-amber-200">
      <div className="flex items-center gap-3 bg-amber-50 px-4 py-3 sm:px-5">
        <span className="grid size-9 place-items-center rounded-xl bg-amber-500 text-white"><BellRing size={18}/></span>
        <div>
          <p className="font-bold text-amber-900">{rows.length} tenant payment{rows.length > 1 ? 's' : ''} waiting for you</p>
          <p className="text-xs text-amber-800">Check your bank/UPI app for each transaction ID, then verify.</p>
        </div>
      </div>
      <div className="divide-y divide-slate-100">
        {(compact ? rows.slice(0, 3) : rows).map(row => (
          <div key={row.request_id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:px-5">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline gap-x-3">
                <p className="font-bold text-slate-900">{row.tenant_name}</p>
                <p className="text-lg font-black text-emerald-700 text-money">₹{fmt(row.amount)}</p>
              </div>
              <p className="text-xs text-slate-500">Room {row.room_number || '—'} · {row.tenant_phone} · Bill {row.month_year}</p>
              <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-xs sm:grid-cols-3">
                <div><dt className="inline text-slate-400">Transaction ID: </dt><dd className="inline font-mono font-bold text-slate-900 select-all">{row.payer_reference}</dd></div>
                <div><dt className="inline text-slate-400">Paid on: </dt><dd className="inline font-semibold text-slate-800">{day(row.paid_on)}</dd></div>
                <div><dt className="inline text-slate-400">Submitted: </dt><dd className="inline text-slate-700">{stamp(row.submitted_at)}</dd></div>
              </dl>
            </div>
            <div className="grid grid-cols-2 gap-2 sm:flex">
              <button disabled={busy === row.request_id} onClick={() => review(row, 'VERIFIED')} className="btn-success btn-sm"><ShieldCheck size={14}/> Received</button>
              <button disabled={busy === row.request_id} onClick={() => review(row, 'FAILED')} className="btn-danger btn-sm"><CircleX size={14}/> Not received</button>
            </div>
          </div>
        ))}
        {compact && rows.length > 3 && <a href="/payments" className="block px-5 py-3 text-center text-sm font-semibold text-indigo-700">See all {rows.length}</a>}
      </div>
    </section>
  )
}
