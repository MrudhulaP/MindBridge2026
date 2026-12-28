import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { Activity, CalendarCheck, LogOut, Shield, Menu, X } from 'lucide-react'
import { useApp } from '../context/AppContext'
import NotificationBell from './NotificationBell'

export default function AdminLayout() {
  const { state, signOut } = useApp()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleSignOut = () => {
    signOut()
    navigate('/admin/login', { replace: true })
  }

  const isSuper = Boolean(state.session?.user?.is_super_admin || state.session?.user?.role === 'super_admin')

  return (
    <div className="min-h-screen bg-calm-50">
      <header className="sticky top-0 z-30 bg-white border-b border-calm-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileOpen(!mobileOpen)} className="sm:hidden p-1.5 text-calm-600">
              {mobileOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
            <div className="w-9 h-9 bg-brand-600 rounded-xl flex items-center justify-center">
              <Activity size={17} className="text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <p className="font-semibold text-calm-900">MindBridge Admin</p>
                {isSuper && (
                  <span className="badge bg-purple-50 text-purple-700 text-[10px]">Super Admin</span>
                )}
              </div>
              <p className="text-xs text-calm-500 hidden sm:block">Institutional insights, approvals &amp; governance</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <NavLink to="/institution" className="hidden sm:flex items-center gap-2 text-sm text-calm-600 hover:text-brand-700 font-medium">
              <CalendarCheck size={16} /> Admin Console
            </NavLink>
            <span className="hidden md:flex items-center gap-1.5 text-xs text-calm-500 bg-calm-50 border border-calm-200 px-2.5 py-1.5 rounded-lg">
              <Shield size={13} className="text-brand-600" /> {state.session?.user?.email}
            </span>
            <NotificationBell />
            <button onClick={handleSignOut} className="btn-secondary text-sm py-2 px-3">
              <LogOut size={15} /> <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
        {mobileOpen && (
          <div className="sm:hidden border-t border-calm-100 px-4 py-3 bg-white flex items-center justify-between">
            <span className="text-xs text-calm-500">{state.session?.user?.email}</span>
            <NavLink to="/institution" onClick={() => setMobileOpen(false)} className="text-xs font-semibold text-brand-700">
              Admin Console
            </NavLink>
          </div>
        )}
      </header>
      <main className="max-w-7xl mx-auto">
        <Outlet />
      </main>
    </div>
  )
}
