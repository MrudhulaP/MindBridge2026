import { useCallback, useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Compass, CalendarPlus, Users, Ticket, Megaphone, History, UserCog,
  Plus, Edit3, Trash2, Download, Send, Save, RefreshCw, ShieldCheck,
  CheckCircle2, Clock, Eye, EyeOff, Upload
} from 'lucide-react'
import { api, resolveMediaUrl } from '../lib/api'
import { useApp } from '../context/AppContext'

const CLUB_CATEGORIES = [
  'Wellness and peer support',
  'Technical',
  'Art and creativity',
  'Social service',
  'Cultural',
  'Sports',
  'Entrepreneurship',
]

function sectionFromPath(pathname) {
  const seg = pathname.replace(/^\/coordinator\/?/, '').split('/')[0]
  return seg || 'dashboard'
}

export default function CoordinatorPortal() {
  const location = useLocation()
  const navigate = useNavigate()
  const { state, setSession, showToast } = useApp()
  const section = sectionFromPath(location.pathname)

  const [loading, setLoading] = useState(true)
  const [dashboard, setDashboard] = useState(null)
  const [club, setClub] = useState(null)
  const [clubForm, setClubForm] = useState({
    name: '',
    category: 'Wellness and peer support',
    department: '',
    description: '',
    meeting_schedule: '',
    contact_email: '',
    logo_url: '',
  })

  const [events, setEvents] = useState([])
  const [editingEventId, setEditingEventId] = useState(null)
  const [eventForm, setEventForm] = useState({
    title: '',
    category: 'Wellness and peer support',
    description: '',
    event_date: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10),
    event_time: '4:00 PM',
    venue: '',
    capacity: 60,
    registration_deadline: '',
    banner_url: '',
    interest_tags: '',
    target_departments: '',
  })

  const [memberships, setMemberships] = useState([])
  const [memberFilter, setMemberFilter] = useState('all')

  const [registrations, setRegistrations] = useState([])
  const [regEventFilter, setRegEventFilter] = useState('')

  const [announcements, setAnnouncements] = useState([])
  const [annForm, setAnnForm] = useState({
    title: '',
    message: '',
    audience: 'club_members',
    event_id: '',
  })

  const [participation, setParticipation] = useState(null)

  const [profileForm, setProfileForm] = useState({
    name: state.session?.user?.name || '',
    department: state.session?.user?.profile?.department || '',
    contact_info: state.session?.user?.profile?.contact_info || '',
  })

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [dRes, cRes, eRes, mRes, rRes, aRes, pRes, meRes] = await Promise.all([
        api.getCoordinatorDashboard(),
        api.getCoordinatorClub(),
        api.getCoordinatorEvents(),
        api.getCoordinatorMemberships(),
        api.getCoordinatorRegistrations(regEventFilter),
        api.getCoordinatorAnnouncements(),
        api.getCoordinatorParticipation(),
        api.getMe().catch(() => null),
      ])
      setDashboard(dRes)
      setClub(cRes.club)
      setClubForm({
        name: cRes.club.name || '',
        category: cRes.club.category || 'Wellness and peer support',
        department: cRes.club.department || '',
        description: cRes.club.description || '',
        meeting_schedule: cRes.club.meeting_schedule || '',
        contact_email: cRes.club.contact_email || '',
        logo_url: cRes.club.logo_url || '',
      })
      setEvents(eRes.events || [])
      setMemberships(mRes.memberships || [])
      setRegistrations(rRes.registrations || [])
      setAnnouncements(aRes.announcements || [])
      setParticipation(pRes)
      if (meRes?.user) {
        setProfileForm({
          name: meRes.user.name || '',
          department: meRes.user.profile?.department || '',
          contact_info: meRes.user.profile?.contact_info || '',
        })
      }
    } catch (err) {
      showToast(err.message || 'Unable to load coordinator portal.', 'error')
    } finally {
      setLoading(false)
    }
  }, [regEventFilter, showToast])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const saveClubProfile = async (e) => {
    e.preventDefault()
    try {
      await api.updateCoordinatorClub(clubForm)
      showToast('Club profile updated.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not update club.', 'error')
    }
  }

  const submitClubApproval = async () => {
    try {
      const res = await api.submitCoordinatorClub()
      showToast(res.message || 'Club submitted for administrator approval.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Submission failed.', 'error')
    }
  }

  const uploadImageFor = async (file, target) => {
    if (!file) return
    try {
      const res = await api.uploadMedia(file)
      if (target === 'club') setClubForm(p => ({ ...p, logo_url: res.url }))
      else setEventForm(p => ({ ...p, banner_url: res.url }))
      showToast('Image uploaded.', 'success')
    } catch (err) {
      showToast(err.message || 'Upload failed.', 'error')
    }
  }

  const saveEvent = async (e) => {
    e.preventDefault()
    const payload = {
      title: eventForm.title.trim(),
      category: eventForm.category,
      description: eventForm.description.trim(),
      event_date: eventForm.event_date,
      event_time: eventForm.event_time.trim(),
      venue: eventForm.venue.trim(),
      capacity: Number(eventForm.capacity),
      registration_deadline: eventForm.registration_deadline,
      banner_url: eventForm.banner_url.trim(),
      interest_tags: eventForm.interest_tags.split(',').map(s => s.trim()).filter(Boolean),
      target_departments: eventForm.target_departments.split(',').map(s => s.trim()).filter(Boolean),
    }
    try {
      if (editingEventId) {
        await api.updateCoordinatorEvent(editingEventId, payload)
        showToast('Event updated and participants notified.', 'success')
        setEditingEventId(null)
      } else {
        await api.createCoordinatorEvent(payload)
        showToast('Event created and published.', 'success')
      }
      setEventForm({
        title: '',
        category: club?.category || 'Wellness and peer support',
        description: '',
        event_date: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10),
        event_time: '4:00 PM',
        venue: '',
        capacity: 60,
        registration_deadline: '',
        banner_url: '',
        interest_tags: '',
        target_departments: '',
      })
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not save event.', 'error')
    }
  }

  const toggleEventStatus = async (ev, nextStatus) => {
    try {
      await api.updateCoordinatorEvent(ev.id, { status: nextStatus })
      showToast(`Event marked ${nextStatus}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not update event status.', 'error')
    }
  }

  const deleteEvent = async (id) => {
    if (!window.confirm('Delete this event and its registration list permanently?')) return
    try {
      await api.deleteCoordinatorEvent(id)
      showToast('Event deleted.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not delete event.', 'error')
    }
  }

  const decideMembership = async (id, status) => {
    try {
      await api.decideCoordinatorMembership(id, status)
      showToast(`Membership ${status}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Failed to update membership.', 'error')
    }
  }

  const updateRegStatus = async (id, status) => {
    try {
      await api.updateRegistrationStatus(id, status)
      showToast(`Registration updated to ${status}.`, 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not update registration.', 'error')
    }
  }

  const sendAnnouncement = async (e) => {
    e.preventDefault()
    try {
      const res = await api.publishCoordinatorAnnouncement({
        title: annForm.title.trim(),
        message: annForm.message.trim(),
        audience: annForm.audience,
        event_id: annForm.audience === 'event_participants' ? (annForm.event_id || null) : null,
      })
      showToast(`Announcement sent (${res.notified_count} student(s) notified).`, 'success')
      setAnnForm({ title: '', message: '', audience: 'club_members', event_id: '' })
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not publish announcement.', 'error')
    }
  }

  const saveCoordinatorProfile = async (e) => {
    e.preventDefault()
    try {
      const res = await api.updateProfile(profileForm)
      setSession({ ...state.session, user: res.user })
      showToast('Coordinator profile updated.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not save profile.', 'error')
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
            {section === 'dashboard' && (club?.name || 'Club Coordinator Dashboard')}
            {section === 'club' && 'Club Profile & Admin Submission'}
            {section === 'events' && 'Event Management'}
            {section === 'members' && 'Club Membership Requests & Roster'}
            {section === 'registrations' && 'Event Registrations & Attendance'}
            {section === 'announcements' && 'Club Announcements'}
            {section === 'history' && 'Participation & Activity History'}
            {section === 'profile' && 'Coordinator Account Profile'}
          </h1>
          <p className="text-sm text-calm-500">
            Manage your student community, campus events, and participation records.
          </p>
        </div>
        <div className="flex items-center gap-2 self-start">
          {club?.status && (
            <span className={`badge capitalize ${
              club.status === 'approved' ? 'bg-teal-50 text-teal-700' :
              club.status === 'pending' ? 'bg-amber-50 text-amber-700' :
              'bg-red-50 text-red-700'
            }`}>
              Club status: {club.status}
            </span>
          )}
          <button onClick={loadAll} className="btn-secondary text-sm py-2">
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {/* Club Approval Banner if not approved */}
      {club && club.status !== 'approved' && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-xs text-amber-900">
            <p className="font-semibold">Your club status is currently &ldquo;{club.status}&rdquo;.</p>
            <p className="mt-0.5">Students can discover your club and events once an administrator approves the club.</p>
          </div>
          <button onClick={submitClubApproval} className="btn-primary text-xs py-2 px-4 shrink-0">
            Submit Club for Admin Approval
          </button>
        </div>
      )}

      {/* SECTION: DASHBOARD */}
      {section === 'dashboard' && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
            {[
              { label: 'Approved Members', value: stats.approved_members ?? 0, color: 'text-teal-600', icon: Users, to: '/coordinator/members' },
              { label: 'Pending Members', value: stats.pending_members ?? 0, color: 'text-amber-600', icon: Clock, to: '/coordinator/members' },
              { label: 'Published Events', value: stats.published_events ?? 0, color: 'text-brand-600', icon: CalendarPlus, to: '/coordinator/events' },
              { label: 'Active Registrations', value: stats.total_registrations ?? 0, color: 'text-purple-600', icon: Ticket, to: '/coordinator/registrations' },
              { label: 'Announcements Sent', value: stats.announcements_sent ?? 0, color: 'text-indigo-600', icon: Megaphone, to: '/coordinator/announcements' },
            ].map(s => (
              <button key={s.label} onClick={() => navigate(s.to)} className="card p-4 text-left hover:shadow-md transition-shadow">
                <s.icon size={18} className={`${s.color} mb-2`} />
                <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
                <p className="text-xs font-medium text-calm-600 mt-0.5">{s.label}</p>
              </button>
            ))}
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <section className="card p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-calm-900">Recent Club Events</h2>
                <button onClick={() => navigate('/coordinator/events')} className="text-xs font-semibold text-brand-700">Manage events →</button>
              </div>
              {(dashboard?.recent_events || []).length === 0 ? (
                <div className="py-8 text-center">
                  <p className="text-sm text-calm-500 mb-3">No events created yet.</p>
                  <button onClick={() => navigate('/coordinator/events')} className="btn-primary text-xs">Create First Event</button>
                </div>
              ) : (
                <div className="space-y-3">
                  {dashboard.recent_events.map(ev => (
                    <div key={ev.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-3">
                      <div>
                        <p className="font-semibold text-sm text-calm-900">{ev.title}</p>
                        <p className="text-xs text-calm-500">{ev.event_date} · {ev.event_time} · {ev.venue}</p>
                      </div>
                      <span className={`badge capitalize ${ev.status === 'published' ? 'bg-teal-50 text-teal-700' : 'bg-calm-200 text-calm-600'}`}>{ev.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="card p-6 space-y-4">
              <h2 className="font-semibold text-calm-900">Quick Coordinator Actions</h2>
              <div className="grid sm:grid-cols-2 gap-3">
                <button onClick={() => navigate('/coordinator/events')} className="rounded-xl border border-calm-200 bg-calm-50 hover:bg-brand-50 p-4 text-left transition-colors">
                  <CalendarPlus size={18} className="text-brand-600 mb-2" />
                  <p className="font-semibold text-sm text-calm-900">Create Campus Event</p>
                  <p className="text-xs text-calm-500 mt-0.5">Publish workshops, jams, or meetups</p>
                </button>
                <button onClick={() => navigate('/coordinator/members')} className="rounded-xl border border-calm-200 bg-calm-50 hover:bg-brand-50 p-4 text-left transition-colors">
                  <Users size={18} className="text-teal-600 mb-2" />
                  <p className="font-semibold text-sm text-calm-900">Review Members ({stats.pending_members ?? 0})</p>
                  <p className="text-xs text-calm-500 mt-0.5">Approve pending student requests</p>
                </button>
                <button onClick={() => navigate('/coordinator/announcements')} className="rounded-xl border border-calm-200 bg-calm-50 hover:bg-brand-50 p-4 text-left transition-colors">
                  <Megaphone size={18} className="text-amber-600 mb-2" />
                  <p className="font-semibold text-sm text-calm-900">Post Announcement</p>
                  <p className="text-xs text-calm-500 mt-0.5">Notify club members or attendees</p>
                </button>
                <button onClick={() => navigate('/coordinator/registrations')} className="rounded-xl border border-calm-200 bg-calm-50 hover:bg-brand-50 p-4 text-left transition-colors">
                  <Ticket size={18} className="text-purple-600 mb-2" />
                  <p className="font-semibold text-sm text-calm-900">Track Attendance</p>
                  <p className="text-xs text-calm-500 mt-0.5">Mark attendance &amp; export CSV</p>
                </button>
              </div>
              <div className="rounded-xl bg-green-50 border border-green-200 p-3 text-xs text-green-800 flex items-center gap-2">
                <ShieldCheck size={15} className="shrink-0" />
                <span>Privacy separation active: Coordinators access only club &amp; event participation data.</span>
              </div>
            </section>
          </div>
        </>
      )}

      {/* SECTION: CLUB PROFILE */}
      {section === 'club' && (
        <form onSubmit={saveClubProfile} className="card p-6 max-w-3xl space-y-4">
          <div className="flex items-center justify-between gap-4">
            <h2 className="font-semibold text-calm-900">Club Information</h2>
            {club?.status !== 'approved' && (
              <button type="button" onClick={submitClubApproval} className="btn-secondary text-xs py-1.5 px-3">
                Submit for Admin Approval
              </button>
            )}
          </div>
          <div className="flex items-center gap-4">
            {clubForm.logo_url ? (
              <img src={resolveMediaUrl(clubForm.logo_url)} alt="Club logo" className="w-16 h-16 rounded-2xl object-cover border border-calm-200" />
            ) : (
              <div className="w-16 h-16 rounded-2xl bg-brand-50 text-brand-700 flex items-center justify-center font-bold text-xl">
                {clubForm.name?.slice(0, 1)?.toUpperCase() || 'C'}
              </div>
            )}
            <label className="btn-secondary text-xs cursor-pointer">
              <Upload size={14} /> Upload Club Image
              <input type="file" accept="image/*" className="hidden" onChange={e => uploadImageFor(e.target.files?.[0], 'club')} />
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <label className="block text-xs font-medium text-calm-700">
              Club Name
              <input className="input-field mt-1 py-2 text-sm" required value={clubForm.name} onChange={e => setClubForm(p => ({ ...p, name: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Category
              <select className="input-field mt-1 py-2 text-sm" value={clubForm.category} onChange={e => setClubForm(p => ({ ...p, category: e.target.value }))}>
                {CLUB_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Department / Affiliation
              <input className="input-field mt-1 py-2 text-sm" value={clubForm.department} onChange={e => setClubForm(p => ({ ...p, department: e.target.value }))} />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Meeting Schedule
              <input className="input-field mt-1 py-2 text-sm" placeholder="e.g. Thursdays, 5:00 PM" value={clubForm.meeting_schedule} onChange={e => setClubForm(p => ({ ...p, meeting_schedule: e.target.value }))} />
            </label>
          </div>
          <label className="block text-xs font-medium text-calm-700">
            Contact Email
            <input type="email" className="input-field mt-1 py-2 text-sm" value={clubForm.contact_email} onChange={e => setClubForm(p => ({ ...p, contact_email: e.target.value }))} />
          </label>
          <label className="block text-xs font-medium text-calm-700">
            Club Description
            <textarea className="input-field mt-1 min-h-24 text-sm" value={clubForm.description} onChange={e => setClubForm(p => ({ ...p, description: e.target.value }))} />
          </label>
          <button type="submit" className="btn-primary text-sm"><Save size={15} /> Save Club Details</button>
        </form>
      )}

      {/* SECTION: EVENTS */}
      {section === 'events' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={saveEvent} className="lg:col-span-5 card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">{editingEventId ? 'Edit Event' : 'Create Campus Event'}</h2>
            <input className="input-field py-2 text-sm" required placeholder="Event title" value={eventForm.title} onChange={e => setEventForm(p => ({ ...p, title: e.target.value }))} />
            <div className="grid grid-cols-2 gap-2.5">
              <select className="input-field py-2 text-xs" value={eventForm.category} onChange={e => setEventForm(p => ({ ...p, category: e.target.value }))}>
                {CLUB_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
              <input type="number" min={1} max={5000} className="input-field py-2 text-xs" placeholder="Capacity" value={eventForm.capacity} onChange={e => setEventForm(p => ({ ...p, capacity: e.target.value }))} />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <input type="date" required className="input-field py-2 text-xs" value={eventForm.event_date} onChange={e => setEventForm(p => ({ ...p, event_date: e.target.value }))} />
              <input required className="input-field py-2 text-xs" placeholder="4:00 PM" value={eventForm.event_time} onChange={e => setEventForm(p => ({ ...p, event_time: e.target.value }))} />
            </div>
            <input required className="input-field py-2 text-sm" placeholder="Venue (e.g. Student Court / Studio B)" value={eventForm.venue} onChange={e => setEventForm(p => ({ ...p, venue: e.target.value }))} />
            <label className="block text-xs font-medium text-calm-700">
              Registration deadline (optional)
              <input type="date" className="input-field mt-1 py-2 text-xs" value={eventForm.registration_deadline} onChange={e => setEventForm(p => ({ ...p, registration_deadline: e.target.value }))} />
            </label>
            <textarea className="input-field min-h-20 text-sm" placeholder="Event description..." value={eventForm.description} onChange={e => setEventForm(p => ({ ...p, description: e.target.value }))} />
            <input className="input-field py-2 text-xs" placeholder="Interest tags (comma-separated, e.g. Wellness, Art)" value={eventForm.interest_tags} onChange={e => setEventForm(p => ({ ...p, interest_tags: e.target.value }))} />
            <input className="input-field py-2 text-xs" placeholder="Target departments (optional, comma-separated)" value={eventForm.target_departments} onChange={e => setEventForm(p => ({ ...p, target_departments: e.target.value }))} />
            <div className="flex items-center gap-2">
              <input className="input-field py-2 text-xs flex-1" placeholder="Poster image URL (or upload)" value={eventForm.banner_url} onChange={e => setEventForm(p => ({ ...p, banner_url: e.target.value }))} />
              <label className="btn-secondary text-xs py-2 px-3 cursor-pointer shrink-0">
                <Upload size={13} />
                <input type="file" accept="image/*" className="hidden" onChange={e => uploadImageFor(e.target.files?.[0], 'event')} />
              </label>
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={club?.status !== 'approved'} className="btn-primary text-xs flex-1 justify-center">
                <Plus size={14} /> {editingEventId ? 'Save Event Changes' : 'Publish Event'}
              </button>
              {editingEventId && (
                <button type="button" onClick={() => setEditingEventId(null)} className="btn-secondary text-xs">Cancel</button>
              )}
            </div>
          </form>

          <div className="lg:col-span-7 space-y-3">
            {events.length === 0 ? (
              <div className="card p-8 text-center text-sm text-calm-500">No events created yet.</div>
            ) : events.map(ev => (
              <article key={ev.id} className="card p-5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-calm-900">{ev.title}</h3>
                      <span className={`badge capitalize ${ev.status === 'published' ? 'bg-teal-50 text-teal-700' : ev.status === 'hidden' ? 'bg-amber-50 text-amber-700' : 'bg-red-50 text-red-700'}`}>
                        {ev.status}
                      </span>
                    </div>
                    <p className="text-xs text-calm-500 mt-0.5">{ev.category} · {ev.event_date} ({ev.event_time}) · {ev.venue}</p>
                    <p className="text-xs text-brand-700 font-medium mt-1">{ev.registered_count} / {ev.capacity} registered</p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      onClick={() => {
                        setEditingEventId(ev.id)
                        setEventForm({
                          title: ev.title,
                          category: ev.category,
                          description: ev.description,
                          event_date: ev.event_date,
                          event_time: ev.event_time,
                          venue: ev.venue,
                          capacity: ev.capacity,
                          registration_deadline: ev.registration_deadline || '',
                          banner_url: ev.banner_url || '',
                          interest_tags: (ev.interest_tags || []).join(', '),
                          target_departments: (ev.target_departments || []).join(', '),
                        })
                      }}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      <Edit3 size={12} /> Edit
                    </button>
                    <button
                      onClick={() => toggleEventStatus(ev, ev.status === 'published' ? 'hidden' : 'published')}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      {ev.status === 'published' ? <><EyeOff size={12} /> Unpublish</> : <><Eye size={12} /> Publish</>}
                    </button>
                    <button onClick={() => deleteEvent(ev.id)} className="btn-ghost text-xs py-1 px-2 text-red-600">
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>
                {ev.description && <p className="text-xs text-calm-600">{ev.description}</p>}
              </article>
            ))}
          </div>
        </div>
      )}

      {/* SECTION: MEMBERSHIPS */}
      {section === 'members' && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-semibold text-calm-900">Club Memberships</h2>
            <div className="flex gap-1.5">
              {['all', 'pending', 'approved', 'rejected'].map(st => (
                <button key={st} onClick={() => setMemberFilter(st)} className={`px-3 py-1 rounded-lg text-xs font-semibold capitalize ${memberFilter === st ? 'bg-brand-600 text-white' : 'bg-calm-100 text-calm-600'}`}>
                  {st}
                </button>
              ))}
            </div>
          </div>
          {memberships.filter(m => memberFilter === 'all' || m.status === memberFilter).length === 0 ? (
            <p className="text-sm text-calm-500 py-8 text-center">No membership records in this view.</p>
          ) : (
            <div className="space-y-3">
              {memberships.filter(m => memberFilter === 'all' || m.status === memberFilter).map(m => (
                <div key={m.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{m.student_name} <span className="font-normal text-xs text-calm-500">· {m.student_email}</span></p>
                    <p className="text-xs text-calm-500">{m.department} · Requested {new Date(m.joined_at).toLocaleDateString()}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`badge capitalize ${m.status === 'approved' ? 'bg-teal-50 text-teal-700' : m.status === 'pending' ? 'bg-amber-50 text-amber-700' : 'bg-calm-200 text-calm-600'}`}>{m.status}</span>
                    {m.status === 'pending' && (
                      <>
                        <button onClick={() => decideMembership(m.id, 'approved')} className="btn-primary text-xs py-1 px-3">Approve</button>
                        <button onClick={() => decideMembership(m.id, 'rejected')} className="btn-secondary text-xs py-1 px-3">Reject</button>
                      </>
                    )}
                    {m.status === 'approved' && (
                      <button onClick={() => decideMembership(m.id, 'left')} className="btn-ghost text-xs py-1 px-2.5 text-red-600">Remove</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* SECTION: REGISTRATIONS */}
      {section === 'registrations' && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h2 className="font-semibold text-calm-900">Event Registrations &amp; Attendance</h2>
            <div className="flex flex-wrap items-center gap-2">
              <select className="input-field py-2 text-xs w-56" value={regEventFilter} onChange={e => setRegEventFilter(e.target.value)}>
                <option value="">All club events</option>
                {events.map(ev => <option key={ev.id} value={ev.id}>{ev.title}</option>)}
              </select>
              <button onClick={() => api.exportRegistrationsCsv(regEventFilter).catch(err => showToast(err.message || 'CSV export failed.', 'error'))} className="btn-secondary text-xs py-2 px-3">
                <Download size={14} /> Export CSV
              </button>
            </div>
          </div>
          {registrations.length === 0 ? (
            <p className="text-sm text-calm-500 py-8 text-center">No student registrations found.</p>
          ) : (
            <div className="space-y-2.5">
              {registrations.map(r => (
                <div key={r.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{r.student_name} <span className="font-normal text-xs text-calm-500">· {r.student_email}</span></p>
                    <p className="text-xs text-calm-500">{r.event_title} · {r.department}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`badge capitalize ${r.status === 'attended' ? 'bg-teal-50 text-teal-700' : r.status === 'cancelled' ? 'bg-calm-200 text-calm-600' : 'bg-brand-50 text-brand-700'}`}>{r.status}</span>
                    {r.status !== 'attended' && (
                      <button onClick={() => updateRegStatus(r.id, 'attended')} className="btn-primary text-xs py-1 px-2.5">Mark Attended</button>
                    )}
                    {r.status !== 'cancelled' && (
                      <button onClick={() => updateRegStatus(r.id, 'cancelled')} className="btn-secondary text-xs py-1 px-2.5">Cancel</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* SECTION: ANNOUNCEMENTS */}
      {section === 'announcements' && (
        <div className="grid lg:grid-cols-3 gap-6 items-start">
          <form onSubmit={sendAnnouncement} className="card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">Publish Announcement</h2>
            <input className="input-field py-2 text-sm" required placeholder="Announcement title" value={annForm.title} onChange={e => setAnnForm(p => ({ ...p, title: e.target.value }))} />
            <select className="input-field py-2 text-xs" value={annForm.audience} onChange={e => setAnnForm(p => ({ ...p, audience: e.target.value }))}>
              <option value="club_members">All Approved Club Members</option>
              <option value="event_participants">Specific Event Registrants</option>
            </select>
            {annForm.audience === 'event_participants' && (
              <select className="input-field py-2 text-xs" required value={annForm.event_id} onChange={e => setAnnForm(p => ({ ...p, event_id: e.target.value }))}>
                <option value="">Choose event</option>
                {events.map(ev => <option key={ev.id} value={ev.id}>{ev.title}</option>)}
              </select>
            )}
            <textarea className="input-field min-h-28 text-sm" required placeholder="Write announcement message..." value={annForm.message} onChange={e => setAnnForm(p => ({ ...p, message: e.target.value }))} />
            <button type="submit" className="btn-primary text-xs w-full justify-center">
              <Send size={13} /> Send &amp; Notify Students
            </button>
          </form>

          <div className="lg:col-span-2 card p-6 space-y-3">
            <h2 className="font-semibold text-calm-900">Announcement History</h2>
            {announcements.length === 0 ? (
              <p className="text-sm text-calm-500 py-6 text-center">No announcements published yet.</p>
            ) : announcements.map(a => (
              <div key={a.id} className="rounded-xl border border-calm-200 p-4 bg-calm-50/50">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-semibold text-sm text-calm-900">{a.title}</p>
                  <span className="badge bg-brand-50 text-brand-700 capitalize">{a.audience.replace('_', ' ')}</span>
                </div>
                <p className="text-sm text-calm-700 mt-1.5 whitespace-pre-wrap">{a.message}</p>
                <p className="text-[11px] text-calm-400 mt-1.5">{new Date(a.created_at).toLocaleString()}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* SECTION: PARTICIPATION HISTORY */}
      {section === 'history' && participation && (
        <div className="space-y-6">
          <div className="grid grid-cols-3 gap-4">
            <div className="card p-5 text-center">
              <p className="text-2xl font-bold text-brand-600">{participation.summary?.total_events ?? 0}</p>
              <p className="text-xs text-calm-500 mt-1">Total Club Events</p>
            </div>
            <div className="card p-5 text-center">
              <p className="text-2xl font-bold text-purple-600">{participation.summary?.total_registrations ?? 0}</p>
              <p className="text-xs text-calm-500 mt-1">Total Registrations</p>
            </div>
            <div className="card p-5 text-center">
              <p className="text-2xl font-bold text-teal-600">{participation.summary?.total_attended ?? 0}</p>
              <p className="text-xs text-calm-500 mt-1">Verified Attendance</p>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Upcoming Events</h2>
              {(participation.upcoming_events || []).length === 0 ? (
                <p className="text-sm text-calm-500">No upcoming events scheduled.</p>
              ) : participation.upcoming_events.map(ev => (
                <div key={ev.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{ev.title}</p>
                    <p className="text-xs text-calm-500">{ev.event_date} · {ev.venue}</p>
                  </div>
                  <span className="badge bg-brand-50 text-brand-700">{ev.registered_count}/{ev.capacity}</span>
                </div>
              ))}
            </section>

            <section className="card p-6 space-y-3">
              <h2 className="font-semibold text-calm-900">Previous Events</h2>
              {(participation.previous_events || []).length === 0 ? (
                <p className="text-sm text-calm-500">No past events recorded yet.</p>
              ) : participation.previous_events.map(ev => (
                <div key={ev.id} className="rounded-xl border border-calm-200 p-3.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-sm text-calm-900">{ev.title}</p>
                    <p className="text-xs text-calm-500">{ev.event_date} · {ev.venue}</p>
                  </div>
                  <span className="badge bg-teal-50 text-teal-700"><CheckCircle2 size={12} /> {ev.attended_count} attended</span>
                </div>
              ))}
            </section>
          </div>
        </div>
      )}

      {/* SECTION: COORDINATOR PROFILE */}
      {section === 'profile' && (
        <form onSubmit={saveCoordinatorProfile} className="card p-6 max-w-xl space-y-4">
          <h2 className="font-semibold text-calm-900">Coordinator Account Profile</h2>
          <label className="block text-xs font-medium text-calm-700">
            Full Name
            <input className="input-field mt-1 py-2 text-sm" required value={profileForm.name} onChange={e => setProfileForm(p => ({ ...p, name: e.target.value }))} />
          </label>
          <label className="block text-xs font-medium text-calm-700">
            Department / Affiliation
            <input className="input-field mt-1 py-2 text-sm" value={profileForm.department} onChange={e => setProfileForm(p => ({ ...p, department: e.target.value }))} />
          </label>
          <label className="block text-xs font-medium text-calm-700">
            Contact Info
            <input className="input-field mt-1 py-2 text-sm" value={profileForm.contact_info} onChange={e => setProfileForm(p => ({ ...p, contact_info: e.target.value }))} />
          </label>
          <button type="submit" className="btn-primary text-sm"><Save size={15} /> Save Profile</button>
        </form>
      )}
    </div>
  )
}
