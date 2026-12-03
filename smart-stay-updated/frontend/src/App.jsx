import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import Login from './pages/Login'
import Register from './pages/Register'
import ForgotPassword from './pages/ForgotPassword'
import ResetPassword from './pages/ResetPassword'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Rooms from './pages/Rooms'
import Tenants from './pages/Tenants'
import TenantProfile from './pages/TenantProfile'
import Payments from './pages/Payments'
import Reports from './pages/Reports'
import TenantPay from './pages/TenantPay'
import FeedbackWidget from './components/FeedbackWidget'
import TenantPortal from './pages/TenantPortal'
import Plans from './pages/Plans'
import PlatformAdmin from './pages/PlatformAdmin'
import { FeatureGate, PlanProvider } from './plan'

const PrivateRoute = ({ children }) => {
  return localStorage.getItem('token') ? <PlanProvider>{children}</PlanProvider> : <Navigate to="/login" />
}

export default function App() {
  return (
    <BrowserRouter>
      <Toaster position="top-right" toastOptions={{
        duration: 4000,
        style: {
          borderRadius: '14px',
          background: '#111827',
          color: '#fff',
          fontSize: '13px',
          fontWeight: 700,
          boxShadow: '0 18px 45px -18px rgba(15,23,42,.55)',
        },
      }} />
      <FeedbackWidget />
      <Routes>
        <Route path="/login"          element={<Login />} />
        <Route path="/register"       element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/pay/:token"      element={<TenantPay />} />
        <Route path="/t/:token"        element={<TenantPortal />} />
        <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
          <Route index                        element={<Dashboard />} />
          <Route path="rooms"                 element={<Rooms />} />
          <Route path="tenants"               element={<Tenants />} />
          <Route path="tenants/:id"           element={<TenantProfile />} />
          <Route path="payments"              element={<FeatureGate feature="payments"><Payments /></FeatureGate>} />
          <Route path="reports"               element={<FeatureGate feature="reports"><Reports /></FeatureGate>} />
          <Route path="plans"                 element={<Plans />} />
          <Route path="platform-admin"        element={<PlatformAdmin />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
