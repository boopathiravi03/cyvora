import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AuthProvider } from "@/hooks/useAuth";
import { PreferencesProvider } from "@/hooks/usePreferences";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { AuthPage } from "@/pages/AuthPage";
import { DashboardOverviewPage } from "@/pages/DashboardOverviewPage";
import { LandingPage } from "@/pages/LandingPage";
import { MessageScannerPage } from "@/pages/MessageScannerPage";
import { ScanHistoryPage } from "@/pages/ScanHistoryPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { UrlAnalyzerPage } from "@/pages/UrlAnalyzerPage";

export default function App() {
  return (
    <AuthProvider>
      <PreferencesProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<AuthPage mode="login" />} />
            <Route path="/register" element={<AuthPage mode="register" />} />

            <Route
              path="/app"
              element={
                <ProtectedRoute>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardOverviewPage />} />
              <Route path="scanner" element={<MessageScannerPage />} />
              <Route path="url-analyzer" element={<UrlAnalyzerPage />} />
              <Route path="history" element={<ScanHistoryPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </PreferencesProvider>
    </AuthProvider>
  );
}
