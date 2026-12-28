import { CheckCircle2, Circle } from 'lucide-react'

const STAGES = [
  { key: 'identify', label: 'Identify', desc: 'Check-in & mood awareness' },
  { key: 'understand', label: 'Understand', desc: 'Reflection & concern themes' },
  { key: 'recommend', label: 'Recommend', desc: 'Matched support options' },
  { key: 'connect', label: 'Connect', desc: 'Counselling, peers & campus' },
  { key: 'support', label: 'Support', desc: 'Plans, guides & sessions' },
  { key: 'followup', label: 'Follow Up', desc: 'Gentle check-in reminders' },
  { key: 'track', label: 'Track Progress', desc: 'Trends & recovery' },
]

export default function SupportJourneyTimeline({ events = [], compact = false }) {
  const reached = new Set(events.map(e => e.step_key))

  return (
    <div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
        {STAGES.map((stage, idx) => {
          const isDone = reached.has(stage.key)
          return (
            <div
              key={stage.key}
              className={`rounded-xl border p-3 transition-all ${
                isDone
                  ? 'bg-brand-50/70 border-brand-200'
                  : 'bg-calm-50 border-calm-200/80 opacity-80'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-[11px] font-bold text-calm-400">0{idx + 1}</span>
                {isDone ? (
                  <CheckCircle2 size={15} className="text-brand-600" />
                ) : (
                  <Circle size={15} className="text-calm-300" />
                )}
              </div>
              <p className={`text-xs font-semibold ${isDone ? 'text-brand-900' : 'text-calm-700'}`}>
                {stage.label}
              </p>
              {!compact && (
                <p className="text-[11px] text-calm-500 mt-0.5 leading-snug">{stage.desc}</p>
              )}
            </div>
          )
        })}
      </div>

      {!compact && events.length > 0 && (
        <div className="mt-5 space-y-2.5 max-h-64 overflow-y-auto pr-1">
          {events.slice(0, 12).map(ev => (
            <div
              key={ev.id}
              className="flex items-start justify-between gap-3 rounded-xl border border-calm-100 bg-calm-50/60 px-3.5 py-2.5"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="badge bg-brand-100 text-brand-700 capitalize">{ev.step_key}</span>
                  <p className="text-sm font-medium text-calm-900">{ev.title}</p>
                </div>
                {ev.detail && <p className="text-xs text-calm-600 mt-1">{ev.detail}</p>}
              </div>
              <span className="text-[11px] text-calm-400 shrink-0">
                {new Date(ev.created_at).toLocaleDateString()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
