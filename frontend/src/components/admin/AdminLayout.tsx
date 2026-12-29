import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Archive,
  Backpack,
  Briefcase,
  Building2,
  Clock,
  DatabaseBackup,
  ExternalLink,
  FolderKanban,
  Gauge,
  ImageIcon,
  Layers,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Package,
  Share2,
  ShieldCheck,
  Sparkles,
  Star,
  UserCog,
  Users,
  Wrench,
  X,
} from "lucide-react";
import { useAuth } from "../../lib/auth";
import { BrandMark } from "../Brand";
import { initials } from "../../lib/format";

interface NavItem {
  to: string;
  label: string;
  icon: typeof Gauge;
  end?: boolean;
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    title: "Overview",
    items: [{ to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true }],
  },
  {
    title: "Website",
    items: [
      { to: "/admin/site", label: "Site Identity", icon: Building2 },
      { to: "/admin/team", label: "Team Content", icon: Users },
      { to: "/admin/services", label: "Services", icon: Layers },
      { to: "/admin/packages", label: "Packages", icon: Package },
    ],
  },
  {
    title: "Portfolio",
    items: [
      { to: "/admin/projects", label: "Projects", icon: Briefcase },
      { to: "/admin/project-categories", label: "Portfolio Categories", icon: FolderKanban },
      { to: "/admin/media", label: "Media Library", icon: ImageIcon },
      { to: "/admin/technologies", label: "Technologies", icon: Wrench },
      { to: "/admin/testimonials", label: "Testimonials", icon: Star },
    ],
  },
  {
    title: "Engagement",
    items: [
      { to: "/admin/inquiries", label: "Inquiries", icon: Mail },
      { to: "/admin/platforms", label: "Platforms & OAuth", icon: Share2 },
    ],
  },
  {
    title: "History & Safety",
    items: [
      { to: "/admin/revisions", label: "Revisions", icon: Clock },
      { to: "/admin/activity", label: "Activity Log", icon: Activity },
      { to: "/admin/backups", label: "Backups", icon: DatabaseBackup },
    ],
  },
  {
    title: "Account",
    items: [
      { to: "/admin/account", label: "My Account", icon: UserCog },
      { to: "/admin/users", label: "Administrators", icon: ShieldCheck },
    ],
  },
];

const TITLES: [RegExp, string][] = [
  [/^\/admin$/, "Dashboard"],
  [/^\/admin\/site/, "Site Identity"],
  [/^\/admin\/team/, "Team Content"],
  [/^\/admin\/services\/new/, "New Service"],
  [/^\/admin\/services\/[^/]+\/edit/, "Edit Service"],
  [/^\/admin\/services/, "Services"],
  [/^\/admin\/packages\/new/, "New Package"],
  [/^\/admin\/packages\/[^/]+\/edit/, "Edit Package"],
  [/^\/admin\/packages/, "Packages"],
  [/^\/admin\/projects\/new/, "New Project"],
  [/^\/admin\/projects\/[^/]+\/edit/, "Edit Project"],
  [/^\/admin\/projects\/[^/]+\/preview/, "Project Preview"],
  [/^\/admin\/projects/, "Projects"],
  [/^\/admin\/project-categories/, "Portfolio Categories"],
  [/^\/admin\/media/, "Media Library"],
  [/^\/admin\/technologies/, "Technologies"],
  [/^\/admin\/testimonials/, "Testimonials"],
  [/^\/admin\/inquiries/, "Inquiries"],
  [/^\/admin\/platforms/, "Platforms & OAuth"],
  [/^\/admin\/revisions/, "Revisions"],
  [/^\/admin\/activity/, "Activity Log"],
  [/^\/admin\/backups/, "Backups"],
  [/^\/admin\/account/, "My Account"],
  [/^\/admin\/users/, "Administrators"],
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const title = TITLES.find(([pattern]) => pattern.test(location.pathname))?.[1] || "Admin";

  const handleLogout = async () => {
    await logout();
    navigate("/admin/login", { replace: true });
  };

  return (
    <div className="admin-shell">
      <aside className={`admin-sidebar${open ? " open" : ""}`} aria-label="Admin navigation">
        <div className="admin-brand">
          <Link to="/admin" className="brand" aria-label="Strawhat Pirates admin dashboard">
            <BrandMark />
            <span className="brand-text">
              <span className="brand-name">Strawhat Pirates</span>
              <span className="brand-sub">Private CMS</span>
            </span>
          </Link>
          <button
            type="button"
            className="btn-icon"
            onClick={() => setOpen(false)}
            aria-label="Close navigation"
            style={{ display: "inline-grid" }}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="admin-nav" aria-label="Admin sections">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <div className="admin-nav-group">{group.title}</div>
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) => `admin-nav-link${isActive ? " active" : ""}`}
                  >
                    <Icon aria-hidden="true" />
                    {item.label}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="admin-sidebar-foot">
          <a href="/" target="_blank" rel="noopener noreferrer" className="btn btn-secondary btn-sm btn-block">
            <ExternalLink size={15} aria-hidden="true" /> View public site
          </a>
          <div className="admin-user-box">
            <span className="avatar" aria-hidden="true">
              {initials(user?.full_name || user?.email || "A")}
            </span>
            <div className="who">
              <strong>{user?.full_name || "Administrator"}</strong>
              <span>{user?.email}</span>
            </div>
          </div>
          <button type="button" className="btn btn-ghost btn-sm btn-block" onClick={() => void handleLogout()}>
            <LogOut size={15} aria-hidden="true" /> Sign out
          </button>
        </div>
      </aside>

      {open && (
        <button type="button" className="admin-sidebar-scrim" aria-label="Close navigation" onClick={() => setOpen(false)} />
      )}

      <div className="admin-main">
        <header className="admin-topbar">
          <button
            type="button"
            className="btn-icon admin-menu-btn"
            onClick={() => setOpen(true)}
            aria-label="Open navigation"
          >
            <Menu size={19} />
          </button>
          <span className="top-title">{title}</span>
          <span className="spacer" />
          <Link to="/admin/projects/new" className="btn btn-primary btn-sm" style={{ minHeight: 38 }}>
            <Sparkles size={15} aria-hidden="true" /> New project
          </Link>
        </header>
        <main className="admin-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export const ADMIN_QUICK_ICONS = { Archive, Backpack, Gauge };
