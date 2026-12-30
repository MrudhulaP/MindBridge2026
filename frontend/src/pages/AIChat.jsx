import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bot, Eraser, History, MessageSquarePlus, PhoneCall, Send,
  Shield, Sparkles, Trash2, User, AlertTriangle, X
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'

const SUGGESTED_PROMPTS = [
  "I'm feeling stressed today.",
  'Help me plan my study schedule.',
  'I cannot concentrate on my studies.',
  'I just want someone to listen.',
  'How can I manage exam pressure?',
]

export default function AIChat() {
  const navigate = useNavigate()
  const { showToast } = useApp()

  const [serviceStatus, setServiceStatus] = useState({ configured: true, provider: '', model: '' })
  const [conversations, setConversations] = useState([])
  const [activeConv, setActiveConv] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [loadingConv, setLoadingConv] = useState(true)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [serviceNotice, setServiceNotice] = useState('')
  const [crisisCard, setCrisisCard] = useState(null)

  const bottomRef = useRef(null)

  const scrollToBottom = () => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, sending])

  const loadConversations = useCallback(async (selectId = null) => {
    setLoadingConv(true)
    try {
      const [statusRes, listRes] = await Promise.all([
        api.getChatStatus().catch(() => ({ configured: false })),
        api.listChatConversations(),
      ])
      setServiceStatus(statusRes)
      const list = listRes.conversations || []
      setConversations(list)

      const targetId = selectId || (list[0]?.id ?? null)
      if (targetId) {
        const detail = await api.getChatConversation(targetId)
        const convMsgs = detail.conversation.messages || []
        setActiveConv(detail.conversation)
        setMessages(convMsgs)
        const flagged = [...convMsgs].reverse().find(m => m.crisis_flagged && m.safety_resources)
        setCrisisCard(flagged ? flagged.safety_resources : null)
      } else {
        setActiveConv(null)
        setMessages([])
        setCrisisCard(null)
      }
    } catch (err) {
      setServiceNotice(err.message || 'Unable to load AI Chat.')
      showToast(err.message || 'Unable to load AI Chat.', 'error')
    } finally {
      setLoadingConv(false)
    }
  }, [showToast])

  useEffect(() => {
    loadConversations()
  }, [loadConversations])

  const startNewConversation = async () => {
    setServiceNotice('')
    setCrisisCard(null)
    try {
      const res = await api.createChatConversation('New conversation')
      const conv = res.conversation
      setConversations(prev => [conv, ...prev])
      setActiveConv(conv)
      setMessages([])
      setHistoryOpen(false)
    } catch (err) {
      showToast(err.message || 'Could not start conversation.', 'error')
    }
  }

  const selectConversation = async (id) => {
    setServiceNotice('')
    setCrisisCard(null)
    setHistoryOpen(false)
    try {
      const detail = await api.getChatConversation(id)
      setActiveConv(detail.conversation)
      setMessages(detail.conversation.messages || [])
      const flagged = [...(detail.conversation.messages || [])].reverse().find(m => m.crisis_flagged && m.safety_resources)
      if (flagged) setCrisisCard(flagged.safety_resources)
    } catch (err) {
      showToast(err.message || 'Could not open conversation.', 'error')
    }
  }

  const handleDeleteConversation = async (id, e) => {
    e?.stopPropagation()
    if (!window.confirm('Delete this conversation permanently?')) return
    try {
      await api.deleteChatConversation(id)
      const remaining = conversations.filter(c => c.id !== id)
      setConversations(remaining)
      if (activeConv?.id === id) {
        if (remaining.length > 0) {
          await selectConversation(remaining[0].id)
        } else {
          setActiveConv(null)
          setMessages([])
        }
      }
      showToast('Conversation deleted.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not delete conversation.', 'error')
    }
  }

  const handleClearConversation = async () => {
    if (!activeConv) return
    if (!window.confirm('Clear all messages in this conversation?')) return
    try {
      await api.clearChatMessages(activeConv.id)
      setMessages([])
      setCrisisCard(null)
      setServiceNotice('')
      setConversations(prev => prev.map(c => c.id === activeConv.id ? { ...c, title: 'New conversation', message_count: 0 } : c))
      setActiveConv(prev => prev ? { ...prev, title: 'New conversation' } : prev)
      showToast('Conversation cleared.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not clear conversation.', 'error')
    }
  }

  const sendMessage = async (textOverride = null) => {
    const text = (textOverride ?? input).trim()
    if (!text || sending) return

    setSending(true)
    setServiceNotice('')
    if (textOverride === null) setInput('')

    let conv = activeConv
    try {
      if (!conv) {
        const created = await api.createChatConversation('New conversation')
        conv = created.conversation
        setActiveConv(conv)
        setConversations(prev => [conv, ...prev])
      }

      // Optimistically render user message while waiting for AI
      const tempId = `temp-${Date.now()}`
      setMessages(prev => [
        ...prev,
        { id: tempId, role: 'user', content: text, created_at: new Date().toISOString() },
      ])

      const res = await api.sendChatMessage(conv.id, text)
      setMessages(prev => [
        ...prev.filter(m => m.id !== tempId),
        res.user_message,
        res.assistant_message,
      ])
      if (res.safety_resources) setCrisisCard(res.safety_resources)

      setConversations(prev => {
        const target = prev.find(c => c.id === conv.id)
        const rest = prev.filter(c => c.id !== conv.id)
        const updatedConv = target
          ? {
              ...target,
              title: res.conversation_title || target.title,
              updated_at: new Date().toISOString(),
              message_count: (target.message_count || 0) + 2,
            }
          : {
              ...conv,
              title: res.conversation_title || conv.title,
              updated_at: new Date().toISOString(),
              message_count: 2,
            }
        return [updatedConv, ...rest]
      })
      setActiveConv(prev => prev ? { ...prev, title: res.conversation_title || prev.title } : prev)
    } catch (err) {
      const payload = err.payload || {}
      if (payload.user_message) {
        setMessages(prev => [...prev.filter(m => !String(m.id).startsWith('temp-')), payload.user_message])
      }
      if (payload.safety_resources) {
        setCrisisCard(payload.safety_resources)
      }
      setServiceNotice(err.message || 'MindBridge AI service is currently unavailable. Please try again shortly or connect with a campus counsellor.')
    } finally {
      setSending(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const HistorySidebar = ({ mobile = false }) => (
    <div className="flex flex-col h-full bg-white">
      <div className="p-4 border-b border-calm-100 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={startNewConversation}
          className="btn-primary text-xs py-2 px-3 flex-1 justify-center"
        >
          <MessageSquarePlus size={15} /> New Chat
        </button>
        {mobile && (
          <button onClick={() => setHistoryOpen(false)} className="p-1.5 text-calm-500">
            <X size={18} />
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-2.5 space-y-1">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-calm-400 px-2.5 py-1">
          Your Conversations
        </p>
        {loadingConv ? (
          <p className="text-xs text-calm-400 px-2.5 py-4">Loading…</p>
        ) : conversations.length === 0 ? (
          <p className="text-xs text-calm-400 px-2.5 py-4">No past chats yet.</p>
        ) : (
          conversations.map(c => {
            const active = activeConv?.id === c.id
            return (
              <div
                key={c.id}
                onClick={() => selectConversation(c.id)}
                className={`group flex items-center justify-between gap-2 px-3 py-2.5 rounded-xl text-xs cursor-pointer transition-colors ${
                  active ? 'bg-brand-50 text-brand-800 font-semibold' : 'text-calm-700 hover:bg-calm-50'
                }`}
              >
                <span className="truncate flex-1">{c.title}</span>
                <button
                  type="button"
                  onClick={(e) => handleDeleteConversation(c.id, e)}
                  title="Delete conversation"
                  className="opacity-60 group-hover:opacity-100 text-calm-400 hover:text-red-600 p-1"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            )
          })
        )}
      </div>

      <div className="p-3 border-t border-calm-100 text-[11px] text-calm-400 leading-relaxed">
        Chats remain private to your student account and are not shared with coordinators or administrators.
      </div>
    </div>
  )

  return (
    <div className="h-full flex bg-calm-50 overflow-hidden">
      {/* Desktop Conversation Sidebar */}
      <aside className="hidden md:flex flex-col w-68 border-r border-calm-200 bg-white shrink-0" style={{ width: '17rem' }}>
        <HistorySidebar />
      </aside>

      {/* Mobile Conversation Drawer */}
      {historyOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/30" onClick={() => setHistoryOpen(false)} />
          <aside className="absolute left-0 top-0 bottom-0 w-72 bg-white shadow-xl z-50">
            <HistorySidebar mobile />
          </aside>
        </div>
      )}

      {/* Main Chat Pane */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Chat Header */}
        <div className="px-4 sm:px-6 py-3 bg-white border-b border-calm-200 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setHistoryOpen(true)}
              className="md:hidden p-2 rounded-xl border border-calm-200 text-calm-600"
              aria-label="Conversation history"
            >
              <History size={16} />
            </button>
            <div className="w-9 h-9 rounded-xl bg-brand-600 text-white flex items-center justify-center shrink-0">
              <Bot size={18} />
            </div>
            <div className="min-w-0">
              <h1 className="font-semibold text-calm-900 text-sm sm:text-base truncate">
                {activeConv?.title && activeConv.title !== 'New conversation' ? activeConv.title : 'MindBridge AI Chat'}
              </h1>
              <p className="text-[11px] text-calm-500 truncate">
                Supportive student companion · Not a clinical diagnosis or emergency service
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button type="button" onClick={startNewConversation} className="btn-secondary text-xs py-1.5 px-3 md:hidden">
              New
            </button>
            {activeConv && messages.length > 0 && (
              <button
                type="button"
                onClick={handleClearConversation}
                className="btn-ghost text-xs py-1.5 px-2.5 text-calm-600"
                title="Clear conversation messages"
              >
                <Eraser size={14} /> <span className="hidden sm:inline">Clear</span>
              </button>
            )}
          </div>
        </div>

        {/* Non-diagnostic / configuration notice */}
        {!serviceStatus.configured && (
          <div className="mx-4 sm:mx-6 mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900 flex items-center gap-2">
            <AlertTriangle size={15} className="shrink-0 text-amber-600" />
            <span>
              AI provider API key is not configured on the backend (<code className="font-mono">GEMINI_API_KEY</code> or <code className="font-mono">OPENAI_API_KEY</code>). You can still explore <button type="button" onClick={() => navigate('/support')} className="underline font-semibold">Support Resources</button> or <button type="button" onClick={() => navigate('/appointments')} className="underline font-semibold">Book a Counsellor</button>.
            </span>
          </div>
        )}

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-5">
          {loadingConv && messages.length === 0 ? (
            <div className="max-w-3xl mx-auto space-y-4 py-8">
              <div className="h-12 w-2/3 bg-calm-200/70 rounded-2xl animate-pulse" />
              <div className="h-20 w-3/4 bg-calm-200/70 rounded-2xl animate-pulse ml-auto" />
              <div className="h-16 w-2/3 bg-calm-200/70 rounded-2xl animate-pulse" />
            </div>
          ) : messages.length === 0 ? (
            <div className="max-w-2xl mx-auto py-8 text-center space-y-6 fade-in">
              <div className="w-14 h-14 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center mx-auto">
                <Sparkles size={26} />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-calm-900">How can I support you today?</h2>
                <p className="text-sm text-calm-500 mt-2 max-w-lg mx-auto">
                  Talk naturally about study stress, exam preparation, time management, college adjustment, loneliness, or everyday challenges.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2.5">
                {SUGGESTED_PROMPTS.map(prompt => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={sending}
                    onClick={() => sendMessage(prompt)}
                    className="rounded-xl border border-calm-200 bg-white hover:border-brand-300 hover:bg-brand-50/60 px-4 py-2.5 text-xs sm:text-sm text-calm-700 font-medium transition-all shadow-sm disabled:opacity-50"
                  >
                    &ldquo;{prompt}&rdquo;
                  </button>
                ))}
              </div>
              <div className="inline-flex items-center gap-2 rounded-xl bg-white border border-calm-200 px-4 py-2.5 text-xs text-calm-500">
                <Shield size={14} className="text-brand-600" />
                MindBridge AI is not a doctor or psychologist and never diagnoses conditions.
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto space-y-4">
              {messages.map(m => {
                const isUser = m.role === 'user'
                return (
                  <div key={m.id} className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
                    {!isUser && (
                      <div className="w-8 h-8 rounded-xl bg-brand-600 text-white flex items-center justify-center shrink-0 mt-0.5">
                        <Bot size={16} />
                      </div>
                    )}
                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                        isUser
                          ? 'bg-brand-600 text-white rounded-tr-sm'
                          : 'bg-white border border-calm-200 text-calm-800 rounded-tl-sm shadow-sm'
                      }`}
                    >
                      {m.content}
                    </div>
                    {isUser && (
                      <div className="w-8 h-8 rounded-xl bg-calm-200 text-calm-700 flex items-center justify-center shrink-0 mt-0.5">
                        <User size={16} />
                      </div>
                    )}
                  </div>
                )
              })}

              {sending && (
                <div className="flex items-start gap-3">
                  <div className="w-8 h-8 rounded-xl bg-brand-600 text-white flex items-center justify-center shrink-0">
                    <Bot size={16} />
                  </div>
                  <div className="bg-white border border-calm-200 rounded-2xl rounded-tl-sm px-4 py-3 text-sm text-calm-500 shadow-sm flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" />
                    <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" style={{ animationDelay: '0.15s' }} />
                    <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" style={{ animationDelay: '0.3s' }} />
                    <span className="ml-2 text-xs">MindBridge AI is thinking…</span>
                  </div>
                </div>
              )}
            </div>
          )}

          {(crisisCard || serviceNotice) && (
            <div className="max-w-3xl mx-auto space-y-4">
              {crisisCard && (
                <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 space-y-3">
                  <div className="flex items-center gap-2 text-red-900 font-semibold text-sm">
                    <PhoneCall size={16} /> Immediate Human &amp; Crisis Support
                  </div>
                  <p className="text-xs text-red-800 leading-relaxed">{crisisCard.message}</p>
                  <div className="grid sm:grid-cols-2 gap-2">
                    {(crisisCard.contacts || []).map(c => (
                      <div key={c.label} className="bg-white rounded-xl border border-red-200 px-3 py-2 flex items-center justify-between">
                        <span className="text-xs font-medium text-calm-800">{c.label}</span>
                        <span className="text-xs font-bold text-red-700">{c.number}</span>
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate('/appointments')}
                    className="btn-secondary text-xs py-1.5 px-3 border-red-200 text-red-800"
                  >
                    Request Campus Counselling Appointment
                  </button>
                </div>
              )}

              {serviceNotice && (
                <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 space-y-2">
                  <p className="font-semibold">AI Service Unavailable</p>
                  <p>{serviceNotice}</p>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={() => navigate('/support')} className="btn-secondary text-xs py-1 px-2.5">Browse Support Resources</button>
                    <button type="button" onClick={() => navigate('/appointments')} className="btn-secondary text-xs py-1 px-2.5">Request Counselling</button>
                  </div>
                </div>
              )}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Bottom Input Bar */}
        <div className="p-3 sm:p-4 bg-white border-t border-calm-200">
          <div className="max-w-3xl mx-auto">
            <div className="flex items-end gap-2 bg-calm-50 border border-calm-200 rounded-2xl p-2 focus-within:ring-2 focus-within:ring-brand-300 focus-within:border-brand-400">
              <textarea
                rows={1}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Message MindBridge AI… (Press Enter to send, Shift+Enter for new line)"
                className="flex-1 bg-transparent px-2.5 py-2 text-sm text-calm-900 placeholder-calm-400 resize-none focus:outline-none max-h-36"
                maxLength={4000}
              />
              <button
                type="button"
                disabled={!input.trim() || sending}
                onClick={() => sendMessage()}
                aria-label="Send message"
                className="btn-primary p-2.5 rounded-xl shrink-0"
              >
                <Send size={16} />
              </button>
            </div>
            <p className="text-[11px] text-calm-400 text-center mt-2">
              MindBridge AI does not diagnose conditions or monitor continuously. Separate from structured check-in assessments.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
