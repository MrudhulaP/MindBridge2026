import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend,
  LineChart, Line, XAxis, YAxis, CartesianGrid
} from 'recharts'
import {
  Users, ClipboardList, HeartHandshake, TrendingUp, Shield, RefreshCw,
  Download, FileText, AlertTriangle, Plus,
  Trash2, Edit3, UserPlus, KeyRound, Settings, ShieldAlert, Search,
  Sparkles, Copy
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'

const COLORS = ['#6366f1', '#f59e0b', '#14b8a6', '#8b5cf6', '#ec4899', '#0ea5e9', '#10b981', '#64748b']

const TABS = [
  { id: 'overview', label: 'Overview & Insights' },
  { id: 'users', label: 'Users & Approvals' },
  { id: 'clubs', label: 'Clubs & Events' },
  { id: 'appointments', label: 'Appointment Queue' },
  { id: 'resources', label: 'Support Resources' },
  { id: 'governance', label: 'Settings, Moderation & Audit' },
]

const RESOURCE_CATEGORIES = ['self-help', 'peer', 'academic', 'professional', 'campus', 'emergency']

export default function Institution() {
  const { state, showToast } = useApp()
  const isSuperAdmin = Boolean(state.session?.user?.is_super_admin || state.session?.user?.role === 'super_admin')

  const [tab, setTab] = useState('overview')
  const [timeFilter, setTimeFilter] = useState('all')
  const [concernFilter, setConcernFilter] = useState('all')
  const [apptFilter, setApptFilter] = useState('pending')
  const [userSearch, setUserSearch] = useState('')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [dashData, setDashData] = useState(null)
  const [students, setStudents] = useState([])
  const [counsellors, setCounsellors] = useState([])
  const [coordinators, setCoordinators] = useState([])
  const [clubs, setClubs] = useState([])
  const [events, setEvents] = useState([])
  const [appointments, setAppointments] = useState([])
  const [resources, setResources] = useState([])
  const [settingsList, setSettingsList] = useState([])
  const [settingsMap, setSettingsMap] = useState({})
  const [auditLogs, setAuditLogs] = useState([])
  const [modQueue, setModQueue] = useState({ pending_memberships: [], open_reports: [] })

  const [invitations, setInvitations] = useState([])
  const [adminUsers, setAdminUsers] = useState([])
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState('admin')
  const [latestInviteToken, setLatestInviteToken] = useState('')

  const [newUserForm, setNewUserForm] = useState({
    name: '',
    email: '',
    password: '',
    role: 'student',
    department: 'Computer Science',
    usn: '',
    designation: 'Student Counsellor',
    club_name: '',
    club_category: 'Wellness and peer support',
  })

  const [editingResourceId, setEditingResourceId] = useState(null)
  const [resForm, setResForm] = useState({
    title: '',
    category: 'self-help',
    concern_tags: 'Academic pressure, Stress',
    resource_type: 'Guide',
    duration: '5 min',
    description: '',
    steps_text: 'Step 1\nStep 2',
    external_url: '',
    is_active: true,
  })

  const loadInsights = useCallback(async () => {
    try {
      const res = await api.getAdminDashboard(timeFilter, concernFilter)
      setDashData(res)
    } catch (err) {
      setError(err.message || 'Unable to load institutional insights.')
    }
  }, [timeFilter, concernFilter])

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [
        dRes, stuRes, cRes, coRes, clubRes, evRes,
        apptRes, resRes, setRes, logRes, modRes,
      ] = await Promise.all([
        api.getAdminDashboard(timeFilter, concernFilter),
        api.getAdminStudents(),
        api.getAdminCounsellors(),
        api.getAdminCoordinators(),
        api.adminGetClubs(),
        api.adminGetEvents(),
        api.getAppointments(apptFilter),
        api.adminGetResources(),
        api.adminGetSettings(),
        api.adminGetAuditLogs(),
        api.getPeerModerationQueue().catch(() => ({ pending_memberships: [], open_reports: [] })),
      ])
      setDashData(dRes)
      setStudents(stuRes.students || [])
      setCounsellors(cRes.counsellors || [])
      setCoordinators(coRes.coordinators || [])
      setClubs(clubRes.clubs || [])
      setEvents(evRes.events || [])
      setAppointments(apptRes.appointments || [])
      setResources(resRes.resources || [])
      const sRows = setRes.settings || []
      setSettingsList(sRows)
      setSettingsMap(Object.fromEntries(sRows.map(r => [r.key, r.value])))
      setAuditLogs(logRes.logs || [])
      setModQueue(modRes)

      if (isSuperAdmin) {
        const invRes = await api.adminListInvitations().catch(() => ({ invitations: [], admin_users: [] }))
        setInvitations(invRes.invitations || [])
        setAdminUsers(invRes.admin_users || [])
      }
    } catch (err) {
      setError(err.message || 'Unable to load administrator data.')
    } finally {
      setLoading(false)
    }
  }, [timeFilter, concernFilter, apptFilter, isSuperAdmin])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  useEffect(() => {
    loadInsights()
  }, [loadInsights])

  const insights = dashData?.insights

  const handleUserStatus = async (userId, status) => {
    try {
      await api.adminSetUserStatus(userId, status)
      showToast(`User status updated to ${status}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Status update failed.', 'error')
    }
  }

  const handleApproveCounsellor = async (id, approved) => {
    try {
      await api.adminApproveCounsellor(id, approved)
      showToast(approved ? 'Counsellor approved and activated.' : 'Counsellor registration rejected.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Action failed.', 'error')
    }
  }

  const handleApproveCoordinator = async (id, approved) => {
    try {
      await api.adminApproveCoordinator(id, approved)
      showToast(approved ? 'Coordinator and club approved.' : 'Coordinator registration rejected.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Action failed.', 'error')
    }
  }

  const handleApproveClub = async (id, approved) => {
    try {
      await api.adminApproveClub(id, approved)
      showToast(approved ? 'Club approved for students.' : 'Club rejected.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Club action failed.', 'error')
    }
  }

  const handleModerateEvent = async (id, status) => {
    try {
      await api.adminModerateEvent(id, status)
      showToast(`Event marked ${status}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Event update failed.', 'error')
    }
  }

  const handleCreateUser = async (e) => {
    e.preventDefault()
    try {
      await api.adminCreateUser({
        ...newUserForm,
        usn: newUserForm.usn || null,
      })
      showToast(`${newUserForm.role} account created and activated.`, 'success')
      setNewUserForm(p => ({ ...p, name: '', email: '', password: '', usn: '', club_name: '' }))
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not create user.', 'error')
    }
  }

  const handleCreateInvite = async (e) => {
    e.preventDefault()
    try {
      const res = await api.adminCreateInvitation({ email: inviteEmail, role: inviteRole, expires_hours: 48 })
      setLatestInviteToken(res.invite_token)
      setInviteEmail('')
      showToast('Admin invitation generated.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not generate invite.', 'error')
    }
  }

  const handleAssignRole = async (userId, role) => {
    try {
      await api.adminAssignRole(userId, role)
      showToast(`Role updated to ${role}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Role update failed.', 'error')
    }
  }

  const handleUpdateAppt = async (apptId, patch) => {
    try {
      await api.adminUpdateAppointment(apptId, patch)
      showToast('Appointment queue updated.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Appointment update failed.', 'error')
    }
  }

  const handleSaveResource = async (e) => {
    e.preventDefault()
    const payload = {
      title: resForm.title.trim(),
      category: resForm.category,
      concern_tags: resForm.concern_tags.split(',').map(s => s.trim()).filter(Boolean),
      resource_type: resForm.resource_type.trim() || 'Guide',
      duration: resForm.duration.trim() || '5 min',
      description: resForm.description.trim(),
      steps: resForm.steps_text.split('\n').map(s => s.trim()).filter(Boolean),
      external_url: resForm.external_url.trim(),
      is_active: resForm.is_active,
    }
    try {
      if (editingResourceId) {
        await api.adminUpdateResource(editingResourceId, payload)
        showToast('Support resource updated.', 'success')
        setEditingResourceId(null)
      } else {
        await api.adminCreateResource(payload)
        showToast('Support resource created.', 'success')
      }
      setResForm({
        title: '',
        category: 'self-help',
        concern_tags: 'Academic pressure, Stress',
        resource_type: 'Guide',
        duration: '5 min',
        description: '',
        steps_text: 'Step 1\nStep 2',
        external_url: '',
        is_active: true,
      })
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save support resource.', 'error')
    }
  }

  const handleDeleteResource = async (id) => {
    if (!window.confirm('Delete this support resource?')) return
    try {
      await api.adminDeleteResource(id)
      showToast('Resource deleted.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Delete failed.', 'error')
    }
  }

  const handleSaveSettings = async (e) => {
    e.preventDefault()
    try {
      await api.adminUpdateSettings(settingsMap)
      showToast('Platform settings saved.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save settings.', 'error')
    }
  }

  const moderatePeer = async (action, targetId) => {
    try {
      await api.moderatePeerGroup(action, targetId)
      showToast('Moderation action applied.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Moderation failed.', 'error')
    }
  }

  const filteredStudents = useMemo(() => {
    const q = userSearch.trim().toLowerCase()
    if (!q) return students
    return students.filter(s => s.name.toLowerCase().includes(q) || s.email.toLowerCase().includes(q) || (s.usn || '').toLowerCase().includes(q))
  }, [students, userSearch])

  const pendingApprovalsTotal =
    (dashData?.pending_counsellor_approvals || 0) +
    (dashData?.pending_coordinator_approvals || 0) +
    (dashData?.pending_club_approvals || 0)

  if (loading && !insights) {
    return (
      <div className="page-container space-y-5">
        <div className="h-10 w-80 bg-calm-200/70 rounded-xl animate-pulse" />
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map(i => <div key={i} className="h-24 bg-calm-200/70 rounded-2xl animate-pulse" />)}
        </div>
      </div>
    )
  }

  const surveySummary = insights?.anonymous_survey_summary || {}

  return (
    <div className="page-container max-w-7xl mx-auto fade-in space-y-6">
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 bg-green-50 border border-green-200 text-green-800 text-xs font-medium px-3 py-1.5 rounded-full mb-3">
            <Shield size={12} /> Aggregated &amp; anonymized insights · private reflections &amp; clinical notes never exposed
          </div>
          <h1 className="section-title mb-1">Institutional Well-being &amp; Operations Console</h1>
          <p className="text-calm-500 text-sm">
            Monitor campus trends with small-group privacy suppression, approve staff &amp; clubs, and manage support operations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 shrink-0">
          <button
            onClick={() => api.downloadAdminCsvReport(timeFilter, concernFilter)}
            className="btn-secondary text-xs py-2 px-3"
          >
            <Download size={14} /> Export CSV
          </button>
          <button
            onClick={() => api.downloadAdminPdfReport(timeFilter, concernFilter)}
            className="btn-secondary text-xs py-2 px-3"
          >
            <FileText size={14} /> Export PDF
          </button>
          <button onClick={loadAll} disabled={loading} className="btn-primary text-xs py-2 px-3">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
          {error}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-calm-200 pb-3">
        {TABS.map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-all flex items-center gap-2 ${
              tab === t.id ? 'bg-brand-600 text-white shadow-sm' : 'bg-white border border-calm-200 text-calm-600 hover:bg-calm-50'
            }`}
          >
            <span>{t.label}</span>
            {t.id === 'users' && pendingApprovalsTotal > 0 && (
              <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold ${tab === t.id ? 'bg-white text-brand-700' : 'bg-amber-100 text-amber-800'}`}>
                {pendingApprovalsTotal}
              </span>
            )}
          </button>
        ))}
      </div>

      {tab === 'overview' && insights && (
        <div className="space-y-6">
          <div className="card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <label className="text-xs font-semibold text-calm-600">
                Time Window
                <select
                  className="input-field py-2 text-xs ml-2 w-44 inline-block"
                  value={timeFilter}
                  onChange={e => setTimeFilter(e.target.value)}
                >
                  <option value="all">All Weeks</option>
                  <option value="last_4_weeks">Last 4 Weeks</option>
                  {(insights.available_weeks || []).map(wk => (
                    <option key={wk} value={wk}>{wk}</option>
                  ))}
                </select>
              </label>

              <label className="text-xs font-semibold text-calm-600">
                Concern Area
                <select
                  className="input-field py-2 text-xs ml-2 w-52 inline-block"
                  value={concernFilter}
                  onChange={e => setConcernFilter(e.target.value)}
                >
                  <option value="all">All Concerns</option>
                  {(insights.available_concerns || []).filter(c => c !== 'all').map(c => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="badge bg-brand-50 text-brand-700">
                Sample size: {insights.sample_size?.checkins ?? 0} check-ins
              </span>
              <span className="badge bg-teal-50 text-teal-700">
                {insights.sample_size?.unique_students ?? 0} unique students
              </span>
              <span className="badge bg-calm-100 text-calm-600">
                Privacy threshold k={insights.min_group_size}
              </span>
            </div>
          </div>

          {insights.low_sample_warning && (
            <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-4 flex items-start gap-3 text-xs text-amber-900">
              <AlertTriangle size={18} className="text-amber-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Low Sample Size Indicator</p>
                <p className="mt-0.5">{insights.low_sample_message}</p>
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: 'Filtered Check-ins', value: insights.total_checkins ?? 0, sub: `${insights.active_users ?? 0} unique students`, icon: ClipboardList, color: 'text-brand-600' },
              { label: 'Avg Well-being / Pressure', value: insights.avg_wellbeing != null ? `${insights.avg_wellbeing} / 5` : '—', sub: `Pressure: ${insights.avg_academic_pressure ?? '—'}/5`, icon: TrendingUp, color: 'text-amber-600' },
              { label: 'Support Navigation Rate', value: `${insights.support_navigation_rate ?? 0}%`, sub: `Top theme: ${insights.common_concern}`, icon: HeartHandshake, color: 'text-teal-600' },
              { label: 'Campus & Counselling', value: `${insights.appointments_pending ?? 0} pending`, sub: `${insights.active_counsellors ?? 0} counsellors · ${insights.approved_clubs ?? 0} clubs`, icon: Users, color: 'text-purple-600' },
            ].map(s => (
              <div key={s.label} className="card p-5">
                <s.icon size={18} className={`${s.color} mb-2`} />
                <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
                <p className="text-xs font-medium text-calm-700 mt-0.5">{s.label}</p>
                <p className="text-[11px] text-calm-400 mt-0.5">{s.sub}</p>
              </div>
            ))}
          </div>

          <section className="card p-6 space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles size={18} className="text-brand-600" />
              <div>
                <h2 className="font-semibold text-calm-900">Recommended Staff Actions</h2>
                <p className="text-xs text-calm-500">Generated dynamically from the current filtered institutional metrics.</p>
              </div>
            </div>
            <div className="grid md:grid-cols-2 gap-3">
              {(insights.recommended_actions || []).map(act => (
                <div
                  key={act.id}
                  className={`rounded-xl border p-4 flex flex-col justify-between gap-3 ${
                    act.severity === 'warning' ? 'bg-amber-50/50 border-amber-200' :
                    act.severity === 'action' ? 'bg-brand-50/50 border-brand-200' :
                    act.severity === 'ok' ? 'bg-teal-50/40 border-teal-200' :
                    'bg-calm-50 border-calm-200'
                  }`}
                >
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{act.title}</p>
                    <p className="text-xs text-calm-600 mt-1 leading-relaxed">{act.description}</p>
                  </div>
                  <div className="flex justify-end">
                    <button
                      onClick={() => act.action_tab === 'overview' ? api.downloadAdminCsvReport(timeFilter, concernFilter) : setTab(act.action_tab)}
                      className="btn-secondary text-xs py-1.5 px-3"
                    >
                      {act.action_label} →
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-6">
              <h3 className="font-semibold text-calm-900 mb-1">Weekly Well-being &amp; Academic Pressure</h3>
              <p className="text-xs text-calm-400 mb-4">Aggregated across filtered check-ins (scale 1–5)</p>
              {(insights.weekly_wellbeing || []).length === 0 ? (
                <div className="h-48 flex items-center justify-center bg-calm-50 rounded-xl text-sm text-calm-500">
                  No weekly check-in data in this filter selection.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={insights.weekly_wellbeing}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="week" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <YAxis domain={[1, 5]} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ border: '1px solid #e2e8f0', borderRadius: '10px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Line type="monotone" dataKey="score" name="Avg Well-being" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} />
                    <Line type="monotone" dataKey="academic_pressure" name="Academic Pressure" stroke="#f59e0b" strokeWidth={2} strokeDasharray="4 4" dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>

            <div className="card p-6">
              <h3 className="font-semibold text-calm-900 mb-1">Concern Category Distribution</h3>
              <p className="text-xs text-calm-400 mb-4">Aggregated NLP reflection themes ({insights.sample_size?.reflections_analyzed ?? 0} analyzed)</p>
              {(insights.concern_distribution || []).length === 0 ? (
                <div className="h-48 flex items-center justify-center bg-calm-50 rounded-xl text-sm text-calm-500">
                  No reflection themes recorded for this filter yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={220}>
                  <PieChart>
                    <Pie
                      data={insights.concern_distribution}
                      dataKey="percentage"
                      nameKey="concern"
                      cx="50%"
                      cy="50%"
                      outerRadius={75}
                      innerRadius={40}
                      paddingAngle={3}
                    >
                      {insights.concern_distribution.map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val, name) => [`${val}%`, name]} contentStyle={{ border: '1px solid #e2e8f0', borderRadius: '10px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <section className="card p-6 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-calm-900">Anonymous Well-being Pulse</h3>
                  <p className="text-xs text-calm-400">Unlinked optional student survey (minimum {surveySummary.min_group_size || 5} responses)</p>
                </div>
                <span className="badge bg-calm-100 text-calm-700">{surveySummary.response_count ?? 0} responses</span>
              </div>
              {surveySummary.suppressed ? (
                <div className="rounded-xl bg-calm-50 border border-calm-200 p-4 text-xs text-calm-600">
                  {surveySummary.message}
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-calm-50 p-3">
                    <p className="text-calm-500">Avg Academic Pressure</p>
                    <p className="text-lg font-bold text-amber-600">{surveySummary.avg_academic_pressure}/5</p>
                  </div>
                  <div className="rounded-xl bg-calm-50 p-3">
                    <p className="text-calm-500">Campus Environment</p>
                    <p className="text-lg font-bold text-teal-600">{surveySummary.avg_campus_environment}/5</p>
                  </div>
                  <div className="rounded-xl bg-calm-50 p-3">
                    <p className="text-calm-500">Needs Academic Mentoring</p>
                    <p className="text-lg font-bold text-brand-600">{surveySummary.pct_needing_academic_mentoring}%</p>
                  </div>
                  <div className="rounded-xl bg-calm-50 p-3">
                    <p className="text-calm-500">Peer Support Interest</p>
                    <p className="text-lg font-bold text-purple-600">{surveySummary.pct_interested_peer_support}%</p>
                  </div>
                </div>
              )}
            </section>

            <section className="card p-6 space-y-3">
              <h3 className="font-semibold text-calm-900">Department Breakdown (Small-Group Suppressed)</h3>
              <p className="text-xs text-calm-400">Groups smaller than {insights.min_group_size} students are suppressed to preserve anonymity.</p>
              <div className="space-y-2">
                {(insights.department_breakdown || []).map(d => (
                  <div key={d.department} className="flex items-center justify-between rounded-xl border border-calm-100 bg-calm-50 px-3.5 py-2.5 text-sm">
                    <span className="font-medium text-calm-800">{d.department}</span>
                    <span className="text-xs font-semibold text-calm-600">{d.students}</span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}

      {tab === 'users' && (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-2 gap-6">
            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Counsellor Registrations &amp; Directory</h2>
              {counsellors.length === 0 ? (
                <p className="text-sm text-calm-500">No counsellors registered.</p>
              ) : counsellors.map(c => (
                <div key={c.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{c.name} <span className="text-xs font-normal text-calm-500">· {c.email}</span></p>
                    <p className="text-xs text-calm-500">{c.designation} · {c.department}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`badge capitalize ${c.status === 'active' ? 'bg-teal-50 text-teal-700' : c.status === 'pending' ? 'bg-amber-50 text-amber-700' : 'bg-red-50 text-red-700'}`}>
                      {c.status}
                    </span>
                    {c.status === 'pending' ? (
                      <>
                        <button onClick={() => handleApproveCounsellor(c.id, true)} className="btn-primary text-xs py-1 px-2.5">Approve</button>
                        <button onClick={() => handleApproveCounsellor(c.id, false)} className="btn-secondary text-xs py-1 px-2.5">Reject</button>
                      </>
                    ) : (
                      <button
                        onClick={() => handleUserStatus(c.id, c.status === 'active' ? 'suspended' : 'active')}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        {c.status === 'active' ? 'Suspend' : 'Activate'}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </section>

            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Club Coordinator Registrations &amp; Directory</h2>
              {coordinators.length === 0 ? (
                <p className="text-sm text-calm-500">No club coordinators registered.</p>
              ) : coordinators.map(co => (
                <div key={co.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{co.name} <span className="text-xs font-normal text-calm-500">· {co.email}</span></p>
                    <p className="text-xs text-calm-500">{co.club_name} ({co.club_category})</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`badge capitalize ${co.status === 'active' ? 'bg-teal-50 text-teal-700' : co.status === 'pending' ? 'bg-amber-50 text-amber-700' : 'bg-red-50 text-red-700'}`}>
                      {co.status}
                    </span>
                    {co.status === 'pending' ? (
                      <>
                        <button onClick={() => handleApproveCoordinator(co.id, true)} className="btn-primary text-xs py-1 px-2.5">Approve</button>
                        <button onClick={() => handleApproveCoordinator(co.id, false)} className="btn-secondary text-xs py-1 px-2.5">Reject</button>
                      </>
                    ) : (
                      <button
                        onClick={() => handleUserStatus(co.id, co.status === 'active' ? 'suspended' : 'active')}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        {co.status === 'active' ? 'Suspend' : 'Activate'}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </section>
          </div>

          <div className="grid lg:grid-cols-12 gap-6 items-start">
            <section className="lg:col-span-7 card p-6 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <h2 className="font-semibold text-calm-900">Student Directory ({students.length})</h2>
                <div className="relative w-full sm:w-64">
                  <Search size={14} className="absolute left-3 top-3 text-calm-400" />
                  <input className="input-field pl-8 py-2 text-xs" placeholder="Search name, email, USN..." value={userSearch} onChange={e => setUserSearch(e.target.value)} />
                </div>
              </div>
              <div className="space-y-2.5 max-h-96 overflow-y-auto">
                {filteredStudents.map(s => (
                  <div key={s.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-sm text-calm-900">{s.name} <span className="text-xs font-normal text-calm-500">· {s.usn}</span></p>
                      <p className="text-xs text-calm-500">{s.email} · {s.department} (Yr {s.year_of_study})</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className={`badge capitalize ${s.status === 'active' ? 'bg-teal-50 text-teal-700' : 'bg-red-50 text-red-700'}`}>{s.status}</span>
                      <button
                        onClick={() => handleUserStatus(s.id, s.status === 'active' ? 'suspended' : 'active')}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        {s.status === 'active' ? 'Deactivate' : 'Activate'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <form onSubmit={handleCreateUser} className="lg:col-span-5 card p-6 space-y-3">
              <div className="flex items-center gap-2">
                <UserPlus size={17} className="text-brand-600" />
                <h2 className="font-semibold text-calm-900">Create Institutional Account</h2>
              </div>
              <select className="input-field py-2 text-sm" value={newUserForm.role} onChange={e => setNewUserForm(p => ({ ...p, role: e.target.value }))}>
                <option value="student">Student</option>
                <option value="counsellor">Counsellor</option>
                <option value="coordinator">Club Coordinator</option>
              </select>
              <input className="input-field py-2 text-sm" required placeholder="Full name" value={newUserForm.name} onChange={e => setNewUserForm(p => ({ ...p, name: e.target.value }))} />
              <input type="email" className="input-field py-2 text-sm" required placeholder="Institutional email" value={newUserForm.email} onChange={e => setNewUserForm(p => ({ ...p, email: e.target.value }))} />
              <input type="password" minLength={8} className="input-field py-2 text-sm" required placeholder="Temporary password (min 8 chars)" value={newUserForm.password} onChange={e => setNewUserForm(p => ({ ...p, password: e.target.value }))} />
              <input className="input-field py-2 text-sm" placeholder="Department" value={newUserForm.department} onChange={e => setNewUserForm(p => ({ ...p, department: e.target.value }))} />
              {newUserForm.role === 'student' && (
                <input className="input-field py-2 text-sm" placeholder="USN / Student ID (optional)" value={newUserForm.usn} onChange={e => setNewUserForm(p => ({ ...p, usn: e.target.value }))} />
              )}
              {newUserForm.role === 'counsellor' && (
                <input className="input-field py-2 text-sm" placeholder="Designation" value={newUserForm.designation} onChange={e => setNewUserForm(p => ({ ...p, designation: e.target.value }))} />
              )}
              {newUserForm.role === 'coordinator' && (
                <input className="input-field py-2 text-sm" required placeholder="Club name" value={newUserForm.club_name} onChange={e => setNewUserForm(p => ({ ...p, club_name: e.target.value }))} />
              )}
              <button type="submit" className="btn-primary text-xs w-full justify-center">Create &amp; Activate Account</button>
            </form>
          </div>

          {isSuperAdmin && (
            <section className="card p-6 space-y-4 border-purple-200 bg-purple-50/20">
              <div className="flex items-center gap-2">
                <KeyRound size={18} className="text-purple-700" />
                <div>
                  <h2 className="font-semibold text-calm-900">Super Admin Controls: Invitations &amp; Role Governance</h2>
                  <p className="text-xs text-calm-500">Admins cannot self-register publicly. Generate time-limited one-time invitation tokens here.</p>
                </div>
              </div>
              <div className="grid lg:grid-cols-2 gap-6 items-start">
                <div className="space-y-3">
                  <form onSubmit={handleCreateInvite} className="flex flex-wrap gap-2">
                    <input type="email" required className="input-field py-2 text-xs flex-1 min-w-48" placeholder="Invitee email address" value={inviteEmail} onChange={e => setInviteEmail(e.target.value)} />
                    <select className="input-field py-2 text-xs w-36" value={inviteRole} onChange={e => setInviteRole(e.target.value)}>
                      <option value="admin">Admin</option>
                      <option value="super_admin">Super Admin</option>
                    </select>
                    <button type="submit" className="btn-primary text-xs py-2 px-4">Send Invite</button>
                  </form>
                  {latestInviteToken && (
                    <div className="rounded-xl border border-purple-200 bg-white p-3 text-xs space-y-1">
                      <p className="font-semibold text-purple-900">One-Time Invitation Token (share securely):</p>
                      <div className="flex items-center gap-2">
                        <code className="font-mono bg-calm-100 px-2 py-1 rounded flex-1 truncate">{latestInviteToken}</code>
                        <button
                          type="button"
                          onClick={() => { navigator.clipboard?.writeText(latestInviteToken); showToast('Token copied.', 'success') }}
                          className="btn-secondary text-[11px] py-1 px-2"
                        >
                          <Copy size={12} /> Copy
                        </button>
                      </div>
                    </div>
                  )}
                  <div className="space-y-2">
                    {invitations.map(inv => (
                      <div key={inv.id} className="rounded-lg border border-calm-200 bg-white px-3 py-2 flex items-center justify-between text-xs">
                        <span>{inv.email} ({inv.role})</span>
                        <span className="badge bg-calm-100 text-calm-700">{inv.accepted_at ? 'Accepted' : 'Pending'}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="space-y-2">
                  <p className="text-xs font-semibold text-calm-700">Active Admin Accounts &amp; Role Assignment</p>
                  {adminUsers.map(au => (
                    <div key={au.id} className="rounded-xl border border-calm-200 bg-white p-3 flex items-center justify-between gap-2 text-xs">
                      <div>
                        <p className="font-semibold text-calm-900">{au.name}</p>
                        <p className="text-calm-500">{au.email}</p>
                      </div>
                      <select
                        className="input-field py-1 text-xs w-32"
                        value={au.role}
                        onChange={e => handleAssignRole(au.id, e.target.value)}
                      >
                        <option value="admin">admin</option>
                        <option value="super_admin">super_admin</option>
                      </select>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          )}
        </div>
      )}

      {tab === 'clubs' && (
        <div className="grid lg:grid-cols-2 gap-6 items-start">
          <section className="card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">Student Clubs &amp; Creation Requests</h2>
            {clubs.map(c => (
              <div key={c.id} className="rounded-xl border border-calm-200 p-4 space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{c.name}</p>
                    <p className="text-xs text-calm-500">{c.category} · {c.department} · Coordinator: {c.coordinator_name}</p>
                  </div>
                  <span className={`badge capitalize ${c.status === 'approved' ? 'bg-teal-50 text-teal-700' : c.status === 'pending' ? 'bg-amber-50 text-amber-700' : 'bg-red-50 text-red-700'}`}>
                    {c.status}
                  </span>
                </div>
                <p className="text-xs text-calm-600">{c.description}</p>
                <div className="flex gap-2 pt-1">
                  {c.status !== 'approved' && (
                    <button onClick={() => handleApproveClub(c.id, true)} className="btn-primary text-xs py-1 px-3">Approve Club</button>
                  )}
                  {c.status !== 'rejected' && (
                    <button onClick={() => handleApproveClub(c.id, false)} className="btn-secondary text-xs py-1 px-3">Reject / Suspend</button>
                  )}
                </div>
              </div>
            ))}
          </section>

          <section className="card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">Institutional Events Monitor</h2>
            {events.length === 0 ? (
              <p className="text-sm text-calm-500">No campus events created yet.</p>
            ) : events.map(ev => (
              <div key={ev.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <p className="font-semibold text-sm text-calm-900">{ev.title}</p>
                  <p className="text-xs text-calm-500">{ev.club_name} · {ev.event_date} · {ev.venue} (cap {ev.capacity})</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className={`badge capitalize ${ev.status === 'published' ? 'bg-teal-50 text-teal-700' : 'bg-calm-200 text-calm-700'}`}>{ev.status}</span>
                  <select
                    className="input-field py-1 text-xs w-28"
                    value={ev.status}
                    onChange={e => handleModerateEvent(ev.id, e.target.value)}
                  >
                    <option value="published">published</option>
                    <option value="hidden">hidden</option>
                    <option value="cancelled">cancelled</option>
                  </select>
                </div>
              </div>
            ))}
          </section>
        </div>
      )}

      {tab === 'appointments' && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="font-semibold text-calm-900">Institutional Appointment Queue</h2>
              <p className="text-xs text-calm-500">Assign counsellors and coordinate appointment statuses. Confidential session notes remain hidden.</p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                ['pending', 'Pending'],
                ['scheduled', 'Scheduled'],
                ['completed', 'Completed'],
                ['cancelled', 'Cancelled'],
                ['all', 'All'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setApptFilter(key)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${apptFilter === key ? 'bg-brand-600 text-white' : 'bg-calm-100 text-calm-600'}`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {appointments.length === 0 ? (
            <p className="text-sm text-calm-500 py-8 text-center">No appointments match this filter.</p>
          ) : (
            <div className="space-y-3">
              {appointments.map(a => (
                <article key={a.id} className="rounded-xl border border-calm-200 p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-semibold text-sm text-calm-900">{a.student_name}</p>
                      <span className="text-xs text-calm-500">({a.student_email})</span>
                      <span className={`badge ${
                        a.status === 'CONFIRMED' ? 'bg-teal-50 text-teal-700' :
                        a.status === 'COMPLETED' ? 'bg-green-50 text-green-700' :
                        a.status === 'CANCELLED' ? 'bg-calm-200 text-calm-600' :
                        'bg-amber-50 text-amber-700'
                      }`}>{a.status}</span>
                    </div>
                    <p className="text-xs text-calm-600 mt-1">
                      Counsellor: <strong>{a.counselor}</strong> · {a.preferred_date} ({a.preferred_time}) · {a.mode}
                    </p>
                    {a.reason && <p className="text-xs text-calm-500 mt-0.5">Topic: {a.reason}</p>}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      className="input-field py-1.5 text-xs w-44"
                      value={a.counsellor_id || ''}
                      onChange={e => e.target.value && handleUpdateAppt(a.id, { counsellor_id: e.target.value })}
                    >
                      <option value="">Assign counsellor…</option>
                      {counsellors.filter(c => c.status === 'active').map(c => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                      ))}
                    </select>
                    <select
                      className="input-field py-1.5 text-xs w-40"
                      value={a.status}
                      onChange={e => handleUpdateAppt(a.id, { status: e.target.value })}
                    >
                      <option value="REQUESTED">REQUESTED</option>
                      <option value="CONFIRMED">CONFIRMED</option>
                      <option value="RESCHEDULE_REQUESTED">RESCHEDULE_REQUESTED</option>
                      <option value="COMPLETED">COMPLETED</option>
                      <option value="CANCELLED">CANCELLED</option>
                    </select>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'resources' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={handleSaveResource} className="lg:col-span-5 card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">{editingResourceId ? 'Edit Support Resource' : 'Add Support Resource'}</h2>
            <input className="input-field py-2 text-sm" required placeholder="Resource title" value={resForm.title} onChange={e => setResForm(p => ({ ...p, title: e.target.value }))} />
            <div className="grid grid-cols-2 gap-2.5">
              <select className="input-field py-2 text-xs" value={resForm.category} onChange={e => setResForm(p => ({ ...p, category: e.target.value }))}>
                {RESOURCE_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
              <input className="input-field py-2 text-xs" placeholder="Type (e.g. Guide, Workshop)" value={resForm.resource_type} onChange={e => setResForm(p => ({ ...p, resource_type: e.target.value }))} />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <input className="input-field py-2 text-xs" placeholder="Duration (e.g. 5 min)" value={resForm.duration} onChange={e => setResForm(p => ({ ...p, duration: e.target.value }))} />
              <label className="flex items-center gap-2 text-xs font-medium text-calm-700 px-2">
                <input type="checkbox" checked={resForm.is_active} onChange={e => setResForm(p => ({ ...p, is_active: e.target.checked }))} />
                Published to students
              </label>
            </div>
            <input className="input-field py-2 text-xs" placeholder="Concern tags (comma-separated)" value={resForm.concern_tags} onChange={e => setResForm(p => ({ ...p, concern_tags: e.target.value }))} />
            <textarea className="input-field min-h-20 text-sm" required placeholder="Description..." value={resForm.description} onChange={e => setResForm(p => ({ ...p, description: e.target.value }))} />
            <textarea className="input-field min-h-20 text-xs" placeholder="Action steps (one per line)" value={resForm.steps_text} onChange={e => setResForm(p => ({ ...p, steps_text: e.target.value }))} />
            <input className="input-field py-2 text-xs" placeholder="External URL (optional)" value={resForm.external_url} onChange={e => setResForm(p => ({ ...p, external_url: e.target.value }))} />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary text-xs flex-1 justify-center">
                <Plus size={14} /> {editingResourceId ? 'Save Resource' : 'Create Resource'}
              </button>
              {editingResourceId && (
                <button type="button" onClick={() => setEditingResourceId(null)} className="btn-secondary text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="lg:col-span-7 space-y-3">
            {resources.map(r => (
              <article key={r.id} className="card p-5 space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-sm text-calm-900">{r.title}</h3>
                      <span className="badge bg-brand-50 text-brand-700 capitalize">{r.category}</span>
                      <span className={`badge ${r.is_active ? 'bg-teal-50 text-teal-700' : 'bg-calm-200 text-calm-600'}`}>
                        {r.is_active ? 'Active' : 'Hidden'}
                      </span>
                    </div>
                    <p className="text-xs text-calm-500 mt-0.5">{r.resource_type} · {r.duration}</p>
                  </div>
                  <div className="flex gap-1">
                    <button
                      onClick={() => {
                        setEditingResourceId(r.id)
                        setResForm({
                          title: r.title,
                          category: r.category,
                          concern_tags: (r.concern_tags || []).join(', '),
                          resource_type: r.resource_type,
                          duration: r.duration,
                          description: r.description,
                          steps_text: (r.steps || []).join('\n'),
                          external_url: r.external_url || '',
                          is_active: r.is_active,
                        })
                      }}
                      className="p-1.5 rounded-lg text-calm-500 hover:text-brand-700 hover:bg-calm-100"
                    >
                      <Edit3 size={14} />
                    </button>
                    <button onClick={() => handleDeleteResource(r.id)} className="p-1.5 rounded-lg text-calm-400 hover:text-red-600 hover:bg-red-50">
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
                <p className="text-xs text-calm-600">{r.description}</p>
              </article>
            ))}
          </div>
        </div>
      )}

      {tab === 'governance' && (
        <div className="grid lg:grid-cols-2 gap-6 items-start">
          <form onSubmit={handleSaveSettings} className="card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Settings size={18} className="text-brand-600" />
              <h2 className="font-semibold text-calm-900">Platform Governance &amp; Privacy Settings</h2>
            </div>
            <div className="space-y-3">
              {settingsList.map(s => (
                <label key={s.key} className="block text-xs font-medium text-calm-700">
                  <span className="font-semibold text-calm-900">{s.key}</span>
                  {s.description && <span className="block text-[11px] text-calm-400">{s.description}</span>}
                  <input
                    className="input-field mt-1 py-2 text-xs"
                    value={settingsMap[s.key] ?? ''}
                    onChange={e => setSettingsMap(p => ({ ...p, [s.key]: e.target.value }))}
                  />
                </label>
              ))}
            </div>
            <button type="submit" className="btn-primary text-xs">Save Settings</button>
          </form>

          <div className="space-y-6">
            <section className="card p-6 space-y-3">
              <div className="flex items-center gap-2">
                <ShieldAlert size={18} className="text-amber-600" />
                <h2 className="font-semibold text-calm-900">Peer-Support Circle Moderation Queue</h2>
              </div>
              {modQueue.pending_memberships?.length === 0 && modQueue.open_reports?.length === 0 ? (
                <p className="text-xs text-calm-500">No pending circle requests or open post reports.</p>
              ) : (
                <div className="space-y-2.5">
                  {modQueue.pending_memberships?.map(m => (
                    <div key={m.id} className="rounded-xl border border-calm-200 p-3 flex items-center justify-between gap-2 text-xs">
                      <span><strong>{m.student_name}</strong> → {m.group_name}</span>
                      <div className="flex gap-1.5">
                        <button onClick={() => moderatePeer('approve_member', m.id)} className="btn-primary text-[11px] py-1 px-2">Approve</button>
                        <button onClick={() => moderatePeer('reject_member', m.id)} className="btn-secondary text-[11px] py-1 px-2">Reject</button>
                      </div>
                    </div>
                  ))}
                  {modQueue.open_reports?.map(r => (
                    <div key={r.id} className="rounded-xl border border-red-200 bg-red-50/40 p-3 text-xs space-y-1.5">
                      <p className="font-semibold text-red-900">Report: {r.reason}</p>
                      <p className="text-calm-700">{r.post_content}</p>
                      <div className="flex gap-1.5">
                        <button onClick={() => moderatePeer('remove_post', r.post_id)} className="btn-primary bg-red-600 text-[11px] py-1 px-2">Remove Post</button>
                        <button onClick={() => moderatePeer('resolve_report', r.id)} className="btn-secondary text-[11px] py-1 px-2">Resolve</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Recent System Audit Logs</h2>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {auditLogs.map(log => (
                  <div key={log.id} className="rounded-lg border border-calm-100 bg-calm-50 px-3 py-2 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-semibold text-calm-900">{log.action}</span>
                      <span className="text-calm-500 ml-2">by {log.actor_role} ({log.target_type})</span>
                    </div>
                    <span className="text-[11px] text-calm-400">{new Date(log.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
  )
}
