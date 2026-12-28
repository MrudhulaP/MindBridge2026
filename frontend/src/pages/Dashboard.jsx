import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ClipboardList, MessageSquare, HeartHandshake, CalendarClock,
  ArrowRight, Calendar, CheckCircle2, Music2, Compass, Bot,
  BellRing, Sparkles, Clock, X
} from 'lucide-react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'
import { useApp } from '../context/AppContext'
import { api } from '../lib/api'
import SupportJourneyTimeline from '../components/SupportJourneyTimeline'

const quickActions = [
  { label: 'AI Chat',          to: '/chat',           icon: Bot,            color: 'bg-brand-600 hover:bg-brand-700 text-white' },
  { label: 'Start Check-in',   to: '/checkin',        icon: ClipboardList,  color: 'bg-teal-600 hover:bg-teal-700 text-white' },
  { label: 'Talk it Out',      to: '/express',        icon: MessageSquare,  color: 'bg-white hover:bg-calm-50 text-calm-800 border border-calm-200' },
  { label: 'MindBridge Vibes', to: '/vibes',          icon: Music2,         color: 'bg-white hover:bg-calm-50 text-calm-800 border border-calm-200' },
  { label: 'Campus Connect',   to: '/campus-connect', icon: Compass,        color: 'bg-white hover:bg-calm-50 text-calm-800 border border-calm-200' },
  { label: 'Appointments',     to: '/appointments',   icon: CalendarClock,  color: 'bg-white hover:bg-calm-50 text-calm-800 border border-calm-200' },
]

function getGreeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { state, showToast } = useApp()
  const [data, setData] = useState(null)
  const [journey, setJourney] = useState([])
  const [survey, setSurvey] = useState(null)
  const [pulseOpen, setPulseOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [pulseForm, setPulseForm] = useState({
    academic_pressure_rating: 3,
    campus_environment_rating: 4,
    support_availability_rating: 4,
    needs_academic_mentoring: false,
    interested_in_peer_support: false,
    participates_in_campus_activities: false,
    most_needed_resource: 'Academic mentoring',
    optional_feedback: '',
  })
  const [pulseSubmitting, setPulseSubmitting] = useState(false)

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [dash, jRes, sRes] = await Promise.all([
        api.getStudentDashboard(),
        api.getJourney().catch(() => ({ events: [] })),
        api.getActiveSurvey().catch(() => ({ survey: null })),
      ])
      setData(dash)
      setJourney(jRes.events || [])
      setSurvey(sRes.survey || null)
    } catch (err) {
      setError(err.message || 'Unable to load dashboard data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleFollowupAction = async (id, action) => {
    try {
      await api.actOnFollowUp(id, { action, snooze_days: 2 })
      showToast(action === 'complete' ? 'Follow-up marked complete.' : action === 'snooze' ? 'Reminder snoozed for 2 days.' : 'Reminder disabled.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Failed to update follow-up.', 'error')
    }
  }

  const submitPulse = async (e) => {
    e.preventDefault()
    if (!survey) return
    setPulseSubmitting(true)
    try {
      const res = await api.submitSurvey(survey.id, pulseForm)
      showToast(res.message || 'Anonymous pulse response submitted.', 'success')
      setPulseOpen(false)
    } catch (err) {
      showToast(err.message || 'Could not submit survey.', 'error')
    } finally {
      setPulseSubmitting(false)
    }
  }

  if (loading) {
    return (
      <div className="page-container space-y-6">
        <div className="h-10 w-64 bg-calm-200/70 rounded-xl animate-pulse" />
        <div className="h-28 bg-calm-200/70 rounded-2xl animate-pulse" />
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map(i => <div key={i} className="h-24 bg-calm-200/70 rounded-2xl animate-pulse" />)}
        </div>
      </div>
    )
  }

  const stats = data?.stats || {}
  const trendPoints = data?.trend_points || []
  const recentCheckins = data?.recent_checkins || []
  const recommended = data?.recommended_resources || []
  const upcomingAppts = data?.upcoming_appointments || []
  const followups = data?.pending_followups || []
  const campusEvents = data?.campus_events || []

  return (
    <div className="page-container fade-in">
      <div className="mb-7 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-calm-900 mb-1">
            {getGreeting()}, {state.session?.user?.name?.split(' ')[0] || 'Student'}
          </h1>
          <p className="text-calm-500 text-sm">
            {data?.profile?.department ? `${data.profile.department} · Semester ${data.profile.semester}` : "Here's your personal well-being overview."}
          </p>
        </div>
        {survey && (
          <button
            type="button"
            onClick={() => setPulseOpen(true)}
            className="btn-secondary text-sm self-start"
          >
            <Sparkles size={15} className="text-brand-600" /> Anonymous Well-being Pulse
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Today's check-in banner */}
      <div className="card p-5 mb-6 bg-gradient-to-r from-brand-50 to-teal-50 border-brand-100 flex flex-col sm:flex-row items-start sm:items-center gap-4">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <Calendar size={15} className="text-brand-500" />
            <span className="text-xs font-medium text-brand-700 uppercase tracking-wide">Daily Well-being</span>
          </div>
          <p className="font-semibold text-calm-900">
            {data?.today_checked_in
              ? `You checked in today (${data.latest_checkin?.mood_label || 'Recorded'}).`
              : 'How are you feeling today?'}
          </p>
          <p className="text-sm text-calm-500 mt-0.5">
            {data?.latest_checkin
              ? `Latest check-in on ${data.latest_checkin.checkin_date} · Support need: ${data.latest_checkin.support_level}`
              : 'Complete a 2-minute check-in to start tracking your well-being journey.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 shrink-0">
          <button onClick={() => navigate('/chat')} className="btn-secondary text-sm">
            <Bot size={15} /> Open AI Chat
          </button>
          <button onClick={() => navigate('/checkin')} className="btn-primary text-sm">
            {data?.today_checked_in ? 'New Check-in' : 'Start Check-in'} <ArrowRight size={15} />
          </button>
        </div>
      </div>

      {/* Pending follow-up reminders */}
      {followups.length > 0 && (
        <div className="card p-5 mb-6 border-teal-200 bg-teal-50/40">
          <div className="flex items-center gap-2 mb-3">
            <BellRing size={16} className="text-teal-700" />
            <h2 className="font-semibold text-calm-900 text-sm">Gentle Follow-up Reminders</h2>
          </div>
          <div className="space-y-2.5">
            {followups.map(f => (
              <div key={f.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white rounded-xl border border-teal-100 px-4 py-3">
                <div>
                  <p className="text-sm font-medium text-calm-900">{f.prompt_message}</p>
                  <p className="text-xs text-calm-500 mt-0.5">Due: {f.due_date} · {f.frequency}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button onClick={() => handleFollowupAction(f.id, 'complete')} className="btn-primary text-xs py-1.5 px-3">
                    Done
                  </button>
                  <button onClick={() => handleFollowupAction(f.id, 'snooze')} className="btn-secondary text-xs py-1.5 px-3">
                    <Clock size={12} /> Snooze 2d
                  </button>
                  <button onClick={() => handleFollowupAction(f.id, 'disable')} className="btn-ghost text-xs py-1.5 px-2.5">
                    Opt out
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Stats row */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
        {[
          { label: 'Total Check-ins', value: stats.total_checkins ?? 0, sub: 'recorded', color: 'text-brand-600' },
          { label: 'Current Level', value: stats.current_support_level || '—', sub: 'support need', color: 'text-amber-600' },
          { label: 'Latest Score', value: stats.latest_wellbeing != null ? `${stats.latest_wellbeing}/5` : '—', sub: 'well-being', color: 'text-teal-600' },
          { label: 'Active Goals', value: stats.active_goals ?? 0, sub: 'personal goals', color: 'text-purple-600' },
        ].map(s => (
          <div key={s.label} className="card p-4 text-center">
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            <p className="text-xs text-calm-600 font-medium mt-0.5">{s.label}</p>
            <p className="text-xs text-calm-400">{s.sub}</p>
          </div>
        ))}
      </div>

      {/* Connected Support Journey Strip */}
      <div className="card p-5 mb-6">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="font-semibold text-calm-900">Your Support Journey</h3>
            <p className="text-xs text-calm-400">Identify → Understand → Recommend → Connect → Support → Follow Up → Track Progress</p>
          </div>
          <button onClick={() => navigate('/progress')} className="text-xs font-semibold text-brand-700 hover:text-brand-800">
            Full Timeline →
          </button>
        </div>
        <SupportJourneyTimeline events={journey} compact />
      </div>

      <div className="grid lg:grid-cols-3 gap-6 mb-6">
        {/* Progress chart */}
        <div className="card p-5 lg:col-span-2">
          <h3 className="font-semibold text-calm-900 mb-1">Recent Well-being Trend</h3>
          <p className="text-xs text-calm-400 mb-4">Your self-reported well-being and stress over recent check-ins</p>
          {trendPoints.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={trendPoints}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis domain={[1, 5]} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ border: '1px solid #e2e8f0', borderRadius: '10px', fontSize: '12px' }} />
                <Line type="monotone" dataKey="wellbeing" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4, fill: '#6366f1' }} name="Well-being" />
                <Line type="monotone" dataKey="stress" stroke="#f59e0b" strokeWidth={2} dot={{ r: 3, fill: '#f59e0b' }} strokeDasharray="4 4" name="Stress" />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex flex-col items-center justify-center text-center bg-calm-50 rounded-xl">
              <p className="text-sm text-calm-500 mb-2">Complete your first check-in to see your trend chart.</p>
              <button onClick={() => navigate('/checkin')} className="btn-primary text-xs py-2 px-4">Start Check-in</button>
            </div>
          )}
        </div>

        {/* Recent check-ins */}
        <div className="card p-5">
          <h3 className="font-semibold text-calm-900 mb-4">Recent Check-ins</h3>
          {recentCheckins.length === 0 ? (
            <p className="text-sm text-calm-500 py-6 text-center">No check-ins yet.</p>
          ) : (
            <div className="space-y-3">
              {recentCheckins.map(c => (
                <div key={c.id} className="flex items-start gap-3 pb-3 border-b border-calm-100 last:border-0 last:pb-0">
                  <CheckCircle2 size={16} className="text-brand-500 mt-0.5 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-calm-900 truncate">{c.mood_label}</p>
                    <p className="text-xs text-calm-400">{c.checkin_date} · {c.well_being_score}/5</p>
                  </div>
                  <span className={`badge text-xs ${
                    c.support_level === 'High' ? 'bg-rose-50 text-rose-700' :
                    c.support_level === 'Moderate' ? 'bg-amber-50 text-amber-700' :
                    'bg-teal-50 text-teal-700'
                  }`}>{c.support_level}</span>
                </div>
              ))}
            </div>
          )}
          <button onClick={() => navigate('/progress')} className="btn-ghost text-sm w-full mt-3 justify-center">
            Mood Calendar & History <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* Recommended support & Upcoming appointments */}
      <div className="grid lg:grid-cols-3 gap-6 mb-6">
        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-semibold text-calm-900">Recommended Support</h3>
              <p className="text-xs text-calm-400 mt-0.5">Matched to your latest check-ins & reflections</p>
            </div>
            <button onClick={() => navigate('/support')} className="text-sm text-brand-600 hover:text-brand-700 font-medium">
              View All
            </button>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            {recommended.map(r => (
              <button
                key={r.id || r.title}
                onClick={() => navigate(`/support?category=${r.category || 'self-help'}`)}
                className="p-4 bg-calm-50 rounded-xl hover:bg-brand-50/60 border border-calm-100 text-left transition-colors"
              >
                <span className="badge bg-white text-brand-700 border border-brand-100 capitalize mb-2">{r.category}</span>
                <p className="font-medium text-calm-900 text-sm">{r.title}</p>
                <p className="text-xs text-calm-500 mt-1 line-clamp-2">{r.reason}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-calm-900">Upcoming Appointments</h3>
            <button onClick={() => navigate('/appointments')} className="text-xs text-brand-600 font-medium">Manage</button>
          </div>
          {upcomingAppts.length === 0 ? (
            <div className="text-center py-6">
              <p className="text-sm text-calm-500 mb-3">No upcoming sessions.</p>
              <button onClick={() => navigate('/appointments')} className="btn-secondary text-xs py-2 px-4">
                Request Appointment
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {upcomingAppts.map(a => (
                <div key={a.id} className="rounded-xl border border-calm-100 p-3 bg-calm-50/70">
                  <p className="text-sm font-medium text-calm-900">{a.counselor}</p>
                  <p className="text-xs text-calm-500 mt-0.5">{a.preferred_date} · {a.preferred_time} ({a.mode})</p>
                  <span className={`badge mt-2 ${a.status === 'CONFIRMED' ? 'bg-teal-50 text-teal-700' : 'bg-amber-50 text-amber-700'}`}>
                    {a.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Campus Connect Preview */}
      {campusEvents.length > 0 && (
        <div className="card p-5 mb-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-semibold text-calm-900">Campus Activities Matched to Your Interests</h3>
              <p className="text-xs text-calm-400">Uses only your selected interests & department — never your mental-health data.</p>
            </div>
            <button onClick={() => navigate('/campus-connect')} className="text-sm text-brand-600 font-medium">
              Explore Campus Connect
            </button>
          </div>
          <div className="grid sm:grid-cols-3 gap-4">
            {campusEvents.map(ev => (
              <div key={ev.id} onClick={() => navigate('/campus-connect')} className="p-4 rounded-xl border border-calm-200 hover:border-brand-200 cursor-pointer transition-colors">
                <span className="badge bg-brand-50 text-brand-700 mb-2">{ev.category}</span>
                <p className="font-semibold text-calm-900 text-sm">{ev.title}</p>
                <p className="text-xs text-calm-500 mt-1">{ev.event_date} · {ev.venue}</p>
                <p className="text-xs text-teal-700 mt-2">{ev.why_recommended}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Quick actions */}
      <div className="card p-5">
        <h3 className="font-semibold text-calm-900 mb-4">Quick Actions</h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {quickActions.map(a => (
            <button
              key={a.label}
              onClick={() => navigate(a.to)}
              className={`flex flex-col items-center gap-2 px-4 py-4 rounded-xl font-medium text-sm transition-all duration-200 ${a.color}`}
            >
              <a.icon size={20} />
              <span className="text-center leading-tight">{a.label}</span>
            </button>
          ))}
        </div>
      </div>

      <p className="text-xs text-calm-400 text-center mt-6">
        MindBridge provides support navigation and is not a diagnosis tool.
      </p>

      {/* Anonymous Well-being Pulse Modal */}
      {pulseOpen && survey && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="card w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto fade-in">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <span className="badge bg-teal-50 text-teal-700 mb-1">Strictly Anonymous</span>
                <h2 className="text-lg font-bold text-calm-900">{survey.title}</h2>
                <p className="text-xs text-calm-500 mt-1">{survey.privacy_notice}</p>
              </div>
              <button onClick={() => setPulseOpen(false)} className="text-calm-400 hover:text-calm-700">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={submitPulse} className="space-y-4">
              {[
                ['academic_pressure_rating', 'Academic pressure this term (1=Low, 5=Very high)'],
                ['campus_environment_rating', 'Campus environment & belonging (1=Low, 5=Great)'],
                ['support_availability_rating', 'Awareness of campus support options (1=Low, 5=Clear)'],
              ].map(([key, label]) => (
                <label key={key} className="block text-sm font-medium text-calm-700">
                  {label}: <strong className="text-brand-700">{pulseForm[key]}/5</strong>
                  <input
                    type="range"
                    min={1}
                    max={5}
                    value={pulseForm[key]}
                    onChange={e => setPulseForm(p => ({ ...p, [key]: Number(e.target.value) }))}
                    className="w-full mt-1.5 accent-brand-600"
                  />
                </label>
              ))}
              <div className="space-y-2 text-sm text-calm-700">
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={pulseForm.needs_academic_mentoring} onChange={e => setPulseForm(p => ({ ...p, needs_academic_mentoring: e.target.checked }))} />
                  I would benefit from academic mentoring
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={pulseForm.interested_in_peer_support} onChange={e => setPulseForm(p => ({ ...p, interested_in_peer_support: e.target.checked }))} />
                  I am interested in peer-support circles
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={pulseForm.participates_in_campus_activities} onChange={e => setPulseForm(p => ({ ...p, participates_in_campus_activities: e.target.checked }))} />
                  I participate in campus clubs or events
                </label>
              </div>
              <label className="block text-sm font-medium text-calm-700">
                Most needed campus resource
                <select className="input-field mt-1" value={pulseForm.most_needed_resource} onChange={e => setPulseForm(p => ({ ...p, most_needed_resource: e.target.value }))}>
                  <option>Academic mentoring</option>
                  <option>Stress & exam workshops</option>
                  <option>Peer support circles</option>
                  <option>Counselling availability</option>
                  <option>Campus clubs & social spaces</option>
                </select>
              </label>
              <label className="block text-sm font-medium text-calm-700">
                Optional anonymous feedback (do not include personal identifiers)
                <textarea className="input-field mt-1 min-h-20" maxLength={1000} value={pulseForm.optional_feedback} onChange={e => setPulseForm(p => ({ ...p, optional_feedback: e.target.value }))} />
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setPulseOpen(false)} className="btn-secondary text-sm">Cancel</button>
                <button type="submit" disabled={pulseSubmitting} className="btn-primary text-sm">
                  {pulseSubmitting ? 'Submitting…' : 'Submit Anonymously'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
