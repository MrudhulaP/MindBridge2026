import { useEffect, useState, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Mic, MicOff, Type, ArrowRight, RotateCcw, Edit3, AlertCircle,
  BookmarkCheck, Trash2, Lock, Share2, CheckCircle2
} from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../lib/api'

const CATEGORIES = [
  'Academic pressure',
  'Stress',
  'Loneliness',
  'Sleep difficulties',
  'Relationship concerns',
  'Financial concerns',
  'Emotional difficulties',
  'General well-being',
  'Other',
]

export default function Express() {
  const navigate = useNavigate()
  const { dispatch, showToast, state } = useApp()
  const [tab, setTab] = useState('write')
  const [title, setTitle] = useState('Personal reflection')
  const [text, setText] = useState('')
  const [moodTag, setMoodTag] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('')
  const [shareWithCounsellor, setShareWithCounsellor] = useState(false)
  const [saveToJournal, setSaveToJournal] = useState(true)
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [reflections, setReflections] = useState([])
  const [loadingRefs, setLoadingRefs] = useState(true)

  // Voice states: idle | listening | processing | done
  const [voiceState, setVoiceState] = useState('idle')
  const [transcript, setTranscript] = useState('')
  const [voiceError, setVoiceError] = useState('')
  const recognitionRef = useRef(null)

  const hasSpeechAPI = typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window)

  const loadReflections = useCallback(async () => {
    setLoadingRefs(true)
    try {
      const res = await api.getReflections()
      setReflections(res.reflections || [])
    } catch {
      setReflections([])
    } finally {
      setLoadingRefs(false)
    }
  }, [])

  useEffect(() => {
    loadReflections()
  }, [loadReflections])

  const startListening = useCallback(() => {
    if (!hasSpeechAPI) {
      setVoiceError('Speech recognition is not supported in this browser. Please use Chrome or Edge, or use the Write tab.')
      return
    }
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    const recognition = new SpeechRecognition()
    recognition.continuous = false
    recognition.interimResults = true
    recognition.lang = 'en-US'

    recognition.onstart = () => {
      setVoiceState('listening')
      setVoiceError('')
      setTranscript('')
    }
    recognition.onresult = (event) => {
      const t = Array.from(event.results).map(r => r[0].transcript).join('')
      setTranscript(t)
    }
    recognition.onerror = (event) => {
      setVoiceState('idle')
      if (event.error === 'not-allowed') {
        setVoiceError('Microphone access was denied. Please allow microphone access and try again.')
      } else {
        setVoiceError(`Voice recognition error: ${event.error}. Please try again or use text input.`)
      }
    }
    recognition.onend = () => {
      setVoiceState('done')
    }

    recognitionRef.current = recognition
    recognition.start()
  }, [hasSpeechAPI])

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop()
      setVoiceState('processing')
      setTimeout(() => setVoiceState('done'), 500)
    }
  }, [])

  const resetVoice = () => {
    setVoiceState('idle')
    setTranscript('')
    setVoiceError('')
  }

  const activeText = tab === 'write' ? text : transcript

  const handleSaveOnly = async () => {
    const content = activeText.trim()
    if (!content) {
      showToast('Please write or speak a reflection first.', 'error')
      return
    }
    setLoading(true)
    setError('')
    try {
      if (editingId) {
        await api.updateReflection(editingId, {
          title,
          content,
          mood_tag: moodTag,
          selected_category: selectedCategory,
          is_shared_with_counsellor: shareWithCounsellor,
        })
        showToast('Reflection updated.', 'success')
        setEditingId(null)
      } else {
        await api.createReflection({
          title,
          content,
          mood_tag: moodTag,
          selected_category: selectedCategory,
          is_shared_with_counsellor: shareWithCounsellor,
        })
        showToast('Private reflection saved.', 'success')
      }
      setText('')
      setTranscript('')
      setTitle('Personal reflection')
      setSelectedCategory('')
      setShareWithCounsellor(false)
      await loadReflections()
    } catch (err) {
      setError(err.message || 'Could not save reflection.')
      showToast(err.message || 'Could not save reflection.', 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleAnalyze = async () => {
    const textToAnalyze = activeText.trim()
    if (!textToAnalyze) {
      showToast('Please enter or speak some text before continuing.', 'error')
      return
    }
    setLoading(true)
    setError('')
    dispatch({ type: 'SET_EXPRESS_TEXT', payload: textToAnalyze })
    try {
      if (saveToJournal && !editingId) {
        await api.createReflection({
          title,
          content: textToAnalyze,
          mood_tag: moodTag,
          selected_category: selectedCategory,
          is_shared_with_counsellor: shareWithCounsellor,
        })
      }
      const result = await api.analyze(textToAnalyze, state.assessment)
      dispatch({ type: 'SET_ANALYSIS_RESULT', payload: result })
      navigate('/analysis')
    } catch (e) {
      const msg = e.message || 'Unable to reach the analysis service. Please verify the backend is running.'
      setError(msg)
      showToast(msg, 'error')
    } finally {
      setLoading(false)
    }
  }

  const startEdit = (r) => {
    setEditingId(r.id)
    setTab('write')
    setTitle(r.title)
    setText(r.content)
    setMoodTag(r.mood_tag || '')
    setSelectedCategory(r.selected_category || '')
    setShareWithCounsellor(Boolean(r.is_shared_with_counsellor))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleDeleteReflection = async (id) => {
    if (!window.confirm('Delete this private reflection?')) return
    try {
      await api.deleteReflection(id)
      showToast('Reflection deleted.', 'success')
      if (editingId === id) {
        setEditingId(null)
        setText('')
      }
      loadReflections()
    } catch (err) {
      showToast(err.message || 'Failed to delete reflection.', 'error')
    }
  }

  const toggleShare = async (r) => {
    try {
      await api.updateReflection(r.id, { is_shared_with_counsellor: !r.is_shared_with_counsellor })
      showToast(!r.is_shared_with_counsellor ? 'Shared with your counsellor (requires consent in Profile & Privacy).' : 'Set back to private.', 'success')
      loadReflections()
    } catch (err) {
      showToast(err.message || 'Failed to update sharing status.', 'error')
    }
  }

  return (
    <div className="page-container max-w-5xl mx-auto fade-in">
      <div className="mb-8">
        <h1 className="section-title mb-1">Tell us what&apos;s been on your mind</h1>
        <p className="text-calm-500 text-sm">
          Share in your own words — written or spoken. Reflections remain private unless you explicitly choose to share them.
        </p>
      </div>

      <div className="grid lg:grid-cols-5 gap-6 items-start">
        <div className="lg:col-span-3 space-y-5">
          {/* Tabs */}
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div className="flex gap-1 bg-calm-100 p-1 rounded-xl w-fit">
              {['write', 'speak'].map(t => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                    tab === t ? 'bg-white text-calm-900 shadow-sm' : 'text-calm-500 hover:text-calm-700'
                  }`}
                >
                  {t === 'write' ? <Type size={15} /> : <Mic size={15} />}
                  {t === 'write' ? 'Write' : 'Speak'}
                </button>
              ))}
            </div>
            {editingId && (
              <button
                type="button"
                onClick={() => { setEditingId(null); setText(''); setTitle('Personal reflection') }}
                className="text-xs text-calm-500 hover:text-calm-800 underline"
              >
                Cancel editing
              </button>
            )}
          </div>

          <div className="card p-5 space-y-4">
            <div className="grid sm:grid-cols-2 gap-3">
              <label className="block text-xs font-medium text-calm-600">
                Title
                <input
                  className="input-field mt-1 py-2 text-sm"
                  maxLength={160}
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                />
              </label>
              <label className="block text-xs font-medium text-calm-600">
                Topic (optional — AI can auto-detect)
                <select
                  className="input-field mt-1 py-2 text-sm"
                  value={selectedCategory}
                  onChange={e => setSelectedCategory(e.target.value)}
                >
                  <option value="">Auto-detect from text</option>
                  {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
              </label>
            </div>

            {tab === 'write' ? (
              <div>
                <textarea
                  value={text}
                  onChange={e => setText(e.target.value)}
                  placeholder="Share what's been troubling you... For example: I've been stressed about exams and struggling to focus."
                  className="input-field min-h-[180px] resize-y leading-relaxed"
                  maxLength={5000}
                />
                <div className="flex items-center justify-between mt-2">
                  <span className="text-xs text-calm-400">{text.length}/5000 characters</span>
                </div>
              </div>
            ) : (
              <div className="py-4 text-center">
                {!hasSpeechAPI && (
                  <div className="flex items-start gap-3 bg-amber-50 border border-amber-200 rounded-xl p-4 mb-5 text-left">
                    <AlertCircle size={16} className="text-amber-600 shrink-0 mt-0.5" />
                    <p className="text-xs text-amber-800">
                      Speech recognition is not supported in this browser. Please use Chrome or Edge, or switch to the Write tab.
                    </p>
                  </div>
                )}
                {voiceError && (
                  <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-xl p-4 mb-5 text-left">
                    <AlertCircle size={16} className="text-red-500 shrink-0 mt-0.5" />
                    <p className="text-sm text-red-700">{voiceError}</p>
                  </div>
                )}

                {voiceState !== 'done' && (
                  <div className="relative inline-flex items-center justify-center mb-4">
                    {voiceState === 'listening' && (
                      <>
                        <span className="absolute w-28 h-28 rounded-full bg-brand-200 pulse-ring" />
                        <span className="absolute w-20 h-20 rounded-full bg-brand-300 pulse-ring" style={{ animationDelay: '0.3s' }} />
                      </>
                    )}
                    <button
                      onClick={voiceState === 'idle' ? startListening : stopListening}
                      disabled={!hasSpeechAPI && voiceState === 'idle'}
                      className={`relative z-10 w-20 h-20 rounded-full flex items-center justify-center transition-all duration-200 shadow-lg disabled:opacity-40 ${
                        voiceState === 'listening' ? 'bg-red-500 hover:bg-red-600 text-white' : 'bg-brand-600 hover:bg-brand-700 text-white'
                      }`}
                    >
                      {voiceState === 'listening' ? <MicOff size={28} /> : <Mic size={28} />}
                    </button>
                  </div>
                )}

                <p className="text-sm font-medium text-calm-700 mb-2">
                  {voiceState === 'idle' && 'Tap to speak'}
                  {voiceState === 'listening' && 'Listening... tap to stop'}
                  {voiceState === 'processing' && 'Processing speech...'}
                  {voiceState === 'done' && 'Transcription complete'}
                </p>

                {(transcript || voiceState === 'done') && (
                  <div className="mt-4">
                    <div className="bg-calm-50 rounded-xl p-4 text-left mb-3">
                      {transcript ? <p className="text-sm text-calm-800">{transcript}</p> : <p className="text-sm text-calm-400 italic">No speech detected.</p>}
                    </div>
                    {transcript && (
                      <div className="flex gap-2 justify-center">
                        <button onClick={() => { setText(transcript); setTab('write') }} className="btn-ghost text-sm">
                          <Edit3 size={14} /> Edit text
                        </button>
                        <button onClick={resetVoice} className="btn-ghost text-sm">
                          <RotateCcw size={14} /> Try again
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-calm-100 text-xs text-calm-600">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={saveToJournal} onChange={e => setSaveToJournal(e.target.checked)} />
                Save to my private reflections journal
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={shareWithCounsellor} onChange={e => setShareWithCounsellor(e.target.checked)} />
                Allow assigned counsellor to view (if consent enabled)
              </label>
            </div>

            {error && (
              <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2.5">
                {error}
              </p>
            )}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={handleSaveOnly}
                disabled={!activeText.trim() || loading}
                className="btn-secondary flex-1 justify-center text-sm"
              >
                <BookmarkCheck size={16} /> {editingId ? 'Save Changes' : 'Save Reflection'}
              </button>
              <button
                type="button"
                onClick={handleAnalyze}
                disabled={!activeText.trim() || loading}
                className="btn-primary flex-1 justify-center text-sm"
              >
                {loading ? 'Analyzing...' : 'Analyze & Get Support'}
                {!loading && <ArrowRight size={16} />}
              </button>
            </div>
          </div>

          <p className="text-xs text-calm-400 text-center">
            Your text is analyzed using non-diagnostic NLP to identify support areas. It is never a medical diagnosis.
          </p>
        </div>

        {/* Saved Private Reflections */}
        <section className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-calm-900">Your Reflections</h2>
              <p className="text-xs text-calm-400">Private journal · edit or delete anytime</p>
            </div>
            <span className="badge bg-calm-100 text-calm-600">{reflections.length}</span>
          </div>

          {loadingRefs ? (
            <p className="text-sm text-calm-400 py-6 text-center">Loading reflections…</p>
          ) : reflections.length === 0 ? (
            <p className="text-sm text-calm-500 py-8 text-center">
              No saved reflections yet. Write your thoughts on the left to save them here.
            </p>
          ) : (
            <div className="space-y-3 max-h-[520px] overflow-y-auto pr-1">
              {reflections.map(r => (
                <article key={r.id} className="rounded-xl border border-calm-200 bg-calm-50/50 p-3.5">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-semibold text-sm text-calm-900">{r.title}</h3>
                    <span className="badge bg-brand-50 text-brand-700 text-[11px]">{r.selected_category || r.nlp_concern}</span>
                  </div>
                  <p className="text-xs text-calm-600 mt-1.5 line-clamp-3 whitespace-pre-wrap">{r.content}</p>
                  <div className="flex items-center justify-between mt-3 pt-2 border-t border-calm-100 text-[11px] text-calm-400">
                    <span>{new Date(r.created_at).toLocaleDateString()}</span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => toggleShare(r)}
                        title={r.is_shared_with_counsellor ? 'Shared with counsellor' : 'Private'}
                        className={`inline-flex items-center gap-1 px-2 py-1 rounded-md ${
                          r.is_shared_with_counsellor ? 'bg-teal-50 text-teal-700' : 'bg-white text-calm-500 border border-calm-200'
                        }`}
                      >
                        {r.is_shared_with_counsellor ? <Share2 size={11} /> : <Lock size={11} />}
                        {r.is_shared_with_counsellor ? 'Shared' : 'Private'}
                      </button>
                      <button type="button" onClick={() => startEdit(r)} className="p-1 text-calm-500 hover:text-brand-700" title="Edit">
                        <Edit3 size={13} />
                      </button>
                      <button type="button" onClick={() => handleDeleteReflection(r.id)} className="p-1 text-calm-400 hover:text-red-600" title="Delete">
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
