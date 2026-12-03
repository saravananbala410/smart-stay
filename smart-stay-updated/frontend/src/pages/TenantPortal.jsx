import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { CheckCircle2, TriangleAlert } from 'lucide-react'
import api from '../api/axios'
import { apiErrorMessage } from '../api/errors'

/** Tenant's permanent link: always opens what they owe right now. No login needed. */
export default function TenantPortal() {
  const { token } = useParams()
  const navigate = useNavigate()
  const [state, setState] = useState({ loading: true })

  useEffect(() => {
    api.get(`/payments/tenant-portal/${token}`).then(({ data }) => {
      if (data.public_token) navigate(`/pay/${data.public_token}`, { replace: true })
      else setState({ paid: data })
    }).catch(err => setState({ error: apiErrorMessage(err, 'This payment link is not available.') }))
  }, [token, navigate])

  return (
    <div className="grid min-h-screen place-items-center bg-[#f5f7fc] p-5">
      {state.loading && <p className="text-sm font-semibold text-slate-500">Opening your bill…</p>}
      {state.paid && (
        <div className="card max-w-md p-7 text-center">
          <CheckCircle2 size={50} className="mx-auto text-emerald-600"/>
          <h1 className="mt-3 text-lg font-black">All paid, {state.paid.tenant_name}!</h1>
          <p className="mt-1 text-sm text-slate-500">Nothing is due right now. Open this same link again next month to pay.</p>
        </div>
      )}
      {state.error && (
        <div className="card max-w-md p-7 text-center">
          <TriangleAlert className="mx-auto text-rose-500"/>
          <p className="mt-3 text-sm leading-6 text-slate-600">{state.error}</p>
        </div>
      )}
    </div>
  )
}
