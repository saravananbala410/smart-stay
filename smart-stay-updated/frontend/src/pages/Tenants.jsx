import { useEffect, useState } from 'react'
import { Plus, Search, Users, UserX, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { apiAssetUrl } from '../api/axios'
import { apiErrorMessage } from '../api/errors'
import { displayDate } from '../dates'
import TenantEditor from '../components/TenantEditor'

function Avatar({ name, photo }) {
  const [failed, setFailed] = useState(false)
  const classes = 'size-11 shrink-0 rounded-xl'
  return photo && !failed
    ? <img src={apiAssetUrl(photo)} alt="" className={`${classes} object-cover`} onError={() => setFailed(true)}/>
    : <span aria-hidden="true" className={`${classes} grid place-items-center bg-indigo-50 font-bold text-indigo-700`}>{name[0]?.toUpperCase()}</span>
}

export default function Tenants() {
  const [tenants, setTenants] = useState([])
  const [search, setSearch] = useState('')
  const [tab, setTab] = useState('Active')
  const [showAdd, setShowAdd] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    const timeout = setTimeout(() => {
      api.get('/tenants/', { params: { status: tab, search: search.trim() || undefined }, signal: controller.signal })
        .then(({ data }) => setTenants(data))
        .catch(err => {
          if (!controller.signal.aborted) setError(apiErrorMessage(err, 'Could not load tenants'))
        })
        .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    }, search ? 300 : 0)

    return () => { clearTimeout(timeout); controller.abort() }
  }, [tab, search, refresh])

  return (
    <div className="page-shell">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="page-title">Tenants</h1>
          <p className="page-subtitle">Manage resident records and room assignments.</p>
        </div>
        <button onClick={() => setShowAdd(true)} className="btn-primary"><Plus size={17}/> Add tenant</button>
      </header>

      <section className="card overflow-hidden" aria-label="Tenant directory">
        <div className="grid gap-3 border-b border-slate-200 p-3 sm:flex sm:items-center sm:justify-between sm:p-4">
          <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1" aria-label="Filter by status">
            {[['Active', Users], ['Vacated', UserX]].map(([status, Icon]) => (
              <button key={status} aria-pressed={tab === status} onClick={() => setTab(status)}
                className={`flex min-h-10 items-center justify-center gap-2 rounded-lg px-3 text-sm font-semibold ${tab === status ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
                <Icon size={15}/>{status}
              </button>
            ))}
          </div>
          <label className="relative w-full sm:max-w-xs">
            <span className="sr-only">Search tenants</span>
            <Search size={17} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"/>
            <input type="search" className="input tenant-search" placeholder="Search by name or phone" value={search} onChange={event => setSearch(event.target.value)}/>
          </label>
        </div>
        {loading ? <p role="status" className="p-8 text-center text-slate-600">Loading tenants…</p>
          : error ? (
            <div className="space-y-3 p-8 text-center">
              <p role="alert" className="text-rose-700">{error}</p>
              <button className="btn-ghost" onClick={() => setRefresh(value => value + 1)}>Try again</button>
            </div>
          ) : tenants.length === 0 ? (
            <div className="grid justify-items-center gap-3 p-8 text-center text-slate-600">
              <Users size={28} className="text-indigo-500" aria-hidden="true"/>
              <p>{search.trim() ? 'No tenants match your search.' : `No ${tab.toLowerCase()} tenants yet.`}</p>
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {tenants.map(tenant => (
                <li key={tenant.tenant_id}>
                  <Link to={`/tenants/${tenant.tenant_id}`} className="flex min-h-[72px] items-center gap-3 px-4 py-3 transition-colors hover:bg-indigo-50/60 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-indigo-500 sm:px-5">
                    <Avatar key={tenant.photo_url} name={tenant.name} photo={tenant.photo_url}/>
                    <div className="min-w-0 flex-1">
                      <p className="break-words font-semibold text-slate-900">{tenant.name}</p>
                      <p className="mt-0.5 text-sm text-slate-600">{tenant.phone}{tenant.room ? ` · Room ${tenant.room.room_number}` : ''}</p>
                      {tenant.vacated_date && <p className="text-sm text-slate-600">Vacated {displayDate(tenant.vacated_date)}</p>}
                    </div>
                    <ChevronRight size={17} className="shrink-0 text-slate-400" aria-hidden="true"/>
                  </Link>
                </li>
              ))}
            </ul>
          )}
      </section>

      {showAdd && <TenantEditor onClose={() => setShowAdd(false)} onSaved={() => {
        setShowAdd(false)
        setTab('Active')
        setSearch('')
        setRefresh(value => value + 1)
      }}/>}
    </div>
  )
}
