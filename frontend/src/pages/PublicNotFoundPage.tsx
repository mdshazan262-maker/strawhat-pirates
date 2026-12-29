import { Link } from "react-router-dom";
import { Compass } from "lucide-react";

export function PublicNotFoundPage() {
  return (
    <div className="container-narrow section-tight">
      <div className="empty-state glass">
        <div className="empty-icon" aria-hidden="true"><Compass size={30} /></div>
        <h3>Route not found</h3>
        <p>The page you are looking for does not exist or has been moved.</p>
        <div className="empty-actions">
          <Link to="/" className="btn btn-primary">Back to welcome</Link>
          <Link to="/portfolio" className="btn btn-secondary">View portfolio</Link>
        </div>
      </div>
    </div>
  );
}
