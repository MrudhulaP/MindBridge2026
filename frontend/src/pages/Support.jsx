import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  BookOpen, Users, GraduationCap, HeartHandshake,
  ArrowRight, ExternalLink, PhoneCall, Globe,
  CheckCircle2, Bookmark, ClipboardCheck, FlaskConical, ChevronDown, ChevronUp
} from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../lib/api'

const CATEGORY_META = {
  'self-help': {
    id: 'self-help',
    icon: BookOpen,
    title: 'Self-Help',
    tagline: 'Practical exercises and guides for day-to-day pressure',
    color: 'border-t-brand-400',
    iconBg: 'bg-brand-50 text-brand-600',
  },
  peer: {
    id: 'peer',
    icon: Users,
    title: 'Peer Support',
    tagline: 'Moderated peer-support circles and community spaces',
    color: 'border-t-teal-400',
    iconBg: 'bg-teal-50 text-teal-600',
  },
  academic: {
    id: 'academic',
    icon: GraduationCap,
    title: 'Academic Support',
    tagline: 'Mentoring, study planning, and workload tools',
    color: 'border-t-purple-400',
    iconBg: 'bg-purple-50 text-purple-600',
  },
  professional: {
    id: 'professional',
    icon: HeartHandshake,
    title: 'Professional Support',
    tagline: 'Qualified campus counselling and urgent helplines',
    color: 'border-t-amber-400',
    iconBg: 'bg-amber-50 text-amber-600',
  },
  campus: {
    id: 'campus',
    icon: Globe,
    title: 'Campus Life',
    tagline: 'Clubs, workshops, and interest communities',
    color: 'border-t-indigo-400',
    iconBg: 'bg-indigo-50 text-indigo-600',
  },
  emergency: {
    id: 'emergency',
    icon: PhoneCall,
    title: '24/7 Crisis Helplines',
    tagline: 'Immediate human crisis support directories',
    color: 'border-t-rose-500',
    iconBg: 'bg-rose-50 text-rose-600',
  },
}

const PRIMARY_TABS = ['all', 'self-help', 'peer', 'academic', 'professional', 'campus', 'emergency']

