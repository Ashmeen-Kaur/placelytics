import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { Loading } from "./components/ui";
import { homeFor, useAuth } from "./hooks/useAuth";
import { AppLayout } from "./layouts/AppLayout";
import AdminDashboard from "./pages/admin/Dashboard";
import DataImport from "./pages/admin/DataImport";
import Documents from "./pages/admin/Documents";
import Models from "./pages/admin/Models";
import Assistant from "./pages/Assistant";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import StudentAssessments from "./pages/student/Assessments";
import StudentCompanies from "./pages/student/Companies";
import Recommendations from "./pages/student/Recommendations";
import ResumePage from "./pages/student/Resume";
import StudentDashboard from "./pages/student/Dashboard";
import StudentProjects from "./pages/student/Projects";
import StudentReadiness from "./pages/student/Readiness";
import StudentSkills from "./pages/student/Skills";
import CompanyDetail from "./pages/tpo/CompanyDetail";
import Companies from "./pages/tpo/Companies";
import TpoDashboard from "./pages/tpo/Dashboard";
import StudentDetail from "./pages/tpo/StudentDetail";
import Students from "./pages/tpo/Students";
import AddStudent from "./pages/tpo/AddStudent";
import Interventions from "./pages/tpo/Interventions";

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <Loading label="Loading…" />;
  return <Navigate to={user ? homeFor(user.role) : "/login"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route element={<AppLayout />}>
        <Route element={<ProtectedRoute roles={["STUDENT"]} />}>
          <Route path="/student/dashboard" element={<StudentDashboard />} />
          <Route path="/student/skills" element={<StudentSkills />} />
          <Route path="/student/assessments" element={<StudentAssessments />} />
          <Route path="/student/projects" element={<StudentProjects />} />
          <Route path="/student/readiness" element={<StudentReadiness />} />
          <Route path="/student/recommendations" element={<Recommendations />} />
          <Route path="/student/companies" element={<StudentCompanies />} />
          <Route path="/student/resume" element={<ResumePage />} />
        </Route>
        <Route element={<ProtectedRoute roles={["STUDENT", "TPO", "ADMIN", "FACULTY"]} />}>
          <Route path="/assistant" element={<Assistant />} />
        </Route>
        <Route element={<ProtectedRoute roles={["TPO", "ADMIN", "FACULTY"]} />}>
          <Route path="/tpo/dashboard" element={<TpoDashboard />} />
          <Route path="/tpo/students" element={<Students />} />
          <Route path="/tpo/students/:id" element={<StudentDetail />} />
          <Route path="/tpo/companies" element={<Companies />} />
          <Route path="/tpo/companies/:id" element={<CompanyDetail />} />
          <Route path="/tpo/interventions" element={<Interventions />} />
        </Route>
        <Route element={<ProtectedRoute roles={["TPO", "ADMIN"]} />}>
          <Route path="/tpo/students/new" element={<AddStudent />} />
        </Route>
        <Route element={<ProtectedRoute roles={["ADMIN"]} />}>
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          <Route path="/admin/import" element={<DataImport />} />
          <Route path="/admin/documents" element={<Documents />} />
          <Route path="/admin/models" element={<Models />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
