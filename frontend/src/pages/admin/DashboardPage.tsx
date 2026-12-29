import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Briefcase,
  Clock,
  DatabaseBackup,
  FileEdit,
  FolderKanban,
  ImageIcon,
  Layers,
  Mail,
  Package,
  ShieldCheck,
  Sparkles,
  Star,
  Users,
  Wrench,
} from "lucide-react";
import { useAsync } from "../../lib/hooks";
import { adminApi } from "../../lib/api";
import type { Overview } from "../../lib/types";
import { AdminPageHead } from "../../components/ui";
import { AdminError, AdminLoading, StateBadge } from "../../components/admin/AdminBits";
import { formatBytes, formatDateTime, relativeTime } from "../../lib/format";

export function DashboardPage() {
  const state = useAsync<Overview>((signal) => adminApi.get("/overview", signal), []);
  const data = state.data;

  return (
    <>
      <AdminPageHead
        title="Dashboard"
        description="A live snapshot of your website content, enquiries, recent changes and backup status."
        actions={
          <>
            <Link to="/admin/projects/new" className="btn btn-primary btn-sm">
              <Sparkles size={15} aria-hidden="true" /> Create project
            </Link>
            <Link to="/admin/site" className="btn btn-secondary btn-sm">
              Edit site identity
            </Link>
          </>
        }
      />

      {state.loading && !data ? (
        <AdminLoading label="Loading dashboard…" />
      ) : state.error || !data ? (
        <AdminError error={state.error} onRetry={state.reload} />
      ) : (
        <>
          <div className="stat-grid">
            <StatCard
              to="/admin/projects?state=published"
              label="Published projects"
              value={data.counts.published_projects ?? 0}
              note={`${data.counts.draft_projects ?? 0} drafts · ${data.counts.unpublished_projects ?? 0} unpublished · ${data.counts.archived_projects ?? 0} archived`}
              icon={<Briefcase size={17} />}
              accent="emerald"
            />
            <StatCard
              to="/admin/inquiries?status=new"
              label="New inquiries"
              value={data.counts.pending_inquiries ?? 0}
              note={`${data.counts.total_inquiries ?? 0} total enquiries received`}
              icon={<Mail size={17} />}
              accent="amber"
            />
            <StatCard
              to="/admin/services"
              label="Active services"
              value={data.counts.active_services ?? 0}
              note={`${data.counts.service_categories ?? 0} service categories`}
              icon={<Layers size={17} />}
              accent="violet"
            />
            <StatCard
              to="/admin/packages"
              label="Active packages"
              value={data.counts.active_packages ?? 0}
              note="Published combined packages"
              icon={<Package size={17} />}
              accent="cyan"
            />
            <StatCard
              to="/admin/project-categories"
              label="Portfolio categories"
              value={data.counts.project_categories ?? 0}
              note="Available categories for projects"
              icon={<FolderKanban size={17} />}
              accent="blue"
            />
            <StatCard
              to="/admin/media"
              label="Media assets"
              value={data.counts.media_assets ?? 0}
              note="Images and videos in your library"
              icon={<ImageIcon size={17} />}
              accent="magenta"
            />
            <StatCard
              to="/admin/technologies"
              label="Technologies"
              value={data.counts.technologies ?? 0}
              note="Reusable technology tags"
              icon={<Wrench size={17} />}
              accent="rose"
            />
            <StatCard
              to="/admin/platforms"
              label="Public profiles"
              value={data.counts.connected_platforms ?? 0}
              note="Approved, public and connected"
              icon={<ShieldCheck size={17} />}
              accent="emerald"
            />
          </div>

          <div className="form-grid-admin two" style={{ alignItems: "start" }}>
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Recent projects</h2>
                  <p>The five most recently updated projects</p>
                </div>
                <Link to="/admin/projects" className="btn btn-ghost btn-sm">
                  View all <ArrowUpRight size={14} aria-hidden="true" />
                </Link>
              </div>
              <div className="panel-body flush">
                {data.recent_projects.length === 0 ? (
                  <div style={{ padding: "1.5rem" }}>
                    <p className="muted" style={{ fontSize: "0.88rem", lineHeight: 1.65 }}>
                      No projects have been created yet. Start with a draft, add your content and media, then publish
                      when it is ready.
                    </p>
                    <Link to="/admin/projects/new" className="btn btn-primary btn-sm" style={{ marginTop: "0.9rem" }}>
                      <Sparkles size={15} aria-hidden="true" /> Create first project
                    </Link>
                  </div>
                ) : (
                  <div className="table-wrap">
                    <table className="data-table" style={{ minWidth: 420 }}>
                      <thead>
                        <tr>
                          <th>Project</th>
                          <th>State</th>
                          <th style={{ textAlign: "right" }}>Updated</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.recent_projects.map((project) => (
                          <tr key={project.id}>
                            <td>
                              <Link to={`/admin/projects/${project.id}/edit`} className="cell-title">
                                {project.title}
                              </Link>
                              <div className="cell-sub">{project.category?.name || "Uncategorised"}</div>
                            </td>
                            <td>
                              <StateBadge state={project.publication_state} />
                            </td>
                            <td style={{ textAlign: "right" }} className="muted">
                              {relativeTime(project.updated_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Latest backup</h2>
                  <p>Verified backup archives are listed with their checksum</p>
                </div>
                <Link to="/admin/backups" className="btn btn-ghost btn-sm">
                  Manage <ArrowUpRight size={14} aria-hidden="true" />
                </Link>
              </div>
              <div className="panel-body">
                {data.latest_backup ? (
                  <div className="form-stack" style={{ gap: "0.7rem" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.7rem" }}>
                      <span className="icon-tile sm">
                        <DatabaseBackup size={19} />
                      </span>
                      <div style={{ minWidth: 0 }}>
                        <strong style={{ color: "#fff", display: "block", overflowWrap: "anywhere", fontSize: "0.9rem" }}>
                          {data.latest_backup.filename}
                        </strong>
                        <span className="muted" style={{ fontSize: "0.8rem" }}>
                          {formatBytes(data.latest_backup.size_bytes)} ·{" "}
                          {data.latest_backup.includes_media ? "with media" : "database only"}
                        </span>
                      </div>
                    </div>
                    <div className="kv-grid">
                      <div className="kv-item">
                        <div className="k">Created</div>
                        <div className="v" style={{ fontSize: "0.82rem" }}>{formatDateTime(data.latest_backup.created_at)}</div>
                      </div>
                      <div className="kv-item">
                        <div className="k">Status</div>
                        <div className="v">{data.latest_backup.status === "verified" ? "Verified" : data.latest_backup.status}</div>
                      </div>
                    </div>
                    <code className="code-block" style={{ fontSize: "0.7rem" }}>
                      sha256: {data.latest_backup.checksum_sha256}
                    </code>
                  </div>
                ) : (
                  <div>
                    <p className="muted" style={{ fontSize: "0.88rem", lineHeight: 1.65 }}>
                      No verified backup exists yet. Create one from the Backups page before making significant changes.
                    </p>
                    <Link to="/admin/backups" className="btn btn-primary btn-sm" style={{ marginTop: "0.9rem" }}>
                      <DatabaseBackup size={15} aria-hidden="true" /> Go to backups
                    </Link>
                  </div>
                )}
              </div>
            </section>
          </div>

          <div className="form-grid-admin two" style={{ alignItems: "start" }}>
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Recent inquiries</h2>
                  <p>Latest messages submitted through the contact form</p>
                </div>
                <Link to="/admin/inquiries" className="btn btn-ghost btn-sm">
                  View all <ArrowUpRight size={14} aria-hidden="true" />
                </Link>
              </div>
              <div className="panel-body flush">
                {data.recent_inquiries.length === 0 ? (
                  <p className="muted" style={{ padding: "1.5rem", fontSize: "0.88rem" }}>
                    No inquiries yet. New contact form submissions will appear here.
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table className="data-table" style={{ minWidth: 420 }}>
                      <thead>
                        <tr>
                          <th>From</th>
                          <th>Status</th>
                          <th style={{ textAlign: "right" }}>Received</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.recent_inquiries.map((inquiry) => (
                          <tr key={inquiry.id}>
                            <td>
                              <Link to={`/admin/inquiries?open=${inquiry.id}`} className="cell-title">
                                {inquiry.name}
                              </Link>
                              <div className="cell-sub">{inquiry.email}</div>
                            </td>
                            <td>
                              <StateBadge state={inquiry.status} />
                            </td>
                            <td style={{ textAlign: "right" }} className="muted">
                              {relativeTime(inquiry.created_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Recent history</h2>
                  <p>Latest content revisions and activity</p>
                </div>
                <Link to="/admin/revisions" className="btn btn-ghost btn-sm">
                  Revisions <ArrowUpRight size={14} aria-hidden="true" />
                </Link>
              </div>
              <div className="panel-body flush">
                {data.recent_revisions.length === 0 && data.recent_activity.length === 0 ? (
                  <p className="muted" style={{ padding: "1.5rem", fontSize: "0.88rem" }}>
                    No history recorded yet.
                  </p>
                ) : (
                  <div className="activity-list">
                    {data.recent_revisions.slice(0, 4).map((rev) => (
                      <Link key={rev.id} to={`/admin/revisions/${rev.id}`} className="activity-item" style={{ color: "inherit" }}>
                        <span className="ai-dot" aria-hidden="true" />
                        <div className="ai-main">
                          <strong>{rev.summary || `${rev.change_type} ${rev.entity_type}`}</strong>
                          <div className="ai-meta">
                            {rev.changed_by_name} · {relativeTime(rev.created_at)}
                          </div>
                        </div>
                        <FileEdit size={15} aria-hidden="true" style={{ color: "var(--muted)", flex: "none" }} />
                      </Link>
                    ))}
                    {data.recent_activity.slice(0, 4).map((item) => (
                      <div key={item.id} className="activity-item">
                        <span className="ai-dot" aria-hidden="true" />
                        <div className="ai-main">
                          <strong>{item.summary}</strong>
                          <div className="ai-meta">
                            {item.user_name || item.user_email || "System"} · {relativeTime(item.created_at)}
                          </div>
                        </div>
                        <Activity size={15} aria-hidden="true" style={{ color: "var(--muted)", flex: "none" }} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </>
  );
}

function StatCard({
  to,
  label,
  value,
  note,
  icon,
  accent,
}: {
  to: string;
  label: string;
  value: number;
  note: string;
  icon: React.ReactNode;
  accent: string;
}) {
  return (
    <Link to={to} className={`admin-stat accent-${accent}`} style={{ color: "inherit" }}>
      <div className="as-top">
        <span className="as-label">{label}</span>
        <span className="as-icon" aria-hidden="true">
          {icon}
        </span>
      </div>
      <div className="as-value">{value}</div>
      <div className="as-note">{note}</div>
    </Link>
  );
}

export const DASHBOARD_UNUSED = { Clock, Star, Users };
