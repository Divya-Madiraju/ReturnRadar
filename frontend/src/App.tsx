import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { GlobalFilterProvider } from "./context/FilterContext";
import { PageLoadingState } from "./components/ui/FeedbackStates";
import { AnomalyDetectionPage } from "./pages/AnomalyDetectionPage";
import { CustomerFeedbackPage } from "./pages/CustomerFeedbackPage";
import { CustomerIntelligencePage } from "./pages/CustomerIntelligencePage";
import { FinancialAnalyticsPage } from "./pages/FinancialAnalyticsPage";
import { LoginPage } from "./pages/LoginPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { OverviewDashboardPage } from "./pages/OverviewDashboardPage";
import { ProductIntelligencePage } from "./pages/ProductIntelligencePage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ReturnAnalyticsPage } from "./pages/ReturnAnalyticsPage";
import { ReturnForecastingPage } from "./pages/ReturnForecastingPage";
import { ReturnInspectionPage } from "./pages/ReturnInspectionPage";
import { ReturnLogisticsPage } from "./pages/ReturnLogisticsPage";
import { ReturnManagementPage } from "./pages/ReturnManagementPage";
import { ReturnPolicyPage } from "./pages/ReturnPolicyPage";
import { ReturnRiskPredictionPage } from "./pages/ReturnRiskPredictionPage";
import { RootCauseAnalysisPage } from "./pages/RootCauseAnalysisPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SupplierAnalyticsPage } from "./pages/SupplierAnalyticsPage";
import { UsersRolesPage } from "./pages/UsersRolesPage";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 p-6">
        <PageLoadingState label="Restoring session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <OverviewDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/returns"
        element={
          <ProtectedRoute>
            <ReturnManagementPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/return-analytics"
        element={
          <ProtectedRoute>
            <ReturnAnalyticsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/products"
        element={
          <ProtectedRoute>
            <ProductIntelligencePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/customers"
        element={
          <ProtectedRoute>
            <CustomerIntelligencePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/suppliers"
        element={
          <ProtectedRoute>
            <SupplierAnalyticsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/financials"
        element={
          <ProtectedRoute>
            <FinancialAnalyticsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/forecasting"
        element={
          <ProtectedRoute>
            <ReturnForecastingPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/risk-prediction"
        element={
          <ProtectedRoute>
            <ReturnRiskPredictionPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/anomalies"
        element={
          <ProtectedRoute>
            <AnomalyDetectionPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/root-causes"
        element={
          <ProtectedRoute>
            <RootCauseAnalysisPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recommendations"
        element={
          <ProtectedRoute>
            <RecommendationsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/inspections"
        element={
          <ProtectedRoute>
            <ReturnInspectionPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/logistics"
        element={
          <ProtectedRoute>
            <ReturnLogisticsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/feedback"
        element={
          <ProtectedRoute>
            <CustomerFeedbackPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/policies"
        element={
          <ProtectedRoute>
            <ReturnPolicyPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <ReportsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/notifications"
        element={
          <ProtectedRoute>
            <NotificationsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/users"
        element={
          <ProtectedRoute>
            <UsersRolesPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/settings"
        element={
          <ProtectedRoute>
            <SettingsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="*"
        element={
          <ProtectedRoute>
            <OverviewDashboardPage />
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <AuthProvider>
        <GlobalFilterProvider>
          <AppRoutes />
        </GlobalFilterProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
