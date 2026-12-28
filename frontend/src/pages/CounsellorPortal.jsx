import { useCallback, useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Users, CalendarClock, CalendarDays, BellRing, Lock, ClipboardCheck,
  ShieldAlert, UserCog, CheckCircle2, XCircle, Clock, Plus, Trash2,
  Edit3, Save, Search, Shield, AlertCircle, Send, RefreshCw, Sparkles
} from 'lucide-react'
import { api, resolveMediaUrl } from '../lib/api'
import { useApp } from '../context/AppContext'
import SupportJourneyTimeline from '../components/SupportJourneyTimeline'

const DAYS_OF_WEEK = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

function sectionFromPath(pathname) {
  const seg = pathname.replace(/^\/counsellor\/?/, '').split('/')[0]
  return seg || 'dashboard'
}

export default function CounsellorPortal() {
  const location = useLocation()
  const navigate = useNavigate()
  const { state, setSession, showToast } = useApp()
  const section = sectionFromPath(location.pathname)

  const [loading, setLoading] = useState(true)
  const [dashboard, setDashboard] = useState(null)
  const [students, setStudents] = useState([])
  const [selectedStudentId, setSelectedStudentId] = useState('')
  const [studentDetail, setStudentDetail] = useState(null)
  const [studentSearch, setStudentSearch] = useState('')

  const [appointments, setAppointments] = useState([])
  const [apptFilter, setApptFilter] = useState('all')
  const [actionAppt, setActionAppt] = useState(null)
  const [actionType, setActionType] = useState('confirm')
  const [actionMsg, setActionMsg] = useState('')
  const [suggestDate, setSuggestDate] = useState('')
  const [suggestTime, setSuggestTime] = useState('')
  const [actionPrivateNote, setActionPrivateNote] = useState('')

  const [newApptForm, setNewApptForm] = useState({
    student_id: '',
    preferred_date: new Date().toISOString().slice(0, 10),
    preferred_time: '10:00 AM',
    reason: 'Follow-up counselling session',
    mode: 'in-person',
    response_message: '',
  })

  const [availability, setAvailability] = useState([])
  const [editingSlotId, setEditingSlotId] = useState(null)
  const [slotForm, setSlotForm] = useState({
    day_of_week: 0,
    specific_date: '',
    start_time: '09:00',
    end_time: '12:00',
    is_blocked: false,
  })

  const [followups, setFollowups] = useState([])
  const [followupFilter, setFollowupFilter] = useState('all')
  const [fuForm, setFuForm] = useState({
    student_id: '',
    due_date: new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10),
    frequency: 'one_time',
    prompt_message: 'Checking in on how your week is going. Feel free to complete a quick check-in when ready.',
    counsellor_notes: '',
  })

  const [notes, setNotes] = useState([])
  const [noteFilterStudent, setNoteFilterStudent] = useState('')
  const [editingNoteId, setEditingNoteId] = useState(null)
  const [noteForm, setNoteForm] = useState({
    student_id: '',
    title: '',
    content: '',
    tags: '',
  })

  const [plans, setPlans] = useState([])
  const [editingPlanId, setEditingPlanId] = useState(null)
  const [planForm, setPlanForm] = useState({
    student_id: '',
    title: '',
    student_visible_summary: '',
    suggested_activities: '',
    goals_text: 'Break study blocks into 25-min sprints\nMaintain steady sleep schedule',
    academic_referrals: '',
    peer_recommendations: '',
    checkin_cadence: 'Weekly',
    outcome_notes: '',
    counsellor_private_notes: '',
    status: 'active',
  })

  const [journeyForm, setJourneyForm] = useState({ step_key: 'support', title: '', detail: '' })

  const [modQueue, setModQueue] = useState({ pending_memberships: [], open_reports: [] })
  const [peerGroups, setPeerGroups] = useState([])
  const [activeCircleId, setActiveCircleId] = useState('')
  const [circlePosts, setCirclePosts] = useState([])
  const [circleAnnouncement, setCircleAnnouncement] = useState('')

  const [profileForm, setProfileForm] = useState({
    name: state.session?.user?.name || '',
    designation: state.session?.user?.profile?.designation || '',
    department: state.session?.user?.profile?.department || '',
    areas_of_support: (state.session?.user?.profile?.areas_of_support || []).join(', '),
    availability_summary: state.session?.user?.profile?.availability_summary || '',
    contact_info: state.session?.user?.profile?.contact_info || '',
    profile_picture_url: state.session?.user?.profile?.profile_picture_url || '',
    bio: state.session?.user?.profile?.bio || '',
  })
  const [savingProfile, setSavingProfile] = useState(false)

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [dRes, sRes, aRes, avRes, fRes, nRes, pRes, mRes, pgRes, meRes] = await Promise.all([
        api.getCounsellorDashboard(),
        api.getCounsellorStudents(),
        api.getAppointments('all'),
        api.getCounsellorAvailability(),
        api.getCounsellorFollowUps(),
        api.getCounsellingNotes(),
        api.getCounsellorSupportPlans(),
        api.getPeerModerationQueue().catch(() => ({ pending_memberships: [], open_reports: [] })),
        api.getPeerGroups().catch(() => ({ groups: [] })),
        api.getMe().catch(() => null),
      ])
      setDashboard(dRes)
      const stuList = sRes.students || []
      setStudents(stuList)
      if (stuList.length > 0) {
        setSelectedStudentId(prev => prev || stuList[0].id)
        setNewApptForm(p => ({ ...p, student_id: p.student_id || stuList[0].id }))
        setFuForm(p => ({ ...p, student_id: p.student_id || stuList[0].id }))
        setNoteForm(p => ({ ...p, student_id: p.student_id || stuList[0].id }))
        setPlanForm(p => ({ ...p, student_id: p.student_id || stuList[0].id }))
      }
      setAppointments(aRes.appointments || [])
      setAvailability(avRes.availability || [])
      setFollowups(fRes.followups || [])
      setNotes(nRes.notes || [])
      setPlans(pRes.support_plans || [])
      setModQueue(mRes)
      const grps = pgRes.groups || []
      setPeerGroups(grps)
      if (grps.length > 0) setActiveCircleId(prev => prev || grps[0].id)
      if (meRes?.user) {
        const u = meRes.user
        setProfileForm({
          name: u.name || '',
          designation: u.profile?.designation || '',
          department: u.profile?.department || '',
          areas_of_support: (u.profile?.areas_of_support || []).join(', '),
          availability_summary: u.profile?.availability_summary || '',
          contact_info: u.profile?.contact_info || '',
          profile_picture_url: u.profile?.profile_picture_url || '',
          bio: u.profile?.bio || '',
        })
      }
    } catch (err) {
      showToast(err.message || 'Unable to load counsellor workspace.', 'error')
    } finally {
      setLoading(false)
    }
  }, [showToast])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const loadStudentCase = useCallback(async (sid) => {
    if (!sid) {
      setStudentDetail(null)
      return
    }
    try {
      const res = await api.getCounsellorStudentDetail(sid)
      setStudentDetail(res)
    } catch (err) {
      showToast(err.message || 'Unable to load student case.', 'error')
    }
  }, [showToast])

  useEffect(() => {
    if (section === 'students' && selectedStudentId) {
      loadStudentCase(selectedStudentId)
    }
  }, [section, selectedStudentId, loadStudentCase])

  useEffect(() => {
    if (section === 'circles' && activeCircleId) {
      api.getPeerGroupPosts(activeCircleId)
        .then(res => setCirclePosts(res.posts || []))
        .catch(() => setCirclePosts([]))
    }
  }, [section, activeCircleId])

  const filteredStudents = useMemo(() => {
    const q = studentSearch.trim().toLowerCase()
    if (!q) return students
    return students.filter(s =>
      s.name.toLowerCase().includes(q) ||
      s.email.toLowerCase().includes(q) ||
      (s.usn || '').toLowerCase().includes(q) ||
      (s.department || '').toLowerCase().includes(q)
    )
  }, [students, studentSearch])

  const filteredAppointments = useMemo(() => {
    if (apptFilter === 'all') return appointments
    if (apptFilter === 'pending') return appointments.filter(a => ['REQUESTED', 'RESCHEDULE_REQUESTED'].includes(a.status))
    if (apptFilter === 'scheduled') return appointments.filter(a => a.status === 'CONFIRMED')
    if (apptFilter === 'completed') return appointments.filter(a => a.status === 'COMPLETED')
    if (apptFilter === 'cancelled') return appointments.filter(a => a.status === 'CANCELLED')
    return appointments
  }, [appointments, apptFilter])

  const handleAppointmentAction = async (e) => {
    e.preventDefault()
    if (!actionAppt) return
    try {
      await api.counsellorUpdateAppointment(actionAppt.id, {
        action: actionType,
        response_message: actionMsg,
        suggested_date: actionType === 'suggest_slot' ? suggestDate : undefined,
        suggested_time: actionType === 'suggest_slot' ? suggestTime : undefined,
        private_notes: actionPrivateNote || undefined,
      })
      showToast('Appointment updated and synchronized with student.', 'success')
      setActionAppt(null)
      setActionMsg('')
      setSuggestDate('')
      setSuggestTime('')
      setActionPrivateNote('')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not update appointment.', 'error')
    }
  }

  const quickApptUpdate = async (appt, action) => {
    try {
      await api.counsellorUpdateAppointment(appt.id, { action, response_message: '' })
      showToast(`Appointment marked ${action === 'confirm' ? 'confirmed' : action === 'complete' ? 'completed' : 'cancelled'}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Update failed.', 'error')
    }
  }

  const scheduleNewAppointment = async (e) => {
    e.preventDefault()
    try {
      await api.counsellorScheduleAppointment(newApptForm)
      showToast('Session scheduled and student notified.', 'success')
      setNewApptForm(p => ({ ...p, response_message: '' }))
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not schedule appointment.', 'error')
    }
  }

  const saveSlot = async (e) => {
    e.preventDefault()
    try {
      const payload = {
        ...slotForm,
        day_of_week: Number(slotForm.day_of_week),
      }
      if (editingSlotId) {
        await api.updateCounsellorAvailability(editingSlotId, payload)
        showToast('Availability slot updated.', 'success')
        setEditingSlotId(null)
      } else {
        await api.addCounsellorAvailability(payload)
        showToast('Availability slot added.', 'success')
      }
      setSlotForm({ day_of_week: 0, specific_date: '', start_time: '09:00', end_time: '12:00', is_blocked: false })
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save availability.', 'error')
    }
  }

  const removeSlot = async (id) => {
    if (!window.confirm('Remove this availability entry?')) return
    try {
      await api.deleteCounsellorAvailability(id)
      showToast('Availability removed.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not delete slot.', 'error')
    }
  }

  const createFollowUp = async (e) => {
    e.preventDefault()
    try {
      await api.createCounsellorFollowUp(fuForm)
      showToast('Follow-up reminder created.', 'success')
      setFuForm(p => ({ ...p, counsellor_notes: '' }))
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not create follow-up.', 'error')
    }
  }

  const updateFollowUpStatus = async (id, status) => {
    try {
      await api.updateCounsellorFollowUp(id, { status })
      showToast(`Follow-up marked ${status}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Failed to update follow-up.', 'error')
    }
  }

  const saveNote = async (e) => {
    e.preventDefault()
    const payload = {
      student_id: noteForm.student_id,
      title: noteForm.title.trim() || 'Session note',
      content: noteForm.content.trim(),
      tags: noteForm.tags.split(',').map(s => s.trim()).filter(Boolean),
    }
    try {
      if (editingNoteId) {
        await api.updateCounsellingNote(editingNoteId, payload)
        showToast('Confidential note updated.', 'success')
        setEditingNoteId(null)
      } else {
        await api.createCounsellingNote(payload)
        showToast('Confidential note saved.', 'success')
      }
      setNoteForm(p => ({ ...p, title: '', content: '', tags: '' }))
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save note.', 'error')
    }
  }

  const deleteNote = async (id) => {
    if (!window.confirm('Delete this confidential note permanently?')) return
    try {
      await api.deleteCounsellingNote(id)
      showToast('Note deleted.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not delete note.', 'error')
    }
  }

  const saveSupportPlan = async (e) => {
    e.preventDefault()
    const goals = planForm.goals_text
      .split('\n')
      .map(line => line.trim())
      .filter(Boolean)
      .map(title => ({ title, status: 'in_progress' }))

    const payload = {
      student_id: planForm.student_id,
      title: planForm.title.trim(),
      student_visible_summary: planForm.student_visible_summary.trim(),
      suggested_activities: planForm.suggested_activities.split(',').map(s => s.trim()).filter(Boolean),
      goals,
      academic_referrals: planForm.academic_referrals.trim(),
      peer_recommendations: planForm.peer_recommendations.trim(),
      checkin_cadence: planForm.checkin_cadence,
      outcome_notes: planForm.outcome_notes.trim(),
      counsellor_private_notes: planForm.counsellor_private_notes.trim(),
      status: planForm.status,
    }
    try {
      if (editingPlanId) {
        await api.updateSupportPlan(editingPlanId, payload)
        showToast('Support plan updated and shared.', 'success')
        setEditingPlanId(null)
      } else {
        await api.createSupportPlan(payload)
        showToast('Personalized support plan shared with student.', 'success')
      }
      setPlanForm(p => ({
        ...p,
        title: '',
        student_visible_summary: '',
        suggested_activities: '',
        academic_referrals: '',
        peer_recommendations: '',
        outcome_notes: '',
        counsellor_private_notes: '',
        status: 'active',
      }))
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save support plan.', 'error')
    }
  }

  const addJourneyMilestone = async (e) => {
    e.preventDefault()
    if (!selectedStudentId || !journeyForm.title.trim()) return
    try {
      await api.counsellorAddJourney(selectedStudentId, journeyForm)
      showToast('Support journey updated.', 'success')
      setJourneyForm({ step_key: 'support', title: '', detail: '' })
      loadStudentCase(selectedStudentId)
    } catch (err) {
      showToast(err.message || 'Could not add journey milestone.', 'error')
    }
  }

  const moderateAction = async (action, targetId) => {
    try {
      await api.moderatePeerGroup(action, targetId)
      showToast('Moderation action completed.', 'success')
      loadAll()
      if (activeCircleId) {
        const res = await api.getPeerGroupPosts(activeCircleId)
        setCirclePosts(res.posts || [])
      }
    } catch (err) {
      showToast(err.message || 'Moderation failed.', 'error')
    }
  }

  const postModeratorNote = async (e) => {
    e.preventDefault()
    if (!activeCircleId || !circleAnnouncement.trim()) return
    try {
      await api.createPeerGroupPost(activeCircleId, {
        content: circleAnnouncement.trim(),
        is_announcement: true,
      })
      setCircleAnnouncement('')
      const res = await api.getPeerGroupPosts(activeCircleId)
      setCirclePosts(res.posts || [])
      showToast('Moderator note posted.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not post note.', 'error')
    }
  }

  const saveProfile = async (e) => {
    e.preventDefault()
    setSavingProfile(true)
    try {
      const res = await api.updateProfile({
        name: profileForm.name,
        designation: profileForm.designation,
        department: profileForm.department,
        areas_of_support: profileForm.areas_of_support.split(',').map(s => s.trim()).filter(Boolean),
        availability_summary: profileForm.availability_summary,
        contact_info: profileForm.contact_info,
        profile_picture_url: profileForm.profile_picture_url,
        bio: profileForm.bio,
      })
      setSession({ ...state.session, user: res.user })
      showToast('Counsellor profile updated.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not update profile.', 'error')
    } finally {
      setSavingProfile(false)
    }
  }

  const uploadPhoto = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const res = await api.uploadMedia(file)
      setProfileForm(p => ({ ...p, profile_picture_url: res.url }))
      showToast('Photo uploaded. Save profile to apply.', 'success')
    } catch (err) {
      showToast(err.message || 'Photo upload failed.', 'error')
    }
  }

  if (loading && !dashboard) {
    return (
      <div className="page-container space-y-5">
        <div className="h-10 w-72 bg-calm-200/70 rounded-xl animate-pulse" />
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map(i => <div key={i} className="h-24 bg-calm-200/70 rounded-2xl animate-pulse" />)}
        </div>
      </div>
    )
  }

  const stats = dashboard?.stats || {}

  return (
    <div className="page-container max-w-7xl mx-auto fade-in space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="section-title mb-1">
            {section === 'dashboard' && `Welcome, ${state.session?.user?.name || 'Counsellor'}`}
            {section === 'students' && 'Assigned Students & Support Cases'}
            {section === 'appointments' && 'Appointment Requests & Scheduling'}
            {section === 'availability' && 'Availability Calendar'}
            {section === 'followups' && 'Student Follow-up Management'}
            {section === 'notes' && 'Confidential Counselling Notes'}
            {section === 'plans' && 'Personalized Student Support Plans'}
            {section === 'circles' && 'Peer-Support Circle Moderation'}
            {section === 'profile' && 'Counsellor Profile & Credentials'}
          </h1>
          <p className="text-sm text-calm-500">
            Access is restricted to authorized student cases, consented check-ins, and your private clinical records.
          </p>
        </div>
        <button onClick={loadAll} className="btn-secondary text-sm self-start">
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {/* SECTION: DASHBOARD */}
      {section === 'dashboard' && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
            {[
              { label: 'Assigned Students', value: stats.assigned_students ?? 0, color: 'text-brand-600', icon: Users, to: '/counsellor/students' },
              { label: 'Pending Requests', value: stats.pending_requests ?? 0, color: 'text-amber-600', icon: CalendarClock, to: '/counsellor/appointments' },
              { label: 'Upcoming Sessions', value: stats.upcoming_sessions ?? 0, color: 'text-teal-600', icon: Clock, to: '/counsellor/appointments' },
              { label: 'Completed Sessions', value: stats.completed_sessions ?? 0, color: 'text-green-600', icon: CheckCircle2, to: '/counsellor/appointments' },
              { label: 'Follow-ups Due', value: stats.due_followups ?? 0, color: 'text-purple-600', icon: BellRing, to: '/counsellor/followups' },
            ].map(s => (
              <button
                key={s.label}
                onClick={() => navigate(s.to)}
                className="card p-4 text-left hover:shadow-md transition-shadow"
              >
                <s.icon size={18} className={`${s.color} mb-2`} />
                <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
                <p className="text-xs font-medium text-calm-600 mt-0.5">{s.label}</p>
              </button>
            ))}
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            {/* Pending Appointment Requests */}
            <section className="card p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-calm-900">Pending Appointment Requests</h2>
                <button onClick={() => navigate('/counsellor/appointments')} className="text-xs font-semibold text-teal-700">View all →</button>
              </div>
              {(dashboard?.pending_appointments || []).length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No pending appointment requests.</p>
              ) : (
                <div className="space-y-3">
                  {dashboard.pending_appointments.map(a => (
                    <div key={a.id} className="rounded-xl border border-calm-200 p-4 bg-calm-50/50 space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold text-sm text-calm-900">{a.student_name}</p>
                          <p className="text-xs text-calm-500">{a.preferred_date} · {a.preferred_time} ({a.mode})</p>
                          <p className="text-xs text-calm-700 mt-1">{a.reason}</p>
                        </div>
                        <span className="badge bg-amber-50 text-amber-700">{a.status}</span>
                      </div>
                      <div className="flex flex-wrap gap-2 pt-1">
                        <button onClick={() => quickApptUpdate(a, 'confirm')} className="btn-primary text-xs py-1.5 px-3">Accept</button>
                        <button onClick={() => { setActionAppt(a); setActionType('suggest_slot'); setSuggestDate(a.preferred_date); setSuggestTime(a.preferred_time); navigate('/counsellor/appointments') }} className="btn-secondary text-xs py-1.5 px-3">Reschedule</button>
                        <button onClick={() => { setActionAppt(a); setActionType('reject'); navigate('/counsellor/appointments') }} className="btn-ghost text-xs py-1.5 px-3 text-red-600">Decline</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Recent Support Requests & Consented Alerts */}
            <section className="card p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-calm-900">Recent Student Support Activity</h2>
                <button onClick={() => navigate('/counsellor/students')} className="text-xs font-semibold text-teal-700">Cases →</button>
              </div>
              {(dashboard?.recent_support_requests || []).length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No recent requests or consented alerts.</p>
              ) : (
                <div className="space-y-3">
                  {dashboard.recent_support_requests.map((item, idx) => (
                    <div
                      key={`${item.type}-${item.id}-${idx}`}
                      onClick={() => { setSelectedStudentId(item.student_id); navigate('/counsellor/students') }}
                      className="rounded-xl border border-calm-200 p-3.5 hover:bg-calm-50 cursor-pointer flex items-start justify-between gap-3"
                    >
                      <div>
                        <p className="text-sm font-semibold text-calm-900">{item.student_name}</p>
                        <p className="text-xs text-calm-700 mt-0.5">{item.title}</p>
                        <p className="text-[11px] text-calm-500 mt-0.5">{item.date} · {item.detail}</p>
                      </div>
                      <span className={`badge text-[11px] ${item.type === 'checkin_alert' ? 'bg-rose-50 text-rose-700' : 'bg-brand-50 text-brand-700'}`}>
                        {item.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Upcoming Confirmed Sessions */}
            <section className="card p-6">
              <h2 className="font-semibold text-calm-900 mb-4">Upcoming Confirmed Sessions</h2>
              {(dashboard?.upcoming_appointments || []).length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No upcoming confirmed sessions.</p>
              ) : (
                <div className="space-y-3">
                  {dashboard.upcoming_appointments.map(a => (
                    <div key={a.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-calm-900">{a.student_name}</p>
                        <p className="text-xs text-calm-500">{a.preferred_date} · {a.preferred_time} ({a.mode})</p>
                      </div>
                      <button onClick={() => quickApptUpdate(a, 'complete')} className="btn-secondary text-xs py-1.5 px-3">Mark Completed</button>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Due Follow-ups */}
            <section className="card p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-calm-900">Follow-ups Due</h2>
                <button onClick={() => navigate('/counsellor/followups')} className="text-xs font-semibold text-teal-700">Manage →</button>
              </div>
              {(dashboard?.due_followups || []).length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No pending follow-ups.</p>
              ) : (
                <div className="space-y-3">
                  {dashboard.due_followups.map(f => (
                    <div key={f.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-calm-900">{f.student_name}</p>
                        <p className="text-xs text-calm-600 mt-0.5">{f.prompt_message}</p>
                        <p className="text-[11px] text-calm-400 mt-0.5">Due: {f.due_date}</p>
                      </div>
                      <button onClick={() => updateFollowUpStatus(f.id, 'completed')} className="btn-primary text-xs py-1.5 px-3 shrink-0">Complete</button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {/* SECTION: STUDENTS & CASES */}
      {section === 'students' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-4 space-y-3">
            <div className="relative">
              <Search size={15} className="absolute left-3.5 top-3.5 text-calm-400" />
              <input
                className="input-field pl-9 py-2.5 text-sm"
                placeholder="Search students by name, USN, dept..."
                value={studentSearch}
                onChange={e => setStudentSearch(e.target.value)}
              />
            </div>
            {filteredStudents.length === 0 ? (
              <div className="card p-6 text-center text-sm text-calm-500">No assigned or requesting students found.</div>
            ) : (
              <div className="space-y-2.5">
                {filteredStudents.map(s => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSelectedStudentId(s.id)}
                    className={`w-full card p-4 text-left transition-all ${
                      selectedStudentId === s.id ? 'ring-2 ring-teal-500 border-teal-300 bg-teal-50/30' : 'hover:border-calm-300'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-sm text-calm-900">{s.name}</p>
                        <p className="text-xs text-calm-500">{s.usn} · {s.department} (Yr {s.year_of_study})</p>
                      </div>
                      {s.last_appointment_status && (
                        <span className="badge bg-calm-100 text-calm-700 text-[10px]">{s.last_appointment_status}</span>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      <span className={`badge text-[10px] ${s.consent_share_checkins ? 'bg-teal-50 text-teal-700' : 'bg-calm-100 text-calm-500'}`}>
                        {s.consent_share_checkins ? 'Check-ins consented' : 'Check-ins private'}
                      </span>
                      <span className={`badge text-[10px] ${s.consent_share_reflections ? 'bg-teal-50 text-teal-700' : 'bg-calm-100 text-calm-500'}`}>
                        {s.consent_share_reflections ? 'Reflections shared' : 'Reflections private'}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="lg:col-span-8">
            {!studentDetail ? (
              <div className="card p-10 text-center text-sm text-calm-500">Select a student to view authorized case details.</div>
            ) : (
              <div className="space-y-5">
                <div className="card p-6">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div>
                      <h2 className="text-xl font-bold text-calm-900">{studentDetail.student.name}</h2>
                      <p className="text-sm text-calm-500">
                        {studentDetail.student.email} · {studentDetail.student.usn} · {studentDetail.student.department} (Year {studentDetail.student.year_of_study}, Sem {studentDetail.student.semester})
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button onClick={() => { setNoteForm(p => ({ ...p, student_id: studentDetail.student.id })); navigate('/counsellor/notes') }} className="btn-secondary text-xs py-1.5 px-3">
                        <Lock size={13} /> Add Private Note
                      </button>
                      <button onClick={() => { setPlanForm(p => ({ ...p, student_id: studentDetail.student.id })); navigate('/counsellor/plans') }} className="btn-primary text-xs py-1.5 px-3">
                        <ClipboardCheck size={13} /> Create Support Plan
                      </button>
                    </div>
                  </div>
                </div>

                {/* Consented Check-ins */}
                <div className="card p-6">
                  <h3 className="font-semibold text-calm-900 mb-3">Consented Well-being Check-ins</h3>
                  {!studentDetail.consents?.share_checkins_with_counsellor ? (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-800 flex items-center gap-2">
                      <Lock size={15} /> Student has not granted consent to share check-in history.
                    </div>
                  ) : studentDetail.checkins.length === 0 ? (
                    <p className="text-sm text-calm-500">No check-ins recorded yet.</p>
                  ) : (
                    <div className="grid sm:grid-cols-2 gap-3">
                      {studentDetail.checkins.slice(0, 6).map(c => (
                        <div key={c.id} className="rounded-xl border border-calm-200 bg-calm-50 p-3">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-sm text-calm-900">{c.mood}</span>
                            <span className={`badge text-[11px] ${c.support_level === 'High' ? 'bg-rose-50 text-rose-700' : c.support_level === 'Moderate' ? 'bg-amber-50 text-amber-700' : 'bg-teal-50 text-teal-700'}`}>
                              {c.support_level}
                            </span>
                          </div>
                          <p className="text-xs text-calm-500 mt-1">
                            {c.checkin_date} · Well-being {c.well_being_score}/5 · Academic pressure {c.academic_pressure}/5 · Sleep {c.sleep_quality}/5
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Consented Reflections */}
                <div className="card p-6">
                  <h3 className="font-semibold text-calm-900 mb-3">Explicitly Shared Reflections</h3>
                  {!studentDetail.consents?.share_reflections_with_counsellor ? (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-800 flex items-center gap-2">
                      <Lock size={15} /> Private student reflections are hidden because reflection-sharing consent is disabled.
                    </div>
                  ) : studentDetail.shared_reflections.length === 0 ? (
                    <p className="text-sm text-calm-500">The student has not marked any reflections as shared.</p>
                  ) : (
                    <div className="space-y-3">
                      {studentDetail.shared_reflections.map(r => (
                        <div key={r.id} className="rounded-xl border border-calm-200 p-3.5 bg-calm-50/50">
                          <div className="flex items-center justify-between gap-2">
                            <p className="font-semibold text-sm text-calm-900">{r.title}</p>
                            {r.category && <span className="badge bg-brand-50 text-brand-700">{r.category}</span>}
                          </div>
                          <p className="text-sm text-calm-700 mt-1.5 whitespace-pre-wrap">{r.content}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Support Journey & Counsellor Milestone */}
                <div className="card p-6 space-y-4">
                  <h3 className="font-semibold text-calm-900">Student Support Journey</h3>
                  <SupportJourneyTimeline events={studentDetail.journey || []} />
                  <form onSubmit={addJourneyMilestone} className="pt-3 border-t border-calm-100 grid sm:grid-cols-4 gap-2.5">
                    <select className="input-field py-2 text-xs" value={journeyForm.step_key} onChange={e => setJourneyForm(p => ({ ...p, step_key: e.target.value }))}>
                      <option value="connect">Connect</option>
                      <option value="support">Support</option>
                      <option value="followup">Follow Up</option>
                      <option value="track">Track Progress</option>
                    </select>
                    <input className="input-field py-2 text-xs sm:col-span-2" required placeholder="Milestone title (e.g. Initial support session completed)" value={journeyForm.title} onChange={e => setJourneyForm(p => ({ ...p, title: e.target.value }))} />
                    <button className="btn-primary text-xs py-2 justify-center"><Plus size={13} /> Log Milestone</button>
                  </form>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* SECTION: APPOINTMENTS */}
      {section === 'appointments' && (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-2">
            {[
              ['all', 'All'],
              ['pending', 'Pending'],
              ['scheduled', 'Confirmed'],
              ['completed', 'Completed'],
              ['cancelled', 'Cancelled'],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setApptFilter(key)}
                className={`px-3.5 py-2 rounded-xl text-xs font-semibold ${
                  apptFilter === key ? 'bg-teal-600 text-white' : 'bg-white border border-calm-200 text-calm-600'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="grid lg:grid-cols-3 gap-6 items-start">
            <div className="lg:col-span-2 space-y-3">
              {filteredAppointments.length === 0 ? (
                <div className="card p-8 text-center text-sm text-calm-500">No appointments match this filter.</div>
              ) : filteredAppointments.map(a => (
                <article key={a.id} className="card p-5 space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-calm-900">{a.student_name} <span className="text-xs font-normal text-calm-500">· {a.student_email}</span></p>
                      <p className="text-xs text-calm-600 mt-1">{a.preferred_date} · {a.preferred_time} · <span className="capitalize">{a.mode}</span></p>
                      <p className="text-sm text-calm-700 mt-1.5">{a.reason}</p>
                    </div>
                    <span className={`badge self-start ${
                      a.status === 'CONFIRMED' ? 'bg-teal-50 text-teal-700' :
                      a.status === 'COMPLETED' ? 'bg-green-50 text-green-700' :
                      a.status === 'CANCELLED' ? 'bg-calm-200 text-calm-600' :
                      'bg-amber-50 text-amber-700'
                    }`}>{a.status}</span>
                  </div>

                  {a.message && <p className="text-xs text-calm-600 bg-calm-50 rounded-xl p-3"><strong>Student note:</strong> {a.message}</p>}
                  {a.counsellor_response && <p className="text-xs text-teal-800 bg-teal-50 rounded-xl p-3"><strong>Your response:</strong> {a.counsellor_response}</p>}

                  <div className="flex flex-wrap gap-2 pt-2 border-t border-calm-100">
                    {['REQUESTED', 'RESCHEDULE_REQUESTED'].includes(a.status) && (
                      <>
                        <button onClick={() => { setActionAppt(a); setActionType('confirm'); setActionMsg('Confirmed — looking forward to meeting you.') }} className="btn-primary text-xs py-1.5 px-3">Accept / Confirm</button>
                        <button onClick={() => { setActionAppt(a); setActionType('suggest_slot'); setSuggestDate(a.preferred_date); setSuggestTime(a.preferred_time) }} className="btn-secondary text-xs py-1.5 px-3">Suggest New Slot</button>
                        <button onClick={() => { setActionAppt(a); setActionType('reject'); setActionMsg('') }} className="btn-ghost text-xs py-1.5 px-3 text-red-600">Decline</button>
                      </>
                    )}
                    {a.status === 'CONFIRMED' && (
                      <>
                        <button onClick={() => quickApptUpdate(a, 'complete')} className="btn-primary text-xs py-1.5 px-3">Mark Completed</button>
                        <button onClick={() => { setActionAppt(a); setActionType('suggest_slot'); setSuggestDate(a.preferred_date); setSuggestTime(a.preferred_time) }} className="btn-secondary text-xs py-1.5 px-3">Reschedule</button>
                        <button onClick={() => quickApptUpdate(a, 'cancel')} className="btn-ghost text-xs py-1.5 px-3 text-red-600">Cancel</button>
                      </>
                    )}
                  </div>
                </article>
              ))}
            </div>

            <div className="space-y-5">
              {actionAppt && (
                <form onSubmit={handleAppointmentAction} className="card p-5 border-teal-300 bg-teal-50/30 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-sm text-calm-900">Update Appointment: {actionAppt.student_name}</h3>
                    <button type="button" onClick={() => setActionAppt(null)} className="text-xs text-calm-500">Close</button>
                  </div>
                  <select className="input-field py-2 text-xs" value={actionType} onChange={e => setActionType(e.target.value)}>
                    <option value="confirm">Confirm Requested Slot</option>
                    <option value="suggest_slot">Suggest Alternative Slot</option>
                    <option value="reject">Decline Request</option>
                    <option value="complete">Mark Completed</option>
                    <option value="cancel">Cancel Session</option>
                  </select>
                  {actionType === 'suggest_slot' && (
                    <div className="grid grid-cols-2 gap-2">
                      <input type="date" required min={new Date().toISOString().slice(0, 10)} className="input-field py-2 text-xs" value={suggestDate} onChange={e => setSuggestDate(e.target.value)} />
                      <input required placeholder="e.g. 03:00 PM" className="input-field py-2 text-xs" value={suggestTime} onChange={e => setSuggestTime(e.target.value)} />
                    </div>
                  )}
                  <textarea
                    required={actionType === 'reject'}
                    className="input-field min-h-20 text-xs"
                    placeholder={actionType === 'reject' ? 'Required reason for declining...' : 'Message visible to student...'}
                    value={actionMsg}
                    onChange={e => setActionMsg(e.target.value)}
                  />
                  <textarea
                    className="input-field min-h-16 text-xs"
                    placeholder="Private session note (never shown to student)..."
                    value={actionPrivateNote}
                    onChange={e => setActionPrivateNote(e.target.value)}
                  />
                  <button type="submit" className="btn-primary text-xs w-full justify-center">Save Appointment Update</button>
                </form>
              )}

              <form onSubmit={scheduleNewAppointment} className="card p-5 space-y-3">
                <h3 className="font-semibold text-calm-900">Schedule New Session</h3>
                <select className="input-field py-2 text-sm" required value={newApptForm.student_id} onChange={e => setNewApptForm(p => ({ ...p, student_id: e.target.value }))}>
                  <option value="">Select authorized student</option>
                  {students.map(s => <option key={s.id} value={s.id}>{s.name} ({s.usn})</option>)}
                </select>
                <div className="grid grid-cols-2 gap-2.5">
                  <input type="date" required min={new Date().toISOString().slice(0, 10)} className="input-field py-2 text-xs" value={newApptForm.preferred_date} onChange={e => setNewApptForm(p => ({ ...p, preferred_date: e.target.value }))} />
                  <input required placeholder="10:00 AM" className="input-field py-2 text-xs" value={newApptForm.preferred_time} onChange={e => setNewApptForm(p => ({ ...p, preferred_time: e.target.value }))} />
                </div>
                <select className="input-field py-2 text-xs" value={newApptForm.mode} onChange={e => setNewApptForm(p => ({ ...p, mode: e.target.value }))}>
                  <option value="in-person">In-person</option>
                  <option value="online">Online video</option>
                </select>
                <input required className="input-field py-2 text-xs" placeholder="Session topic" value={newApptForm.reason} onChange={e => setNewApptForm(p => ({ ...p, reason: e.target.value }))} />
                <button type="submit" disabled={!newApptForm.student_id} className="btn-primary text-xs w-full justify-center">
                  <Plus size={14} /> Schedule Confirmed Session
                </button>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* SECTION: AVAILABILITY CALENDAR */}
      {section === 'availability' && (
        <div className="grid lg:grid-cols-3 gap-6 items-start">
          <form onSubmit={saveSlot} className="card p-6 space-y-4">
            <h2 className="font-semibold text-calm-900">{editingSlotId ? 'Edit Availability Slot' : 'Add Availability or Blocked Date'}</h2>
            <label className="flex items-center gap-2 text-xs font-medium text-calm-700">
              <input type="checkbox" checked={slotForm.is_blocked} onChange={e => setSlotForm(p => ({ ...p, is_blocked: e.target.checked }))} />
              Block an unavailable date (holiday / leave)
            </label>
            {!slotForm.is_blocked && (
              <label className="block text-xs font-medium text-calm-700">
                Day of week (recurring)
                <select className="input-field mt-1 py-2 text-sm" value={slotForm.day_of_week} onChange={e => setSlotForm(p => ({ ...p, day_of_week: Number(e.target.value) }))}>
                  {DAYS_OF_WEEK.map((d, idx) => <option key={d} value={idx}>{d}</option>)}
                </select>
              </label>
            )}
            <label className="block text-xs font-medium text-calm-700">
              {slotForm.is_blocked ? 'Blocked date (required)' : 'Specific date override (optional)'}
              <input type="date" required={slotForm.is_blocked} className="input-field mt-1 py-2 text-sm" value={slotForm.specific_date} onChange={e => setSlotForm(p => ({ ...p, specific_date: e.target.value }))} />
            </label>
            {!slotForm.is_blocked && (
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs font-medium text-calm-700">
                  Start time
                  <input type="time" required className="input-field mt-1 py-2 text-sm" value={slotForm.start_time} onChange={e => setSlotForm(p => ({ ...p, start_time: e.target.value }))} />
                </label>
                <label className="block text-xs font-medium text-calm-700">
                  End time
                  <input type="time" required className="input-field mt-1 py-2 text-sm" value={slotForm.end_time} onChange={e => setSlotForm(p => ({ ...p, end_time: e.target.value }))} />
                </label>
              </div>
            )}
            <div className="flex gap-2">
              <button type="submit" className="btn-primary text-xs flex-1 justify-center">
                {editingSlotId ? 'Update Slot' : 'Add to Calendar'}
              </button>
              {editingSlotId && (
                <button type="button" onClick={() => { setEditingSlotId(null); setSlotForm({ day_of_week: 0, specific_date: '', start_time: '09:00', end_time: '12:00', is_blocked: false }) }} className="btn-secondary text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="lg:col-span-2 card p-6">
            <h2 className="font-semibold text-calm-900 mb-4">Your Published Availability Windows</h2>
            {availability.length === 0 ? (
              <p className="text-sm text-calm-500 py-6 text-center">No availability windows configured yet.</p>
            ) : (
              <div className="grid sm:grid-cols-2 gap-3">
                {availability.map(s => (
                  <div key={s.id} className={`rounded-xl border p-4 flex items-center justify-between gap-3 ${s.is_blocked ? 'bg-red-50 border-red-200' : 'bg-calm-50 border-calm-200'}`}>
                    <div>
                      <p className="font-semibold text-sm text-calm-900">
                        {s.is_blocked ? `Blocked: ${s.specific_date}` : (s.specific_date ? `${s.specific_date}` : DAYS_OF_WEEK[s.day_of_week])}
                      </p>
                      <p className="text-xs text-calm-600 mt-0.5">
                        {s.is_blocked ? 'Unavailable for student bookings' : `${s.start_time} – ${s.end_time}`}
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          setEditingSlotId(s.id)
                          setSlotForm({
                            day_of_week: s.day_of_week,
                            specific_date: s.specific_date || '',
                            start_time: s.start_time,
                            end_time: s.end_time,
                            is_blocked: s.is_blocked,
                          })
                        }}
                        className="p-1.5 rounded-lg text-calm-500 hover:text-brand-700 hover:bg-white"
                      >
                        <Edit3 size={14} />
                      </button>
                      <button type="button" onClick={() => removeSlot(s.id)} className="p-1.5 rounded-lg text-calm-400 hover:text-red-600 hover:bg-white">
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* SECTION: FOLLOW-UPS */}
      {section === 'followups' && (
        <div className="grid lg:grid-cols-3 gap-6 items-start">
          <form onSubmit={createFollowUp} className="card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">Schedule Follow-up Reminder</h2>
            <select className="input-field py-2 text-sm" required value={fuForm.student_id} onChange={e => setFuForm(p => ({ ...p, student_id: e.target.value }))}>
              <option value="">Select student</option>
              {students.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <div className="grid grid-cols-2 gap-2.5">
              <input type="date" required className="input-field py-2 text-xs" value={fuForm.due_date} onChange={e => setFuForm(p => ({ ...p, due_date: e.target.value }))} />
              <select className="input-field py-2 text-xs" value={fuForm.frequency} onChange={e => setFuForm(p => ({ ...p, frequency: e.target.value }))}>
                <option value="one_time">One time</option>
                <option value="weekly">Weekly</option>
                <option value="every_3_days">Every 3 days</option>
              </select>
            </div>
            <label className="block text-xs font-medium text-calm-700">
              Non-sensitive reminder prompt (visible to student)
              <textarea className="input-field mt-1 min-h-20 text-xs" required value={fuForm.prompt_message} onChange={e => setFuForm(p => ({ ...p, prompt_message: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Private follow-up notes
              <textarea className="input-field mt-1 min-h-16 text-xs" value={fuForm.counsellor_notes} onChange={e => setFuForm(p => ({ ...p, counsellor_notes: e.target.value }))} />
            </label>
            <button type="submit" disabled={!fuForm.student_id} className="btn-primary text-xs w-full justify-center">Create Follow-up</button>
          </form>

          <div className="lg:col-span-2 card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-semibold text-calm-900">Follow-up Tracker</h2>
              <div className="flex gap-1.5">
                {['all', 'pending', 'completed', 'disabled'].map(st => (
                  <button key={st} onClick={() => setFollowupFilter(st)} className={`px-3 py-1 rounded-lg text-xs font-semibold capitalize ${followupFilter === st ? 'bg-teal-600 text-white' : 'bg-calm-100 text-calm-600'}`}>
                    {st}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-3">
              {followups.filter(f => followupFilter === 'all' || f.status === followupFilter).length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No follow-ups in this view.</p>
              ) : followups.filter(f => followupFilter === 'all' || f.status === followupFilter).map(f => (
                <div key={f.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{f.student_name} · <span className="text-xs font-normal text-calm-500">Due {f.due_date} ({f.frequency})</span></p>
                    <p className="text-xs text-calm-700 mt-1">{f.prompt_message}</p>
                    {f.counsellor_notes && <p className="text-xs text-calm-500 italic mt-1">Private note: {f.counsellor_notes}</p>}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`badge capitalize ${f.status === 'completed' ? 'bg-teal-50 text-teal-700' : f.status === 'pending' ? 'bg-amber-50 text-amber-700' : 'bg-calm-200 text-calm-600'}`}>{f.status}</span>
                    {f.status === 'pending' && (
                      <button onClick={() => updateFollowUpStatus(f.id, 'completed')} className="btn-primary text-xs py-1 px-2.5">Complete</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SECTION: CONFIDENTIAL COUNSELLING NOTES */}
      {section === 'notes' && (
        <div className="space-y-5">
          <div className="rounded-xl bg-teal-50 border border-teal-200 p-4 text-xs text-teal-900 flex items-center gap-2.5">
            <Shield size={16} className="shrink-0 text-teal-700" />
            <span>Confidential counselling notes are encrypted at rest/DB-isolated under your counsellor ID and are NEVER exposed to students, club coordinators, or institutional administrators.</span>
          </div>
          <div className="grid lg:grid-cols-3 gap-6 items-start">
            <form onSubmit={saveNote} className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">{editingNoteId ? 'Edit Confidential Note' : 'New Confidential Note'}</h2>
              <select className="input-field py-2 text-sm" required disabled={Boolean(editingNoteId)} value={noteForm.student_id} onChange={e => setNoteForm(p => ({ ...p, student_id: e.target.value }))}>
                <option value="">Select authorized student</option>
                {students.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
              <input className="input-field py-2 text-sm" required placeholder="Note title (e.g. Session 2 reflection)" value={noteForm.title} onChange={e => setNoteForm(p => ({ ...p, title: e.target.value }))} />
              <textarea className="input-field min-h-32 text-sm" required placeholder="Private professional observations..." value={noteForm.content} onChange={e => setNoteForm(p => ({ ...p, content: e.target.value }))} />
              <input className="input-field py-2 text-xs" placeholder="Tags (comma-separated, e.g. exam-stress, follow-up)" value={noteForm.tags} onChange={e => setNoteForm(p => ({ ...p, tags: e.target.value }))} />
              <div className="flex gap-2">
                <button type="submit" disabled={!noteForm.student_id} className="btn-primary text-xs flex-1 justify-center">
                  <Lock size={13} /> {editingNoteId ? 'Update Note' : 'Save Confidential Note'}
                </button>
                {editingNoteId && (
                  <button type="button" onClick={() => { setEditingNoteId(null); setNoteForm(p => ({ ...p, title: '', content: '', tags: '' })) }} className="btn-secondary text-xs">Cancel</button>
                )}
              </div>
            </form>

            <div className="lg:col-span-2 card p-6 space-y-4">
              <div className="flex items-center justify-between gap-3">
                <h2 className="font-semibold text-calm-900">Your Confidential Notes</h2>
                <select className="input-field py-1.5 text-xs w-48" value={noteFilterStudent} onChange={e => setNoteFilterStudent(e.target.value)}>
                  <option value="">All students</option>
                  {students.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              {notes.filter(n => !noteFilterStudent || n.student_id === noteFilterStudent).length === 0 ? (
                <p className="text-sm text-calm-500 py-8 text-center">No confidential notes saved yet.</p>
              ) : (
                <div className="space-y-3">
                  {notes.filter(n => !noteFilterStudent || n.student_id === noteFilterStudent).map(n => (
                    <article key={n.id} className="rounded-xl border border-calm-200 p-4 bg-calm-50/50">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold text-sm text-calm-900">{n.title}</p>
                          <p className="text-xs text-calm-500">{n.student_name} · Updated {new Date(n.updated_at).toLocaleString()}</p>
                        </div>
                        <div className="flex gap-1">
                          <button onClick={() => { setEditingNoteId(n.id); setNoteForm({ student_id: n.student_id, title: n.title, content: n.content, tags: (n.tags || []).join(', ') }) }} className="p-1.5 rounded-lg text-calm-500 hover:text-brand-700 hover:bg-white"><Edit3 size={14} /></button>
                          <button onClick={() => deleteNote(n.id)} className="p-1.5 rounded-lg text-calm-400 hover:text-red-600 hover:bg-white"><Trash2 size={14} /></button>
                        </div>
                      </div>
                      <p className="text-sm text-calm-700 mt-2 whitespace-pre-wrap">{n.content}</p>
                      {n.tags?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 mt-2">
                          {n.tags.map(t => <span key={t} className="badge bg-white border border-calm-200 text-calm-600 text-[10px]">{t}</span>)}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* SECTION: SUPPORT PLANS */}
      {section === 'plans' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={saveSupportPlan} className="lg:col-span-5 card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">{editingPlanId ? 'Update Support Plan' : 'Create Personalized Support Plan'}</h2>
            <select className="input-field py-2 text-sm" required disabled={Boolean(editingPlanId)} value={planForm.student_id} onChange={e => setPlanForm(p => ({ ...p, student_id: e.target.value }))}>
              <option value="">Select authorized student</option>
              {students.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <input className="input-field py-2 text-sm" required placeholder="Plan title (e.g. Exam Stress & Pacing Plan)" value={planForm.title} onChange={e => setPlanForm(p => ({ ...p, title: e.target.value }))} />
            <label className="block text-xs font-medium text-calm-700">
              Student-visible summary
              <textarea className="input-field mt-1 min-h-20 text-xs" required placeholder="Shared encouraging summary and recommended approach..." value={planForm.student_visible_summary} onChange={e => setPlanForm(p => ({ ...p, student_visible_summary: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Support goals (one per line)
              <textarea className="input-field mt-1 min-h-20 text-xs" value={planForm.goals_text} onChange={e => setPlanForm(p => ({ ...p, goals_text: e.target.value }))} />
            </label>
            <input className="input-field py-2 text-xs" placeholder="Suggested activities (comma-separated)" value={planForm.suggested_activities} onChange={e => setPlanForm(p => ({ ...p, suggested_activities: e.target.value }))} />
            <input className="input-field py-2 text-xs" placeholder="Academic mentoring / faculty referrals" value={planForm.academic_referrals} onChange={e => setPlanForm(p => ({ ...p, academic_referrals: e.target.value }))} />
            <input className="input-field py-2 text-xs" placeholder="Peer support recommendations" value={planForm.peer_recommendations} onChange={e => setPlanForm(p => ({ ...p, peer_recommendations: e.target.value }))} />
            <div className="grid grid-cols-2 gap-2.5">
              <select className="input-field py-2 text-xs" value={planForm.checkin_cadence} onChange={e => setPlanForm(p => ({ ...p, checkin_cadence: e.target.value }))}>
                <option>Daily</option>
                <option>Twice Weekly</option>
                <option>Weekly</option>
                <option>Bi-weekly</option>
              </select>
              <select className="input-field py-2 text-xs" value={planForm.status} onChange={e => setPlanForm(p => ({ ...p, status: e.target.value }))}>
                <option value="active">Active</option>
                <option value="completed">Completed</option>
                <option value="paused">Paused</option>
              </select>
            </div>
            <textarea className="input-field min-h-16 text-xs" placeholder="Follow-up outcome / progress update (visible to student)" value={planForm.outcome_notes} onChange={e => setPlanForm(p => ({ ...p, outcome_notes: e.target.value }))} />
            <textarea className="input-field min-h-16 text-xs" placeholder="Private counsellor notes (strictly hidden from student)" value={planForm.counsellor_private_notes} onChange={e => setPlanForm(p => ({ ...p, counsellor_private_notes: e.target.value }))} />
            <div className="flex gap-2">
              <button type="submit" disabled={!planForm.student_id} className="btn-primary text-xs flex-1 justify-center">
                {editingPlanId ? 'Save Plan Progress' : 'Share Support Plan'}
              </button>
              {editingPlanId && (
                <button type="button" onClick={() => setEditingPlanId(null)} className="btn-secondary text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="lg:col-span-7 space-y-3">
            {plans.length === 0 ? (
              <div className="card p-8 text-center text-sm text-calm-500">No support plans created yet.</div>
            ) : plans.map(p => (
              <article key={p.id} className="card p-5 space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-calm-900">{p.title}</h3>
                    <p className="text-xs text-calm-500">{p.student_name} · Cadence: {p.checkin_cadence}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`badge capitalize ${p.status === 'completed' ? 'bg-teal-50 text-teal-700' : 'bg-brand-50 text-brand-700'}`}>{p.status}</span>
                    <button
                      onClick={() => {
                        setEditingPlanId(p.id)
                        setPlanForm({
                          student_id: p.student_id,
                          title: p.title,
                          student_visible_summary: p.student_visible_summary,
                          suggested_activities: (p.suggested_activities || []).join(', '),
                          goals_text: (p.goals || []).map(g => g.title || g).join('\n'),
                          academic_referrals: p.academic_referrals || '',
                          peer_recommendations: p.peer_recommendations || '',
                          checkin_cadence: p.checkin_cadence || 'Weekly',
                          outcome_notes: p.outcome_notes || '',
                          counsellor_private_notes: p.counsellor_private_notes || '',
                          status: p.status,
                        })
                      }}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      <Edit3 size={12} /> Edit
                    </button>
                  </div>
                </div>
                <p className="text-sm text-calm-700">{p.student_visible_summary}</p>
                {p.goals?.length > 0 && (
                  <ul className="text-xs text-calm-600 list-disc list-inside space-y-0.5">
                    {p.goals.map((g, i) => <li key={i}>{g.title || g}</li>)}
                  </ul>
                )}
                {p.outcome_notes && <p className="text-xs text-teal-800 bg-teal-50 rounded-lg p-2.5"><strong>Outcome:</strong> {p.outcome_notes}</p>}
                {p.counsellor_private_notes && <p className="text-xs text-calm-600 bg-calm-100 rounded-lg p-2.5"><strong>Private clinical note:</strong> {p.counsellor_private_notes}</p>}
              </article>
            ))}
          </div>
        </div>
      )}

      {/* SECTION: PEER CIRCLE MODERATION */}
      {section === 'circles' && (
        <div className="grid lg:grid-cols-2 gap-6 items-start">
          <div className="space-y-5">
            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Pending Peer-Circle Join Requests</h2>
              {(modQueue.pending_memberships || []).length === 0 ? (
                <p className="text-sm text-calm-500">No pending join requests.</p>
              ) : modQueue.pending_memberships.map(m => (
                <div key={m.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{m.student_name}</p>
                    <p className="text-xs text-calm-500">Requested: {m.group_name}</p>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => moderateAction('approve_member', m.id)} className="btn-primary text-xs py-1 px-2.5">Approve</button>
                    <button onClick={() => moderateAction('reject_member', m.id)} className="btn-secondary text-xs py-1 px-2.5">Reject</button>
                  </div>
                </div>
              ))}
            </section>

            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Reported Peer Discussions</h2>
              {(modQueue.open_reports || []).length === 0 ? (
                <p className="text-sm text-calm-500">No open content reports.</p>
              ) : modQueue.open_reports.map(r => (
                <div key={r.id} className="rounded-xl border border-red-200 bg-red-50/40 p-3.5 space-y-2">
                  <p className="text-xs font-semibold text-red-800">Report reason: {r.reason}</p>
                  <p className="text-sm text-calm-800 bg-white rounded-lg p-2.5 border border-calm-200">{r.post_content}</p>
                  <div className="flex gap-2">
                    <button onClick={() => moderateAction('remove_post', r.post_id)} className="btn-primary bg-red-600 hover:bg-red-700 text-xs py-1 px-2.5">Remove Post</button>
                    <button onClick={() => moderateAction('resolve_report', r.id)} className="btn-secondary text-xs py-1 px-2.5">Dismiss / Resolve</button>
                  </div>
                </div>
              ))}
            </section>
          </div>

          <section className="card p-6 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="font-semibold text-calm-900">Circle Discussions &amp; Moderator Notes</h2>
              <select className="input-field py-1.5 text-xs w-56" value={activeCircleId} onChange={e => setActiveCircleId(e.target.value)}>
                {peerGroups.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}
              </select>
            </div>
            <form onSubmit={postModeratorNote} className="flex gap-2">
              <input className="input-field py-2 text-xs flex-1" placeholder="Post a supportive moderator note..." value={circleAnnouncement} onChange={e => setCircleAnnouncement(e.target.value)} />
              <button className="btn-primary text-xs px-3"><Send size={13} /></button>
            </form>
            <div className="space-y-2.5 max-h-96 overflow-y-auto">
              {circlePosts.length === 0 ? (
                <p className="text-sm text-calm-500 py-6 text-center">No posts in this circle yet.</p>
              ) : circlePosts.map(p => (
                <div key={p.id} className="rounded-xl border border-calm-200 p-3 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-calm-900">{p.author_name} {p.is_announcement && <span className="badge bg-amber-50 text-amber-700 ml-1">Moderator</span>}</p>
                    <p className="text-sm text-calm-700 mt-1">{p.content}</p>
                  </div>
                  <button onClick={() => moderateAction('remove_post', p.id)} className="text-calm-400 hover:text-red-600 p-1" title="Remove post"><Trash2 size={14} /></button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* SECTION: PROFILE */}
      {section === 'profile' && (
        <form onSubmit={saveProfile} className="card p-6 max-w-3xl space-y-4">
          <h2 className="font-semibold text-calm-900">Counsellor Profile Information</h2>
          <div className="flex items-center gap-4">
            {profileForm.profile_picture_url ? (
              <img src={resolveMediaUrl(profileForm.profile_picture_url)} alt="Counsellor" className="w-16 h-16 rounded-2xl object-cover border border-calm-200" />
            ) : (
              <div className="w-16 h-16 rounded-2xl bg-teal-50 text-teal-700 flex items-center justify-center font-bold text-xl">
                {profileForm.name?.slice(0, 1)?.toUpperCase() || 'C'}
              </div>
            )}
            <label className="btn-secondary text-xs cursor-pointer">
              Upload Profile Photo
              <input type="file" accept="image/*" className="hidden" onChange={uploadPhoto} />
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <label className="block text-xs font-medium text-calm-700">
              Full Name
              <input className="input-field mt-1 py-2 text-sm" required value={profileForm.name} onChange={e => setProfileForm(p => ({ ...p, name: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Designation
              <input className="input-field mt-1 py-2 text-sm" required value={profileForm.designation} onChange={e => setProfileForm(p => ({ ...p, designation: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Department / Unit
              <input className="input-field mt-1 py-2 text-sm" required value={profileForm.department} onChange={e => setProfileForm(p => ({ ...p, department: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Contact Info
              <input className="input-field mt-1 py-2 text-sm" value={profileForm.contact_info} onChange={e => setProfileForm(p => ({ ...p, contact_info: e.target.value }))} />
            </label>
          </div>
          <label className="block text-xs font-medium text-calm-700">
            Areas of Support (comma-separated)
            <input className="input-field mt-1 py-2 text-sm" value={profileForm.areas_of_support} onChange={e => setProfileForm(p => ({ ...p, areas_of_support: e.target.value }))} />
          </label>
          <label className="block text-xs font-medium text-calm-700">
            Availability Summary
            <input className="input-field mt-1 py-2 text-sm" value={profileForm.availability_summary} onChange={e => setProfileForm(p => ({ ...p, availability_summary: e.target.value }))} />
          </label>
          <label className="block text-xs font-medium text-calm-700">
            Professional Bio
            <textarea className="input-field mt-1 min-h-24 text-sm" value={profileForm.bio} onChange={e => setProfileForm(p => ({ ...p, bio: e.target.value }))} />
          </label>
          <button disabled={savingProfile} className="btn-primary text-sm">
            <Save size={15} /> {savingProfile ? 'Saving…' : 'Save Counsellor Profile'}
          </button>
        </form>
      )}
    </div>
  )
}
