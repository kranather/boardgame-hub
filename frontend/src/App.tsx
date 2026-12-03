import { useEffect, type ReactNode } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './lib/queryClient';
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { Toaster } from './components/ui/sonner';
import { initializeNativeGoogleAuth } from './helpers/googleAuth';
import { registerDeepLinkHandler } from './helpers/deepLinks';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { PlayGroupsPage } from './pages/PlayGroupsPage';
import { PlayGroupDetailPage } from './pages/PlayGroupDetailPage';
import { GameSessionsPage } from './pages/GameSessionsPage';
import { GameSessionDetailPage } from './pages/GameSessionDetailPage';
import { CreateSessionPage } from './pages/CreateSessionPage';
import { LibraryPage } from './pages/LibraryPage';
import { SettingsPage } from './pages/SettingsPage';
import { NotificationsHistoryPage } from './pages/NotificationsHistoryPage';
import { GoogleCallbackPage } from './pages/GoogleCallbackPage';
import { Layout } from './components/Layout';
import './App.css';

const ProtectedRoute = ({ children }: { children: ReactNode }) => {
  const { user, loading } = useAuth();
  
  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }
  
  if (!user) {
    return <Navigate to="/auth" replace />;
  }
  
  return children;
};

const PublicRoute = ({ children }: { children: ReactNode }) => {
  const { user, loading } = useAuth();
  
  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }
  
  if (user) {
    return <Navigate to="/dashboard" replace />;
  }
  
  return children;
};

function AppRoutes() {
  const navigate = useNavigate();

  useEffect(() => {
    return registerDeepLinkHandler(navigate);
  }, [navigate]);

  return (
    <Routes>
      <Route path="/" element={<PublicRoute><LandingPage /></PublicRoute>} />
      <Route path="/auth" element={<PublicRoute><AuthPage /></PublicRoute>} />
      {/* Google OAuth callback — no auth guard, must work regardless of existing session */}
      <Route path="/auth/google" element={<GoogleCallbackPage />} />
      <Route path="/dashboard" element={<ProtectedRoute><Layout><DashboardPage /></Layout></ProtectedRoute>} />
      <Route path="/groups" element={<ProtectedRoute><Layout><PlayGroupsPage /></Layout></ProtectedRoute>} />
      <Route path="/groups/:groupId" element={<ProtectedRoute><Layout><PlayGroupDetailPage /></Layout></ProtectedRoute>} />
      <Route path="/sessions" element={<ProtectedRoute><Layout><GameSessionsPage /></Layout></ProtectedRoute>} />
      <Route path="/sessions/create" element={<ProtectedRoute><Layout><CreateSessionPage /></Layout></ProtectedRoute>} />
      <Route path="/sessions/:sessionId" element={<ProtectedRoute><Layout><GameSessionDetailPage /></Layout></ProtectedRoute>} />
      <Route path="/library" element={<ProtectedRoute><Layout><LibraryPage /></Layout></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><Layout><SettingsPage /></Layout></ProtectedRoute>} />
      <Route path="/notifications" element={<ProtectedRoute><Layout><NotificationsHistoryPage /></Layout></ProtectedRoute>} />
    </Routes>
  );
}

function App() {
  useEffect(() => {
    // No-op on the web; on Android initializes the native Google Sign-In plugin.
    initializeNativeGoogleAuth().catch((err) => {
      // eslint-disable-next-line no-console
      console.error('[GoogleAuth] init failed:', err);
    });
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
          <Toaster position="top-right" richColors />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
