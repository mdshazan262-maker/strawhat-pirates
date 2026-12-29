import { useState } from "react";
import { Link } from "react-router-dom";
import { Edit3, Package, Plus, Trash2 } from "lucide-react";
import { adminApi, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { ComboPackage } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState } from "../../components/ui";
import { AdminError, AdminLoading, ReorderButtons } from "../../components/admin/AdminBits";

export function PackagesPage() {
  const toast = useToast();
  const state = useAsync<{ packages: ComboPackage[] }>((signal) => adminApi.get("/packages", signal), []);
  const [deleting, setDeleting] = useState<ComboPackage | null>(null);
  const [busy, setBusy] = useState(false);
  const [reordering, setReordering] = useState(false);

  const packages = state.data?.packages || [];

  const move = async (from: number, to: number) => {
    if (to < 0 || to >= packages.length) return;
    const next = [...packages];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    setReordering(true);
    try {
      await adminApi.post("/packages/reorder", { ids: next.map((p) => p.id) });
      toast.success("Package order saved.");
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setReordering(false);
    }
  };

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await adminApi.delete(`/packages/${deleting.id}`);
      toast.success(`Deleted “${deleting.title}”.`);
      setDeleting(null);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <AdminPageHead
        title="Packages"
        description="Combined service packages shown on the About Services page. Each package links to its own call-to-action URL."
        actions={
          <Link to="/admin/packages/new" className="btn btn-primary btn-sm">
            <Plus size={15} aria-hidden="true" /> New package
          </Link>
        }
      />

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>All packages</h2>
            <p>{packages.length} package{packages.length === 1 ? "" : "s"} · reorder to change how packages appear publicly.</p>
          </div>
        </div>
        <div className="panel-body flush">
          {state.loading && !state.data ? (
            <div style={{ padding: "1.2rem" }}><AdminLoading /></div>
          ) : state.error ? (
            <div style={{ padding: "1.2rem" }}><AdminError error={state.error} onRetry={state.reload} /></div>
          ) : packages.length === 0 ? (
            <div style={{ padding: "1.2rem" }}>
              <EmptyState
                icon={<Package size={28} />}
                title="No packages yet"
                description="Create a package to bundle services together for a common goal."
              >
                <Link to="/admin/packages/new" className="btn btn-primary btn-sm">
                  <Plus size={15} aria-hidden="true" /> New package
                </Link>
              </EmptyState>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Package</th>
                    <th>Services</th>
                    <th>CTA</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {packages.map((pkg, index) => (
                    <tr key={pkg.id}>
                      <td>
                        <Link to={`/admin/packages/${pkg.id}/edit`} className="cell-title">
                          {pkg.title}
                        </Link>
                        <div className="cell-sub">{pkg.short_description}</div>
                        <div className="cell-sub mono">/{pkg.slug}</div>
                      </td>
                      <td>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.25rem" }}>
                          {pkg.services.slice(0, 4).map((service) => (
                            <span key={service.id} className="badge badge-slate">
                              {service.name}
                              {service.is_optional ? " (optional)" : ""}
                            </span>
                          ))}
                          {pkg.services.length > 4 && <span className="muted">+{pkg.services.length - 4}</span>}
                        </div>
                      </td>
                      <td>
                        <span className="mono muted" style={{ fontSize: "0.76rem" }}>{pkg.cta_url}</span>
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                          <span className={`badge ${pkg.is_published ? "badge-emerald" : "badge-slate"}`}>
                            {pkg.is_published ? "Published" : "Hidden"}
                          </span>
                          {pkg.is_archived && <span className="badge badge-rose">Archived</span>}
                        </div>
                      </td>
                      <td>
                        <div className="cell-actions">
                          <ReorderButtons index={index} count={packages.length} onMove={move} busy={reordering} label={pkg.title} />
                          <Link to={`/admin/packages/${pkg.id}/edit`} className="btn-icon" aria-label={`Edit ${pkg.title}`} title="Edit">
                            <Edit3 size={15} />
                          </Link>
                          <button type="button" className="btn-icon danger" onClick={() => setDeleting(pkg)} aria-label={`Delete ${pkg.title}`} title="Delete">
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete package?"
        message={
          <>
            <strong>{deleting?.title}</strong> will be permanently deleted. Services included in it are not deleted. A revision is kept in history.
          </>
        }
        confirmLabel={busy ? "Deleting…" : "Delete package"}
        danger
        busy={busy}
        onConfirm={() => void remove()}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}
