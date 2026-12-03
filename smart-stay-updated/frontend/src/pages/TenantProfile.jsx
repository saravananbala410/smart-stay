import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, Phone, Calendar, Home, Receipt, Clock, RefreshCw, UserX, ShieldCheck, CreditCard, AlertCircle, CheckCircle2, Pencil, Send } from 'lucide-react'
import api, { apiAssetUrl } from '../api/axios'
import { apiErrorMessage } from '../api/errors'
import { displayDate } from '../dates'
import TenantEditor from '../components/TenantEditor'
import { openInvoice } from '../api/invoices'
import toast from 'react-hot-toast'
import { hasFeature, usePlan } from '../plan'

function fmt(n) { return Number(n || 0).toLocaleString('en-IN') }

export default function TenantProfile() {
  const { id }   = useParams()
  const navigate = useNavigate()
  const { plan } = usePlan()

  // Permanent link: the tenant bookmarks it and pays any month without the admin re-sending.
  const sharePayLink = async () => {
    try {
      const { data } = await api.get(`/payments/tenant-link/${id}`)
      window.open(data.whatsapp_url, '_blank', 'noopener')
      try { await navigator.clipboard.writeText(data.url); toast.success('Pay link copied & WhatsApp opened') } catch { /* clipboard optional */ }
    } catch (error) { toast.error(apiErrorMessage(error, 'Could not create pay link')) }
  }
  const [tenant,   setTenant]    = useState(null)
  const [payments, setPayments]  = useState(null)
  const [imgErr,   setImgErr]    = useState(false)
  const [tab,      setTab]       = useState('ledger')  // 'ledger' | 'txlog'
  const [editing, setEditing] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [profileError, setProfileError] = useState('')
  const [paymentsError, setPaymentsError] = useState('')
  const [updatingStatus, setUpdatingStatus] = useState(false)

  const reload = () => setRefresh(value => value + 1)
  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    setProfileError('')
    setPaymentsError('')
    api.get(`/tenants/${id}`, options).then(({ data }) => {
      setTenant(data)
      setImgErr(false)
    }).catch(error => {
      if (!controller.signal.aborted) setProfileError(apiErrorMessage(error, 'Could not load tenant'))
    })
    api.get(`/tenants/${id}/payments`, options).then(({ data }) => setPayments(data)).catch(error => {
      if (!controller.signal.aborted) setPaymentsError(apiErrorMessage(error, 'Could not load payment history'))
    })
    return () => controller.abort()
  }, [id, refresh])

  const changeStatus = async status => {
    if (!confirm(status === 'Vacated' ? 'Mark this tenant as vacated and free their bed?' : 'Reactivate this tenant?')) return
    setUpdatingStatus(true)
    try {
      await api.patch(`/tenants/${id}`, { status })
      toast.success(status === 'Vacated' ? 'Tenant marked as vacated' : 'Tenant reactivated')
      reload()
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not change tenant status'))
    } finally { setUpdatingStatus(false) }
  }

  const downloadAadhaar = async () => {
    try {
      const { data } = await api.get(tenant.aadhaar_pdf_url, { responseType: 'blob' })
      const url = URL.createObjectURL(data)
      const link = document.createElement('a')
      link.href = url
      link.download = 'aadhaar.pdf'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not download Aadhaar PDF'))
    }
  }

  if (profileError || !tenant || String(tenant.tenant_id) !== id) return (
    <div className="page-shell">
      {profileError ? <div className="card space-y-3 p-6">
        <p role="alert" className="text-rose-700">{profileError}</p>
        <button className="btn-ghost" onClick={reload}>Try again</button>
        <button className="btn-ghost" onClick={() => navigate('/tenants')}>Back to tenants</button>
      </div> : <p role="status" className="py-12 text-center text-slate-600">Loading profile…</p>}
    </div>
  )

  const photoUrl = apiAssetUrl(tenant.photo_url)
  const isActive  = tenant.status === 'Active'
  const canCollect = hasFeature(plan, 'payments')

  return (
    <div className="page-shell max-w-5xl">
      <button onClick={() => navigate('/tenants')}
        className="flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-700 transition-colors font-medium">
        <ArrowLeft size={15}/> Back to Tenants
      </button>

      {/* ─── PROFILE CARD ─── */}
      <div className="card p-4 sm:p-6">
        <div className="flex flex-col items-start gap-4 sm:flex-row sm:gap-5">

          {/* Avatar */}
          <div className="w-20 h-20 flex-shrink-0">
            {photoUrl && !imgErr
              ? <img src={photoUrl} alt={tenant.name} onError={() => setImgErr(true)}
                  className="w-20 h-20 rounded-2xl object-cover ring-2 ring-slate-100"/>
              : <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-blue-100 to-blue-200 flex items-center justify-center text-blue-700 text-2xl font-bold">
                  {tenant.name.charAt(0).toUpperCase()}
                </div>
            }
          </div>

          {/* Info */}
          <div className="w-full min-w-0 flex-1">
            <div className="flex items-start justify-between gap-3 flex-wrap">
              <div>
                <h1 className="page-title break-words">{tenant.name}</h1>
                <span className={`badge mt-1 ${isActive ? 'badge-green' : 'badge-slate'}`}>
                  {isActive ? <><ShieldCheck size={11}/>Active</> : <><UserX size={11}/>Vacated</>}
                </span>
              </div>
              <div className="flex w-full flex-wrap gap-2 sm:w-auto">
                <button onClick={() => setEditing(true)} disabled={updatingStatus} className="btn-primary flex-1 sm:flex-none">
                  <Pencil size={15}/> Edit details
                </button>
                {isActive && canCollect && <button onClick={sharePayLink} className="btn-success flex-1 sm:flex-none"><Send size={15}/> Send pay link</button>}
                {isActive
                  ? <button onClick={() => changeStatus('Vacated')} disabled={updatingStatus} className="btn-danger flex-1 sm:flex-none"><UserX size={15}/> Mark vacated</button>
                  : <button onClick={() => changeStatus('Active')} disabled={updatingStatus} className="btn-success flex-1 sm:flex-none"><RefreshCw size={15}/> Reactivate</button>
                }
              </div>
            </div>

            <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1.5 text-sm text-slate-500">
              <span className="flex items-center gap-2"><Phone size={13} className="text-slate-300"/> {tenant.phone}</span>
              <span className="flex items-center gap-2"><Calendar size={13} className="text-slate-400"/> Joined {displayDate(tenant.joining_date)}</span>
              {tenant.vacated_date && <span className="flex items-center gap-2 text-orange-700"><Calendar size={13}/> Vacated {displayDate(tenant.vacated_date)}</span>}
              {tenant.room && <span className="flex items-center gap-2"><Home size={13} className="text-slate-300"/> Room {tenant.room.room_number} · {tenant.room.sharing_type}-sharing · ₹{fmt(tenant.room.base_rent)}/mo</span>}
            </div>
          </div>
        </div>

        {/* Meta row */}
        <div className="mt-5 pt-5 border-t border-slate-100 flex flex-wrap gap-x-8 gap-y-2 text-sm">
          <div><span className="text-slate-400 text-xs font-semibold uppercase tracking-wide">Aadhaar</span><p className="font-mono font-medium text-slate-700 mt-0.5">{tenant.aadhaar_number}</p></div>
          {tenant.emergency_contact && <div><span className="text-slate-400 text-xs font-semibold uppercase tracking-wide">Emergency</span><p className="font-medium text-slate-700 mt-0.5">{tenant.emergency_contact}</p></div>}
          {tenant.aadhaar_pdf_url && (
            <div className="w-full sm:w-auto sm:ml-auto">
              {tenant.aadhaar_pdf_url.startsWith('/api/') ? (
                <button onClick={downloadAadhaar} className="btn-ghost border border-slate-200 w-full sm:w-auto">Download Aadhaar PDF</button>
              ) : (
                <a href={apiAssetUrl(tenant.aadhaar_pdf_url)} target="_blank" rel="noreferrer"
                  className="btn-ghost border border-slate-200 w-full sm:w-auto">Open Aadhaar PDF</a>
              )}
            </div>
          )}
        </div>
      </div>
      {editing && <TenantEditor tenant={tenant} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); reload() }}/>}

      {/* ─── LEDGER SECTION ─── */}
      {paymentsError ? <div className="card p-4">
        <p role="alert" className="text-rose-700">{paymentsError}</p>
        <button className="btn-ghost" onClick={reload}>Retry payment history</button>
      </div> : payments && (
        <div className="card overflow-hidden">

          {/* Outstanding banner */}
          <div className={`px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-4 flex-wrap
            ${payments.outstanding_balance > 0 ? 'bg-rose-50' : 'bg-emerald-50'}`}>
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-1">
                Total remaining from generated bills
              </p>
              <p className={`text-lg font-bold ${payments.outstanding_balance > 0 ? 'text-rose-700' : 'text-emerald-700'}`}>
                {payments.ledger_summary}
              </p>
            </div>
            <div className="flex gap-3 text-xs text-slate-500 flex-wrap">
              <div className="text-center"><p className="font-bold text-base text-money text-slate-700">{payments.months_active}</p><p>months active</p></div>
              <div className="w-px bg-slate-200"/>
              <div className="text-center"><p className="font-bold text-base text-money text-slate-700">₹{fmt(payments.monthly_rent)}</p><p>monthly rent</p></div>
              <div className="w-px bg-slate-200"/>
              <div className="text-center"><p className="font-bold text-base text-money text-slate-700">₹{fmt(payments.cumulative_rent_due)}</p><p>rent bills generated</p></div>
            </div>
          </div>

          {/* 3 KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-slate-100 border-b border-slate-100">
            {[
              { label: 'Money received', val: `₹${fmt(payments.total_paid)}`, color: 'text-emerald-600', bg: '' },
              { label: 'Bills generated', val: `₹${fmt(payments.total_due)}`, color: 'text-slate-800', bg: '' },
              { label: 'Still remaining', val: `₹${fmt(payments.outstanding_balance)}`, color: 'text-rose-600', bg: '' },
            ].map(k => (
              <div key={k.label} className={`text-center py-4 ${k.bg}`}>
                <p className="text-xs text-slate-400 font-semibold uppercase tracking-wide mb-1">{k.label}</p>
                <p className={`text-xl font-bold text-money ${k.color}`}>{k.val}</p>
              </div>
            ))}
          </div>

          {/* Tabs */}
          <div className="flex overflow-x-auto border-b border-slate-100 px-4 sm:px-5 pt-1 gap-0">
            {[['ledger','Monthly Breakdown'],['txlog','Transaction Log']].map(([k,l]) => (
              <button key={k} onClick={() => setTab(k)}
                className={`flex items-center gap-1.5 px-3 py-2.5 text-xs font-bold uppercase tracking-wide border-b-2 transition-colors ${
                  tab === k ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-400 hover:text-slate-600'
                }`}>
                {k === 'ledger' ? <CreditCard size={12}/> : <Clock size={12}/>} {l}
                {k === 'txlog' && payments.transactions?.length > 0 &&
                  <span className="ml-1 bg-blue-100 text-blue-600 text-[10px] font-bold px-1.5 py-0.5 rounded-full">{payments.transactions.length}</span>}
              </button>
            ))}
          </div>

          {/* ── Monthly breakdown ── */}
          {tab === 'ledger' && (
            <>
              {payments.payments?.length === 0 ? (
                <p className="text-center text-slate-400 text-sm py-8">No bills generated yet.</p>
              ) : (
                <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Month</th>
                      <th className="text-right">Rent</th>
                      <th className="text-right">Elec</th>
                      <th className="text-right">Other</th>
                      <th className="text-right">Paid</th>
                      <th>Status</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {payments.payments.map(p => (
                      <tr key={p.payment_id}>
                        <td className="font-bold text-slate-800">{p.month_year}</td>
                        <td className="text-right text-money">₹{fmt(p.due_amount)}</td>
                        <td className="text-right text-money text-amber-600">
                          {p.electricity_amount > 0 ? `₹${fmt(p.electricity_amount)}` : <span className="text-slate-200">—</span>}
                        </td>
                        <td className="text-right text-money text-violet-600">
                          {p.additional_amount > 0 ? `₹${fmt(p.additional_amount)}` : <span className="text-slate-200">—</span>}
                        </td>
                        <td className="text-right text-money font-bold text-emerald-600">₹{fmt(p.amount_paid)}</td>
                        <td>
                          {p.balance === 0
                            ? <span className="badge-green"><CheckCircle2 size={11}/> Cleared</span>
                            : <span className="badge-red"><AlertCircle size={11}/> ₹{fmt(p.balance)} due</span>}
                        </td>
                        <td>
                          <button onClick={() => openInvoice(id, p.month_year).catch(error => toast.error(apiErrorMessage(error, 'Could not open invoice')))}
                            title="Open invoice" className="btn-icon text-blue-400 hover:text-blue-700">
                            <Receipt size={14}/>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              )}
            </>
          )}

          {/* ── Transaction log ── */}
          {tab === 'txlog' && (
            <>
              {payments.transactions?.length === 0 ? (
                <p className="text-center text-slate-400 text-sm py-8">No payment transactions recorded yet.</p>
              ) : (
                <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th className="text-right">Amount</th>
                      <th>Month</th>
                      <th>Date & Time</th>
                      <th>Reference / Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {payments.transactions.map(t => (
                      <tr key={t.txn_id}>
                        <td className="text-slate-300 font-mono text-xs">#{t.txn_id}</td>
                        <td className="text-right text-money font-bold text-emerald-600">₹{fmt(t.amount)}</td>
                        <td><span className="badge-blue text-[10px]">{t.month_year}</span></td>
                        <td className="text-slate-500 text-xs">
                          {t.paid_at ? new Date(t.paid_at).toLocaleString('en-IN', {
                            day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'
                          }) : '—'}
                        </td>
                        <td className="text-slate-400 text-xs">{t.transaction_id || t.note || <span className="text-slate-200">—</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
