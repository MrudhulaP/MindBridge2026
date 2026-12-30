import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Activity, ArrowLeft, ArrowRight, CheckCircle2, Compass, HeartHandshake, ShieldCheck, Users } from 'lucide-react'
import { homePathForRole, useApp } from '../context/AppContext'
import { api } from '../lib/api'

const PORTALS = [
  { id: 'student', label: 'Student', icon: Activity },
  { id: 'counsellor', label: 'Counsellor', icon: HeartHandshake },
  { id: 'coordinator', label: 'Club Coordinator', icon: Compass },
]

export default function AuthPage({ admin = false }) {
  const { state, setSession } = useApp()
  const location = useLocation()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const initialPortal = searchParams.get('portal')
  const [portal, setPortal] = useState(
    PORTALS.some(p => p.id === initialPortal) ? initialPortal : 'student'
  )
  const [signup, setSignup] = useState(false)
  const [adminMode, setAdminMode] = useState(searchParams.get('invite') ? 'invite' : 'login') // login | setup | invite
  const [setupStatus, setSetupStatus] = useState({ has_admin: true, initial_setup_available: false })

  // Shared fields
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')

  // Student signup fields
  const [usn, setUsn] = useState('')
  const [department, setDepartment] = useState('Computer Science')
  const [yearOfStudy, setYearOfStudy] = useState(1)
  const [semester, setSemester] = useState(1)
  const [section, setSection] = useState('A')

  // Counsellor signup fields
  const [designation, setDesignation] = useState('Student Counsellor')
  const [areasOfSupport, setAreasOfSupport] = useState('Academic pressure, Stress, Adjustment')
  const [availabilitySummary, setAvailabilitySummary] = useState('Mon–Fri, 9:30 AM – 4:30 PM')
  const [contactInfo, setContactInfo] = useState('')
  const [bio, setBio] = useState('')

  // Coordinator signup fields
  const [clubName, setClubName] = useState('')
  const [clubCategory, setClubCategory] = useState('Wellness and peer support')

  // Admin invite token
  const [inviteToken, setInviteToken] = useState(searchParams.get('invite') || '')

  const [error, setError] = useState('')
  const [pendingNotice, setPendingNotice] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (admin) {
      api.adminSetupStatus()
        .then(res => {
          setSetupStatus(res)
          if (res.initial_setup_available && !searchParams.get('invite')) {
            setAdminMode('setup')
          }
        })
        .catch(() => {})
    }
  }, [admin, searchParams])

  if (state.session) {
    return <Navigate to={homePathForRole(state.session.user?.role)} replace />
  }

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setPendingNotice('')
    setLoading(true)
    try {
      if (admin) {
        let session
        if (adminMode === 'setup') {
          session = await api.adminInitialSetup({ name, email, password })
        } else if (adminMode === 'invite') {
          session = await api.adminAcceptInvite({ token: inviteToken, name, password })
        } else {
          session = await api.adminLogin({ email, password })
        }
        setSession(session)
        navigate('/institution', { replace: true })
        return
      }

      if (portal === 'student') {
        const session = signup
          ? await api.studentSignup({
              name,
              email,
              password,
              usn: usn || null,
              department,
              year_of_study: Number(yearOfStudy),
              semester: Number(semester),
              section,
            })
          : await api.studentLogin({ identifier, password })
        setSession(session)
        const destination = location.state?.from?.pathname
        const validStudentDest =
          destination &&
          destination.startsWith('/') &&
          !destination.startsWith('/admin') &&
          !destination.startsWith('/institution') &&
          !destination.startsWith('/counsellor') &&
          !destination.startsWith('/coordinator') &&
          destination !== '/login'
        navigate(validStudentDest ? destination : '/dashboard', { replace: true })
        return
      }

      if (portal === 'counsellor') {
        if (signup) {
          const res = await api.counsellorRegister({
            name,
            email,
            password,
            designation,
            department,
            areas_of_support: areasOfSupport.split(',').map(s => s.trim()).filter(Boolean),
            availability_summary: availabilitySummary,
            contact_info: contactInfo,
            bio,
          })
          setPendingNotice(res.message || 'Registration submitted. Awaiting administrator approval.')
          setSignup(false)
          return
        }
        const session = await api.counsellorLogin({ email, password })
        setSession(session)
        const destination = location.state?.from?.pathname
        navigate(destination && destination.startsWith('/counsellor') ? destination : '/counsellor', { replace: true })
        return
      }

      if (portal === 'coordinator') {
        if (signup) {
          const res = await api.coordinatorRegister({
            name,
            email,
            password,
            club_name: clubName,
            club_category: clubCategory,
            department,
            contact_info: contactInfo,
          })
          setPendingNotice(res.message || 'Club coordinator registration submitted for administrator approval.')
          setSignup(false)
          return
        }
        const session = await api.coordinatorLogin({ email, password })
        setSession(session)
        const destination = location.state?.from?.pathname
        navigate(destination && destination.startsWith('/coordinator') ? destination : '/coordinator', { replace: true })
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to sign in. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-brand-50/70 to-white px-4 py-8 flex flex-col">
      <div className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <Link to="/" className="inline-flex items-center gap-2 text-sm text-calm-600 hover:text-brand-700">
          <ArrowLeft size={16} /> Back to MindBridge
        </Link>
        {admin ? (
          <Link to="/login" className="text-xs font-medium text-calm-500 hover:text-brand-700">
            Student / Staff Portal Sign in
          </Link>
        ) : (
          <Link to="/admin/login" className="text-xs font-medium text-calm-500 hover:text-brand-700">
            Administrator Sign in
          </Link>
        )}
      </div>

      <div className="flex-1 flex items-center justify-center py-8">
        <div className="card w-full max-w-lg p-7 sm:p-9">
          <div className="w-12 h-12 bg-brand-600 rounded-2xl flex items-center justify-center mb-5">
            {admin ? <ShieldCheck size={23} className="text-white" /> : <Users size={23} className="text-white" />}
          </div>

          {!admin && (
            <div className="grid grid-cols-3 gap-1.5 bg-calm-100 p-1 rounded-xl mb-6">
              {PORTALS.map(item => {
                const Icon = item.icon
                const active = portal === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => { setPortal(item.id); setError(''); setPendingNotice('') }}
                    className={`flex items-center justify-center gap-1.5 py-2 px-2 rounded-lg text-xs font-semibold transition-all ${
                      active ? 'bg-white text-brand-700 shadow-sm' : 'text-calm-600 hover:text-calm-900'
                    }`}
                  >
                    <Icon size={14} />
                    <span>{item.label}</span>
                  </button>
                )
              })}
            </div>
          )}

          {admin && (
            <div className="flex flex-wrap gap-2 mb-5">
              <button
                type="button"
                onClick={() => { setAdminMode('login'); setError('') }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${adminMode === 'login' ? 'bg-brand-600 text-white' : 'bg-calm-100 text-calm-600'}`}
              >
                Admin Sign In
              </button>
              <button
                type="button"
                onClick={() => { setAdminMode('invite'); setError('') }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${adminMode === 'invite' ? 'bg-brand-600 text-white' : 'bg-calm-100 text-calm-600'}`}
              >
                Accept Invite
              </button>
              {setupStatus.initial_setup_available && (
                <button
                  type="button"
                  onClick={() => { setAdminMode('setup'); setError('') }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${adminMode === 'setup' ? 'bg-teal-600 text-white' : 'bg-teal-50 text-teal-700'}`}
                >
                  Initial Super Admin Setup
                </button>
              )}
            </div>
          )}

          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700 mb-1.5">
            {admin
              ? (adminMode === 'setup' ? 'One-Time Super Admin Setup' : adminMode === 'invite' ? 'Admin Invitation' : 'Institutional Administration')
              : `${portal === 'coordinator' ? 'Club Coordinator' : portal} portal`}
          </p>
          <h1 className="text-2xl font-bold text-calm-900 mb-2">
            {admin
              ? (adminMode === 'setup' ? 'Initialize Super Admin' : adminMode === 'invite' ? 'Activate Admin Account' : 'Administrator Sign In')
              : signup
                ? (portal === 'student' ? 'Create student account' : portal === 'counsellor' ? 'Counsellor registration' : 'Club coordinator registration')
                : 'Welcome back'}
          </h1>
          <p className="text-sm text-calm-500 mb-6">
            {admin
              ? (adminMode === 'setup'
                ? 'No administrator exists yet. Create the initial institutional Super Admin account.'
                : adminMode === 'invite'
                  ? 'Enter your invitation token from a Super Admin to activate your administrator access.'
                  : 'Sign in with authorized institutional administrator credentials.')
              : signup
                ? (portal === 'student'
                  ? 'Create your private student account to access check-ins, support, AI chat, and campus life.'
                  : 'Submit your details for administrator verification before portal activation.')
                : (portal === 'student'
                  ? 'Sign in with your college email or USN / Student ID.'
                  : 'Sign in with your approved institutional email and password.')}
          </p>

          {pendingNotice && (
            <div role="status" className="flex items-start gap-2.5 text-sm text-teal-800 bg-teal-50 border border-teal-200 rounded-xl px-4 py-3 mb-5">
              <CheckCircle2 size={18} className="shrink-0 mt-0.5 text-teal-600" />
              <span>{pendingNotice}</span>
            </div>
          )}

          <form onSubmit={submit} className="space-y-4">
            {(signup || (admin && (adminMode === 'setup' || adminMode === 'invite'))) && (
              <label className="block text-sm font-medium text-calm-700">
                Full name
                <input className="input-field mt-1.5" autoComplete="name" required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} />
              </label>
            )}

            {admin && adminMode === 'invite' && (
              <label className="block text-sm font-medium text-calm-700">
                Invitation token
                <input className="input-field mt-1.5 font-mono text-sm" required minLength={12} value={inviteToken} onChange={e => setInviteToken(e.target.value)} placeholder="Paste the one-time token" />
              </label>
            )}

            {!admin && portal === 'student' && !signup ? (
              <label className="block text-sm font-medium text-calm-700">
                College Email or USN / Student ID
                <input className="input-field mt-1.5" required maxLength={254} value={identifier} onChange={e => setIdentifier(e.target.value)} placeholder="student@mindbridge.edu or 1MB23CS042" />
              </label>
            ) : !(admin && adminMode === 'invite') && (
              <label className="block text-sm font-medium text-calm-700">
                Email address
                <input className="input-field mt-1.5" type="email" autoComplete="email" required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} />
              </label>
            )}

            <label className="block text-sm font-medium text-calm-700">
              Password
              <input
                className="input-field mt-1.5"
                type="password"
                autoComplete={signup || adminMode !== 'login' ? 'new-password' : 'current-password'}
                required
                minLength={admin && adminMode !== 'login' ? 10 : signup ? 8 : 1}
                maxLength={128}
                value={password}
                onChange={e => setPassword(e.target.value)}
              />
              {(signup || (admin && adminMode !== 'login')) && (
                <span className="block text-xs text-calm-400 mt-1">
                  Use at least {admin ? 10 : 8} characters.
                </span>
              )}
            </label>

            {!admin && signup && portal === 'student' && (
              <div className="grid sm:grid-cols-2 gap-3 pt-1">
                <label className="block text-sm font-medium text-calm-700">
                  USN / Student ID
                  <input className="input-field mt-1" maxLength={64} value={usn} onChange={e => setUsn(e.target.value)} placeholder="e.g. 1MB24CS001" />
                </label>
                <label className="block text-sm font-medium text-calm-700">
                  Department
                  <input className="input-field mt-1" required maxLength={120} value={department} onChange={e => setDepartment(e.target.value)} />
                </label>
                <label className="block text-sm font-medium text-calm-700">
                  Year of Study
                  <select className="input-field mt-1" value={yearOfStudy} onChange={e => setYearOfStudy(e.target.value)}>
                    {[1, 2, 3, 4, 5, 6].map(y => <option key={y} value={y}>Year {y}</option>)}
                  </select>
                </label>
                <label className="block text-sm font-medium text-calm-700">
                  Semester & Section
                  <div className="grid grid-cols-2 gap-2 mt-1">
                    <input className="input-field" type="number" min={1} max={12} value={semester} onChange={e => setSemester(e.target.value)} />
                    <input className="input-field" maxLength={12} value={section} onChange={e => setSection(e.target.value)} placeholder="A" />
                  </div>
                </label>
              </div>
            )}

            {!admin && signup && portal === 'counsellor' && (
              <div className="space-y-3 pt-1">
                <div className="grid sm:grid-cols-2 gap-3">
                  <label className="block text-sm font-medium text-calm-700">
                    Designation
                    <input className="input-field mt-1" required value={designation} onChange={e => setDesignation(e.target.value)} />
                  </label>
                  <label className="block text-sm font-medium text-calm-700">
                    Department
                    <input className="input-field mt-1" required value={department} onChange={e => setDepartment(e.target.value)} />
                  </label>
                </div>
                <label className="block text-sm font-medium text-calm-700">
                  Areas of support (comma-separated)
                  <input className="input-field mt-1" value={areasOfSupport} onChange={e => setAreasOfSupport(e.target.value)} />
                </label>
                <label className="block text-sm font-medium text-calm-700">
                  Availability summary
                  <input className="input-field mt-1" value={availabilitySummary} onChange={e => setAvailabilitySummary(e.target.value)} />
                </label>
                <label className="block text-sm font-medium text-calm-700">
                  Short professional bio
                  <textarea className="input-field mt-1 min-h-20" value={bio} onChange={e => setBio(e.target.value)} />
                </label>
              </div>
            )}

            {!admin && signup && portal === 'coordinator' && (
              <div className="space-y-3 pt-1">
                <label className="block text-sm font-medium text-calm-700">
                  Club name
                  <input className="input-field mt-1" required minLength={2} maxLength={140} value={clubName} onChange={e => setClubName(e.target.value)} placeholder="e.g. Campus Wellness Collective" />
                </label>
                <div className="grid sm:grid-cols-2 gap-3">
                  <label className="block text-sm font-medium text-calm-700">
                    Club category
                    <select className="input-field mt-1" value={clubCategory} onChange={e => setClubCategory(e.target.value)}>
                      <option>Wellness and peer support</option>
                      <option>Technical</option>
                      <option>Cultural</option>
                      <option>Sports</option>
                      <option>Art and creativity</option>
                      <option>Social service</option>
                      <option>Entrepreneurship</option>
                    </select>
                  </label>
                  <label className="block text-sm font-medium text-calm-700">
                    Department / Affiliation
                    <input className="input-field mt-1" value={department} onChange={e => setDepartment(e.target.value)} />
                  </label>
                </div>
                <label className="block text-sm font-medium text-calm-700">
                  Contact info
                  <input className="input-field mt-1" value={contactInfo} onChange={e => setContactInfo(e.target.value)} placeholder="Phone or club desk email" />
                </label>
              </div>
            )}

            {error && (
              <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2.5">
                {error}
              </p>
            )}

            <button disabled={loading} className="btn-primary w-full justify-center py-3">
              {loading
                ? 'Please wait…'
                : admin
                  ? (adminMode === 'setup' ? 'Create Super Admin' : adminMode === 'invite' ? 'Activate Admin Account' : 'Sign in securely')
                  : signup
                    ? (portal === 'student' ? 'Create student account' : 'Submit for admin approval')
                    : 'Sign in'}
              {!loading && <ArrowRight size={16} />}
            </button>
          </form>

          {!admin && (
            <p className="text-sm text-center text-calm-500 mt-6">
              {signup ? 'Already have an account?' : 'Need a new account?'}{' '}
              <button
                type="button"
                onClick={() => { setSignup(!signup); setError(''); setPendingNotice('') }}
                className="font-semibold text-brand-700 hover:text-brand-800"
              >
                {signup ? 'Sign in' : portal === 'student' ? 'Register as student' : `Apply as ${portal}`}
              </button>
            </p>
          )}
          {admin && (
            <p className="text-xs text-calm-400 text-center mt-6">
              Administrator registration is restricted to one-time initial setup or Super Admin invitations.
            </p>
          )}
        </div>
      </div>
      <p className="text-center text-xs text-calm-400">MindBridge offers support navigation and is not a diagnosis tool.</p>
    </div>
  )
}
