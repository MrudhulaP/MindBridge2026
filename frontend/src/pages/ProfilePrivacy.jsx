import { useEffect, useState } from 'react'
import { Bell, Lock, Save, Shield, UserCheck } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../lib/api'

const CONSENT_LABELS = {
  share_checkins_with_counsellor: {
    title: 'Share check-in summaries with assigned counsellor',
    desc: 'Allows your assigned or requested counsellor to view your mood check-in scores and support level.',
  },
  share_reflections_with_counsellor: {
    title: 'Share selected reflections with assigned counsellor',
    desc: 'Allows your counsellor to read reflections that you explicitly mark as "Shared".',
  },
  followup_reminders: {
    title: 'Gentle follow-up reminders',
    desc: 'Allows MindBridge and your counsellor to schedule optional check-in reminders.',
  },
  anonymous_research: {
    title: 'Include anonymized trends in institutional planning',
    desc: 'Only aggregated, small-group-suppressed statistics are ever visible to administrators.',
  },
}

export default function ProfilePrivacy() {
  const { state, setSession, showToast } = useApp()
  const [profileForm, setProfileForm] = useState({
    name: '',
    department: '',
    year_of_study: 1,
    semester: 1,
    section: 'A',
    phone: '',
    bio: '',
  })
  const [consents, setConsents] = useState([])
  const [notifPrefs, setNotifPrefs] = useState({
    in_app_enabled: true,
    email_enabled: false,
    followup_reminders_enabled: true,
    event_updates_enabled: true,
    email_provider_configured: false,
  })
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    Promise.all([
      api.getMe(),
      api.getConsents(),
      api.getNotificationPreferences(),
    ]).then(([meRes, cRes, nRes]) => {
      const u = meRes.user
      setProfileForm({
        name: u.name || '',
        department: u.profile?.department || '',
        year_of_study: u.profile?.year_of_study || 1,
        semester: u.profile?.semester || 1,
        section: u.profile?.section || 'A',
        phone: u.profile?.phone || '',
        bio: u.profile?.bio || '',
      })
      setConsents(cRes.consents || [])
      setNotifPrefs(nRes)
    }).catch(err => showToast(err.message || 'Unable to load profile settings.', 'error'))
  }, [showToast])

  const saveProfile = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const res = await api.updateProfile({
        ...profileForm,
        year_of_study: Number(profileForm.year_of_study),
        semester: Number(profileForm.semester),
      })
      setSession({ ...state.session, user: res.user })
      showToast('Profile updated.', 'success')
    } catch (err) {
      showToast(err.message || 'Could not update profile.', 'error')
    } finally {
      setSaving(false)
    }
  }

  const toggleConsent = async (scope, current) => {
    try {
      await api.updateConsent(scope, !current)
      setConsents(prev => prev.map(c => c.scope === scope ? { ...c, granted: !current } : c))
      showToast('Consent preference saved.', 'success')
    } catch (err) {
      showToast(err.message || 'Failed to update consent.', 'error')
    }
  }

  const toggleNotifPref = async (key) => {
    const next = { ...notifPrefs, [key]: !notifPrefs[key] }
    setNotifPrefs(next)
    try {
      await api.updateNotificationPreferences({
        in_app_enabled: next.in_app_enabled,
        email_enabled: next.email_enabled,
        followup_reminders_enabled: next.followup_reminders_enabled,
        event_updates_enabled: next.event_updates_enabled,
      })
      showToast('Notification preferences saved.', 'success')
    } catch (err) {
      showToast(err.message || 'Failed to update notification preferences.', 'error')
    }
  }

  return (
    <div className="page-container max-w-4xl mx-auto fade-in space-y-6">
      <div>
        <h1 className="section-title mb-1">Profile, Consent &amp; Notification Controls</h1>
        <p className="text-sm text-calm-500">Manage your academic profile and decide exactly what information is shared.</p>
      </div>

      {/* Profile Form */}
      <form onSubmit={saveProfile} className="card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <UserCheck size={18} className="text-brand-600" />
          <h2 className="font-semibold text-calm-900">Student Profile</h2>
        </div>
        <div className="grid sm:grid-cols-2 gap-4">
          <label className="block text-sm font-medium text-calm-700">
            Full name
            <input className="input-field mt-1" required value={profileForm.name} onChange={e => setProfileForm(p => ({ ...p, name: e.target.value }))} />
          </label>
          <label className="block text-sm font-medium text-calm-700">
            Department
            <input className="input-field mt-1" required value={profileForm.department} onChange={e => setProfileForm(p => ({ ...p, department: e.target.value }))} />
          </label>
          <label className="block text-sm font-medium text-calm-700">
            Year of study
            <select className="input-field mt-1" value={profileForm.year_of_study} onChange={e => setProfileForm(p => ({ ...p, year_of_study: e.target.value }))}>
              {[1, 2, 3, 4, 5, 6].map(y => <option key={y} value={y}>Year {y}</option>)}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm font-medium text-calm-700">
              Semester
              <input type="number" min={1} max={12} className="input-field mt-1" value={profileForm.semester} onChange={e => setProfileForm(p => ({ ...p, semester: e.target.value }))} />
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Section
              <input className="input-field mt-1" value={profileForm.section} onChange={e => setProfileForm(p => ({ ...p, section: e.target.value }))} />
            </label>
          </div>
          <label className="block text-sm font-medium text-calm-700">
            Phone (optional)
            <input className="input-field mt-1" value={profileForm.phone} onChange={e => setProfileForm(p => ({ ...p, phone: e.target.value }))} />
          </label>
          <label className="block text-sm font-medium text-calm-700">
            Short bio (optional)
            <input className="input-field mt-1" value={profileForm.bio} onChange={e => setProfileForm(p => ({ ...p, bio: e.target.value }))} />
          </label>
        </div>
        <button disabled={saving} className="btn-primary text-sm">
          <Save size={15} /> {saving ? 'Saving…' : 'Save Profile'}
        </button>
      </form>

      {/* Consent Management */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Lock size={18} className="text-teal-600" />
          <div>
            <h2 className="font-semibold text-calm-900">Privacy &amp; Consent Controls</h2>
            <p className="text-xs text-calm-500">Club coordinators never have access to any of your well-being data regardless of these settings.</p>
          </div>
        </div>
        <div className="space-y-3">
          {consents.map(c => {
            const meta = CONSENT_LABELS[c.scope] || { title: c.scope, desc: '' }
            return (
              <label key={c.scope} className="flex items-start justify-between gap-4 rounded-xl border border-calm-200 p-4 cursor-pointer hover:bg-calm-50">
                <div>
                  <p className="text-sm font-medium text-calm-900">{meta.title}</p>
                  <p className="text-xs text-calm-500 mt-0.5">{meta.desc}</p>
                </div>
                <input
                  type="checkbox"
                  checked={c.granted}
                  onChange={() => toggleConsent(c.scope, c.granted)}
                  className="mt-1 h-4 w-4 accent-brand-600"
                />
              </label>
            )
          })}
        </div>
      </section>

      {/* Notification Preferences */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Bell size={18} className="text-brand-600" />
          <div>
            <h2 className="font-semibold text-calm-900">Notification Preferences</h2>
            <p className="text-xs text-calm-500">Control in-app reminders and updates. Notification previews never contain sensitive mental-health details.</p>
          </div>
        </div>
        <div className="space-y-3 text-sm">
          {[
            ['in_app_enabled', 'In-app notifications (appointments, clubs, support plans)'],
            ['followup_reminders_enabled', 'Follow-up check-in reminders'],
            ['event_updates_enabled', 'Campus event & club announcement updates'],
            ['email_enabled', `Email notifications (${notifPrefs.email_provider_configured ? 'SMTP configured' : 'SMTP not configured on server'})`],
          ].map(([key, label]) => (
            <label key={key} className="flex items-center justify-between rounded-xl border border-calm-200 px-4 py-3 cursor-pointer hover:bg-calm-50">
              <span className="text-calm-800">{label}</span>
              <input
                type="checkbox"
                checked={Boolean(notifPrefs[key])}
                onChange={() => toggleNotifPref(key)}
                className="h-4 w-4 accent-brand-600"
              />
            </label>
          ))}
        </div>
      </section>

      <div className="flex items-start gap-3 bg-green-50 border border-green-200 rounded-xl p-4 text-xs text-green-800">
        <Shield size={15} className="shrink-0 mt-0.5" />
        <span>Your AI Chat conversations, private reflections, and daily mood entries are stored strictly under your student account and never exposed to coordinators or administrators.</span>
      </div>
    </div>
  )
}
