import { useState } from 'react'
import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Compass, CalendarPlus, Users, Ticket, Megaphone,
  History, UserCog, Menu, X, Activity, LogOut
} from 'lucide-react'
import { useApp } from '../context/AppContext'
import NotificationBell from './NotificationBell'

const coordinatorNav = [
  { to: '/coordinator', icon: LayoutDashboard, label: 'Dashboard', end: true },
  { to: '/coordinator/club', icon: Compass, label: 'Club Profile' },
  { to: '/coordinator/events', icon: CalendarPlus, label: 'Manage Events' },
  { to: '/coordinator/members', icon: Users, label: 'Club Members' },
  { to: '/coordinator/registrations', icon: Ticket, label: 'Event Registrations' },
  { to: '/coordinator/announcements', icon: Megaphone, label: 'Announcements' },
  { to: '/coordinator/history', icon: History, label: 'Participation History' },
  { to: '/coordinator/profile', icon: UserCog, label: 'Coordinator Profile' },
]

export default function CoordinatorLayout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { state, signOut } = useApp()
  const navigate = useNavigate()

  const handleSignOut = () => {
    signOut()
    navigate('/login?portal=coordinator', { replace: true })
  }

  const NavItem = ({ item }) => (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={() => setMobileOpen(false)}
      className={({ isActive }) =>
        `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
          isActive
            ? 'bg-brand-50 text-brand-700 shadow-sm'
            : 'text-calm-600 hover:text-calm-900 hover:bg-calm-100'
        }`
      }
    >
      <item.icon size={17} />
      <span>{item.label}</span>
    </NavLink>
  )

  const Sidebar = ({ mobile = false }) => (
    <div className={`${mobile ? 'w-full' : 'w-64'} flex flex-col h-full`}>
      <div className="flex items-center gap-2.5 px-4 py-5 border-b border-calm-100">
        <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
          <Activity size={16} className="text-white" />
        </div>
        <div>
          <span className="font-semibold text-calm-900 text-base tracking-tight block leading-tight">MindBridge</span>
          <span className="text-[11px] font-medium text-brand-700">Club Coordinator</span>
        </div>
        {mobile && (
          <button onClick={() => setMobileOpen(false)} className="ml-auto text-calm-500 hover:text-calm-900">
            <X size={20} />
          </button>
        )}
      </div>

      <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
        <p className="text-xs font-semibold text-calm-400 uppercase tracking-wider px-3 mb-2">Campus Clubs &amp; Events</p>
        {coordinatorNav.map(item => <NavItem key={item.to} item={item} />)}
      </nav>

      <div className="px-3 py-4 border-t border-calm-100">
        <div className="flex items-center gap-3 px-3 py-2.5">
          <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 font-semibold text-xs shrink-0">
            {state.session?.user?.name?.slice(0, 1)?.toUpperCase() || 'C'}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-calm-900 truncate">{state.session?.user?.name || 'Coordinator'}</p>
            <p className="text-xs text-calm-500 truncate">{state.session?.user?.profile?.club_name || state.session?.user?.email}</p>
          </div>
          <button onClick={handleSignOut} title="Sign out" className="text-calm-400 hover:text-calm-700 p-1">
            <LogOut size={15} />
          </button>
        </div>
        <p className="text-[10px] text-calm-400 px-3 pt-2 leading-relaxed">
          Campus life only. Student well-being &amp; clinical records are strictly isolated.
        </p>
      </div>
    </div>
  )

  return (
    <div className="flex h-screen bg-calm-50 overflow-hidden">
      <aside className="hidden lg:flex flex-col bg-white border-r border-calm-200 shrink-0 w-64">
        <Sidebar />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/30" onClick={() => setMobileOpen(false)} />
          <aside className="absolute left-0 top-0 bottom-0 w-72 bg-white shadow-xl z-50 flex flex-col">
            <Sidebar mobile />
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <header className="flex items-center justify-between gap-3 px-4 sm:px-6 py-3 bg-white border-b border-calm-200">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileOpen(true)} className="lg:hidden text-calm-600 hover:text-calm-900 p-1">
              <Menu size={20} />
            </button>
            <div className="flex lg:hidden items-center gap-2">
              <div className="w-7 h-7 bg-brand-600 rounded-lg flex items-center justify-center">
                <Activity size={14} className="text-white" />
              </div>
              <span className="font-semibold text-calm-900">Coordinator</span>
            </div>
            <p className="hidden lg:block text-xs text-calm-500">
              Club Management, Event Publishing, Memberships &amp; Announcements
            </p>
          </div>
          <div className="flex items-center gap-3">
            <NotificationBell />
          </div>
        </header>

        <main className="flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
