import { useEffect, useState } from 'react'
import { CalendarClock, CheckCircle2, Clock, RefreshCw, Send, UserCheck, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'

const today = new Date().toISOString().slice(0, 10)
const FALLBACK_SLOTS = ['09:30 AM', '10:30 AM', '11:30 AM', '02:00 PM', '03:00 PM', '04:00 PM']

export default function AppointmentRequest() {
  const { showToast } = useApp()
  const [counsellors, setCounsellors] = useState([])
  const [appointments, setAppointments] = useState([])
  const [selectedCounsellorId, setSelectedCounsellorId] = useState('')
  const [preferredDate, setPreferredDate] = useState('')
  const [availableSlots, setAvailableSlots] = useState(FALLBACK_SLOTS)
  const [bookedSlots, setBookedSlots] = useState([])
  const [isDateBlocked, setIsDateBlocked] = useState(false)
  const [preferredTime, setPreferredTime] = useState('')
  const [mode, setMode] = useState('in-person')
  const [reason, setReason] = useState('Academic stress & study balance')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  const [loading, setLoading] = useState(false)

  // Reschedule modal/inline state
  const [rescheduleId, setRescheduleId] = useState(null)
  const [newDate, setNewDate] = useState('')
  const [newTime, setNewTime] = useState('')

  const loadData = async () => {
    try {
      const [cRes, aRes] = await Promise.all([api.listCounsellors(), api.getAppointments()])
      const list = cRes.counsellors || []
      setCounsellors(list)
      if (!selectedCounsellorId && list.length > 0) {
        setSelectedCounsellorId(list[0].id)
      }
      setAppointments(aRes.appointments || [])
    } catch (err) {
      setError(err.message || 'Unable to load counsellors or appointments.')
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  useEffect(() => {
    if (!selectedCounsellorId || !preferredDate) {
      setAvailableSlots(FALLBACK_SLOTS)
      setBookedSlots([])
      setIsDateBlocked(false)
      return
    }
    api.getCounsellorDateSlots(selectedCounsellorId, preferredDate)
      .then(res => {
        setIsDateBlocked(Boolean(res.is_blocked))
        setBookedSlots(res.booked_slots || [])
        setAvailableSlots(res.available_slots?.length ? res.available_slots : FALLBACK_SLOTS.filter(t => !(res.booked_slots || []).includes(t)))
      })
      .catch(() => {
        setAvailableSlots(FALLBACK_SLOTS)
      })
  }, [selectedCounsellorId, preferredDate])

  const selectedCounsellor = counsellors.find(c => c.id === selectedCounsellorId)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setSent(false)
    setLoading(true)
    try {
      await api.createAppointment({
        counsellor_id: selectedCounsellorId || undefined,
        counselor: selectedCounsellor?.name || 'Student Counselling Services',
        preferred_date: preferredDate,
        preferred_time: preferredTime,
        reason,
        mode,
        message,
      })
      setSent(true)
      setPreferredTime('')
      setMessage('')
      showToast('Appointment request sent to counsellor.', 'success')
      await loadData()
    } catch (requestError) {
      setError(requestError.message || 'Could not send your request.')
    } finally {
      setLoading(false)
    }
  }

  const handleCancel = async (id) => {
    if (!window.confirm('Cancel this appointment request?')) return
    try {
      await api.studentActAppointment(id, { action: 'cancel' })
      showToast('Appointment cancelled.', 'success')
      loadData()
    } catch (err) {
      showToast(err.message || 'Could not cancel.', 'error')
    }
  }

  const handleReschedule = async (e) => {
    e.preventDefault()
    if (!rescheduleId || !newDate || !newTime) return
    try {
      await api.studentActAppointment(rescheduleId, {
        action: 'reschedule',
        preferred_date: newDate,
        preferred_time: newTime,
      })
      showToast('Reschedule request sent.', 'success')
      setRescheduleId(null)
      setNewDate('')
      setNewTime('')
      loadData()
    } catch (err) {
      showToast(err.message || 'Reschedule failed.', 'error')
    }
  }

  return (
    <div className="page-container max-w-6xl fade-in">
      <div className="mb-7">
        <div className="w-11 h-11 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center mb-4">
          <CalendarClock size={21} />
        </div>
        <h1 className="section-title mb-2">Counselling Appointments</h1>
        <p className="text-sm text-calm-500">
          Choose an approved campus counsellor, pick an open slot, and track live status updates.
        </p>
      </div>

      {/* Counsellors Directory */}
      {counsellors.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
          {counsellors.map(c => {
            const active = c.id === selectedCounsellorId
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedCounsellorId(c.id)}
                className={`card p-4 text-left transition-all ${active ? 'ring-2 ring-brand-500 border-brand-300 bg-brand-50/30' : 'hover:border-calm-300'}`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-calm-900 text-sm">{c.name}</p>
                    <p className="text-xs text-calm-500">{c.designation} · {c.department}</p>
                  </div>
                  {active && <UserCheck size={16} className="text-brand-600 shrink-0" />}
                </div>
                <p className="text-xs text-calm-600 mt-2 line-clamp-2">{c.bio}</p>
                <p className="text-[11px] text-teal-700 mt-2 font-medium">{c.availability_summary}</p>
                <div className="flex flex-wrap gap-1 mt-2">
                  {(c.areas_of_support || []).slice(0, 3).map(area => (
                    <span key={area} className="badge bg-calm-100 text-calm-600 text-[10px]">{area}</span>
                  ))}
                </div>
              </button>
            )
          })}
        </div>
      )}

      <div className="grid lg:grid-cols-5 gap-6 items-start">
        <form onSubmit={submit} className="card p-6 space-y-4 lg:col-span-3">
          <h2 className="font-semibold text-calm-900">Request a Session</h2>

          <div className="grid sm:grid-cols-2 gap-4">
            <label className="block text-sm font-medium text-calm-700">
              Counsellor
              <select
                className="input-field mt-1.5"
                value={selectedCounsellorId}
                onChange={e => setSelectedCounsellorId(e.target.value)}
              >
                {counsellors.map(c => (
                  <option key={c.id} value={c.id}>{c.name} ({c.department})</option>
                ))}
              </select>
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Session mode
              <select className="input-field mt-1.5" value={mode} onChange={e => setMode(e.target.value)}>
                <option value="in-person">In-person (Wellness Centre)</option>
                <option value="online">Online video session</option>
              </select>
            </label>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <label className="block text-sm font-medium text-calm-700">
              Preferred date
              <input
                className="input-field mt-1.5"
                type="date"
                min={today}
                required
                value={preferredDate}
                onChange={e => { setPreferredDate(e.target.value); setPreferredTime('') }}
              />
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Available time slot
              <select
                className="input-field mt-1.5"
                required
                disabled={isDateBlocked}
                value={preferredTime}
                onChange={e => setPreferredTime(e.target.value)}
              >
                <option value="">{isDateBlocked ? 'Counsellor unavailable on this date' : 'Select an available slot'}</option>
                {availableSlots.map(slot => (
                  <option key={slot} value={slot}>{slot}</option>
                ))}
              </select>
              {bookedSlots.length > 0 && (
                <span className="text-[11px] text-calm-400 mt-1 block">Booked slots hidden: {bookedSlots.join(', ')}</span>
              )}
            </label>
          </div>

          <label className="block text-sm font-medium text-calm-700">
            Primary topic
            <input className="input-field mt-1.5" required maxLength={160} value={reason} onChange={e => setReason(e.target.value)} />
          </label>

          <label className="block text-sm font-medium text-calm-700">
            Anything you would like the counsellor to know? <span className="font-normal text-calm-400">(optional)</span>
            <textarea
              className="input-field mt-1.5 min-h-24 resize-y"
              maxLength={2000}
              value={message}
              onChange={e => setMessage(e.target.value)}
              placeholder="Share only what you feel comfortable sharing."
            />
          </label>

          {error && <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2.5">{error}</p>}
          {sent && <p role="status" className="flex items-center gap-2 text-sm text-green-800 bg-green-50 border border-green-200 rounded-xl px-3 py-2.5"><CheckCircle2 size={16} /> Request sent to {selectedCounsellor?.name || 'the counsellor'}.</p>}

          <button className="btn-primary justify-center w-full sm:w-auto" disabled={loading || isDateBlocked || !preferredDate || !preferredTime}>
            <Send size={15} /> {loading ? 'Sending…' : 'Send appointment request'}
          </button>
          <p className="text-xs text-calm-400">Not an emergency service. For urgent help, call 112, 14416 (Tele-MANAS), or 988.</p>
        </form>

        {/* Appointments History & Actions */}
        <section className="card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-calm-900">Your Appointments</h2>
              <p className="text-xs text-calm-400">Live status synchronized with your counsellor</p>
            </div>
            <button onClick={loadData} className="p-1.5 rounded-lg text-calm-400 hover:text-calm-700"><RefreshCw size={14} /></button>
          </div>

          {appointments.length === 0 ? (
            <p className="text-sm text-calm-500 py-6 text-center">No appointment requests yet.</p>
          ) : (
            <div className="space-y-3 max-h-[520px] overflow-y-auto pr-1">
              {appointments.map(item => (
                <div key={item.id} className="border border-calm-200 rounded-xl p-3.5 bg-calm-50/50">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-calm-900">{item.counselor}</p>
                      <p className="text-xs text-calm-500 mt-0.5">{item.preferred_date} · {item.preferred_time} ({item.mode})</p>
                    </div>
                    <span className={`badge text-[11px] ${
                      item.status === 'CONFIRMED' ? 'bg-teal-50 text-teal-700' :
                      item.status === 'COMPLETED' ? 'bg-green-50 text-green-700' :
                      item.status === 'CANCELLED' ? 'bg-calm-200 text-calm-600' :
                      'bg-amber-50 text-amber-700'
                    }`}>{item.status}</span>
                  </div>
                  {item.reason && <p className="text-xs text-calm-600 mt-1.5">{item.reason}</p>}
                  {item.counsellor_response && (
                    <p className="text-xs text-brand-800 bg-brand-50 rounded-lg px-2.5 py-1.5 mt-2">
                      <strong>Counsellor note:</strong> {item.counsellor_response}
                    </p>
                  )}
                  {item.suggested_date && (
                    <p className="text-xs text-amber-800 bg-amber-50 rounded-lg px-2.5 py-1.5 mt-2">
                      Suggested new slot: {item.suggested_date} ({item.suggested_time})
                    </p>
                  )}
                  {['REQUESTED', 'CONFIRMED', 'RESCHEDULE_REQUESTED'].includes(item.status) && (
                    <div className="flex gap-2 mt-3 pt-2 border-t border-calm-100">
                      <button
                        type="button"
                        onClick={() => { setRescheduleId(item.id); setNewDate(item.suggested_date || item.preferred_date); setNewTime(item.suggested_time || item.preferred_time) }}
                        className="btn-secondary text-[11px] py-1 px-2.5"
                      >
                        <Clock size={11} /> Reschedule
                      </button>
                      <button
                        type="button"
                        onClick={() => handleCancel(item.id)}
                        className="btn-ghost text-[11px] py-1 px-2.5 text-red-600 hover:bg-red-50"
                      >
                        <XCircle size={11} /> Cancel
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {rescheduleId && (
            <form onSubmit={handleReschedule} className="mt-4 p-3.5 rounded-xl border border-brand-200 bg-brand-50/40 space-y-2.5">
              <p className="text-xs font-semibold text-brand-900">Request New Time</p>
              <input type="date" min={today} required className="input-field py-1.5 text-xs" value={newDate} onChange={e => setNewDate(e.target.value)} />
              <select required className="input-field py-1.5 text-xs" value={newTime} onChange={e => setNewTime(e.target.value)}>
                <option value="">Choose time</option>
                {Array.from(new Set([...(newTime ? [newTime] : []), ...FALLBACK_SLOTS])).map(s => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
              <div className="flex gap-2">
                <button type="submit" className="btn-primary text-xs py-1.5 px-3">Confirm Reschedule</button>
                <button type="button" onClick={() => setRescheduleId(null)} className="btn-secondary text-xs py-1.5 px-3">Close</button>
              </div>
            </form>
          )}
        </section>
      </div>
    </div>
  )
}
