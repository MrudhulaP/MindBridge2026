// In production (Vercel), set VITE_API_URL to your Render backend URL,
// e.g. https://mindbridge-api.onrender.com
// In local dev, the Vite proxy forwards /api -> http://localhost:8000
const API_ROOT = import.meta.env.VITE_API_URL ? import.meta.env.VITE_API_URL.replace(/\/$/, '') : ''
const API_BASE = API_ROOT ? `${API_ROOT}/api` : '/api'
const HEALTH_URL = API_ROOT ? `${API_ROOT}/health` : '/health'

export function resolveMediaUrl(url) {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  if (url.startsWith('/') && API_ROOT) return `${API_ROOT}${url}`
  return url
}

export function getSessionToken() {
  try {
    return JSON.parse(localStorage.getItem('mindbridge-session') || 'null')?.token
  } catch {
    return null
  }
}

async function request(path, options = {}) {
  const token = getSessionToken()
  const isFormData = options.body instanceof FormData
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  })
  if (!res.ok) {
    const errPayload = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }))
    if (res.status === 401 && token && !path.startsWith('/auth/logout')) {
      window.dispatchEvent(new CustomEvent('mindbridge:unauthorized'))
    }
    const error = new Error(errPayload.detail || `HTTP ${res.status}`)
    error.status = res.status
    error.payload = errPayload
    throw error
  }
  return res.json()
}

