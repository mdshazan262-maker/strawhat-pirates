import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Archive,
  ArchiveRestore,
  Briefcase,
  Copy,
  Eye,
  Edit3,
  ExternalLink,
  ImageOff,
  Plus,
  Search,
  Send,
  Trash2,
  Undo2,
  X,
} from "lucide-react";
import { adminApi, errorMessage, qs } from "../../lib/api";
import { useAsync, useDebounced } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { ProjectCategory, ProjectSummary } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, Pagination, Spinner } from "../../components/ui";
import { AdminError, AdminLoading, StateBadge, TableEmpty } from "../../components/admin/AdminBits";
import { formatDateTime, statusLabel } from "../../lib/format";

interface ProjectsResponse {
  projects: ProjectSummary[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  counts: Record<string, number>;
}

type BulkAction = "publish" | "unpublish" | "archive" | "restore" | "delete";

const STATES = ["draft", "published", "unpublished", "archived"] as const;
const STATUSES = ["completed", "live", "demo", "personal", "experimental", "in_progress"] as const;

export function ProjectsPage() {
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const stateFilter = searchParams.get("state") || "";
  const categoryFilter = searchParams.get("category") || "";
  const statusFilter = searchParams.get("status") || "";
  const featuredFilter = searchParams.get("featured") || "";
  const sort = searchParams.get("sort") || "updated";
  const page = Math.max(1, Number(searchParams.get("page") || "1") || 1);
  const q = searchParams.get("q") || "";

  const [searchInput, setSearchInput] = useState(q);
  const debounced = useDebounced(searchInput, 400);
  const [selected, setSelected] = useState<string[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ProjectSummary | null>(null);
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);
  const [failed, setFailed] = useState<{ id: string; title: string; reason: string }[]>([]);

  const categoriesState = useAsync<{ categories: ProjectCategory[] }>(
    (signal) => adminApi.get("/project-categories", signal),
    [],
  );

  const update = (next: Record<string, string | null>) => {
    const params = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(next)) {
      if (value === null || value === "") params.delete(key);
      else params.set(key, value);
    }
    if (!("page" in next)) params.delete("page");
    setSearchParams(params, { replace: true });
  };

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  useEffect(() => {
    if (debounced !== q) update({ q: debounced || null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);

  const state = useAsync<ProjectsResponse>(
    (signal) =>
      adminApi.get(
        `/projects${qs({
          q,
          category_id: categoryFilter,
          publication_state: stateFilter,
          status: statusFilter,
          featured: featuredFilter,
          sort: sort === "updated" ? "" : sort,
          page: page > 1 ? page : "",
        })}`,
        signal,
      ),
    [q, categoryFilter, stateFilter, statusFilter, featuredFilter, sort, page],
  );

  const data = state.data;
  const projects = data?.projects || [];
  const categories = categoriesState.data?.categories || [];
  const allCount = data ? Object.values(data.counts).reduce((sum, value) => sum + value, 0) : 0;

  useEffect(() => {
    setSelected((current) => current.filter((id) => projects.some((p) => p.id === id)));
  }, [projects]);

  const runAction = async (project: ProjectSummary, action: "publish" | "unpublish" | "archive" | "restore" | "duplicate") => {
    setBusyId(project.id);
    try {
      const res = await adminApi.post<{ message?: string; project?: ProjectSummary }>(`/projects/${project.id}/${action}`);
      toast.success(res.message || `${statusLabel(action)}d “${project.title}”.`);
      if (action === "duplicate" && res.project) {
        toast.info(`“${res.project.title}” was created as a draft.`);
      }
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const deleteProject = async () => {
    if (!deleteTarget) return;
    setBusyId(deleteTarget.id);
    try {
      await adminApi.delete(`/projects/${deleteTarget.id}?confirm=true`);
      toast.success("Project deleted. Its revision history was kept.");
      setDeleteTarget(null);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const runBulk = async (action: BulkAction) => {
    if (selected.length === 0) return;
    if (action === "delete") {
      setBulkDeleteOpen(true);
      return;
    }
    setBulkBusy(true);
    setFailed([]);
    try {
      const res = await adminApi.post<{ updated: number; failed: { id: string; title: string; reason: string }[]; message: string }>(
        "/projects/bulk",
        { action, ids: selected },
      );
      if (res.updated > 0) toast.success(`${res.updated} project(s) updated.`);
      if (res.failed.length > 0) {
        setFailed(res.failed);
        toast.error(`${res.failed.length} project(s) could not be ${action === "archive" ? "archived" : action + "d"}.`);
      }
      setSelected([]);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBulkBusy(false);
    }
  };

  const confirmBulkDelete = async () => {
    setBulkBusy(true);
    setFailed([]);
    try {
      const res = await adminApi.post<{ updated: number; failed: { id: string; title: string; reason: string }[]; message: string }>(
        "/projects/bulk",
        { action: "delete", ids: selected, confirm: true },
      );
      if (res.updated > 0) toast.success(`${res.updated} project(s) deleted.`);
      if (res.failed.length > 0) {
        setFailed(res.failed);
        toast.error(`${res.failed.length} project(s) could not be deleted.`);
      }
      setSelected([]);
      setBulkDeleteOpen(false);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
      setBulkDeleteOpen(false);
    } finally {
      setBulkBusy(false);
    }
  };

  const toggleSelected = (id: string) => {
    setSelected((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));
  };
  const allSelected = projects.length > 0 && projects.every((p) => selected.includes(p.id));

  const clearFilters = () => {
    setSearchInput("");
    setSearchParams(new URLSearchParams(), { replace: true });
  };
  const hasFilters = Boolean(q || stateFilter || categoryFilter || statusFilter || featuredFilter);

  return (
    <>
      <AdminPageHead
        title="Projects"
        description="Create, edit, publish and archive portfolio case studies. Drafts and unpublished projects are never shown publicly."
        actions={
          <Link to="/admin/projects/new" className="btn btn-primary btn-sm">
            <Plus size={15} aria-hidden="true" /> New project
          </Link>
        }
      />

      <section className="panel">
        <div className="panel-body form-stack">
          <div className="tabs" role="tablist" aria-label="Filter projects by publication state">
            <button type="button" role="tab" aria-selected={stateFilter === ""} className={`tab${stateFilter === "" ? " active" : ""}`} onClick={() => update({ state: null })}>
              All <span className="cnt">{allCount}</span>
            </button>
            {STATES.map((item) => (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={stateFilter === item}
                className={`tab${stateFilter === item ? " active" : ""}`}
                onClick={() => update({ state: stateFilter === item ? null : item })}
              >
                {statusLabel(item)} <span className="cnt">{data?.counts[item] ?? 0}</span>
              </button>
            ))}
          </div>

          <div className="toolbar">
            <div className="search-field" style={{ flex: "1 1 220px" }}>
              <Search size={16} aria-hidden="true" />
              <input
                type="search"
                placeholder="Search title, description or slug…"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                aria-label="Search projects"
              />
              {searchInput && (
                <button type="button" className="clear-btn" onClick={() => { setSearchInput(""); update({ q: null }); }} aria-label="Clear search">
                  <X size={15} />
                </button>
              )}
            </div>
            <select className="select" value={categoryFilter} onChange={(e) => update({ category: e.target.value || null })} aria-label="Filter by category">
              <option value="">All categories</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>{category.name}</option>
              ))}
            </select>
            <select className="select" value={statusFilter} onChange={(e) => update({ status: e.target.value || null })} aria-label="Filter by project status">
              <option value="">Any project status</option>
              {STATUSES.map((item) => (
                <option key={item} value={item}>{statusLabel(item)}</option>
              ))}
            </select>
            <select className="select" value={featuredFilter} onChange={(e) => update({ featured: e.target.value || null })} aria-label="Filter by featured">
              <option value="">Featured: any</option>
              <option value="1">Featured only</option>
              <option value="0">Not featured</option>
            </select>
            <select className="select" value={sort} onChange={(e) => update({ sort: e.target.value === "updated" ? null : e.target.value })} aria-label="Sort projects">
              <option value="updated">Recently updated</option>
              <option value="created">Newest created</option>
              <option value="title">Title A–Z</option>
              <option value="published">Recently published</option>
              <option value="hours">Most working hours</option>
            </select>
            {hasFilters && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
                <X size={14} aria-hidden="true" /> Clear
              </button>
            )}
          </div>

          {selected.length > 0 && (
            <div className="form-alert info" role="region" aria-label="Bulk actions">
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0.5rem", width: "100%" }}>
                <strong style={{ marginRight: "0.25rem" }}>{selected.length} selected</strong>
                <button type="button" className="btn btn-secondary btn-sm" disabled={bulkBusy} onClick={() => void runBulk("publish")}>
                  <Send size={14} aria-hidden="true" /> Publish
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={bulkBusy} onClick={() => void runBulk("unpublish")}>
                  <Undo2 size={14} aria-hidden="true" /> Unpublish
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={bulkBusy} onClick={() => void runBulk("archive")}>
                  <Archive size={14} aria-hidden="true" /> Archive
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={bulkBusy} onClick={() => void runBulk("restore")}>
                  <ArchiveRestore size={14} aria-hidden="true" /> Restore
                </button>
                <button type="button" className="btn btn-danger btn-sm" disabled={bulkBusy} onClick={() => void runBulk("delete")}>
                  <Trash2 size={14} aria-hidden="true" /> Delete
                </button>
                {bulkBusy && <Spinner />}
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSelected([])} disabled={bulkBusy}>
                  Clear selection
                </button>
              </div>
            </div>
          )}

          {failed.length > 0 && (
            <div className="form-alert error" role="alert">
              <div>
                <strong>Some actions could not be completed:</strong>
                <ul style={{ marginTop: "0.35rem", paddingLeft: "1.1rem", listStyle: "disc" }}>
                  {failed.map((item) => (
                    <li key={item.id}>{item.title}: {item.reason}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>

        <div className="panel-body flush">
          {state.loading && !data ? (
            <div style={{ padding: "1.2rem" }}><AdminLoading label="Loading projects…" /></div>
          ) : state.error ? (
            <div style={{ padding: "1.2rem" }}><AdminError error={state.error} onRetry={state.reload} /></div>
          ) : projects.length === 0 ? (
            <div style={{ padding: "1.2rem" }}>
              {hasFilters ? (
                <EmptyState icon={<Search size={28} />} title="No projects match these filters" description="Try a different search term or clear the filters.">
                  <button type="button" className="btn btn-primary btn-sm" onClick={clearFilters}>Clear filters</button>
                </EmptyState>
              ) : (
                <EmptyState
                  icon={<Briefcase size={28} />}
                  title="No projects yet"
                  description="Your portfolio is empty because no real projects have been added. Create a draft, add your content and media, then publish when it is ready."
                >
                  <Link to="/admin/projects/new" className="btn btn-primary btn-sm">
                    <Plus size={15} aria-hidden="true" /> Create first project
                  </Link>
                </EmptyState>
              )}
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th style={{ width: 36 }}>
                      <input
                        type="checkbox"
                        checked={allSelected}
                        onChange={() => setSelected(allSelected ? [] : projects.map((p) => p.id))}
                        aria-label="Select all projects on this page"
                      />
                    </th>
                    <th>Project</th>
                    <th>Category / Status</th>
                    <th>Publication</th>
                    <th>Updated</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {projects.map((project) => {
                    const cover = project.cover;
                    const busy = busyId === project.id;
                    return (
                      <tr key={project.id}>
                        <td>
                          <input
                            type="checkbox"
                            checked={selected.includes(project.id)}
                            onChange={() => toggleSelected(project.id)}
                            aria-label={`Select ${project.title}`}
                          />
                        </td>
                        <td>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                            <span style={{ width: 46, height: 36, borderRadius: 8, overflow: "hidden", flex: "none", display: "grid", placeItems: "center", background: "#0a0e1c", border: "1px solid var(--line)" }}>
                              {cover ? <img src={cover.thumbnail_url || cover.url} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : <ImageOff size={16} aria-hidden="true" color="#64748b" />}
                            </span>
                            <div style={{ minWidth: 0 }}>
                              <Link to={`/admin/projects/${project.id}/edit`} className="cell-title">{project.title}</Link>
                              <div className="cell-sub mono">/{project.slug}</div>
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="cell-title" style={{ fontWeight: 500, fontSize: "0.82rem" }}>{project.category?.name || "Uncategorised"}</div>
                          <div className="cell-sub">{statusLabel(project.status)}</div>
                        </td>
                        <td>
                          <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem", alignItems: "flex-start" }}>
                            <StateBadge state={project.publication_state} />
                            {project.is_featured && <span className="badge badge-amber">Featured</span>}
                          </div>
                        </td>
                        <td className="muted" style={{ fontSize: "0.78rem", whiteSpace: "nowrap" }}>{formatDateTime(project.updated_at)}</td>
                        <td>
                          <div className="cell-actions" style={{ alignItems: "center" }}>
                            <Link to={`/admin/projects/${project.id}/edit`} className="btn-icon" aria-label={`Edit ${project.title}`} title="Edit project">
                              <Edit3 size={15} />
                            </Link>
                            <Link to={`/admin/projects/${project.id}/preview`} className="btn-icon" aria-label={`Preview ${project.title}`} title="Preview project">
                              <Eye size={15} />
                            </Link>
                            {project.publication_state === "published" && (
                              <a href={`/projects/${project.slug}`} target="_blank" rel="noopener noreferrer" className="btn-icon" aria-label={`Open public page for ${project.title}`} title="Open public page">
                                <ExternalLink size={15} />
                              </a>
                            )}
                            {project.publication_state === "archived" ? (
                              <button type="button" className="btn-secondary btn-sm" style={{ minHeight: 34, padding: "0.3rem 0.6rem" }} disabled={busy} onClick={() => void runAction(project, "restore")} title="Restore as draft">
                                <ArchiveRestore size={14} aria-hidden="true" /> Restore
                              </button>
                            ) : project.publication_state === "published" ? (
                              <button type="button" className="btn-secondary btn-sm" style={{ minHeight: 34, padding: "0.3rem 0.6rem" }} disabled={busy} onClick={() => void runAction(project, "unpublish")} title="Hide from public">
                                <Undo2 size={14} aria-hidden="true" /> Unpublish
                              </button>
                            ) : (
                              <button type="button" className="btn-secondary btn-sm" style={{ minHeight: 34, padding: "0.3rem 0.6rem" }} disabled={busy} onClick={() => void runAction(project, "publish")} title="Publish project">
                                <Send size={14} aria-hidden="true" /> Publish
                              </button>
                            )}
                            {project.publication_state !== "archived" && (
                              <button type="button" className="btn-icon" disabled={busy} onClick={() => void runAction(project, "archive")} aria-label={`Archive ${project.title}`} title="Archive project">
                                <Archive size={15} />
                              </button>
                            )}
                            <button type="button" className="btn-icon" disabled={busy} onClick={() => void runAction(project, "duplicate")} aria-label={`Duplicate ${project.title}`} title="Duplicate as draft">
                              <Copy size={15} />
                            </button>
                            <button type="button" className="btn-icon danger" disabled={busy} onClick={() => setDeleteTarget(project)} aria-label={`Delete ${project.title}`} title="Delete permanently">
                              {busy ? <Spinner /> : <Trash2 size={15} />}
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
        {data && data.pages > 1 && (
          <div className="panel-body" style={{ paddingTop: 0 }}>
            <Pagination
              page={data.page}
              pages={data.pages}
              onChange={(nextPage) => update({ page: nextPage > 1 ? String(nextPage) : null })}
              label="Projects pagination"
            />
          </div>
        )}
      </section>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete project permanently?"
        message={
          <>
            <strong>{deleteTarget?.title}</strong> will be removed from the database. Its revision history is kept so it can be restored from Revisions if needed. To simply hide it, use Unpublish or Archive instead.
          </>
        }
        confirmLabel={busyId === deleteTarget?.id ? "Deleting…" : "Delete permanently"}
        danger
        busy={busyId === deleteTarget?.id}
        onConfirm={() => void deleteProject()}
        onClose={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={bulkDeleteOpen}
        title={`Delete ${selected.length} project(s)?`}
        message="This permanently deletes the selected projects. Revision history is kept. This cannot be undone from the project list."
        confirmLabel={bulkBusy ? "Deleting…" : "Delete selected"}
        danger
        busy={bulkBusy}
        onConfirm={() => void confirmBulkDelete()}
        onClose={() => setBulkDeleteOpen(false)}
      />
    </>
  );
}

export const PROJECTS_PAGE_UNUSED = { TableEmpty };
