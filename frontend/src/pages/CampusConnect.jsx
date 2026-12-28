import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Calendar, MapPin, Clock3, Sparkles, Ticket, Users, Megaphone,
  Search, Heart, EyeOff, Flag, Send, ShieldCheck, CheckCircle2, LogOut
} from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api, resolveMediaUrl } from '../lib/api'

const INTEREST_CHOICES = [
  'Wellness', 'Mindfulness', 'Technical', 'Coding', 'Study groups',
  'Art', 'Literature', 'Creative writing', 'Volunteering', 'Social service',
  'Outdoors', 'Sports', 'Music', 'Photography', 'Entrepreneurship',
]

const CATEGORIES = [
  'All', 'Wellness and peer support', 'Technical', 'Art and creativity',
  'Social service', 'Cultural', 'Sports', 'Entrepreneurship',
]

const TABS = [
  { id: 'foryou', label: 'Smart Match For You' },
  { id: 'events', label: 'Campus Events' },
  { id: 'clubs', label: 'Clubs & Announcements' },
  { id: 'registrations', label: 'My Registrations' },
  { id: 'circles', label: 'Peer-Support Circles' },
]

export default function CampusConnect() {
  const { showToast } = useApp()
  const [searchParams, setSearchParams] = useSearchParams()
  const [tab, setTab] = useState(searchParams.get('tab') || 'foryou')

  const [recommendations, setRecommendations] = useState([])
  const [interests, setInterests] = useState([])
  const [events, setEvents] = useState([])
  const [clubs, setClubs] = useState([])
  const [announcements, setAnnouncements] = useState([])
  const [registrations, setRegistrations] = useState([])
  const [peerGroups, setPeerGroups] = useState([])

  const [category, setCategory] = useState('All')
  const [searchQ, setSearchQ] = useState('')
  const [loading, setLoading] = useState(true)

  // Active Peer Circle discussion
  const [activeGroup, setActiveGroup] = useState(null)
  const [groupPosts, setGroupPosts] = useState([])
  const [postText, setPostText] = useState('')
  const [reportingPostId, setReportingPostId] = useState(null)
  const [reportReason, setReportReason] = useState('')

  useEffect(() => {
    const t = searchParams.get('tab')
    if (t && TABS.some(x => x.id === t)) setTab(t)
  }, [searchParams])

  const switchTab = (next) => {
    setTab(next)
    setSearchParams({ tab: next })
  }

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [recRes, intRes, evRes, clubRes, annRes, regRes, grpRes] = await Promise.all([
        api.getCampusRecommendations(),
        api.getInterests(),
        api.getEvents(category, searchQ),
        api.getClubs(category, searchQ),
        api.getStudentAnnouncements(),
        api.getMyRegistrations(),
        api.getPeerGroups(),
      ])
      setRecommendations(recRes.recommendations || [])
      setInterests(intRes.interests || [])
      setEvents(evRes.events || [])
      setClubs(clubRes.clubs || [])
      setAnnouncements(annRes.announcements || [])
      setRegistrations(regRes.registrations || [])
      setPeerGroups(grpRes.groups || [])
    } catch (err) {
      showToast(err.message || 'Unable to load Campus Connect data.', 'error')
    } finally {
      setLoading(false)
    }
  }, [category, searchQ, showToast])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const toggleInterest = async (interest) => {
    const next = interests.includes(interest)
      ? interests.filter(i => i !== interest)
      : [...interests, interest]
    setInterests(next)
    try {
      await api.updateInterests(next)
      const recRes = await api.getCampusRecommendations()
      setRecommendations(recRes.recommendations || [])
    } catch (err) {
      showToast(err.message || 'Could not save interests.', 'error')
    }
  }

  const handleRegister = async (eventId, isRegistered) => {
    try {
      if (isRegistered) {
        await api.cancelEventRegistration(eventId)
        showToast('Event registration cancelled.', 'info')
      } else {
        const res = await api.registerForEvent(eventId)
        showToast(res.message || 'Registered for event!', 'success')
      }
      loadAll()
    } catch (err) {
      showToast(err.message || 'Action failed.', 'error')
    }
  }

  const handleSaveRec = async (eventId) => {
    try {
      const res = await api.toggleSaveEvent(eventId)
      showToast(res.saved ? 'Event saved' : 'Removed from saved', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not update saved state.', 'error')
    }
  }

  const handleHideRec = async (eventId) => {
    try {
      await api.hideRecommendedEvent(eventId)
      setRecommendations(prev => prev.filter(r => r.id !== eventId))
      showToast('Hidden from your recommendations.', 'info')
    } catch (err) {
      showToast(err.message || 'Could not hide event.', 'error')
    }
  }

  const handleJoinClub = async (clubId) => {
    try {
      const res = await api.joinClub(clubId)
      showToast(res.message || 'Membership request submitted.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not join club.', 'error')
    }
  }

  const openCircle = async (grp) => {
    setActiveGroup(grp)
    if (grp.membership_status !== 'approved') {
      setGroupPosts([])
      return
    }
    try {
      const res = await api.getPeerGroupPosts(grp.id)
      setGroupPosts(res.posts || [])
    } catch (err) {
      showToast(err.message || 'Could not load circle discussions.', 'error')
      setGroupPosts([])
    }
  }

  const handleJoinCircle = async (groupId) => {
    try {
      const res = await api.joinPeerGroup(groupId)
      showToast(res.message || 'Join request sent to circle moderator.', 'success')
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not request join.', 'error')
    }
  }

  const handleLeaveCircle = async (groupId) => {
    if (!window.confirm('Leave this peer-support circle?')) return
    try {
      await api.leavePeerGroup(groupId)
      showToast('Left circle.', 'info')
      if (activeGroup?.id === groupId) setActiveGroup(null)
      loadAll()
    } catch (err) {
      showToast(err.message || 'Could not leave circle.', 'error')
    }
  }

  const handleCreatePost = async (e) => {
    e.preventDefault()
    if (!activeGroup || !postText.trim()) return
    try {
      await api.createPeerGroupPost(activeGroup.id, { content: postText.trim() })
      setPostText('')
      const res = await api.getPeerGroupPosts(activeGroup.id)
      setGroupPosts(res.posts || [])
      showToast('Message posted.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not post message.', 'error')
    }
  }

  const submitReport = async (e) => {
    e.preventDefault()
    if (!reportingPostId || !reportReason.trim()) return
    try {
      await api.reportPeerGroupPost(reportingPostId, reportReason.trim())
      showToast('Report sent to circle moderators.', 'success')
      setReportingPostId(null)
      setReportReason('')
    } catch (err) {
      showToast(err.message || 'Could not submit report.', 'error')
    }
  }

  return (
    <div className="page-container max-w-6xl mx-auto fade-in space-y-6">
      {/* Header Banner */}
      <section className="card overflow-hidden bg-gradient-to-r from-brand-50 via-white to-teal-50 border-brand-100 p-6 sm:p-8">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 bg-white text-brand-700 px-3 py-1 rounded-full border border-brand-100 text-xs font-semibold uppercase tracking-wide mb-3">
              <Sparkles size={12} /> Campus Connect
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-calm-900">
              Clubs, Campus Events &amp; Moderated Peer Circles
            </h1>
            <p className="text-sm text-calm-600 mt-1.5 max-w-2xl">
              Discover activities matched purely to your chosen interests and department, join student clubs, and connect in moderated peer-support circles.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => switchTab('events')} className="btn-primary text-sm">
              Explore Events
            </button>
            <button onClick={() => switchTab('circles')} className="btn-secondary text-sm">
              <Users size={15} /> Peer Circles
            </button>
          </div>
        </div>
      </section>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-calm-200 pb-3">
        {TABS.map(t => (
          <button
            key={t.id}
            onClick={() => switchTab(t.id)}
            className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${
              tab === t.id ? 'bg-brand-600 text-white shadow-sm' : 'bg-white text-calm-600 border border-calm-200 hover:bg-calm-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: SMART MATCHING FOR YOU */}
      {tab === 'foryou' && (
        <div className="space-y-6">
          <div className="card p-5">
            <div className="flex items-start justify-between gap-4 mb-3">
              <div>
                <h2 className="font-semibold text-calm-900">Your Activity Interests</h2>
                <p className="text-xs text-calm-500">
                  Select topics you enjoy. Activity matching strictly uses interests, department, and event history — never mental-health check-ins or reflections.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {INTEREST_CHOICES.map(item => {
                const active = interests.includes(item)
                return (
                  <button
                    key={item}
                    type="button"
                    onClick={() => toggleInterest(item)}
                    className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-all ${
                      active ? 'bg-teal-600 text-white border-teal-600' : 'bg-calm-50 text-calm-700 border-calm-200 hover:border-teal-300'
                    }`}
                  >
                    {item}
                  </button>
                )
              })}
            </div>
          </div>

          <div>
            <h2 className="text-lg font-semibold text-calm-900 mb-3">Recommended Campus Activities</h2>
            {loading ? (
              <div className="grid md:grid-cols-3 gap-4">{[1, 2, 3].map(i => <div key={i} className="card h-56 animate-pulse bg-calm-100" />)}</div>
            ) : recommendations.length === 0 ? (
              <div className="card p-8 text-center text-sm text-calm-500">
                No upcoming recommendations right now. Try selecting interests above or browse all events.
              </div>
            ) : (
              <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
                {recommendations.map(ev => (
                  <article key={ev.id} className="card p-5 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="badge bg-brand-50 text-brand-700">{ev.category}</span>
                        <div className="flex items-center gap-1">
                          <button onClick={() => handleSaveRec(ev.id)} title="Save event" className={`p-1.5 rounded-lg ${ev.is_saved ? 'text-rose-600 bg-rose-50' : 'text-calm-400 hover:bg-calm-100'}`}>
                            <Heart size={14} fill={ev.is_saved ? 'currentColor' : 'none'} />
                          </button>
                          <button onClick={() => handleHideRec(ev.id)} title="Hide recommendation" className="p-1.5 rounded-lg text-calm-400 hover:bg-calm-100">
                            <EyeOff size={14} />
                          </button>
                        </div>
                      </div>
                      <h3 className="font-semibold text-calm-900 text-lg">{ev.title}</h3>
                      <p className="text-xs text-calm-500 mt-0.5">{ev.club_name}</p>
                      <p className="text-xs text-teal-700 bg-teal-50 rounded-lg px-2.5 py-1.5 mt-3">{ev.why_recommended}</p>
                      <div className="space-y-1 text-xs text-calm-600 mt-3">
                        <div className="flex items-center gap-2"><Calendar size={13} className="text-brand-500" /> {ev.event_date} · {ev.event_time}</div>
                        <div className="flex items-center gap-2"><MapPin size={13} className="text-brand-500" /> {ev.venue}</div>
                      </div>
                    </div>
                    <div className="mt-4 pt-3 border-t border-calm-100 flex justify-end">
                      <button
                        onClick={() => handleRegister(ev.id, ev.is_registered)}
                        className={ev.is_registered ? 'btn-secondary text-xs py-2 px-3' : 'btn-primary text-xs py-2 px-3'}
                      >
                        {ev.is_registered ? 'Cancel Registration' : 'Register'}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: ALL CAMPUS EVENTS */}
      {tab === 'events' && (
        <div className="space-y-5">
          <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
            <div className="relative flex-1 max-w-md">
              <Search size={15} className="absolute left-3.5 top-3.5 text-calm-400" />
              <input
                className="input-field pl-9 py-2.5 text-sm"
                placeholder="Search events by title or description..."
                value={searchQ}
                onChange={e => setSearchQ(e.target.value)}
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {CATEGORIES.map(c => (
                <button
                  key={c}
                  onClick={() => setCategory(c)}
                  className={`px-3 py-1.5 rounded-full text-xs font-medium ${
                    category === c ? 'bg-brand-600 text-white' : 'bg-white border border-calm-200 text-calm-600'
                  }`}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>

          {events.length === 0 ? (
            <div className="card p-10 text-center text-sm text-calm-500">No published events match your filter.</div>
          ) : (
            <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
              {events.map(ev => (
                <article key={ev.id} className="card overflow-hidden flex flex-col">
                  {ev.banner_url && (
                    <img src={resolveMediaUrl(ev.banner_url)} alt={ev.title} className="w-full h-44 object-cover" />
                  )}
                  <div className="p-5 flex-1 flex flex-col">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="badge bg-brand-50 text-brand-700">{ev.category}</span>
                      {ev.is_registered && <span className="badge bg-teal-50 text-teal-700">Registered</span>}
                    </div>
                    <h3 className="font-semibold text-calm-900 text-lg">{ev.title}</h3>
                    <p className="text-xs text-calm-500 mb-3">{ev.club_name}</p>
                    <div className="space-y-1.5 text-xs text-calm-700">
                      <div className="flex items-center gap-2"><Calendar size={13} className="text-brand-500" /> {ev.event_date}</div>
                      <div className="flex items-center gap-2"><Clock3 size={13} className="text-brand-500" /> {ev.event_time}</div>
                      <div className="flex items-center gap-2"><MapPin size={13} className="text-brand-500" /> {ev.venue}</div>
                    </div>
                    <p className="text-sm text-calm-600 mt-3 flex-1">{ev.description}</p>
                    <div className="mt-4 pt-3 border-t border-calm-100 flex items-center justify-between">
                      <span className="text-xs text-calm-500">{ev.spots_remaining} of {ev.capacity} spots left</span>
                      <button
                        onClick={() => handleRegister(ev.id, ev.is_registered)}
                        disabled={!ev.is_registered && ev.spots_remaining === 0}
                        className={ev.is_registered ? 'btn-secondary text-xs py-1.5 px-3' : 'btn-primary text-xs py-1.5 px-3'}
                      >
                        {ev.is_registered ? 'Cancel' : ev.spots_remaining === 0 ? 'Full' : 'Register'}
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: CLUBS & ANNOUNCEMENTS */}
      {tab === 'clubs' && (
        <div className="grid lg:grid-cols-3 gap-6 items-start">
          <div className="lg:col-span-2 space-y-4">
            <h2 className="font-semibold text-calm-900">Approved Student Clubs</h2>
            <div className="grid sm:grid-cols-2 gap-4">
              {clubs.map(club => (
                <article key={club.id} className="card p-5 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="badge bg-brand-50 text-brand-700">{club.category}</span>
                      <span className="text-xs text-calm-400">{club.member_count} members</span>
                    </div>
                    <h3 className="font-semibold text-calm-900">{club.name}</h3>
                    <p className="text-xs text-calm-500 mt-0.5">{club.department} · {club.meeting_schedule}</p>
                    <p className="text-sm text-calm-600 mt-3">{club.description}</p>
                  </div>
                  <div className="mt-4 pt-3 border-t border-calm-100 flex items-center justify-between">
                    <span className="text-xs text-calm-500">{club.contact_email}</span>
                    {club.membership_status === 'approved' ? (
                      <span className="badge bg-teal-50 text-teal-700"><CheckCircle2 size={12} /> Member</span>
                    ) : club.membership_status === 'pending' ? (
                      <span className="badge bg-amber-50 text-amber-700">Pending Approval</span>
                    ) : (
                      <button onClick={() => handleJoinClub(club.id)} className="btn-primary text-xs py-1.5 px-3">
                        Request to Join
                      </button>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </div>

          <aside className="card p-5">
            <div className="flex items-center gap-2 mb-4">
              <Megaphone size={17} className="text-brand-600" />
              <h2 className="font-semibold text-calm-900">Club Announcements</h2>
            </div>
            {announcements.length === 0 ? (
              <p className="text-sm text-calm-500 py-4">Join a club or register for an event to receive club announcements here.</p>
            ) : (
              <div className="space-y-3">
                {announcements.map(ann => (
                  <div key={ann.id} className="rounded-xl border border-calm-100 bg-calm-50 p-3">
                    <p className="text-[11px] font-semibold text-brand-700">{ann.club_name}</p>
                    <p className="text-sm font-semibold text-calm-900 mt-0.5">{ann.title}</p>
                    <p className="text-xs text-calm-600 mt-1">{ann.message}</p>
                    <p className="text-[10px] text-calm-400 mt-1.5">{new Date(ann.created_at).toLocaleDateString()}</p>
                  </div>
                ))}
              </div>
            )}
          </aside>
        </div>
      )}

      {/* TAB 4: MY REGISTRATIONS */}
      {tab === 'registrations' && (
        <div className="card p-6">
          <div className="flex items-center gap-2 mb-4">
            <Ticket size={18} className="text-brand-600" />
            <h2 className="font-semibold text-calm-900">Your Event Registrations &amp; Participation History</h2>
          </div>
          {registrations.length === 0 ? (
            <p className="text-sm text-calm-500 py-6">You haven&apos;t registered for any campus events yet.</p>
          ) : (
            <div className="space-y-3">
              {registrations.map(r => (
                <div key={r.id} className="rounded-xl border border-calm-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-calm-900">{r.event_title}</p>
                    <p className="text-xs text-calm-500 mt-0.5">{r.club_name} · {r.event_date} ({r.event_time}) · {r.venue}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`badge capitalize ${
                      r.status === 'attended' ? 'bg-teal-50 text-teal-700' :
                      r.status === 'cancelled' ? 'bg-calm-200 text-calm-600' :
                      'bg-brand-50 text-brand-700'
                    }`}>{r.status}</span>
                    {r.status === 'registered' && (
                      <button onClick={() => handleRegister(r.event_id, true)} className="btn-secondary text-xs py-1 px-2.5">Cancel</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 5: MODERATED PEER-SUPPORT CIRCLES */}
      {tab === 'circles' && (
        <div className="grid lg:grid-cols-5 gap-6 items-start">
          <div className="lg:col-span-2 space-y-3">
            <div className="rounded-xl bg-teal-50 border border-teal-200 p-3.5 text-xs text-teal-900 flex items-start gap-2">
              <ShieldCheck size={16} className="shrink-0 mt-0.5 text-teal-700" />
              <span>Peer-support circles are moderated by staff. Private assessments and reflections are never shared here.</span>
            </div>
            {peerGroups.map(grp => (
              <div
                key={grp.id}
                onClick={() => openCircle(grp)}
                className={`card p-4 cursor-pointer transition-all ${activeGroup?.id === grp.id ? 'ring-2 ring-brand-500 border-brand-300' : 'hover:border-calm-300'}`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-sm text-calm-900">{grp.name}</h3>
                    <p className="text-xs text-calm-500 mt-0.5">{grp.topic} · {grp.member_count} members</p>
                  </div>
                  {grp.membership_status && (
                    <span className={`badge capitalize ${grp.membership_status === 'approved' ? 'bg-teal-50 text-teal-700' : 'bg-amber-50 text-amber-700'}`}>
                      {grp.membership_status}
                    </span>
                  )}
                </div>
                <p className="text-xs text-calm-600 mt-2">{grp.description}</p>
                <div className="mt-3 flex gap-2" onClick={e => e.stopPropagation()}>
                  {grp.membership_status === 'approved' ? (
                    <>
                      <button onClick={() => openCircle(grp)} className="btn-primary text-xs py-1.5 px-3">Open Discussion</button>
                      <button onClick={() => handleLeaveCircle(grp.id)} className="btn-ghost text-xs py-1.5 px-2.5"><LogOut size={12} /> Leave</button>
                    </>
                  ) : grp.membership_status === 'pending' ? (
                    <span className="text-xs text-amber-700 font-medium">Awaiting moderator approval</span>
                  ) : (
                    <button onClick={() => handleJoinCircle(grp.id)} className="btn-secondary text-xs py-1.5 px-3">Request to Join</button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <section className="card p-6 lg:col-span-3">
            {!activeGroup ? (
              <div className="py-12 text-center text-sm text-calm-500">
                Select a peer-support circle on the left to view its guidelines and moderated discussion.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="border-b border-calm-100 pb-3">
                  <h2 className="font-bold text-calm-900 text-lg">{activeGroup.name}</h2>
                  <p className="text-xs text-calm-600 mt-1"><strong>Guidelines:</strong> {activeGroup.guidelines}</p>
                </div>

                {activeGroup.membership_status !== 'approved' ? (
                  <div className="p-6 rounded-xl bg-calm-50 text-center space-y-3">
                    <p className="text-sm text-calm-600">
                      {activeGroup.membership_status === 'pending'
                        ? 'Your request is pending moderator approval. Discussions unlock once approved.'
                        : 'Join this moderated peer circle to read and participate in discussions.'}
                    </p>
                    {!activeGroup.membership_status && (
                      <button onClick={() => handleJoinCircle(activeGroup.id)} className="btn-primary text-xs">Request to Join</button>
                    )}
                  </div>
                ) : (
                  <>
                    <form onSubmit={handleCreatePost} className="flex gap-2">
                      <input
                        className="input-field py-2.5 text-sm flex-1"
                        placeholder="Share supportive encouragement or study tips..."
                        value={postText}
                        onChange={e => setPostText(e.target.value)}
                        maxLength={2000}
                      />
                      <button className="btn-primary text-sm px-4"><Send size={15} /></button>
                    </form>

                    <div className="space-y-3 max-h-96 overflow-y-auto">
                      {groupPosts.length === 0 ? (
                        <p className="text-sm text-calm-400 text-center py-6">No posts in this circle yet. Start the conversation kindly!</p>
                      ) : groupPosts.map(post => (
                        <div key={post.id} className="rounded-xl border border-calm-200 bg-calm-50/50 p-3.5">
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-semibold text-calm-900">{post.author_name}</span>
                              {post.author_role !== 'student' && (
                                <span className="badge bg-brand-50 text-brand-700 text-[10px] capitalize">{post.author_role}</span>
                              )}
                              {post.is_announcement && <span className="badge bg-amber-50 text-amber-700 text-[10px]">Moderator Note</span>}
                            </div>
                            <button
                              type="button"
                              onClick={() => setReportingPostId(post.id)}
                              className="text-calm-400 hover:text-red-600 p-1"
                              title="Report inappropriate content"
                            >
                              <Flag size={13} />
                            </button>
                          </div>
                          <p className="text-sm text-calm-700 mt-1.5 whitespace-pre-wrap">{post.content}</p>
                          <p className="text-[10px] text-calm-400 mt-1.5">{new Date(post.created_at).toLocaleString()}</p>
                        </div>
                      ))}
                    </div>

                    {reportingPostId && (
                      <form onSubmit={submitReport} className="rounded-xl border border-red-200 bg-red-50 p-3.5 space-y-2">
                        <p className="text-xs font-semibold text-red-900">Report Post to Moderators</p>
                        <input
                          required
                          minLength={3}
                          className="input-field py-2 text-xs"
                          placeholder="Reason for reporting (e.g. disrespectful or unsafe content)"
                          value={reportReason}
                          onChange={e => setReportReason(e.target.value)}
                        />
                        <div className="flex gap-2">
                          <button type="submit" className="btn-primary text-xs py-1.5 px-3 bg-red-600 hover:bg-red-700">Submit Report</button>
                          <button type="button" onClick={() => setReportingPostId(null)} className="btn-secondary text-xs py-1.5 px-3">Cancel</button>
                        </div>
                      </form>
                    )}
                  </>
                )}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  )
}
