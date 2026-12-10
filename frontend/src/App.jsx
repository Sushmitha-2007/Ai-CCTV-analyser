import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './components/CommonUI';
import Layout from './components/Layout';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardOverview from './pages/DashboardOverview';
import LiveMonitoring from './pages/LiveMonitoring';
import IncidentDetection from './pages/IncidentDetection';
import NaturalLanguageSearch from './pages/NaturalLanguageSearch';
import AlertsCenter from './pages/AlertsCenter';
import CameraManagement from './pages/CameraManagement';
import IncidentHistory from './pages/IncidentHistory';
import AnalyticsReports from './pages/AnalyticsReports';
import UserProfile from './pages/UserProfile';
import SystemSettings from './pages/SystemSettings';
import UploadAnalyze from './pages/UploadAnalyze';
import MyUploads from './pages/MyUploads';

function AppShell({ children }) {
  return <Layout>{children}</Layout>;
}

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public / Marketing & Auth Routes */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/auth" element={<Navigate to="/login" replace />} />

            {/* Enterprise Surveillance Command Center Routes */}
            <Route path="/dashboard" element={<AppShell><DashboardOverview /></AppShell>} />
            <Route path="/upload" element={<AppShell><UploadAnalyze /></AppShell>} />
            <Route path="/my-uploads" element={<AppShell><MyUploads /></AppShell>} />
            <Route path="/live" element={<AppShell><LiveMonitoring /></AppShell>} />
            <Route path="/incidents" element={<AppShell><IncidentDetection /></AppShell>} />
            <Route path="/search" element={<AppShell><NaturalLanguageSearch /></AppShell>} />
            <Route path="/alerts" element={<AppShell><AlertsCenter /></AppShell>} />
            <Route path="/cameras" element={<AppShell><CameraManagement /></AppShell>} />
            <Route path="/history" element={<AppShell><IncidentHistory /></AppShell>} />
            <Route path="/analytics" element={<AppShell><AnalyticsReports /></AppShell>} />
            <Route path="/profile" element={<AppShell><UserProfile /></AppShell>} />
            <Route path="/settings" element={<AppShell><SystemSettings /></AppShell>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