async function downloadFile(path, filename) {
  const token = getSessionToken()
  const res = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) {
    const errPayload = await res.json().catch(() => ({ detail: `Download failed (${res.status})` }))
    throw new Error(errPayload.detail || 'Download failed')
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  health: () => fetch(HEALTH_URL).then(r => r.json()),

  // Auth & Profiles
  studentSignup: (data) => request('/auth/student/signup', { method: 'POST', body: JSON.stringify(data) }),
  studentLogin: (data) => request('/auth/student/login', { method: 'POST', body: JSON.stringify(data) }),
  counsellorRegister: (data) => request('/auth/counsellor/register', { method: 'POST', body: JSON.stringify(data) }),
  counsellorLogin: (data) => request('/auth/counsellor/login', { method: 'POST', body: JSON.stringify(data) }),
  coordinatorRegister: (data) => request('/auth/coordinator/register', { method: 'POST', body: JSON.stringify(data) }),
  coordinatorLogin: (data) => request('/auth/coordinator/login', { method: 'POST', body: JSON.stringify(data) }),
  adminLogin: (data) => request('/auth/admin/login', { method: 'POST', body: JSON.stringify(data) }),
  adminSetupStatus: () => request('/auth/admin/setup-status'),
  adminInitialSetup: (data) => request('/auth/admin/setup', { method: 'POST', body: JSON.stringify(data) }),
  adminAcceptInvite: (data) => request('/auth/admin/accept-invite', { method: 'POST', body: JSON.stringify(data) }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  getMe: () => request('/auth/me'),
  updateProfile: (data) => request('/auth/profile', { method: 'PUT', body: JSON.stringify(data) }),
  getConsents: () => request('/auth/consent'),
  updateConsent: (scope, granted) => request('/auth/consent', { method: 'PUT', body: JSON.stringify({ scope, granted }) }),

  // Student Core
  submitCheckIn: (data) => request('/checkin', { method: 'POST', body: JSON.stringify(data) }),
  getCheckIns: (limit = 100) => request(`/checkins?limit=${limit}`),
  updateCheckIn: (id, data) => request(`/checkins/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteCheckIn: (id) => request(`/checkins/${id}`, { method: 'DELETE' }),
  analyze: (text, assessment) => request('/analyze', { method: 'POST', body: JSON.stringify({ text, assessment: assessment || {} }) }),
  getStudentDashboard: () => request('/student/dashboard'),
  getStudentProgress: (range = '30d', startDate = '', endDate = '') => {
    const params = new URLSearchParams({ range })
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    return request(`/student/progress?${params.toString()}`)
  },

  // Reflections
  getReflections: () => request('/student/reflections'),
  createReflection: (data) => request('/student/reflections', { method: 'POST', body: JSON.stringify(data) }),
  updateReflection: (id, data) => request(`/student/reflections/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteReflection: (id) => request(`/student/reflections/${id}`, { method: 'DELETE' }),

  // Goals, Support Resources, Journey, Support Plans
  getGoals: () => request('/student/goals'),
  createGoal: (data) => request('/student/goals', { method: 'POST', body: JSON.stringify(data) }),
  updateGoal: (id, data) => request(`/student/goals/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteGoal: (id) => request(`/student/goals/${id}`, { method: 'DELETE' }),
  getSupportResources: () => request('/student/support'),
  toggleSupportResource: (id, action = 'complete') => request(`/student/support/${id}/toggle?action=${encodeURIComponent(action)}`, { method: 'POST' }),
  getStudentSupportPlans: () => request('/student/support-plans'),
  getJourney: () => request('/student/journey'),
  addJourneyEvent: (data) => request('/student/journey', { method: 'POST', body: JSON.stringify(data) }),

  // Follow-ups (Student)
  getStudentFollowUps: () => request('/student/followups'),
  createStudentFollowUp: (data) => request('/student/followups', { method: 'POST', body: JSON.stringify(data) }),
  actOnFollowUp: (id, data) => request(`/student/followups/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // Vibes & Music
  getVibesActivities: () => request('/student/vibes/activities'),
  logVibesActivity: (data) => request('/student/vibes/activities', { method: 'POST', body: JSON.stringify(data) }),
  getMusicPreferences: () => request('/music/preferences'),
  saveMusicPreferences: (data) => request('/music/preferences', { method: 'PUT', body: JSON.stringify(data) }),
  saveMusicFavorites: (favorites) => request('/music/favorites', { method: 'PUT', body: JSON.stringify({ favorites }) }),
  getMusicRecommendations: (data) => request('/music/recommendations', { method: 'POST', body: JSON.stringify(data) }),

  // Anonymous Well-being Pulse & ML Explorer
  getActiveSurvey: () => request('/surveys/active'),
  submitSurvey: (surveyId, data) => request(`/surveys/${surveyId}/respond`, { method: 'POST', body: JSON.stringify(data) }),
  getMlModelInfo: () => request('/ml/model-info'),
  predictDatasetProfile: (data) => request('/ml/predict-dataset-profile', { method: 'POST', body: JSON.stringify(data) }),

  // MindBridge AI Chat
  getChatStatus: () => request('/chat/status'),
  listChatConversations: () => request('/chat/conversations'),
  createChatConversation: (title = 'New conversation') => request('/chat/conversations', { method: 'POST', body: JSON.stringify({ title }) }),
  getChatConversation: (id) => request(`/chat/conversations/${id}`),
  deleteChatConversation: (id) => request(`/chat/conversations/${id}`, { method: 'DELETE' }),
  clearChatMessages: (id) => request(`/chat/conversations/${id}/messages`, { method: 'DELETE' }),
  sendChatMessage: (id, content) => request(`/chat/conversations/${id}/messages`, { method: 'POST', body: JSON.stringify({ content }) }),

  // Campus Connect & Peer Circles (Student + Shared)
  getClubs: (category = '', q = '') => {
    const params = new URLSearchParams()
    if (category && category !== 'All') params.set('category', category)
    if (q) params.set('q', q)
    const qs = params.toString()
    return request(`/clubs${qs ? `?${qs}` : ''}`)
  },
  joinClub: (clubId) => request(`/clubs/${clubId}/join`, { method: 'POST' }),
  getEvents: (category = '', q = '') => {
    const params = new URLSearchParams()
    if (category && category !== 'All') params.set('category', category)
    if (q) params.set('q', q)
    const qs = params.toString()
    return request(`/events${qs ? `?${qs}` : ''}`)
  },
  registerForEvent: (eventId) => request(`/events/${eventId}/register`, { method: 'POST' }),
  cancelEventRegistration: (eventId) => request(`/events/${eventId}/cancel`, { method: 'POST' }),
  getMyRegistrations: () => request('/student/campus/registrations'),
  getStudentAnnouncements: () => request('/student/announcements'),
  getInterests: () => request('/student/interests'),
  updateInterests: (interests) => request('/student/interests', { method: 'PUT', body: JSON.stringify({ interests }) }),
  getCampusRecommendations: () => request('/student/campus/recommendations'),
  hideRecommendedEvent: (eventId) => request(`/student/campus/events/${eventId}/hide`, { method: 'POST' }),
  toggleSaveEvent: (eventId) => request(`/student/campus/events/${eventId}/save`, { method: 'POST' }),

  // Peer-Support Circles
  getPeerGroups: () => request('/peer-groups'),
  joinPeerGroup: (groupId) => request(`/peer-groups/${groupId}/join`, { method: 'POST' }),
  leavePeerGroup: (groupId) => request(`/peer-groups/${groupId}/leave`, { method: 'POST' }),
  getPeerGroupPosts: (groupId) => request(`/peer-groups/${groupId}/posts`),
  createPeerGroupPost: (groupId, data) => request(`/peer-groups/${groupId}/posts`, { method: 'POST', body: JSON.stringify(data) }),
  reportPeerGroupPost: (postId, reason) => request(`/peer-groups/posts/${postId}/report`, { method: 'POST', body: JSON.stringify({ reason }) }),
  getPeerModerationQueue: () => request('/peer-groups/moderation/queue'),
  moderatePeerGroup: (action, targetId) => request('/peer-groups/moderation/act', { method: 'POST', body: JSON.stringify({ action, target_id: targetId }) }),

  // Appointments & Counsellors
  listCounsellors: () => request('/counsellors'),
  getCounsellorDateSlots: (counsellorId, dateStr) => request(`/counsellors/${counsellorId}/slots?date_str=${encodeURIComponent(dateStr)}`),
  createAppointment: (data) => request('/appointments', { method: 'POST', body: JSON.stringify(data) }),
  getAppointments: (status = 'all') => request(`/appointments${status && status !== 'all' ? `?status=${encodeURIComponent(status)}` : ''}`),
  studentActAppointment: (id, data) => request(`/appointments/${id}/student`, { method: 'PATCH', body: JSON.stringify(data) }),

  // Counsellor Portal
  getCounsellorDashboard: () => request('/counsellor/dashboard'),
  getCounsellorStudents: () => request('/counsellor/students'),
  getCounsellorStudentDetail: (id) => request(`/counsellor/students/${id}`),
  counsellorAddJourney: (studentId, data) => request(`/counsellor/students/${studentId}/journey`, { method: 'POST', body: JSON.stringify(data) }),
  counsellorUpdateAppointment: (id, data) => request(`/counsellor/appointments/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  counsellorScheduleAppointment: (data) => request('/counsellor/appointments', { method: 'POST', body: JSON.stringify(data) }),
  getCounsellorAvailability: () => request('/counsellor/availability'),
  addCounsellorAvailability: (data) => request('/counsellor/availability', { method: 'POST', body: JSON.stringify(data) }),
  updateCounsellorAvailability: (id, data) => request(`/counsellor/availability/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteCounsellorAvailability: (id) => request(`/counsellor/availability/${id}`, { method: 'DELETE' }),
  getCounsellorSharedCheckins: () => request('/counsellor/checkins'),
  getCounsellorFollowUps: () => request('/counsellor/followups'),
  createCounsellorFollowUp: (data) => request('/counsellor/followups', { method: 'POST', body: JSON.stringify(data) }),
  updateCounsellorFollowUp: (id, data) => request(`/counsellor/followups/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  getCounsellingNotes: (studentId = '') => request(`/counsellor/notes${studentId ? `?student_id=${encodeURIComponent(studentId)}` : ''}`),
  createCounsellingNote: (data) => request('/counsellor/notes', { method: 'POST', body: JSON.stringify(data) }),
  updateCounsellingNote: (id, data) => request(`/counsellor/notes/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteCounsellingNote: (id) => request(`/counsellor/notes/${id}`, { method: 'DELETE' }),
  getCounsellorSupportPlans: () => request('/counsellor/support-plans'),
  createSupportPlan: (data) => request('/counsellor/support-plans', { method: 'POST', body: JSON.stringify(data) }),
  updateSupportPlan: (id, data) => request(`/counsellor/support-plans/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // Club Coordinator Portal
  getCoordinatorDashboard: () => request('/coordinator/dashboard'),
  getCoordinatorClub: () => request('/coordinator/club'),
  updateCoordinatorClub: (data) => request('/coordinator/club', { method: 'PUT', body: JSON.stringify(data) }),
  submitCoordinatorClub: () => request('/coordinator/club/submit', { method: 'POST' }),
  getCoordinatorEvents: () => request('/coordinator/events'),
  createCoordinatorEvent: (data) => request('/coordinator/events', { method: 'POST', body: JSON.stringify(data) }),
  updateCoordinatorEvent: (id, data) => request(`/coordinator/events/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteCoordinatorEvent: (id) => request(`/coordinator/events/${id}`, { method: 'DELETE' }),
  getCoordinatorMemberships: () => request('/coordinator/memberships'),
  decideCoordinatorMembership: (id, status) => request(`/coordinator/memberships/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  getCoordinatorRegistrations: (eventId = '') => request(`/coordinator/registrations${eventId ? `?event_id=${encodeURIComponent(eventId)}` : ''}`),
  updateRegistrationStatus: (id, status) => request(`/coordinator/registrations/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  exportRegistrationsCsv: (eventId = '') => downloadFile(`/coordinator/registrations/export${eventId ? `?event_id=${encodeURIComponent(eventId)}` : ''}`, 'event_registrations.csv'),
  getCoordinatorParticipation: () => request('/coordinator/participation'),
  getCoordinatorAnnouncements: () => request('/coordinator/announcements'),
  publishCoordinatorAnnouncement: (data) => request('/coordinator/announcements', { method: 'POST', body: JSON.stringify(data) }),
  uploadMedia: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return request('/coordinator/upload', { method: 'POST', body: fd })
  },

  // Notifications
  getNotifications: (unreadOnly = false) => request(`/notifications?unread_only=${unreadOnly ? 'true' : 'false'}`),
  markNotificationRead: (id) => request(`/notifications/${id}/read`, { method: 'PATCH' }),
  markAllNotificationsRead: () => request('/notifications/read-all', { method: 'POST' }),
  getNotificationPreferences: () => request('/notifications/preferences'),
  updateNotificationPreferences: (data) => request('/notifications/preferences', { method: 'PUT', body: JSON.stringify(data) }),

  // Admin & Super Admin Portal
  getTrends: (timeFilter = 'all', concernFilter = 'all') =>
    request(`/trends?time_filter=${encodeURIComponent(timeFilter)}&concern_filter=${encodeURIComponent(concernFilter)}`),
  getAdminDashboard: (timeFilter = 'all', concernFilter = 'all') =>
    request(`/admin/dashboard?time_filter=${encodeURIComponent(timeFilter)}&concern_filter=${encodeURIComponent(concernFilter)}`),
  getAdminStudents: () => request('/admin/students'),
  getAdminCounsellors: () => request('/admin/counsellors'),
  getAdminCoordinators: () => request('/admin/coordinators'),
  adminSetUserStatus: (userId, status) => request(`/admin/users/${userId}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  adminApproveCounsellor: (id, approved) => request(`/admin/counsellors/${id}/approve`, { method: 'PATCH', body: JSON.stringify({ approved }) }),
  adminApproveCoordinator: (id, approved) => request(`/admin/coordinators/${id}/approve`, { method: 'PATCH', body: JSON.stringify({ approved }) }),
  adminCreateUser: (data) => request('/admin/users', { method: 'POST', body: JSON.stringify(data) }),
  adminAssignRole: (userId, role) => request(`/admin/users/${userId}/role`, { method: 'PATCH', body: JSON.stringify({ role }) }),
  adminListInvitations: () => request('/admin/invitations'),
  adminCreateInvitation: (data) => request('/admin/invitations', { method: 'POST', body: JSON.stringify(data) }),
  adminGetClubs: () => request('/admin/clubs'),
  adminApproveClub: (id, approved) => request(`/admin/clubs/${id}/approve`, { method: 'PATCH', body: JSON.stringify({ approved }) }),
  adminGetEvents: () => request('/admin/events'),
  adminModerateEvent: (id, status) => request(`/admin/events/${id}/moderate`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  adminUpdateAppointment: (id, data) => request(`/admin/appointments/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  adminGetResources: () => request('/admin/resources'),
  adminCreateResource: (data) => request('/admin/resources', { method: 'POST', body: JSON.stringify(data) }),
  adminUpdateResource: (id, data) => request(`/admin/resources/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  adminDeleteResource: (id) => request(`/admin/resources/${id}`, { method: 'DELETE' }),
  adminGetSettings: () => request('/admin/settings'),
  adminUpdateSettings: (settingsMap) => request('/admin/settings', { method: 'PUT', body: JSON.stringify({ settings: settingsMap }) }),
  adminGetAuditLogs: () => request('/admin/audit-logs'),
  downloadAdminCsvReport: (timeFilter = 'all', concernFilter = 'all') =>
    downloadFile(`/admin/reports/csv?time_filter=${encodeURIComponent(timeFilter)}&concern_filter=${encodeURIComponent(concernFilter)}`, 'mindbridge_institutional_report.csv'),
  downloadAdminPdfReport: (timeFilter = 'all', concernFilter = 'all') =>
    downloadFile(`/admin/reports/pdf?time_filter=${encodeURIComponent(timeFilter)}&concern_filter=${encodeURIComponent(concernFilter)}`, 'mindbridge_institutional_report.pdf'),
}
