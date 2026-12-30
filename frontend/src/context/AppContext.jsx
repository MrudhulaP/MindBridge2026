import { createContext, useContext, useReducer, useCallback, useEffect } from 'react'
import { api } from '../lib/api'

const AppContext = createContext(null)

export function homePathForRole(role) {
  if (role === 'admin' || role === 'super_admin') return '/institution'
  if (role === 'counsellor') return '/counsellor'
  if (role === 'coordinator') return '/coordinator'
  return '/dashboard'
}

const initialState = {
  assessment: readStoredJson('mindbridge-assessment', {}),
  expressText: localStorage.getItem('mindbridge-express-text') || '',
  analysisResult: readStoredJson('mindbridge-analysis', null),
  toast: null,
  session: readStoredSession(),
}

function readStoredJson(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key) || 'null') ?? fallback
  } catch {
    return fallback
  }
}

function readStoredSession() {
  try {
    return JSON.parse(localStorage.getItem('mindbridge-session') || 'null')
  } catch {
    return null
  }
}

function reducer(state, action) {
  switch (action.type) {
    case 'SET_ASSESSMENT':
      return { ...state, assessment: action.payload }
    case 'SET_EXPRESS_TEXT':
      return { ...state, expressText: action.payload }
    case 'SET_ANALYSIS_RESULT':
      return { ...state, analysisResult: action.payload }
    case 'SHOW_TOAST':
      return { ...state, toast: action.payload }
    case 'CLEAR_TOAST':
      return { ...state, toast: null }
    case 'SET_SESSION':
      return { ...state, session: action.payload }
    case 'CLEAR_SESSION':
      return { ...state, session: null, assessment: {}, expressText: '', analysisResult: null }
    default:
      return state
  }
}

export function AppProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState)

  useEffect(() => {
    localStorage.setItem('mindbridge-assessment', JSON.stringify(state.assessment))
  }, [state.assessment])

  useEffect(() => {
    localStorage.setItem('mindbridge-express-text', state.expressText)
  }, [state.expressText])

  useEffect(() => {
    if (state.analysisResult) {
      localStorage.setItem('mindbridge-analysis', JSON.stringify(state.analysisResult))
    }
  }, [state.analysisResult])

  const showToast = useCallback((message, type = 'info') => {
    dispatch({ type: 'SHOW_TOAST', payload: { message, type } })
    setTimeout(() => dispatch({ type: 'CLEAR_TOAST' }), 4000)
  }, [])

  const setSession = useCallback((session) => {
    localStorage.setItem('mindbridge-session', JSON.stringify(session))
    dispatch({ type: 'SET_SESSION', payload: session })
  }, [])

  const signOut = useCallback(() => {
    if (localStorage.getItem('mindbridge-session')) {
      api.logout().catch(() => {})
    }
    localStorage.removeItem('mindbridge-session')
    localStorage.removeItem('mindbridge-assessment')
    localStorage.removeItem('mindbridge-express-text')
    localStorage.removeItem('mindbridge-analysis')
    dispatch({ type: 'CLEAR_SESSION' })
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => {
      localStorage.removeItem('mindbridge-session')
      dispatch({ type: 'CLEAR_SESSION' })
    }
    window.addEventListener('mindbridge:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('mindbridge:unauthorized', handleUnauthorized)
  }, [])

  useEffect(() => {
    if (!state.session?.token) return
    let active = true
    api.getMe()
      .then(res => {
        if (active && res?.user) {
          const nextSession = { ...state.session, user: res.user }
          localStorage.setItem('mindbridge-session', JSON.stringify(nextSession))
          dispatch({ type: 'SET_SESSION', payload: nextSession })
        }
      })
      .catch(() => {})
    return () => { active = false }
  }, [state.session?.token])

  return (
    <AppContext.Provider value={{ state, dispatch, showToast, setSession, signOut }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used within AppProvider')
  return ctx
}
