import { Outlet, NavLink, useNavigate, useLocation } from 'react-router-dom'
import { LayoutDashboard, BedDouble, Users, WalletCards, BarChart3, LogOut, Building2 } from 'lucide-react'
import { clearSession } from '../api/axios'

const NAV = [
  { to: '/', icon: LayoutDashboard, label: 'Home', title: 'Overview' },
  { to: '/rooms', icon: BedDouble, label: 'Rooms', title: 'Rooms' },
  { to: '/tenants', icon: Users, label: 'Tenants', title: 'Tenants' },
  { to: '/payments', icon: WalletCards, label: 'Payments', title: 'Payments' },
  { to: '/reports', icon: BarChart3, label: 'Reports', title: 'Reports' },
]

function BrandMark() {
  return (
    <div className="flex shrink-0 items-center gap-2.5">
      <span className="grid size-10 place-items-center rounded-xl bg-indigo-600 text-white"><Building2 size={21}/></span>
      <span className="hidden text-base font-bold tracking-tight min-[360px]:block">Smart Stay</span>
    </div>
  )
}

function SignOutButton({ compact = false }) {
  const navigate = useNavigate()
  return (
    <button type="button" aria-label="Sign out" title="Sign out"
      className={compact ? 'btn-icon shrink-0' : 'btn-ghost w-full justify-start text-slate-300 hover:bg-white/10 hover:text-white'}
      onClick={() => { clearSession(); navigate('/login', { replace: true }) }}>
      <LogOut size={19}/>{!compact && 'Sign out'}
    </button>
  )
}

function DesktopSidebar({ hostelName }) {
  return (
    <aside className="hidden w-56 shrink-0 flex-col overflow-y-auto bg-[#181c31] p-4 text-white md:flex lg:w-60">
      <div className="px-2 pb-8 pt-4"><BrandMark/></div>
      <p title={hostelName} className="mb-4 truncate rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-slate-200">{hostelName}</p>
      <nav className="flex-1 space-y-1" aria-label="Main navigation">
        {NAV.map(({ to, icon: Icon, title }) => (
          <NavLink key={to} to={to} end={to === '/'}
            className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition-colors ${
              isActive ? 'bg-indigo-500/25 text-indigo-100 ring-1 ring-inset ring-indigo-300/30' : 'text-slate-300 hover:bg-white/10 hover:text-white'
            }`}>
            <Icon size={19}/>{title}
          </NavLink>
        ))}
      </nav>
      <div className="mt-5 border-t border-white/10 pt-3"><SignOutButton/></div>
    </aside>
  )
}

function MobileNav() {
  return (
    <nav className="mobile-nav grid grid-cols-5 border-t border-slate-200 bg-white px-1 pt-1 md:hidden" aria-label="Mobile navigation">
      {NAV.map(({ to, icon: Icon, label }) => (
        <NavLink key={to} to={to} end={to === '/'}
          className={({ isActive }) => `flex min-h-12 flex-col items-center justify-center gap-1 rounded-xl px-0.5 text-[11px] font-semibold transition-colors ${
            isActive ? 'bg-indigo-50 text-indigo-700' : 'text-slate-600 hover:bg-slate-50'
          }`}>
          <Icon size={19}/>{label}
        </NavLink>
      ))}
    </nav>
  )
}

export default function Layout() {
  const location = useLocation()
  const hostelName = localStorage.getItem('hostel_name') || 'My Property'
  const section = NAV.find(({ to }) => to === '/' ? location.pathname === '/' : location.pathname.startsWith(to))
  return (
    <div className="app-layout flex overflow-hidden">
      <DesktopSidebar hostelName={hostelName}/>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-16 shrink-0 items-center gap-3 border-b border-slate-200 bg-white px-4 md:px-7 lg:px-9">
          <div className="md:hidden"><BrandMark/></div>
          <strong className="hidden text-sm font-semibold text-slate-800 md:block">{section?.title || 'Smart Stay'}</strong>
          <span className="ml-auto min-w-0 truncate text-sm text-slate-600" title={hostelName}>{hostelName}</span>
          <div className="md:hidden"><SignOutButton compact/></div>
        </header>
        <main key={location.pathname} className="min-w-0 flex-1 overflow-y-auto px-3.5 py-5 pb-20 sm:px-5 md:px-7 lg:px-9 lg:py-8">
          <Outlet/>
        </main>
        <MobileNav/>
      </div>
    </div>
  )
}
