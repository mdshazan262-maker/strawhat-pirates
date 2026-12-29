import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ImageIcon, Save, Trash2, X } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { ComboPackage, Service, ServiceCategory } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, FieldError, FormAlert, Spinner } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";
import { MediaPicker } from "../../components/admin/MediaPicker";

interface PackageForm {
  title: string;
  slug: string;
  short_description: string;
  description: string;
  image_url: string;
  cta_label: string;
  cta_url: string;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
}

const EMPTY: PackageForm = {
  title: "",
  slug: "",
  short_description: "",
  description: "",
  image_url: "",
  cta_label: "REQUEST A CUSTOM SOLUTION",
  cta_url: "/contact",
  sort_order: 0,
  is_published: true,
  is_archived: false,
};

export function PackageEditorPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const toast = useToast();
  const state = useAsync<{ packages: ComboPackage[]; services: Service[]; categories: ServiceCategory[] }>(
    async (signal) => {
      const [packages, services, categories] = await Promise.all([
        adminApi.get<{ packages: ComboPackage[] }>("/packages", signal),
        adminApi.get<{ services: Service[] }>("/services", signal),
        adminApi.get<{ categories: ServiceCategory[] }>("/service-categories", signal),
      ]);
      return { packages: packages.packages, services: services.services, categories: categories.categories };
    },
    [id],
  );

  const [form, setForm] = useState<PackageForm>(EMPTY);
  const [included, setIncluded] = useState<string[]>([]);
  const [optional, setOptional] = useState<string[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const existing = id ? state.data?.packages.find((p) => p.id === id) : undefined;

  useEffect(() => {
    if (!state.data || loaded) return;
    if (isEdit && existing) {
      setForm({
        title: existing.title,
        slug: existing.slug,
        short_description: existing.short_description || "",
        description: existing.description || "",
        image_url: existing.image_url || "",
        cta_label: existing.cta_label || "REQUEST A CUSTOM SOLUTION",
        cta_url: existing.cta_url || "/contact",
        sort_order: existing.sort_order ?? 0,
        is_published: existing.is_published,
        is_archived: existing.is_archived,
      });
      setIncluded(existing.service_ids || existing.services.filter((s) => !s.is_optional).map((s) => s.id));
      setOptional(existing.optional_service_ids || existing.services.filter((s) => s.is_optional).map((s) => s.id));
      setLoaded(true);
    } else if (!isEdit) {
      const next = state.data.packages.reduce((max, p) => Math.max(max, p.sort_order ?? 0), -1) + 1;
      setForm({ ...EMPTY, sort_order: next });
      setLoaded(true);
    }
  }, [state.data, existing, isEdit, loaded]);

  const set = <K extends keyof PackageForm>(key: K, value: PackageForm[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => {
      if (!current[key as string]) return current;
      const next = { ...current };
      delete next[key as string];
      return next;
    });
  };

  const setServiceRole = (serviceId: string, role: "" | "included" | "optional") => {
    setIncluded((current) => {
      const without = current.filter((x) => x !== serviceId);
      return role === "included" ? [...without, serviceId] : without;
    });
    setOptional((current) => {
      const without = current.filter((x) => x !== serviceId);
      return role === "optional" ? [...without, serviceId] : without;
    });
    setErrors((current) => {
      if (!current.service_ids) return current;
      const next = { ...current };
      delete next.service_ids;
      return next;
    });
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    const payload = {
      ...form,
      title: form.title.trim(),
      slug: form.slug.trim(),
      short_description: form.short_description.trim(),
      description: form.description.trim(),
      cta_label: form.cta_label.trim(),
      cta_url: form.cta_url.trim(),
      sort_order: Number.isFinite(Number(form.sort_order)) ? Number(form.sort_order) : 0,
      service_ids: included,
      optional_service_ids: optional,
    };
    try {
      if (isEdit && id) {
        const res = await adminApi.patch<{ package: ComboPackage }>(`/packages/${id}`, payload);
        toast.success(`Package “${res.package.title}” updated.`);
        state.reload();
      } else {
        const res = await adminApi.post<{ package: ComboPackage }>("/packages", payload);
        toast.success(`Package “${res.package.title}” created.`);
        navigate(`/admin/packages/${res.package.id}/edit`, { replace: true });
        setLoaded(false);
        state.reload();
      }
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setErrors(map);
        setFormError(err.message);
      } else {
        setFormError(errorMessage(err));
      }
      toast.error("Package could not be saved.");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async () => {
    if (!id) return;
    setDeleting(true);
    try {
      await adminApi.delete(`/packages/${id}`);
      toast.success("Package deleted.");
      navigate("/admin/packages");
    } catch (err) {
      toast.error(errorMessage(err));
      setDeleteOpen(false);
    } finally {
      setDeleting(false);
    }
  };

  if (state.loading && !state.data) return <AdminLoading label="Loading package editor…" />;
  if (state.error && !state.data) return <AdminError error={state.error} onRetry={state.reload} />;
  if (isEdit && state.data && !existing) {
    return (
      <>
        <AdminPageHead title="Package not found" description="This package may have been deleted." />
        <Link to="/admin/packages" className="btn btn-secondary btn-sm" style={{ width: "fit-content" }}>
          <ArrowLeft size={15} aria-hidden="true" /> Back to packages
        </Link>
      </>
    );
  }
  if (!state.data || !loaded) return <AdminLoading label="Preparing editor…" />;

  const { services, categories } = state.data;
  const activeServices = services.filter((s) => !s.is_archived);

  return (
    <>
      <AdminPageHead
        title={isEdit ? `Edit: ${form.title || "Package"}` : "New Package"}
        description="Combine services into a package, mark some as optional, and choose where its call-to-action leads."
        actions={
          <>
            <Link to="/admin/packages" className="btn btn-secondary btn-sm">
              <ArrowLeft size={15} aria-hidden="true" /> All packages
            </Link>
            {isEdit && (
              <button type="button" className="btn btn-danger btn-sm" onClick={() => setDeleteOpen(true)}>
                <Trash2 size={15} aria-hidden="true" /> Delete
              </button>
            )}
          </>
        }
      />

      <form className="panel" onSubmit={onSubmit} noValidate>
        <div className="panel-head">
          <div>
            <h2>Package details</h2>
            <p>At least one included service is required to save.</p>
          </div>
          <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
            {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} {isEdit ? "Save changes" : "Create package"}
          </button>
        </div>
        <div className="panel-body form-stack">
          {formError && <FormAlert kind="error">{formError}</FormAlert>}

          <div>
            <div className="form-section-title">Basics</div>
            <div className="form-grid-admin two">
              <div className="field">
                <label htmlFor="pkg-title">Package title *</label>
                <input id="pkg-title" className="input" value={form.title} onChange={(e) => set("title", e.target.value)} aria-invalid={Boolean(errors.title) || undefined} />
                <FieldError message={errors.title} />
              </div>
              <div className="field">
                <label htmlFor="pkg-slug">URL slug</label>
                <input id="pkg-slug" className="input" value={form.slug} placeholder="Generated from title if blank" onChange={(e) => set("slug", e.target.value)} />
                <FieldError message={errors.slug} />
              </div>
              <div className="field span-2">
                <label htmlFor="pkg-short">Short description *</label>
                <textarea id="pkg-short" className="textarea" style={{ minHeight: 80 }} value={form.short_description} onChange={(e) => set("short_description", e.target.value)} aria-invalid={Boolean(errors.short_description) || undefined} />
                <span className="hint">At least 15 characters. Shown on the package card.</span>
                <FieldError message={errors.short_description} />
              </div>
              <div className="field span-2">
                <label htmlFor="pkg-desc">Full description</label>
                <textarea id="pkg-desc" className="textarea" rows={5} value={form.description} onChange={(e) => set("description", e.target.value)} />
                <FieldError message={errors.description} />
              </div>
              <div className="field span-2">
                <label htmlFor="pkg-image">Image URL</label>
                <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                  <input id="pkg-image" className="input" style={{ flex: "1 1 200px" }} value={form.image_url} placeholder="https://… or /uploads/…" onChange={(e) => set("image_url", e.target.value)} aria-invalid={Boolean(errors.image_url) || undefined} />
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setPickerOpen(true)}>
                    <ImageIcon size={15} aria-hidden="true" /> Choose media
                  </button>
                  {form.image_url && (
                    <button type="button" className="btn-icon" onClick={() => set("image_url", "")} aria-label="Remove image">
                      <X size={15} />
                    </button>
                  )}
                </div>
                <FieldError message={errors.image_url} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Call to action & order</div>
            <div className="form-grid-admin three">
              <div className="field">
                <label htmlFor="pkg-cta-label">CTA button label</label>
                <input id="pkg-cta-label" className="input" value={form.cta_label} onChange={(e) => set("cta_label", e.target.value)} aria-invalid={Boolean(errors.cta_label) || undefined} />
                <FieldError message={errors.cta_label} />
              </div>
              <div className="field">
                <label htmlFor="pkg-cta-url">CTA URL *</label>
                <input id="pkg-cta-url" className="input" value={form.cta_url} placeholder="/contact?package=my-package" onChange={(e) => set("cta_url", e.target.value)} aria-invalid={Boolean(errors.cta_url) || undefined} />
                <span className="hint">Use an internal path such as /contact?package=slug or a full https:// URL.</span>
                <FieldError message={errors.cta_url} />
              </div>
              <div className="field">
                <label htmlFor="pkg-sort">Sort order</label>
                <input id="pkg-sort" className="input" type="number" min={0} value={form.sort_order} onChange={(e) => set("sort_order", Number(e.target.value))} />
                <FieldError message={errors.sort_order} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Services in this package</div>
            <p className="muted" style={{ fontSize: "0.84rem", marginBottom: "0.6rem" }}>
              Mark each service as included (always part of the package) or optional (can be added after a conversation).
            </p>
            {activeServices.length === 0 ? (
              <FormAlert kind="info">No active services exist yet. Create services first.</FormAlert>
            ) : (
              <div className="card-list-editor">
                {categories.map((category) => {
                  const group = activeServices.filter((s) => s.category_id === category.id);
                  if (group.length === 0) return null;
                  return (
                    <div key={category.id} style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
                      <div className="field-label">{category.name}</div>
                      {group.map((service) => {
                        const role: "" | "included" | "optional" = included.includes(service.id)
                          ? "included"
                          : optional.includes(service.id)
                            ? "optional"
                            : "";
                        return (
                          <div
                            key={service.id}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: "0.75rem",
                              flexWrap: "wrap",
                              padding: "0.6rem 0.75rem",
                              borderRadius: 12,
                              border: "1px solid var(--line)",
                              background: role ? "rgba(124, 58, 237, 0.1)" : "rgba(255, 255, 255, 0.02)",
                            }}
                          >
                            <div style={{ minWidth: 0 }}>
                              <strong style={{ color: "#fff", fontSize: "0.88rem", display: "block" }}>{service.name}</strong>
                              <span className="muted" style={{ fontSize: "0.76rem" }}>
                                {service.is_published ? "Published" : "Hidden from public"}
                              </span>
                            </div>
                            <select
                              className="select"
                              style={{ width: "auto", minWidth: 160, minHeight: 38 }}
                              value={role}
                              onChange={(e) => setServiceRole(service.id, e.target.value as "" | "included" | "optional")}
                              aria-label={`Package role for ${service.name}`}
                            >
                              <option value="">Not included</option>
                              <option value="included">Included</option>
                              <option value="optional">Optional</option>
                            </select>
                          </div>
                        );
                      })}
                    </div>
                  );
                })}
              </div>
            )}
            <FieldError message={errors.service_ids} />
            <span className="hint" style={{ display: "block", marginTop: "0.5rem" }}>
              {included.length} included · {optional.length} optional
            </span>
          </div>

          <div>
            <div className="form-section-title">Publishing</div>
            <div className="form-grid-admin two">
              <div className="toggle-row">
                <div className="tr-text">
                  <strong>Published</strong>
                  <span>Visible on the public About Services page.</span>
                </div>
                <button type="button" role="switch" aria-checked={form.is_published} aria-label="Published" className="switch" onClick={() => set("is_published", !form.is_published)} />
              </div>
              <div className="toggle-row">
                <div className="tr-text">
                  <strong>Archived</strong>
                  <span>Hides the package everywhere without deleting it.</span>
                </div>
                <button type="button" role="switch" aria-checked={form.is_archived} aria-label="Archived" className="switch" onClick={() => set("is_archived", !form.is_archived)} />
              </div>
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.6rem", borderTop: "1px solid var(--line)", paddingTop: "1rem", flexWrap: "wrap" }}>
            <Link to="/admin/packages" className="btn btn-secondary">Cancel</Link>
            <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
              {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} {isEdit ? "Save changes" : "Create package"}
            </button>
          </div>
        </div>
      </form>

      <MediaPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        mediaType="image"
        title="Choose package image"
        onSelect={(selected) => {
          if (selected[0]) set("image_url", selected[0].url);
        }}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete package?"
        message="This package will be permanently deleted. Its services are not deleted. A revision is kept in history."
        confirmLabel={deleting ? "Deleting…" : "Delete package"}
        danger
        busy={deleting}
        onConfirm={() => void onDelete()}
        onClose={() => setDeleteOpen(false)}
      />
    </>
  );
}