export default function Support() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const { state, showToast } = useApp()
  const concern = state.analysisResult?.concern

  const [selectedCategory, setSelectedCategory] = useState(searchParams.get('category') || 'all')
  const [resources, setResources] = useState([])
  const [supportPlans, setSupportPlans] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Experimental ML Research Explorer (kept strictly separate from check-in scoring)
  const [mlOpen, setMlOpen] = useState(false)
  const [mlInfo, setMlInfo] = useState(null)
  const [mlForm, setMlForm] = useState({
    age: 20,
    gender: 'Female',
    academic_pressure: 3,
    cgpa: 7.8,
    study_satisfaction: 3,
    sleep_duration: '5-6 hours',
    dietary_habits: 'Moderate',
    degree: 'B.Tech',
    suicidal_thoughts: 'No',
    work_study_hours: 7,
    financial_stress: 2,
    family_history: 'No',
  })
  const [mlPred, setMlPred] = useState(null)
  const [mlLoading, setMlLoading] = useState(false)

  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      const [resData, planData] = await Promise.all([
        api.getSupportResources(),
        api.getStudentSupportPlans().catch(() => ({ support_plans: [] })),
      ])
      setResources(resData.resources || [])
      setSupportPlans(planData.support_plans || [])
    } catch (err) {
      setError(err.message || 'Could not load support resources.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  useEffect(() => {
    const cat = searchParams.get('category') || 'all'
    setSelectedCategory(cat)
  }, [searchParams])

  const openCategory = (cat) => {
    setSelectedCategory(cat)
    setSearchParams(cat === 'all' ? {} : { category: cat })
  }

  const toggleResource = async (resourceId, action) => {
    try {
      const res = await api.toggleSupportResource(resourceId, action)
      setResources(prev =>
        prev.map(r => (r.id === resourceId ? { ...r, saved: res.saved, completed: res.completed } : r))
      )
      showToast(
        action === 'save'
          ? (res.saved ? 'Resource saved' : 'Removed from saved')
          : (res.completed ? 'Marked completed' : 'Marked incomplete'),
        'success'
      )
    } catch (err) {
      showToast(err.message || 'Action failed.', 'error')
    }
  }

  const filteredResources = useMemo(() => {
    if (selectedCategory === 'all') return resources
    return resources.filter(r => r.category === selectedCategory)
  }, [resources, selectedCategory])

  const openMlExplorer = async () => {
    const next = !mlOpen
    setMlOpen(next)
    if (next && !mlInfo) {
      try {
        const info = await api.getMlModelInfo()
        setMlInfo(info)
      } catch {
        setMlInfo(null)
      }
    }
  }

  const runMlDemo = async (e) => {
    e.preventDefault()
    setMlLoading(true)
    try {
      const res = await api.predictDatasetProfile(mlForm)
      setMlPred(res)
    } catch (err) {
      showToast(err.message || 'Model prediction failed.', 'error')
    } finally {
      setMlLoading(false)
    }
  }

  return (
    <div className="page-container fade-in">
      <div className="mb-8 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="section-title mb-1">Support that fits what you&apos;re going through</h1>
          {concern ? (
            <p className="text-calm-500 text-sm">
              Based on your recent reflection, we&apos;ve highlighted options relevant to <strong className="text-calm-700">{concern}</strong>.
            </p>
          ) : (
            <p className="text-calm-500 text-sm">
              Explore institution-approved self-help, academic, peer, and professional support resources.
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => navigate('/appointments')} className="btn-primary text-sm">
            Book Counselling <ArrowRight size={15} />
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Counsellor-Shared Support Plans */}
      {supportPlans.length > 0 && (
        <section className="card p-6 mb-8 border-brand-200 bg-brand-50/30">
          <div className="flex items-center gap-2 mb-4">
            <ClipboardCheck size={18} className="text-brand-700" />
            <div>
              <h2 className="font-semibold text-calm-900">Your Personalized Support Plans</h2>
              <p className="text-xs text-calm-500">Shared with you by your campus counsellor (private counsellor notes are never shown)</p>
            </div>
          </div>
          <div className="grid md:grid-cols-2 gap-4">
            {supportPlans.map(plan => (
              <article key={plan.id} className="bg-white rounded-2xl border border-calm-200 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-calm-900">{plan.title}</h3>
                    <p className="text-xs text-calm-500 mt-0.5">With {plan.counsellor_name} · Cadence: {plan.checkin_cadence}</p>
                  </div>
                  <span className={`badge capitalize ${plan.status === 'completed' ? 'bg-teal-50 text-teal-700' : 'bg-brand-50 text-brand-700'}`}>
                    {plan.status}
                  </span>
                </div>
                {plan.summary && <p className="text-sm text-calm-700 mt-3">{plan.summary}</p>}
                {plan.suggested_activities?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {plan.suggested_activities.map(act => (
                      <span key={act} className="badge bg-calm-100 text-calm-700">{act}</span>
                    ))}
                  </div>
                )}
                {plan.academic_referrals && (
                  <p className="text-xs text-calm-600 mt-2"><strong>Academic guidance:</strong> {plan.academic_referrals}</p>
                )}
                {plan.peer_recommendations && (
                  <p className="text-xs text-calm-600 mt-1"><strong>Peer connection:</strong> {plan.peer_recommendations}</p>
                )}
                {plan.outcome_notes && (
                  <p className="text-xs text-teal-700 mt-2 bg-teal-50 rounded-lg px-2.5 py-1.5"><strong>Progress update:</strong> {plan.outcome_notes}</p>
                )}
              </article>
            ))}
          </div>
        </section>
      )}

      {/* Category Filter Pills */}
      <div className="flex flex-wrap gap-2 mb-6">
        {PRIMARY_TABS.map(cat => (
          <button
            key={cat}
            onClick={() => openCategory(cat)}
            className={`px-3.5 py-2 rounded-full text-xs sm:text-sm font-medium transition-all ${
              selectedCategory === cat
                ? 'bg-brand-600 text-white shadow-sm'
                : 'bg-white border border-calm-200 text-calm-700 hover:bg-calm-50'
            }`}
          >
            {cat === 'all' ? 'All Support Areas' : CATEGORY_META[cat]?.title || cat}
          </button>
        ))}
      </div>

      {/* Resource Cards */}
      {loading ? (
        <div className="grid lg:grid-cols-2 gap-4 mb-8">
          {[1, 2, 3, 4].map(i => <div key={i} className="card h-56 animate-pulse bg-calm-100" />)}
        </div>
      ) : filteredResources.length === 0 ? (
        <div className="card p-10 text-center mb-8">
          <p className="text-sm text-calm-500">No support resources found in this category.</p>
        </div>
      ) : (
        <div className="grid lg:grid-cols-2 gap-5 mb-8">
          {filteredResources.map(resource => {
            const meta = CATEGORY_META[resource.category] || CATEGORY_META['self-help']
            const Icon = meta.icon
            return (
              <article key={resource.id} className={`card border-t-4 ${meta.color} p-5 flex flex-col`}>
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div className="flex items-start gap-3">
                    <div className={`w-10 h-10 rounded-xl ${meta.iconBg} flex items-center justify-center shrink-0`}>
                      <Icon size={18} />
                    </div>
                    <div>
                      <h3 className="font-semibold text-calm-900">{resource.title}</h3>
                      <div className="flex items-center gap-2 mt-1 flex-wrap">
                        <span className="badge bg-calm-100 text-calm-600">{resource.resource_type}</span>
                        <span className="text-xs text-calm-400">{resource.duration}</span>
                      </div>
                    </div>
                  </div>
                  {resource.completed && <CheckCircle2 size={18} className="text-teal-600 shrink-0" />}
                </div>

                {resource.why_suggested && (
                  <p className="text-xs text-brand-700 bg-brand-50 border border-brand-100 rounded-lg px-2.5 py-1.5 mb-3">
                    Suggested for you: {resource.why_suggested}
                  </p>
                )}

                <p className="text-sm text-calm-600 leading-relaxed mb-3">{resource.description}</p>

                {resource.steps?.length > 0 && (
                  <ol className="space-y-1.5 mb-4 text-sm text-calm-700 list-decimal list-inside flex-1">
                    {resource.steps.map(step => <li key={step}>{step}</li>)}
                  </ol>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-calm-100 mt-auto">
                  <button
                    onClick={() => toggleResource(resource.id, 'complete')}
                    className={resource.completed ? 'btn-secondary text-xs py-1.5 px-3' : 'btn-primary text-xs py-1.5 px-3'}
                  >
                    <CheckCircle2 size={13} /> {resource.completed ? 'Completed' : 'Mark complete'}
                  </button>
                  <button
                    onClick={() => toggleResource(resource.id, 'save')}
                    className={`btn-secondary text-xs py-1.5 px-3 ${resource.saved ? 'border-brand-300 bg-brand-50 text-brand-700' : ''}`}
                  >
                    <Bookmark size={13} /> {resource.saved ? 'Saved' : 'Save'}
                  </button>
                  {resource.category === 'professional' && (
                    <button onClick={() => navigate('/appointments')} className="btn-ghost text-xs py-1.5 px-3">
                      Request session →
                    </button>
                  )}
                  {resource.category === 'peer' && (
                    <button onClick={() => navigate('/campus-connect?tab=circles')} className="btn-ghost text-xs py-1.5 px-3">
                      Open Peer Circles →
                    </button>
                  )}
                  {resource.external_url && (
                    <a
                      href={resource.external_url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-ghost text-xs py-1.5 px-3 ml-auto"
                    >
                      Open link <ExternalLink size={12} />
                    </a>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}

      {/* Experimental ML Dataset Research Section (strictly separated) */}
      <div className="card p-5 mb-8">
        <button
          type="button"
          onClick={openMlExplorer}
          className="w-full flex items-center justify-between gap-3 text-left"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center shrink-0">
              <FlaskConical size={18} />
            </div>
            <div>
              <h3 className="font-semibold text-calm-900 text-sm">Academic ML Research Demonstration (Experimental)</h3>
              <p className="text-xs text-calm-500">
                Separate from your personal check-ins — demonstrates the Student Depression Dataset model evaluation (non-diagnostic).
              </p>
            </div>
          </div>
          {mlOpen ? <ChevronUp size={18} className="text-calm-400" /> : <ChevronDown size={18} className="text-calm-400" />}
        </button>

        {mlOpen && (
          <div className="mt-5 pt-5 border-t border-calm-100 space-y-5">
            {mlInfo?.available && (
              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                {mlInfo.models?.map(m => (
                  <div key={m.model_name} className="rounded-xl border border-calm-200 bg-calm-50 p-3">
                    <p className="font-semibold text-calm-900">{m.model_name}</p>
                    <p className="text-calm-600 mt-1">
                      Accuracy: {(m.accuracy * 100).toFixed(1)}% · F1: {(m.f1_score * 100).toFixed(1)}% · ROC-AUC: {m.roc_auc}
                    </p>
                  </div>
                ))}
              </div>
            )}

            <form onSubmit={runMlDemo} className="grid sm:grid-cols-3 gap-3 text-xs">
              <label className="font-medium text-calm-700">
                Academic Pressure (0–5)
                <input type="number" min={0} max={5} step={1} className="input-field mt-1 py-2 text-sm" value={mlForm.academic_pressure} onChange={e => setMlForm(p => ({ ...p, academic_pressure: Number(e.target.value) }))} />
              </label>
              <label className="font-medium text-calm-700">
                Study Satisfaction (0–5)
                <input type="number" min={0} max={5} step={1} className="input-field mt-1 py-2 text-sm" value={mlForm.study_satisfaction} onChange={e => setMlForm(p => ({ ...p, study_satisfaction: Number(e.target.value) }))} />
              </label>
              <label className="font-medium text-calm-700">
                Sleep Duration
                <select className="input-field mt-1 py-2 text-sm" value={mlForm.sleep_duration} onChange={e => setMlForm(p => ({ ...p, sleep_duration: e.target.value }))}>
                  <option>Less than 5 hours</option>
                  <option>5-6 hours</option>
                  <option>7-8 hours</option>
                  <option>More than 8 hours</option>
                </select>
              </label>
              <label className="font-medium text-calm-700">
                Work/Study Hours per Day
                <input type="number" min={0} max={16} className="input-field mt-1 py-2 text-sm" value={mlForm.work_study_hours} onChange={e => setMlForm(p => ({ ...p, work_study_hours: Number(e.target.value) }))} />
              </label>
              <label className="font-medium text-calm-700">
                Financial Stress (0–5)
                <input type="number" min={0} max={5} className="input-field mt-1 py-2 text-sm" value={mlForm.financial_stress} onChange={e => setMlForm(p => ({ ...p, financial_stress: Number(e.target.value) }))} />
              </label>
              <div className="flex items-end">
                <button disabled={mlLoading} className="btn-secondary w-full justify-center text-xs py-2.5">
                  {mlLoading ? 'Estimating…' : 'Run Dataset Estimate'}
                </button>
              </div>
            </form>

            {mlPred && (
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 text-xs space-y-1.5">
                <p className="font-semibold text-indigo-900">
                  Experimental Support Tier: {mlPred.support_need_tier} (Model: {mlPred.model_name}, Probability: {(mlPred.risk_probability * 100).toFixed(1)}%)
                </p>
                <p className="text-indigo-800">Factors: {(mlPred.contributing_factors || []).join(', ')}</p>
                <p className="text-calm-600 italic">{mlPred.disclaimer}</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Emergency Banner */}
      <div className="card p-5 bg-red-50 border-red-200">
        <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4">
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-1">
              <PhoneCall size={15} className="text-red-600" />
              <span className="text-sm font-semibold text-red-800">Need immediate support?</span>
            </div>
            <p className="text-xs text-red-700 leading-relaxed">
              MindBridge does not provide emergency intervention. If you feel unsafe or in crisis, contact 112 (India Emergency), Tele-MANAS at 14416 / 1-800-891-4416, or 988 (International).
            </p>
          </div>
          <div className="flex gap-2 shrink-0">
            <a
              href="https://telemanas.mohfw.gov.in/"
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 bg-red-600 hover:bg-red-700 text-white text-sm font-medium px-4 py-2 rounded-xl transition-colors"
            >
              <PhoneCall size={14} /> Tele-MANAS
            </a>
            <a
              href="https://988lifeline.org/"
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 bg-white hover:bg-red-50 text-red-700 text-sm font-medium px-4 py-2 rounded-xl border border-red-200 transition-colors"
            >
              <Globe size={14} /> 988 Lifeline
            </a>
          </div>
        </div>
      </div>
    </div>
  )
}
