import { Navigate, Outlet } from "react-router-dom";
import { homeFor, useAuth } from "../hooks/useAuth";
import type { Role } from "../types";
import { Loading } from "./ui";

export function ProtectedRoute({ roles }: { roles: Role[] }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading label="Checking session…" />;
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}
