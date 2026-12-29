import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ArrowDown, ArrowUp, Edit3, Layers, Plus, Trash2 } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Service, ServiceCategory } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, EntityIcon, FieldError, FormAlert, Modal, Spinner, ACCENTS, ICON_NAMES } from "../../components/ui";
import { AdminError, AdminLoading, ReorderButtons, StateBadge } from "../../components/admin/AdminBits";

interface CategoryForm {
  name: string;
  slug: string;
  short_description: string;
  description: string;
  icon: string;
  accent: string;
  image_url: string;
  is_published: boolean;
  is_archived: boolean;
}

const EMPTY_CATEGORY: CategoryForm = {
  name: "",
  slug: "",
  short_description: "",
  description: "",
  icon: "layers",
  accent: "violet",
  image_url: "",
  is_published: true,
  is_archived: false,
};

export function ServicesPage() {
  const toast = useToast();
  const servicesState = useAsync<{ services: Service[] }>((signal) => adminApi.get("/services", signal), []);
  const categoriesState = useAsync<{ categories: ServiceCategory[] }>(
    (signal) => adminApi.get("/service-categories", signal),
    [],
  );
  const [filter, setFilter] = useState("");
  const [catModal, setCatModal] = useState<{ open: boolean; editing: ServiceCategory | null }>({ open: false, editing: null });
  const [catForm, setCatForm] = useState<CategoryForm>(EMPTY_CATEGORY);
  const [catErrors, setCatErrors] = useState<Record<string, string>>({});
  const [catFormError, setCatFormError] = useState("");
  const [catSaving, setCatSaving] = useState(false);
  const [deletingCategory, setDeletingCategory] = useState<ServiceCategory | null>(null);
  const [deletingService, setDeletingService] = useState<Service | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [reordering, setReordering] = useState(false);

  const services = servicesState.data?.services || [];
  const categories = categoriesState.data?.categories || [];
  const filtered = filter ? services.filter((s) => s.category_id === filter) : services;

  const openCategory = (category: ServiceCategory | null) => {
    setCatErrors({});
    setCatFormError("");
    if (category) {
      setCatForm({
        name: category.name,
        slug: category.slug,
        short_description: category.short_description || "",
        description: category.description || "",
        icon: category.icon || "layers",
        accent: category.accent || "violet",
        image_url: category.image_url || "",
        is_published: category.is_published,
        is_archived: category.is_archived,
      });
    } else {
      setCatForm(EMPTY_CATEGORY);
    }
    setCatModal({ open: true, editing: category });
  };

  const saveCategory = async (event?: FormEvent) => {
    event?.preventDefault();
    setCatSaving(true);
    setCatErrors({});
    setCatFormError("");
    try {
      const payload = { ...catForm };
      if (catModal.editing) {
        await adminApi.patch(`/service-categories/${catModal.editing.id}`, payload);
        toast.success("Service category updated.");
      } else {
        await adminApi.post("/service-categories", payload);
        toast.success("Service category created.");
      }
      setCatModal({ open: false, editing: null });
      categoriesState.reload();
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setCatErrors(map);
        setCatFormError(err.message);
      } else {
        setCatFormError(errorMessage(err));
      }
    } finally {
      setCatSaving(false);
    }
  };

  const deleteCategory = async () => {
    if (!deletingCategory) return;
    setBusyId(deletingCategory.id);
    try {
      await adminApi.delete(`/service-categories/${deletingCategory.id}`);
      toast.success("Service category deleted.");
      setDeletingCategory(null);
      categoriesState.reload();
      servicesState.reload();
    } catch (err) {
      toast.error(errorMessage(err));
      setDeletingCategory(null);
    } finally {
      setBusyId(null);
    }
  };

  const deleteService = async () => {
    if (!deletingService) return;
    setBusyId(deletingService.id);
    try {
      await adminApi.delete(`/services/${deletingService.id}`);
      toast.success(`Deleted “${deletingService.name}”. Its revision history was kept.`);
      setDeletingService(null);
      servicesState.reload();
      categoriesState.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const reorder = async (from: number, to: number) => {
    if (filter || to < 0 || to >= services.length) return;
    const next = [...services];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    setReordering(true);
    try {
      await adminApi.post("/services/reorder", { ids: next.map((s) => s.id) });
      toast.success("Service order saved.");
      servicesState.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setReordering(false);
    }
  };

  const reorderCategory = async (from: number, to: number) => {
    if (to < 0 || to >= categories.length) return;
    const next = [...categories];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    setReordering(true);
    try {
      await adminApi.post("/service-categories/reorder", { ids: next.map((c) => c.id) });
      toast.success("Category order saved.");
      categoriesState.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setReordering(false);
    }
  };

  return (
    <>
      <AdminPageHead
        title="Services"
        description="Manage service categories and the individual services shown on the public website."
        actions={
          <>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => openCategory(null)}>
              <Plus size={15} aria-hidden="true" /> New category
            </button>
            <Link to="/admin/services/new" className="btn btn-primary btn-sm">
              <Plus size={15} aria-hidden="true" /> New service
            </Link>
          </>
        }
      />

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Service categories</h2>
            <p>Categories group services on the About Services page. A category containing services cannot be deleted.</p>
          </div>
        </div>
        <div className="panel-body flush">
          {categoriesState.loading && !categoriesState.data ? (
            <div style={{ padding: "1.2rem" }}><AdminLoading /></div>
          ) : categoriesState.error ? (
            <div style={{ padding: "1.2rem" }}><AdminError error={categoriesState.error} onRetry={categoriesState.reload} /></div>
          ) : categories.length === 0 ? (
            <div style={{ padding: "1.2rem" }}>
              <EmptyState
                icon={<Layers size={28} />}
                title="No service categories yet"
                description="Create your first category before adding services."
              >
                <button type="button" className="btn btn-primary btn-sm" onClick={() => openCategory(null)}>
                  <Plus size={15} aria-hidden="true" /> New category
                </button>
              </EmptyState>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Category</th>
                    <th>Slug</th>
                    <th>Services</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {categories.map((category, index) => (
                    <tr key={category.id}>
                      <td>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                          <span className={`icon-tile sm accent-${category.accent || "violet"}`} style={{ width: 34, height: 34 }}>
                            <EntityIcon name={category.icon} size={17} />
                          </span>
                          <div>
                            <div className="cell-title">{category.name}</div>
                            <div className="cell-sub">{category.short_description || "No description"}</div>
                          </div>
                        </div>
                      </td>
                      <td className="mono muted">{category.slug}</td>
                      <td>{category.service_count ?? 0}</td>
                      <td>
                        <div style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                          <span className={`badge ${category.is_archived ? "badge-rose" : category.is_published ? "badge-emerald" : "badge-slate"}`}>
                            {category.is_archived ? "Archived" : category.is_published ? "Published" : "Hidden"}
                          </span>
                        </div>
                      </td>
                      <td>
                        <div className="cell-actions">
                          <ReorderButtons index={index} count={categories.length} onMove={reorderCategory} busy={reordering} label={`category ${category.name}`} />
                          <button type="button" className="btn-icon" onClick={() => openCategory(category)} aria-label={`Edit ${category.name}`} title="Edit">
                            <Edit3 size={15} />
                          </button>
                          <button type="button" className="btn-icon danger" onClick={() => setDeletingCategory(category)} aria-label={`Delete ${category.name}`} title="Delete">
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

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>All services</h2>
            <p>{services.length} service{services.length === 1 ? "" : "s"} · use the arrows to change public order when all categories are shown.</p>
          </div>
          <div className="tabs" role="group" aria-label="Filter services by category">
            <button type="button" className={`tab${filter === "" ? " active" : ""}`} onClick={() => setFilter("")}>
              All <span className="cnt">{services.length}</span>
            </button>
            {categories.map((category) => (
              <button
                key={category.id}
                type="button"
                className={`tab${filter === category.id ? " active" : ""}`}
                onClick={() => setFilter(category.id)}
              >
                {category.name} <span className="cnt">{category.service_count ?? 0}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="panel-body flush">
          {servicesState.loading && !servicesState.data ? (
            <div style={{ padding: "1.2rem" }}><AdminLoading label="Loading services…" /></div>
          ) : servicesState.error ? (
            <div style={{ padding: "1.2rem" }}><AdminError error={servicesState.error} onRetry={servicesState.reload} /></div>
          ) : filtered.length === 0 ? (
            <div style={{ padding: "1.2rem" }}>
              <EmptyState
                icon={<Layers size={28} />}
                title={filter ? "No services in this category" : "No services yet"}
                description="Create a service to publish it in the public catalogue."
              >
                <Link to="/admin/services/new" className="btn btn-primary btn-sm">
                  <Plus size={15} aria-hidden="true" /> New service
                </Link>
              </EmptyState>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Service</th>
                    <th>Category</th>
                    <th>Flags</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((service) => {
                    const globalIndex = services.findIndex((s) => s.id === service.id);
                    return (
                      <tr key={service.id}>
                        <td>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                            <span className="icon-tile sm" style={{ width: 34, height: 34 }}>
                              <EntityIcon name={service.icon} size={17} />
                            </span>
                            <div>
                              <Link to={`/admin/services/${service.id}/edit`} className="cell-title">
                                {service.name}
                              </Link>
                              <div className="cell-sub mono">/{service.slug}</div>
                            </div>
                          </div>
                        </td>
                        <td>{categories.find((c) => c.id === service.category_id)?.name || service.category?.name || "—"}</td>
                        <td>
                          {service.is_featured ? <span className="badge badge-amber">Featured</span> : <span className="muted">—</span>}
                        </td>
                        <td>
                          <span className={`badge ${service.is_archived ? "badge-rose" : service.is_published ? "badge-emerald" : "badge-slate"}`}>
                            {service.is_archived ? "Archived" : service.is_published ? "Published" : "Hidden"}
                          </span>
                        </td>
                        <td>
                          <div className="cell-actions">
                            {!filter && (
                              <>
                                <button type="button" className="btn-icon" disabled={reordering || globalIndex === 0} onClick={() => reorder(globalIndex, globalIndex - 1)} aria-label={`Move ${service.name} up`} title="Move up">
                                  <ArrowUp size={15} />
                                </button>
                                <button type="button" className="btn-icon" disabled={reordering || globalIndex === services.length - 1} onClick={() => reorder(globalIndex, globalIndex + 1)} aria-label={`Move ${service.name} down`} title="Move down">
                                  <ArrowDown size={15} />
                                </button>
                              </>
                            )}
                            <Link to={`/admin/services/${service.id}/edit`} className="btn-icon" aria-label={`Edit ${service.name}`} title="Edit">
                              <Edit3 size={15} />
                            </Link>
                            <button type="button" className="btn-icon danger" onClick={() => setDeletingService(service)} aria-label={`Delete ${service.name}`} title="Delete">
                              <Trash2 size={15} />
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
      </section>

      <Modal
        open={catModal.open}
        onClose={() => setCatModal({ open: false, editing: null })}
        title={catModal.editing ? "Edit service category" : "New service category"}
        size="md"
        footer={
          <>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setCatModal({ open: false, editing: null })} disabled={catSaving}>
              Cancel
            </button>
            <button type="submit" form="category-form" className={`btn btn-primary btn-sm${catSaving ? " is-busy" : ""}`} disabled={catSaving}>
              {catSaving && <Spinner />} {catModal.editing ? "Save changes" : "Create category"}
            </button>
          </>
        }
      >
        <form id="category-form" className="form-stack" onSubmit={saveCategory} noValidate>
          {catFormError && <FormAlert kind="error">{catFormError}</FormAlert>}
          <div className="form-grid-admin two">
            <div className="field">
              <label htmlFor="cat-name">Category name *</label>
              <input id="cat-name" className="input" value={catForm.name} onChange={(e) => setCatForm((f) => ({ ...f, name: e.target.value }))} aria-invalid={Boolean(catErrors.name) || undefined} />
              <FieldError message={catErrors.name} />
            </div>
            <div className="field">
              <label htmlFor="cat-slug">Slug</label>
              <input id="cat-slug" className="input" value={catForm.slug} placeholder="Generated from name if blank" onChange={(e) => setCatForm((f) => ({ ...f, slug: e.target.value }))} />
              <FieldError message={catErrors.slug} />
            </div>
            <div className="field">
              <label htmlFor="cat-icon">Icon</label>
              <select id="cat-icon" className="select" value={catForm.icon} onChange={(e) => setCatForm((f) => ({ ...f, icon: e.target.value }))}>
                {ICON_NAMES.map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="cat-accent">Accent colour</label>
              <select id="cat-accent" className="select" value={catForm.accent} onChange={(e) => setCatForm((f) => ({ ...f, accent: e.target.value }))}>
                {ACCENTS.map((accent) => (
                  <option key={accent} value={accent}>{accent}</option>
                ))}
              </select>
            </div>
            <div className="field span-2">
              <label htmlFor="cat-short">Short description</label>
              <textarea id="cat-short" className="textarea" style={{ minHeight: 70 }} value={catForm.short_description} onChange={(e) => setCatForm((f) => ({ ...f, short_description: e.target.value }))} />
              <FieldError message={catErrors.short_description} />
            </div>
            <div className="field span-2">
              <label htmlFor="cat-desc">Full description</label>
              <textarea id="cat-desc" className="textarea" rows={5} value={catForm.description} onChange={(e) => setCatForm((f) => ({ ...f, description: e.target.value }))} />
              <FieldError message={catErrors.description} />
            </div>
            <div className="field span-2">
              <label htmlFor="cat-image">Image URL</label>
              <input id="cat-image" className="input" value={catForm.image_url} placeholder="https://… or /uploads/…" onChange={(e) => setCatForm((f) => ({ ...f, image_url: e.target.value }))} aria-invalid={Boolean(catErrors.image_url) || undefined} />
              <FieldError message={catErrors.image_url} />
            </div>
          </div>
          <div className="form-grid-admin two">
            <div className="toggle-row">
              <div className="tr-text">
                <strong>Published</strong>
                <span>Visible on the public website.</span>
              </div>
              <button type="button" role="switch" aria-checked={catForm.is_published} aria-label="Published" className="switch" onClick={() => setCatForm((f) => ({ ...f, is_published: !f.is_published }))} />
            </div>
            <div className="toggle-row">
              <div className="tr-text">
                <strong>Archived</strong>
                <span>Hidden from public and admin pickers. Existing services remain linked.</span>
              </div>
              <button type="button" role="switch" aria-checked={catForm.is_archived} aria-label="Archived" className="switch" onClick={() => setCatForm((f) => ({ ...f, is_archived: !f.is_archived }))} />
            </div>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deletingCategory)}
        title="Delete service category?"
        message={
          <>
            <strong>{deletingCategory?.name}</strong>{" "}
            {(deletingCategory?.service_count ?? 0) > 0
              ? `still contains ${deletingCategory?.service_count} service(s) and cannot be deleted. No services will be removed. Move or delete those services first.`
              : "will be permanently deleted. This category has no services. A revision will be kept so it can be reviewed in history."}
          </>
        }
        confirmLabel={busyId ? "Working…" : "Delete category"}
        danger
        busy={busyId === deletingCategory?.id}
        onConfirm={() => void deleteCategory()}
        onClose={() => setDeletingCategory(null)}
      />

      <ConfirmDialog
        open={Boolean(deletingService)}
        title="Delete service?"
        message={
          <>
            <strong>{deletingService?.name}</strong> will be permanently deleted from the public catalogue and from any packages that include it. It can only be recovered by restoring a revision. Consider hiding it instead.
          </>
        }
        confirmLabel={busyId ? "Deleting…" : "Delete service"}
        danger
        busy={busyId === deletingService?.id}
        onConfirm={() => void deleteService()}
        onClose={() => setDeletingService(null)}
      />
    </>
  );
}

export const SERVICES_PAGE_UNUSED = { StateBadge };
