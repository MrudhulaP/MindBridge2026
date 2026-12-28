import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, CheckCheck, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'

export default function NotificationBell() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const containerRef = useRef(null)

  const loadNotifications = async () => {
    setLoading(true)
    try {
      const data = await api.getNotifications(false)
      setNotifications(data.notifications || [])
      setUnreadCount(data.unread_count || 0)
    } catch {
      // Fail silently on background bell poll
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadNotifications()
    const timer = setInterval(loadNotifications, 45000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  const handleOpen = () => {
    const next = !open
    setOpen(next)
    if (next) loadNotifications()
  }

  const handleMarkRead = async (item) => {
    if (!item.is_read) {
      try {
        await api.markNotificationRead(item.id)
        setNotifications(prev => prev.map(n => n.id === item.id ? { ...n, is_read: true } : n))
        setUnreadCount(c => Math.max(0, c - 1))
      } catch {
        // ignore
      }
    }
    if (item.link) {
      setOpen(false)
      navigate(item.link)
    }
  }

  const handleMarkAll = async () => {
    try {
      await api.markAllNotificationsRead()
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
      setUnreadCount(0)
    } catch {
      // ignore
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={handleOpen}
        aria-label="Notifications"
        className="relative p-2 rounded-xl border border-calm-200 bg-white text-calm-600 hover:text-calm-900 hover:bg-calm-50 transition-colors"
      >
        <Bell size={18} />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-brand-600 text-white text-[10px] font-bold flex items-center justify-center">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-2xl border border-calm-200 shadow-xl z-50 overflow-hidden fade-in">
          <div className="flex items-center justify-between px-4 py-3 border-b border-calm-100 bg-calm-50/70">
            <div>
              <p className="text-sm font-semibold text-calm-900">Notifications</p>
              <p className="text-[11px] text-calm-500">{unreadCount} unread</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={loadNotifications}
                className="p-1.5 rounded-lg text-calm-500 hover:bg-calm-100"
                title="Refresh notifications"
              >
                <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
              </button>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAll}
                  className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:text-brand-800 px-2 py-1 rounded-lg hover:bg-brand-50"
                >
                  <CheckCheck size={13} /> Mark all read
                </button>
              )}
            </div>
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-calm-100">
            {notifications.length === 0 ? (
              <div className="py-10 px-4 text-center">
                <Bell size={22} className="mx-auto text-calm-300 mb-2" />
                <p className="text-sm text-calm-500">No notifications yet.</p>
              </div>
            ) : (
              notifications.map(item => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleMarkRead(item)}
                  className={`w-full text-left px-4 py-3 hover:bg-calm-50 transition-colors ${!item.is_read ? 'bg-brand-50/40' : ''}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className={`text-sm ${!item.is_read ? 'font-semibold text-calm-900' : 'font-medium text-calm-700'}`}>
                      {item.title}
                    </p>
                    {!item.is_read && <span className="w-2 h-2 rounded-full bg-brand-600 mt-1.5 shrink-0" />}
                  </div>
                  <p className="text-xs text-calm-600 mt-0.5 line-clamp-2">{item.message}</p>
                  <p className="text-[11px] text-calm-400 mt-1">
                    {new Date(item.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
                  </p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}
