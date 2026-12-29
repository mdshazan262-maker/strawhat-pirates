import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, booting } = useAuth();
  const location = useLocation();
  if (booting) return <div className="loading-block" role="status"><span className="spinner lg" aria-hidden="true" /></div>;
  if (!user) return <Navigate to="/admin/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}
