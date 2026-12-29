import { Link } from "react-router-dom";
import { Compass } from "lucide-react";

export function AdminNotFoundPage() {
  return (
    <div className="container-narrow section-tight">
      <div className="empty-state glass">
        <div className="empty-icon" aria-hidden="true"><Compass size={30} /></div>
        <h3>Admin route not found</h3>
        <p>The admin URL does not match a known section.</p>
        <div className="empty-actions">
          <Link to="/admin" className="btn btn-primary">Back to dashboard</Link>
        </div>
      </div>
    </div>
  );
}
