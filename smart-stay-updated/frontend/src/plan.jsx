import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Crown, Lock } from 'lucide-react'
import api from './api/axios'

const PlanContext = createContext({ plan: null, reload: () => {} })

export function PlanProvider({ children }) {
  const [plan, setPlan] = useState(null)
  const reload = useCallback(() => api.get('/subscription/').then(r => setPlan(r.data)).catch(() => {}), [])
  useEffect(() => { reload() }, [reload])
  return <PlanContext.Provider value={{ plan, reload }}>{children}</PlanContext.Provider>
}

export const usePlan = () => useContext(PlanContext)

/** Which plan first unlocks a feature (from the server's plan list). */
export function planFor(plan, feature) {
  return plan?.plans?.find(p => p.features.includes(feature))
}

export function hasFeature(plan, feature) {
  return !feature || !plan || plan.features.includes(feature)
}

export function FeatureGate({ feature, children }) {
  const { plan } = usePlan()
  if (hasFeature(plan, feature)) return children
  const needed = planFor(plan, feature)
  return (
    <div className="page-shell">
      <div className="card mx-auto max-w-lg p-8 text-center">
        <div className="mx-auto grid size-14 place-items-center rounded-2xl bg-indigo-50 text-indigo-600"><Lock size={26}/></div>
        <h1 className="mt-4 text-xl font-black tracking-tight text-slate-950">Available on {needed?.name || 'a paid'} plan</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">
          You are on the <strong>{plan.plan_name}</strong> plan. Upgrade to collect rent online, track every tenant
          payment with its transaction ID and date, and send receipts.
        </p>
        <Link to="/plans" className="btn-primary mt-6 w-full"><Crown size={16}/> See plans{needed ? ` · from ₹${needed.price_monthly}/month` : ''}</Link>
      </div>
    </div>
  )
}
