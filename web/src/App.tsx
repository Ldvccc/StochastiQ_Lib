import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Loading } from "./components/common";
import { AppLayout, ProjectLayout } from "./components/Layout";
import { LoginPage, RegisterPage, RequireAuth } from "./pages/AuthPages";
import { InvitationPage } from "./pages/InvitationPage";
import { ProjectPage } from "./pages/ProjectPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { TeamPage } from "./pages/TeamPage";

// Écrans scientifiques chargés à la demande : ils embarquent les graphiques (Recharts).
const ProblemsPage = lazy(() => import("./pages/ProblemsPage").then((m) => ({ default: m.ProblemsPage })));
const CustomAnsatzPage = lazy(() => import("./pages/CustomAnsatzPage").then((m) => ({ default: m.CustomAnsatzPage })));
const AnalysisPage = lazy(() => import("./pages/AnalysisPage").then((m) => ({ default: m.AnalysisPage })));
const RecommendationPage = lazy(() => import("./pages/RecommendationPage").then((m) => ({ default: m.RecommendationPage })));
const ReportPage = lazy(() => import("./pages/ReportPage").then((m) => ({ default: m.ReportPage })));
const TrainingPage = lazy(() => import("./pages/TrainingPage").then((m) => ({ default: m.TrainingPage })));
const DiagnosticPage = lazy(() => import("./pages/DiagnosticPage").then((m) => ({ default: m.DiagnosticPage })));
const ComparePage = lazy(() => import("./pages/ComparePage").then((m) => ({ default: m.ComparePage })));
const AnsatzPage = lazy(() => import("./pages/AnsatzPage").then((m) => ({ default: m.AnsatzPage })));
const BarrenPage = lazy(() => import("./pages/BarrenPage").then((m) => ({ default: m.BarrenPage })));
const HardwarePage = lazy(() => import("./pages/HardwarePage").then((m) => ({ default: m.HardwarePage })));
const JobsPage = lazy(() => import("./pages/JobsPage").then((m) => ({ default: m.JobsPage })));
const RunDetailPage = lazy(() => import("./pages/JobsPage").then((m) => ({ default: m.RunDetailPage })));
const LicencePage = lazy(() => import("./pages/LicencePage").then((m) => ({ default: m.LicencePage })));
const ReportsPage = lazy(() => import("./pages/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const DocsPage = lazy(() => import("./pages/DocsPage").then((m) => ({ default: m.DocsPage })));

function Screen({ children }: { children: ReactNode }) {
  return <Suspense fallback={<Loading label="Loading screen" />}>{children}</Suspense>;
}

/** Mode local : les écrans d'équipe (connexion, projets, équipe, invitations) renvoient au projet unique. */
function TeamOnly({ children }: { children: JSX.Element }) {
  const { localProjectId, loading } = useAuth();
  if (loading) return <Loading label="Checking session" />;
  if (localProjectId !== null) return <Navigate to={`/projects/${localProjectId}`} replace />;
  return children;
}

export function AppRoutes() {
  return (
    <AuthProvider tryLocal>
      <Routes>
        <Route path="/login" element={<TeamOnly><LoginPage /></TeamOnly>} />
        <Route path="/register" element={<TeamOnly><RegisterPage /></TeamOnly>} />
        <Route path="/invitations/:token" element={<TeamOnly><InvitationPage /></TeamOnly>} />
        <Route
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          <Route path="/projects" element={<TeamOnly><ProjectsPage /></TeamOnly>} />
        </Route>
        <Route
          path="/projects/:projectId"
          element={
            <RequireAuth>
              <ProjectLayout />
            </RequireAuth>
          }
        >
          <Route index element={<ProjectPage />} />
          <Route path="equipe" element={<TeamOnly><TeamPage /></TeamOnly>} />
          <Route path="problemes" element={<Screen><ProblemsPage /></Screen>} />
          <Route path="diagnostic" element={<Screen><DiagnosticPage /></Screen>} />
          <Route path="comparateur" element={<Screen><ComparePage /></Screen>} />
          <Route path="ansatz" element={<Screen><AnsatzPage /></Screen>} />
          <Route path="mes-ansatz" element={<Screen><CustomAnsatzPage /></Screen>} />
          <Route path="entrainement" element={<Screen><TrainingPage /></Screen>} />
          <Route path="analyse" element={<Screen><AnalysisPage /></Screen>} />
          <Route path="recommandation" element={<Screen><RecommendationPage /></Screen>} />
          <Route path="rapport" element={<Screen><ReportPage /></Screen>} />
          <Route path="rapports" element={<Screen><ReportsPage /></Screen>} />
          <Route path="licence" element={<Screen><LicencePage /></Screen>} />
          <Route path="materiels" element={<Screen><HardwarePage /></Screen>} />
          <Route path="plateau-sterile" element={<Screen><BarrenPage /></Screen>} />
          <Route path="jobs" element={<Screen><JobsPage /></Screen>} />
          <Route path="jobs/:runId" element={<Screen><RunDetailPage /></Screen>} />
          <Route path="docs" element={<Screen><DocsPage /></Screen>} />
          <Route path="docs/:slug" element={<Screen><DocsPage /></Screen>} />
        </Route>
        <Route path="*" element={<Navigate to="/projects" replace />} />
      </Routes>
    </AuthProvider>
  );
}
