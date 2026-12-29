import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Aurora } from "./Aurora";
import { BrandMark } from "./Brand";

/**
 * Shared obsidian/navy glass shell for every sign-in / account-access screen.
 * Circular brand mark + the same visual language as the public welcome screen.
 */
export function AuthShell({
  kicker = "Private CMS",
  title,
  description,
  children,
  footer,
}: {
  kicker?: string;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="auth-stage">
      <Aurora />
      <main className="auth-shell">
        <div className="auth-card">
          <Link to="/" className="auth-brand" aria-label="Strawhat Pirates home">
            <BrandMark className="brand-mark auth-logo" size={68} />
            <span className="auth-brand-text">
              <span className="auth-brand-name">Strawhat Pirates</span>
              <span className="auth-brand-sub">Private CMS</span>
            </span>
          </Link>

          <div className="auth-heading">
            <span className="kicker">{kicker}</span>
            <h1>{title}</h1>
            {description && <p className="auth-lead">{description}</p>}
          </div>

          {children}

          {footer && <div className="auth-footer">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
