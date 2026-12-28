import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts'
import {
  Calendar, ChevronLeft, ChevronRight, Plus, Shield, Trash2, Edit3,
  CheckCircle2, Clock, BellRing, Target
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import SupportJourneyTimeline from '../components/SupportJourneyTimeline'

const MOOD_OPTIONS = [
  { label: 'Peaceful', score: 4, color: 'bg-teal-100 text-teal-800 border-teal-300' },
  { label: 'Happy', score: 4, color: 'bg-amber-100 text-amber-800 border-amber-300' },
  { label: 'Excited', score: 4, color: 'bg-violet-100 text-violet-800 border-violet-300' },
  { label: 'Okay', score: 3, color: 'bg-slate-100 text-slate-800 border-slate-300' },
  { label: 'Stressed', score: 2, color: 'bg-rose-100 text-rose-800 border-rose-300' },
  { label: 'Overwhelmed', score: 1, color: 'bg-orange-100 text-orange-800 border-orange-300' },
  { label: 'Sad', score: 2, color: 'bg-blue-100 text-blue-800 border-blue-300' },
  { label: 'Lonely', score: 2, color: 'bg-indigo-100 text-indigo-800 border-indigo-300' },
  { label: 'Anxious', score: 2, color: 'bg-fuchsia-100 text-fuchsia-800 border-fuchsia-300' },
  { label: 'Exhausted', score: 1, color: 'bg-zinc-200 text-zinc-800 border-zinc-300' },
]

function moodBadgeColor(mood) {
  return MOOD_OPTIONS.find(m => m.label.toLowerCase() === (mood || '').toLowerCase())?.color || 'bg-brand-100 text-brand-800 border-brand-200'
}

export default function Progress() {
  const { showToast } = useApp()
  const [range, setRange] = useState('30d')
  const [customStart, setCustomStart] = useState('')
  const [customEnd, setCustomEnd] = useState('')
  const [chartMode, setChartMode] = useState('weekly') // weekly | daily
  const [progress, setProgress] = useState(null)
  const [journey, setJourney] = useState([])
  const [followups, setFollowups] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Mood Calendar state
  const [calMonth, setCalMonth] = useState(() => {
    const d = new Date()
    return new Date(d.getFullYear(), d.getMonth(), 1)
  })
  const [selectedDay, setSelectedDay] = useState(new Date().toISOString().slice(0, 10))
  const [dayForm, setDayForm] = useState({ mood_label: 'Okay', mood_score: 3, academic_pressure: 3, note: '' })
  const [savingDay, setSavingDay] = useState(false)

  // Follow-up create form
  const [fuFreq, setFuFreq] = useState('weekly')
  const [fuDate, setFuDate] = useState('')
  const [fuMsg, setFuMsg] = useState("Hi! Check in for 2 minutes on how your week is going.")

  // Goal create form
  const [goalTitle, setGoalTitle] = useState('')
  const [goalTarget, setGoalTarget] = useState(5)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [pRes, jRes, fRes] = await Promise.all([
        api.getStudentProgress(range, customStart, customEnd),
        api.getJourney(),
        api.getStudentFollowUps(),
      ])
      setProgress(pRes)
      setJourney(jRes.events || [])
      setFollowups(fRes.followups || [])
    } catch (err) {
      setError(err.message || 'Unable to load progress data.')
    } finally {
      setLoading(false)
    }
  }, [range, customStart, customEnd])

  useEffect(() => {
    if (range === 'custom' && (!customStart || !customEnd)) return
    loadData()
  }, [loadData, range, customStart, customEnd])

  const dayMap = useMemo(() => {
    const map = {}
    for (const d of progress?.calendar_days || []) {
      map[d.date] = d
    }
    return map
  }, [progress])

  useEffect(() => {
    const existing = dayMap[selectedDay]
    if (existing && existing.id) {
      setDayForm({
        mood_label: existing.mood || 'Okay',
        mood_score: existing.mood_score || 3,
        academic_pressure: existing.academic_pressure || 3,
        note: existing.note || '',
      })
    } else {
      setDayForm({ mood_label: 'Okay', mood_score: 3, academic_pressure: 3, note: '' })
    }
  }, [selectedDay, dayMap])

  const calendarCells = useMemo(() => {
    const yr = calMonth.getFullYear()
    const mo = calMonth.getMonth()
    const firstDow = new Date(yr, mo, 1).getDay() // 0=Sun
    const daysInMonth = new Date(yr, mo + 1, 0).getDate()
    const cells = []
    for (let i = 0; i < firstDow; i++) cells.push(null)
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${yr}-${String(mo + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`
      cells.push({ day: d, iso, entry: dayMap[iso] || null })
    }
    return cells
  }, [calMonth, dayMap])

  const selectedEntry = dayMap[selectedDay]

  const saveDayMood = async (e) => {
    e.preventDefault()
    setSavingDay(true)
    try {
      if (selectedEntry?.id) {
        await api.updateCheckIn(selectedEntry.id, {
          mood_label: dayForm.mood_label,
          mood_score: Number(dayForm.mood_score),
          academic_pressure: Number(dayForm.academic_pressure),
          note: dayForm.note,
        })
        showToast('Daily mood entry updated.', 'success')
      } else {
        await api.submitCheckIn({
          cadence: 'daily',
          checkin_date: selectedDay,
          mood_label: dayForm.mood_label,
          mood: Number(dayForm.mood_score),
          academic_pressure: Number(dayForm.academic_pressure),
          note: dayForm.note,
        })
        showToast('Daily mood recorded.', 'success')
      }
      await loadData()
    } catch (err) {
      showToast(err.message || 'Could not save mood entry.', 'error')
    } finally {
      setSavingDay(false)
    }
  }

  const deleteDayMood = async () => {
    if (!selectedEntry?.id) return
    if (!window.confirm(`Delete your mood entry for ${selectedDay}?`)) return
    try {
      await api.deleteCheckIn(selectedEntry.id)
      showToast('Mood entry deleted.', 'success')
      await loadData()
    } catch (err) {
      showToast(err.message || 'Could not delete mood entry.', 'error')
    }
  }

  const createFollowUp = async (e) => {
    e.preventDefault()
    try {
      await api.createStudentFollowUp({
        frequency: fuFreq,
        due_date: fuDate || undefined,
        prompt_message: fuMsg,
      })
      showToast('Follow-up reminder scheduled.', 'success')
      setFuDate('')
      loadData()
    } catch (err) {
      showToast(err.message || 'Failed to schedule reminder.', 'error')
    }
  }

  const actFollowUp = async (id, action) => {
    try {
      await api.actOnFollowUp(id, { action, snooze_days: 2 })
      showToast('Reminder updated.', 'success')
      loadData()
    } catch (err) {
      showToast(err.message || 'Update failed.', 'error')
    }
  }

  const addGoal = async (e) => {
    e.preventDefault()
    if (!goalTitle.trim()) return
    try {
      await api.createGoal({ title: goalTitle.trim(), category: 'Well-being', target_count: Number(goalTarget) })
      setGoalTitle('')
      showToast('Personal goal added.', 'success')
      loadData()
    } catch (err) {
      showToast(err.message || 'Failed to add goal.', 'error')
    }
  }

  const incrementGoal = async (g) => {
    try {
      await api.updateGoal(g.id, { current_count: g.current_count + 1 })
      loadData()
    } catch (err) {
      showToast(err.message || 'Could not update goal.', 'error')
    }
  }

  const removeGoal = async (id) => {
    try {
      await api.deleteGoal(id)
      loadData()
    } catch (err) {
      showToast(err.message || 'Could not delete goal.', 'error')
    }
  }

  const summary = progress?.summary || {}
  const chartData = chartMode === 'weekly' ? (progress?.weekly_trends || []) : (progress?.daily_series || [])
  const xKey = chartMode === 'weekly' ? 'week' : 'date'

  return (
    <div className="page-container fade-in space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="section-title mb-1">Your Well-being Journey &amp; Mood Calendar</h1>
          <p className="text-calm-500 text-sm">Self-reported trends, daily mood calendar, support timeline, and reminders — strictly private to you.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            ['7d', '7 Days'],
            ['30d', '30 Days'],
            ['3m', '3 Months'],
            ['custom', 'Custom'],
          ].map(([key, label]) => (
            <button
              key={key}
              onClick={() => setRange(key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
                range === key ? 'bg-brand-600 text-white' : 'bg-white border border-calm-200 text-calm-600'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {range === 'custom' && (
        <div className="card p-4 flex flex-wrap items-center gap-3">
          <label className="text-xs font-medium text-calm-600">
            Start <input type="date" className="input-field py-1.5 text-xs ml-2 w-auto inline" value={customStart} onChange={e => setCustomStart(e.target.value)} />
          </label>
          <label className="text-xs font-medium text-calm-600">
            End <input type="date" className="input-field py-1.5 text-xs ml-2 w-auto inline" value={customEnd} onChange={e => setCustomEnd(e.target.value)} />
          </label>
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      {/* Summary KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label: 'Avg Well-being', value: summary.avg_wellbeing != null ? `${summary.avg_wellbeing}/5` : '—', desc: 'Selected range', color: 'text-brand-600' },
          { label: 'Avg Academic Pressure', value: summary.avg_academic_pressure != null ? `${summary.avg_academic_pressure}/5` : '—', desc: 'Lower is lighter', color: 'text-amber-600' },
          { label: 'Check-ins Done', value: summary.total_checkins ?? 0, desc: 'Entries in range', color: 'text-teal-600' },
          { label: 'Activities & Sessions', value: (summary.completed_activities ?? 0) + (summary.completed_sessions ?? 0), desc: 'Support actions', color: 'text-purple-600' },
        ].map(s => (
          <div key={s.label} className="card p-4">
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            <p className="text-sm font-medium text-calm-800 mt-0.5">{s.label}</p>
            <p className="text-xs text-calm-400">{s.desc}</p>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="card p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="font-semibold text-calm-900">Well-being &amp; Stress Patterns</h2>
            <p className="text-xs text-calm-400">Switch between weekly averages and daily check-ins (scale 1–5)</p>
          </div>
          <div className="flex gap-1 bg-calm-100 p-1 rounded-lg w-fit">
            {['weekly', 'daily'].map(m => (
              <button
                key={m}
                onClick={() => setChartMode(m)}
                className={`px-3 py-1 rounded-md text-xs font-semibold capitalize ${chartMode === m ? 'bg-white text-calm-900 shadow-sm' : 'text-calm-500'}`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>
        {loading ? (
          <div className="h-56 bg-calm-100 rounded-xl animate-pulse" />
        ) : chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <YAxis domain={[1, 5]} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ border: '1px solid #e2e8f0', borderRadius: '10px', fontSize: '12px' }} />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Line type="monotone" dataKey="wellbeing" name="Well-being" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="academic_pressure" name="Academic Pressure" stroke="#f59e0b" strokeWidth={2} strokeDasharray="4 4" dot={{ r: 3 }} />
              <Line type="monotone" dataKey="stress" name="Stress" stroke="#ec4899" strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-44 flex items-center justify-center bg-calm-50 rounded-xl text-sm text-calm-500">
            No check-ins recorded in this time window yet. Use the Daily Mood Calendar below to log today&apos;s mood.
          </div>
        )}
      </div>

      {/* Daily Mood Calendar */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Calendar size={18} className="text-brand-600" />
              <h2 className="font-semibold text-calm-900">Daily Mood Calendar</h2>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCalMonth(d => new Date(d.getFullYear(), d.getMonth() - 1, 1))}
                className="p-1.5 rounded-lg border border-calm-200 hover:bg-calm-50"
                aria-label="Previous month"
              >
                <ChevronLeft size={16} />
              </button>
              <span className="text-sm font-semibold text-calm-800 min-w-32 text-center">
                {calMonth.toLocaleString('default', { month: 'long', year: 'numeric' })}
              </span>
              <button
                type="button"
                onClick={() => setCalMonth(d => new Date(d.getFullYear(), d.getMonth() + 1, 1))}
                className="p-1.5 rounded-lg border border-calm-200 hover:bg-calm-50"
                aria-label="Next month"
              >
                <ChevronRight size={16} />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-semibold text-calm-400 mb-2">
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(d => <div key={d}>{d}</div>)}
          </div>
          <div className="grid grid-cols-7 gap-1.5">
            {calendarCells.map((cell, idx) => {
              if (!cell) return <div key={`empty-${idx}`} className="h-14" />
              const isSelected = cell.iso === selectedDay
              return (
                <button
                  key={cell.iso}
                  type="button"
                  onClick={() => setSelectedDay(cell.iso)}
                  className={`h-14 rounded-xl border p-1.5 text-left flex flex-col justify-between transition-all ${
                    isSelected
                      ? 'ring-2 ring-brand-500 border-brand-400 bg-brand-50/40'
                      : 'border-calm-200 bg-white hover:bg-calm-50'
                  }`}
                >
                  <span className="text-[11px] font-semibold text-calm-700">{cell.day}</span>
                  {cell.entry && (
                    <span className={`text-[10px] px-1.5 py-0.5 rounded-md border truncate font-medium ${moodBadgeColor(cell.entry.mood)}`}>
                      {cell.entry.mood}
                    </span>
                  )}
                </button>
              )
            })}
          </div>
        </div>

        {/* Selected Day Mood Editor */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">Selected Date</p>
              <h3 className="font-bold text-calm-900">{selectedDay}</h3>
            </div>
            {selectedEntry?.id && (
              <button
                type="button"
                onClick={deleteDayMood}
                className="p-2 rounded-lg text-calm-400 hover:text-red-600 hover:bg-red-50"
                title="Delete entry"
              >
                <Trash2 size={16} />
              </button>
            )}
          </div>

          <form onSubmit={saveDayMood} className="space-y-3">
            <label className="block text-xs font-medium text-calm-700">
              Mood
              <select
                className="input-field mt-1 py-2 text-sm"
                value={dayForm.mood_label}
                onChange={e => {
                  const found = MOOD_OPTIONS.find(m => m.label === e.target.value)
                  setDayForm(p => ({ ...p, mood_label: e.target.value, mood_score: found?.score || p.mood_score }))
                }}
              >
                {MOOD_OPTIONS.map(m => <option key={m.label} value={m.label}>{m.label}</option>)}
              </select>
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Mood intensity (1–5): <strong>{dayForm.mood_score}</strong>
              <input type="range" min={1} max={5} value={dayForm.mood_score} onChange={e => setDayForm(p => ({ ...p, mood_score: Number(e.target.value) }))} className="w-full mt-1 accent-brand-600" />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Academic pressure (1–5): <strong>{dayForm.academic_pressure}</strong>
              <input type="range" min={1} max={5} value={dayForm.academic_pressure} onChange={e => setDayForm(p => ({ ...p, academic_pressure: Number(e.target.value) }))} className="w-full mt-1 accent-brand-600" />
            </label>
            <label className="block text-xs font-medium text-calm-700">
              Private note
              <textarea
                className="input-field mt-1 min-h-20 text-sm"
                value={dayForm.note}
                onChange={e => setDayForm(p => ({ ...p, note: e.target.value }))}
                placeholder="Optional note for this day..."
              />
            </label>
            <button disabled={savingDay} className="btn-primary w-full justify-center text-sm py-2.5">
              {selectedEntry?.id ? <><Edit3 size={14} /> Update Mood Entry</> : <><Plus size={14} /> Record Daily Mood</>}
            </button>
          </form>
        </div>
      </div>

      {/* Connected Student Support Journey */}
      <div className="card p-6">
        <div className="mb-4">
          <h2 className="font-semibold text-calm-900">Connected Student Support Journey</h2>
          <p className="text-xs text-calm-400">Your end-to-end progress from check-in to ongoing care</p>
        </div>
        <SupportJourneyTimeline events={journey} />
      </div>

      {/* Smart Follow-ups & Goals */}
      <div className="grid lg:grid-cols-2 gap-6">
        <section className="card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <BellRing size={18} className="text-teal-600" />
            <div>
              <h2 className="font-semibold text-calm-900">Smart Follow-up Reminders</h2>
              <p className="text-xs text-calm-400">Student-controlled gentle nudges — snooze or opt out anytime</p>
            </div>
          </div>

          <form onSubmit={createFollowUp} className="rounded-xl bg-calm-50 border border-calm-200 p-4 space-y-3">
            <div className="grid sm:grid-cols-2 gap-2.5">
              <select className="input-field py-2 text-xs" value={fuFreq} onChange={e => setFuFreq(e.target.value)}>
                <option value="daily">Daily</option>
                <option value="every_3_days">Every 3 days</option>
                <option value="weekly">Weekly</option>
                <option value="one_time">One time</option>
              </select>
              <input type="date" className="input-field py-2 text-xs" value={fuDate} onChange={e => setFuDate(e.target.value)} />
            </div>
            <input className="input-field py-2 text-xs" value={fuMsg} onChange={e => setFuMsg(e.target.value)} maxLength={500} />
            <button className="btn-secondary text-xs py-2"><Plus size={13} /> Add Opt-in Reminder</button>
          </form>

          <div className="space-y-2.5 max-h-60 overflow-y-auto">
            {followups.length === 0 ? (
              <p className="text-sm text-calm-500">No follow-up reminders scheduled.</p>
            ) : followups.map(f => (
              <div key={f.id} className="rounded-xl border border-calm-100 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-calm-800">{f.prompt_message}</p>
                  <p className="text-xs text-calm-400">Due: {f.due_date} · {f.frequency} · <span className="capitalize font-medium">{f.status}</span></p>
                </div>
                {f.status === 'pending' && (
                  <div className="flex gap-1.5 shrink-0">
                    <button onClick={() => actFollowUp(f.id, 'complete')} className="btn-primary text-[11px] py-1 px-2.5">Done</button>
                    <button onClick={() => actFollowUp(f.id, 'snooze')} className="btn-secondary text-[11px] py-1 px-2.5"><Clock size={11} /> Snooze</button>
                    <button onClick={() => actFollowUp(f.id, 'disable')} className="btn-ghost text-[11px] py-1 px-2">Opt out</button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* Personal Well-being Goals */}
        <section className="card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Target size={18} className="text-brand-600" />
            <div>
              <h2 className="font-semibold text-calm-900">Personal Well-being Goals</h2>
              <p className="text-xs text-calm-400">Track small, achievable daily habits</p>
            </div>
          </div>

          <form onSubmit={addGoal} className="flex gap-2">
            <input
              className="input-field py-2 text-sm flex-1"
              placeholder="e.g. 15 min evening walk or 3 study blocks"
              value={goalTitle}
              onChange={e => setGoalTitle(e.target.value)}
            />
            <input
              type="number"
              min={1}
              max={30}
              className="input-field py-2 text-sm w-20"
              value={goalTarget}
              onChange={e => setGoalTarget(e.target.value)}
              title="Target count"
            />
            <button className="btn-primary text-xs px-3"><Plus size={14} /></button>
          </form>

          <div className="space-y-2.5 max-h-60 overflow-y-auto">
            {(progress?.goals || []).length === 0 ? (
              <p className="text-sm text-calm-500">No goals created yet.</p>
            ) : (progress.goals || []).map(g => (
              <div key={g.id} className="rounded-xl border border-calm-100 p-3 flex items-center justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-calm-900 truncate">{g.title}</p>
                  <div className="flex items-center gap-2 mt-1">
                    <div className="flex-1 h-1.5 bg-calm-100 rounded-full overflow-hidden">
                      <div className="h-full bg-brand-600 rounded-full" style={{ width: `${Math.min(100, (g.current_count / g.target_count) * 100)}%` }} />
                    </div>
                    <span className="text-xs text-calm-500">{g.current_count}/{g.target_count}</span>
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  {g.status !== 'completed' ? (
                    <button onClick={() => incrementGoal(g)} className="btn-secondary text-xs py-1 px-2.5">+1</button>
                  ) : (
                    <span className="badge bg-teal-50 text-teal-700"><CheckCircle2 size={12} /> Done</span>
                  )}
                  <button onClick={() => removeGoal(g.id)} className="p-1 text-calm-400 hover:text-red-600"><Trash2 size={13} /></button>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="flex items-start gap-3 bg-calm-50 border border-calm-200 rounded-xl p-4">
        <Shield size={15} className="text-calm-400 shrink-0 mt-0.5" />
        <p className="text-xs text-calm-500 leading-relaxed">
          Your mood calendar and reflections are strictly private. Counsellors can only view check-ins if you explicitly grant consent in Profile &amp; Privacy.
        </p>
      </div>
    </div>
  )
}
