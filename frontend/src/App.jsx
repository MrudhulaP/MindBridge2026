import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import AdminLayout from './components/AdminLayout'
import CounsellorLayout from './components/CounsellorLayout'
import CoordinatorLayout from './components/CoordinatorLayout'
import LandingPage from './pages/LandingPage'
import AuthPage from './pages/AuthPage'
import AppointmentRequest from './pages/AppointmentRequest'
import Dashboard from './pages/Dashboard'
import AIChat from './pages/AIChat'
import CheckIn from './pages/CheckIn'
import Express from './pages/Express'
import Analysis from './pages/Analysis'
import Support from './pages/Support'
import MindbridgeVibes from './pages/MindbridgeVibes'
import CampusConnect from './pages/CampusConnect'
import Progress from './pages/Progress'
import ProfilePrivacy from './pages/ProfilePrivacy'
import Institution from './pages/Institution'
import CounsellorPortal from './pages/CounsellorPortal'
import CoordinatorPortal from './pages/CoordinatorPortal'
import { AppProvider, homePathForRole, useApp } from './context/AppContext'
import Toast from './components/Toast'

function ProtectedRoute({ roles, children }) {
  const { state } = useApp()
  const location = useLocation()
  if (!state.session) {
    const isAdminRoute = roles.includes('admin') || roles.includes('super_admin')
    return <Navigate to={isAdminRoute ? '/admin/login' : '/login'} replace state={{ from: location }} />
  }
  const userRole = state.session.user?.role
  if (!roles.includes(userRole)) {
    return <Navigate to={homePathForRole(userRole)} replace />
  }
  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Toast />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/admin/login" element={<AuthPage admin />} />

          {/* Student Portal */}
          <Route element={<ProtectedRoute roles={['student']}><AppLayout /></ProtectedRoute>}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/chat" element={<AIChat />} />
            <Route path="/checkin" element={<CheckIn />} />
            <Route path="/express" element={<Express />} />
            <Route path="/analysis" element={<Analysis />} />
            <Route path="/support" element={<Support />} />
            <Route path="/vibes" element={<MindbridgeVibes />} />
            <Route path="/campus-connect" element={<CampusConnect />} />
            <Route path="/progress" element={<Progress />} />
            <Route path="/appointments" element={<AppointmentRequest />} />
            <Route path="/profile" element={<ProfilePrivacy />} />
          </Route>

          {/* Counsellor Portal */}
          <Route element={<ProtectedRoute roles={['counsellor']}><CounsellorLayout /></ProtectedRoute>}>
            <Route path="/counsellor" element={<CounsellorPortal />} />
            <Route path="/counsellor/students" element={<CounsellorPortal />} />
            <Route path="/counsellor/appointments" element={<CounsellorPortal />} />
            <Route path="/counsellor/availability" element={<CounsellorPortal />} />
            <Route path="/counsellor/followups" element={<CounsellorPortal />} />
            <Route path="/counsellor/notes" element={<CounsellorPortal />} />
            <Route path="/counsellor/plans" element={<CounsellorPortal />} />
            <Route path="/counsellor/circles" element={<CounsellorPortal />} />
            <Route path="/counsellor/profile" element={<CounsellorPortal />} />
          </Route>

          {/* Club Coordinator Portal */}
          <Route element={<ProtectedRoute roles={['coordinator']}><CoordinatorLayout /></ProtectedRoute>}>
            <Route path="/coordinator" element={<CoordinatorPortal />} />
            <Route path="/coordinator/club" element={<CoordinatorPortal />} />
            <Route path="/coordinator/events" element={<CoordinatorPortal />} />
            <Route path="/coordinator/members" element={<CoordinatorPortal />} />
            <Route path="/coordinator/registrations" element={<CoordinatorPortal />} />
            <Route path="/coordinator/announcements" element={<CoordinatorPortal />} />
            <Route path="/coordinator/history" element={<CoordinatorPortal />} />
            <Route path="/coordinator/profile" element={<CoordinatorPortal />} />
          </Route>

          {/* Institutional Admin & Super Admin Portal */}
          <Route element={<ProtectedRoute roles={['admin', 'super_admin']}><AdminLayout /></ProtectedRoute>}>
            <Route path="/institution" element={<Institution />} />
            <Route path="/admin" element={<Navigate to="/institution" replace />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppProvider>
    </BrowserRouter>
  )
}
