import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Clock3, Crown, ExternalLink, ShieldCheck, X } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '../api/axios'
import { apiErrorMessage } from '../api/errors'
import { usePlan } from '../plan'

const dateText = value => value ? new Date(value.endsWith('Z') ? value : `${value}Z`).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '—'
const STATUS = { PENDING: 'bg-amber-50 text-amber-800', APPROVED: 'bg-emerald-50 text-emerald-700', REJECTED: 'bg-rose-50 text-rose-700' }

function UsageBar({ label, used, limit }) {
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 0
  return (
    <div>
      <div className="flex justify-between text-xs font-semibold text-slate-600"><span>{label}</span><span>{used} / {limit ?? '∞'}</span></div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${pct >= 90 ? 'bg-rose-500' : 'bg-indigo-500'}`} style={{ width: `${limit ? pct : 4}%` }}/></div>
    </div>
  )
}

export default function Plans() {
  const { plan: sub, reload } = usePlan()
  const [checkout, setCheckout] = useState(null)   // { plan, months }
  const [quote, setQuote] = useState(null)
  const [reference, setReference] = useState('')
  const [saving, setSaving] = useState(false)

  const [qrSrc, setQrSrc] = useState(null)
  useEffect(() => {
    if (!checkout) { setQuote(null); return }
    let objectUrl
    api.get('/subscription/quote', { params: checkout }).then(async r => {
      setQuote(r.data)
      if (!r.data.qr_image_url) return
      const qr = await api.get(r.data.qr_image_url, { responseType: 'blob' })
      objectUrl = URL.createObjectURL(qr.data)
      setQrSrc(objectUrl)
    }).catch(err => toast.error(apiErrorMessage(err, 'Could not prepare payment')))
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); setQrSrc(null) }
  }, [checkout])

  if (!sub) return <div className="page-shell text-sm text-slate-500">Loading plans…</div>
  const pending = sub.history.find(h => h.status === 'PENDING')

  const submit = async event => {
    event.preventDefault(); setSaving(true)
    try {
      await api.post('/subscription/payments', { ...checkout, reference })
      toast.success('Payment submitted. Your plan activates once it is verified.')
      setCheckout(null); setReference(''); reload()
    } catch (err) { toast.error(apiErrorMessage(err, 'Could not submit payment')) }
    finally { setSaving(false) }
  }

  return (
    <div className="page-shell">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mb-2 text-[10px] font-extrabold uppercase tracking-[0.16em] text-indigo-500">Subscription</p>
          <h1 className="page-title">Plans & billing</h1>
          <p className="page-subtitle">
            You are on <strong>{sub.plan_name}</strong>{sub.expires_at ? <> until <strong>{dateText(sub.expires_at)}</strong></> : ''}.
          </p>
        </div>
        {sub.is_platform_admin && <Link to="/platform-admin" className="btn-ghost btn-sm border border-slate-200"><ShieldCheck size={14}/> Platform admin</Link>}
      </div>

      <div className="card grid gap-4 p-5 sm:grid-cols-3">
        <UsageBar label="Rooms" used={sub.usage.rooms} limit={sub.limits.rooms}/>
        <UsageBar label="Active tenants" used={sub.usage.tenants} limit={sub.limits.tenants}/>
        {sub.limits.alerts_per_month !== 0 && <UsageBar label="Tenant alerts this month" used={sub.usage.alerts_this_month} limit={sub.limits.alerts_per_month}/>}
      </div>

      {pending && (
        <div className="flex items-start gap-3 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-inset ring-amber-200">
          <Clock3 size={18} className="mt-0.5 shrink-0"/>
          <p>Your {pending.plan_name} payment of ₹{pending.amount} (ref <strong>{pending.reference}</strong>) is being verified. This usually takes a few hours.</p>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
        {sub.plans.map(p => {
          const current = p.key === sub.plan
          return (
            <div key={p.key} className={`card flex flex-col p-5 ${p.key === 'pro' ? 'ring-2 ring-indigo-500' : ''}`}>
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-black text-slate-950">{p.name}</h2>
                {p.key === 'pro' && <span className="badge bg-indigo-600 text-white">Popular</span>}
              </div>
              <p className="mt-3"><span className="text-3xl font-black tracking-tight text-money">₹{p.price_monthly}</span><span className="text-sm text-slate-500">/month</span></p>
              <ul className="mt-4 flex-1 space-y-2 text-sm text-slate-700">
                {p.highlights.map(h => <li key={h} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-emerald-600"/>{h}</li>)}
              </ul>
              {current ? <button disabled className="btn-ghost mt-5 w-full border border-slate-200">Current plan</button>
                : p.price_monthly === 0 ? <div className="mt-5 text-center text-xs text-slate-400">Used automatically when a paid plan ends</div>
                : <button disabled={!!pending} onClick={() => setCheckout({ plan: p.key, months: 1 })} className="btn-primary mt-5 w-full"><Crown size={15}/> Choose {p.name}</button>}
            </div>
          )
        })}
      </div>

      {sub.history.length > 0 && (
        <div className="card overflow-hidden">
          <p className="border-b border-slate-100 px-5 py-3 font-bold text-slate-900">Billing history</p>
          <div className="divide-y divide-slate-100">
            {sub.history.map(h => (
              <div key={h.sub_payment_id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
                <span className="font-semibold">{h.plan_name} · {h.months} month{h.months > 1 ? 's' : ''}</span>
                <span className="text-money">₹{h.amount}</span>
                <span className="font-mono text-xs text-slate-500">{h.reference}</span>
                <span className="text-xs text-slate-400">{dateText(h.created_at)}</span>
                <span className={`badge ml-auto ${STATUS[h.status]}`}>{h.status}</span>
                {h.reject_reason && <p className="w-full text-xs text-rose-600">{h.reject_reason}</p>}
              </div>
            ))}
          </div>
        </div>
      )}

      {checkout && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 p-0 sm:items-center sm:p-4" onClick={() => setCheckout(null)}>
          <div className="max-h-[92vh] w-full max-w-md overflow-y-auto rounded-t-3xl bg-white p-5 sm:rounded-3xl" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-black">Upgrade to {sub.plans.find(p => p.key === checkout.plan)?.name}</h2>
              <button onClick={() => setCheckout(null)} className="btn-icon"><X size={18}/></button>
            </div>
            <div className="mt-4 grid grid-cols-4 gap-2">
              {sub.billing_periods.map(b => (
                <button key={b.months} onClick={() => setCheckout(c => ({ ...c, months: b.months }))}
                  className={`rounded-xl border p-2 text-center text-xs font-bold ${checkout.months === b.months ? 'border-indigo-600 bg-indigo-50 text-indigo-700' : 'border-slate-200 text-slate-600'}`}>
                  {b.months}m{b.discount_percent ? <span className="block text-[10px] text-emerald-600">−{b.discount_percent}%</span> : null}
                </button>
              ))}
            </div>
            <p className="mt-4 text-center text-4xl font-black tracking-tight text-money">₹{quote?.amount ?? '…'}</p>
            {quote && (sub.upi_configured ? (
              <>
                {qrSrc && <img src={qrSrc} alt="Subscription UPI QR" className="mx-auto mt-3 size-52 rounded-xl border border-slate-200 p-2"/>}
                <a href={quote.upi_url} className="btn-primary mt-3 w-full"><ExternalLink size={15}/> Pay with UPI app</a>
                <form onSubmit={submit} className="mt-5 border-t border-slate-100 pt-4">
                  <label className="label" htmlFor="sub-ref">After paying, enter the UPI transaction ID (UTR)</label>
                  <input id="sub-ref" className="input font-mono" required minLength={6} maxLength={100} value={reference} onChange={e => setReference(e.target.value)} placeholder="12-digit UPI reference"/>
                  <button disabled={saving} className="btn-success mt-3 w-full"><ShieldCheck size={15}/> {saving ? 'Submitting…' : 'Submit for activation'}</button>
                </form>
              </>
            ) : <p className="mt-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">Online subscription payment is not set up yet. Please contact support to upgrade.</p>)}
          </div>
        </div>
      )}
    </div>
  )
}
