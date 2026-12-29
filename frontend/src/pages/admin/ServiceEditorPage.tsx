import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ImageIcon, Plus, Save, Trash2, X } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Faq, ProjectCategory, Service, ServiceCategory, Technology } from "../../lib/types";
import {
  AdminPageHead,
  ConfirmDialog,
  FieldError,
  FormAlert,
  ListEditor,
  Spinner,
  ACCENTS,
  ICON_NAMES,
} from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";
import { MediaPicker } from "../../components/admin/MediaPicker";

interface ServiceForm {
  category_id: string;
  name: string;
  slug: string;
  tagline: string;
  short_description: string;
  intro: string;
  what_is: string;
  what_we_can_build: string[];
  problems: string[];
  capabilities: string[];
  deliverables: string[];
  faqs: Faq[];
  icon: string;
  image_url: string;
  related_project_category_ids: string[];
  technology_ids: string[];
  is_featured: boolean;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
  meta_title: string;
  meta_description: string;
}

const EMPTY: ServiceForm = {
  category_id: "",
  name: "",
  slug: "",
  tagline: "",
  short_description: "",
  intro: "",
  what_is: "",
  what_we_can_build: [],
  problems: [],
  capabilities: [],
  deliverables: [],
  faqs: [],
  icon: "sparkles",
  image_url: "",
  related_project_category_ids: [],
  technology_ids: [],
  is_featured: false,
  sort_order: 0,
  is_published: true,
  is_archived: false,
  meta_title: "",
  meta_description: "",
};

interface Lookups {
  categories: ServiceCategory[];
  services: Service[];
  technologies: Technology[];
  projectCategories: ProjectCategory[];
}

export function ServiceEditorPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const toast = useToast();
  const state = useAsync<Lookups>(
    async (signal) => {
      const [categories, services, technologies, projectCategories] = await Promise.all([
        adminApi.get<{ categories: ServiceCategory[] }>("/service-categories", signal),
        adminApi.get<{ services: Service[] }>("/services", signal),
        adminApi.get<{ technologies: Technology[] }>("/technologies", signal),
        adminApi.get<{ categories: ProjectCategory[] }>("/project-categories", signal),
      ]);
      return {
        categories: categories.categories,
        services: services.services,
        technologies: technologies.technologies,
        projectCategories: projectCategories.categories,
      };
    },
    [id],
  );

  const [form, setForm] = useState<ServiceForm>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const existing = id ? state.data?.services.find((s) => s.id === id) : undefined;

  useEffect(() => {
    if (!state.data || loaded) return;
    if (isEdit && existing) {
      setForm({
        category_id: existing.category_id,
        name: existing.name,
        slug: existing.slug,
        tagline: existing.tagline || "",
        short_description: existing.short_description || "",
        intro: existing.intro || "",
        what_is: existing.what_is || "",
        what_we_can_build: existing.what_we_can_build || [],
        problems: existing.problems || [],
        capabilities: existing.capabilities || [],
        deliverables: existing.deliverables || [],
        faqs: existing.faqs || [],
        icon: existing.icon || "sparkles",
        image_url: existing.image_url || "",
        related_project_category_ids: existing.related_project_category_ids || [],
        technology_ids: existing.technology_ids || [],
        is_featured: existing.is_featured,
        sort_order: existing.sort_order ?? 0,
        is_published: existing.is_published,
        is_archived: existing.is_archived,
        meta_title: existing.meta_title || "",
        meta_description: existing.meta_description || "",
      });
      setLoaded(true);
    } else if (!isEdit) {
      const firstCategory = state.data.categories[0]?.id || "";
      const nextSort = state.data.services.reduce((max, item) => Math.max(max, item.sort_order ?? 0), -1) + 1;
      setForm({ ...EMPTY, category_id: firstCategory, sort_order: nextSort });
      setLoaded(true);
    }
  }, [state.data, existing, isEdit, loaded]);

  const set = <K extends keyof ServiceForm>(key: K, value: ServiceForm[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => {
      if (!current[key as string]) return current;
      const next = { ...current };
      delete next[key as string];
      return next;
    });
  };

  const toggleId = (key: "technology_ids" | "related_project_category_ids", value: string) => {
    setForm((current) => {
      const list = current[key];
      return { ...current, [key]: list.includes(value) ? list.filter((x) => x !== value) : [...list, value] };
    });
    setErrors((current) => {
      if (!current[key]) return current;
      const next = { ...current };
      delete next[key];
      return next;
    });
  };

  const updateFaq = (index: number, patch: Partial<Faq>) => {
    setForm((current) => ({
      ...current,
      faqs: current.faqs.map((faq, i) => (i === index ? { ...faq, ...patch } : faq)),
    }));
  };

  const cleanList = (items: string[]) => items.map((s) => s.trim()).filter(Boolean);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    const payload = {
      ...form,
      name: form.name.trim(),
      tagline: form.tagline.trim(),
      short_description: form.short_description.trim(),
      intro: form.intro.trim(),
      what_is: form.what_is.trim(),
      what_we_can_build: cleanList(form.what_we_can_build),
      problems: cleanList(form.problems),
      capabilities: cleanList(form.capabilities),
      deliverables: cleanList(form.deliverables),
      faqs: form.faqs
        .map((faq) => ({ question: faq.question.trim(), answer: faq.answer.trim() }))
        .filter((faq) => faq.question && faq.answer),
      sort_order: Number.isFinite(Number(form.sort_order)) ? Number(form.sort_order) : 0,
      meta_title: form.meta_title.trim(),
      meta_description: form.meta_description.trim(),
    };
    try {
      if (isEdit && id) {
        const res = await adminApi.patch<{ service: Service }>(`/services/${id}`, payload);
        toast.success(`Service “${res.service.name}” updated.`);
        state.reload();
      } else {
        const res = await adminApi.post<{ service: Service }>("/services", payload);
        toast.success(`Service “${res.service.name}” created.`);
        navigate(`/admin/services/${res.service.id}/edit`, { replace: true });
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
      toast.error("Service could not be saved.");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async () => {
    if (!id) return;
    setDeleting(true);
    try {
      await adminApi.delete(`/services/${id}`);
      toast.success("Service deleted.");
      navigate("/admin/services");
    } catch (err) {
      toast.error(errorMessage(err));
      setDeleteOpen(false);
    } finally {
      setDeleting(false);
    }
  };

  if (state.loading && !state.data) return <AdminLoading label="Loading service editor…" />;
  if (state.error && !state.data) return <AdminError error={state.error} onRetry={state.reload} />;
  if (isEdit && state.data && !existing) {
    return (
      <>
        <AdminPageHead title="Service not found" description="This service may have been deleted." />
        <Link to="/admin/services" className="btn btn-secondary btn-sm" style={{ width: "fit-content" }}>
          <ArrowLeft size={15} aria-hidden="true" /> Back to services
        </Link>
      </>
    );
  }
  if (!state.data || !loaded) return <AdminLoading label="Preparing editor…" />;

  const { categories, technologies, projectCategories } = state.data;

  return (
    <>
      <AdminPageHead
        title={isEdit ? `Edit: ${form.name || "Service"}` : "New Service"}
        description={
          isEdit
            ? "Update this service's content, relationships and publishing status. Slug changes affect the public URL."
            : "Create a service and assign it to a category. A slug is generated from the name unless you provide one."
        }
        actions={
          <>
            <Link to="/admin/services" className="btn btn-secondary btn-sm">
              <ArrowLeft size={15} aria-hidden="true" /> All services
            </Link>
            {isEdit && (
              <button type="button" className="btn btn-danger btn-sm" onClick={() => setDeleteOpen(true)}>
                <Trash2 size={15} aria-hidden="true" /> Delete
              </button>
            )}
          </>
        }
      />

      {categories.length === 0 && (
        <FormAlert kind="error">
          You need at least one service category before creating a service.{" "}
          <Link to="/admin/services" className="link-inline">Create a category on the Services page</Link>.
        </FormAlert>
      )}

      <form className="panel" onSubmit={onSubmit} noValidate>
        <div className="panel-head">
          <div>
            <h2>Service details</h2>
            <p>Fields marked with * are required to save the service.</p>
          </div>
          <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving || categories.length === 0}>
            {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} {isEdit ? "Save changes" : "Create service"}
          </button>
        </div>
        <div className="panel-body form-stack">
          {formError && <FormAlert kind="error">{formError}</FormAlert>}

          <div>
            <div className="form-section-title">Basics</div>
            <div className="form-grid-admin two">
              <div className="field">
                <label htmlFor="svc-name">Service name *</label>
                <input id="svc-name" className="input" value={form.name} onChange={(e) => set("name", e.target.value)} aria-invalid={Boolean(errors.name) || undefined} />
                <FieldError message={errors.name} />
              </div>
              <div className="field">
                <label htmlFor="svc-category">Category *</label>
                <select id="svc-category" className="select" value={form.category_id} onChange={(e) => set("category_id", e.target.value)} aria-invalid={Boolean(errors.category_id) || undefined}>
                  <option value="">Select a category…</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>
                <FieldError message={errors.category_id} />
              </div>
              <div className="field">
                <label htmlFor="svc-slug">URL slug</label>
                <input id="svc-slug" className="input" value={form.slug} placeholder="Generated from the name if left blank" onChange={(e) => set("slug", e.target.value)} />
                <span className="hint">Public URL: /services/{form.slug || "your-service"}</span>
                <FieldError message={errors.slug} />
              </div>
              <div className="field">
                <label htmlFor="svc-tagline">Tagline</label>
                <input id="svc-tagline" className="input" value={form.tagline} onChange={(e) => set("tagline", e.target.value)} />
                <FieldError message={errors.tagline} />
              </div>
              <div className="field span-2">
                <label htmlFor="svc-short">Short description *</label>
                <textarea id="svc-short" className="textarea" style={{ minHeight: 80 }} value={form.short_description} onChange={(e) => set("short_description", e.target.value)} aria-invalid={Boolean(errors.short_description) || undefined} />
                <span className="hint">At least 15 characters. Used on category cards and in search results.</span>
                <FieldError message={errors.short_description} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Content</div>
            <div className="form-stack">
              <div className="field">
                <label htmlFor="svc-intro">Professional introduction *</label>
                <textarea id="svc-intro" className="textarea" rows={5} value={form.intro} onChange={(e) => set("intro", e.target.value)} aria-invalid={Boolean(errors.intro) || undefined} />
                <span className="hint">At least 20 characters. Separate paragraphs with a blank line.</span>
                <FieldError message={errors.intro} />
              </div>
              <div className="field">
                <label htmlFor="svc-what-is">What it is</label>
                <textarea id="svc-what-is" className="textarea" rows={5} value={form.what_is} onChange={(e) => set("what_is", e.target.value)} />
                <FieldError message={errors.what_is} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">What We Can Build</div>
            <ListEditor items={form.what_we_can_build} onChange={(items) => set("what_we_can_build", items)} placeholder="e.g. Responsive business website with CMS" addLabel="Add item" error={errors.what_we_can_build} />
          </div>

          <div>
            <div className="form-section-title">Problems It Solves</div>
            <ListEditor items={form.problems} onChange={(items) => set("problems", items)} placeholder="Describe a problem this service addresses…" addLabel="Add problem" error={errors.problems} />
          </div>

          <div>
            <div className="form-section-title">Capabilities</div>
            <ListEditor items={form.capabilities} onChange={(items) => set("capabilities", items)} placeholder="Add a capability…" addLabel="Add capability" error={errors.capabilities} />
          </div>

          <div>
            <div className="form-section-title">Deliverables</div>
            <ListEditor items={form.deliverables} onChange={(items) => set("deliverables", items)} placeholder="Add a deliverable…" addLabel="Add deliverable" error={errors.deliverables} />
          </div>

          <div>
            <div className="form-section-title">Frequently Asked Questions</div>
            <div className="card-list-editor">
              {form.faqs.map((faq, index) => (
                <div className="card-list-item" key={index}>
                  <div className="cli-head">
                    <span>Question {String(index + 1).padStart(2, "0")}</span>
                    <div className="cli-tools">
                      <button type="button" className="btn-icon danger" onClick={() => set("faqs", form.faqs.filter((_, i) => i !== index))} aria-label={`Remove question ${index + 1}`}>
                        <X size={14} />
                      </button>
                    </div>
                  </div>
                  <input className="input" placeholder="Question" value={faq.question} onChange={(e) => updateFaq(index, { question: e.target.value })} aria-label={`FAQ ${index + 1} question`} />
                  <textarea className="textarea" style={{ minHeight: 80 }} placeholder="Answer" value={faq.answer} onChange={(e) => updateFaq(index, { answer: e.target.value })} aria-label={`FAQ ${index + 1} answer`} />
                </div>
              ))}
              <button type="button" className="btn btn-secondary btn-sm" style={{ width: "fit-content" }} onClick={() => set("faqs", [...form.faqs, { question: "", answer: "" }])}>
                <Plus size={15} aria-hidden="true" /> Add question
              </button>
              <FieldError message={errors.faqs} />
            </div>
          </div>

          <div>
            <div className="form-section-title">Appearance & Media</div>
            <div className="form-grid-admin three">
              <div className="field">
                <label htmlFor="svc-icon">Icon</label>
                <select id="svc-icon" className="select" value={form.icon} onChange={(e) => set("icon", e.target.value)}>
                  {ICON_NAMES.map((name) => (
                    <option key={name} value={name}>{name}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="svc-accent-note">Accent colour</label>
                <div className="input" style={{ display: "flex", alignItems: "center", color: "var(--muted)", fontSize: "0.84rem" }}>
                  Inherited from the selected service category
                </div>
              </div>
              <div className="field">
                <label htmlFor="svc-sort">Sort order</label>
                <input id="svc-sort" className="input" type="number" min={0} value={form.sort_order} onChange={(e) => set("sort_order", Number(e.target.value))} />
                <FieldError message={errors.sort_order} />
              </div>
              <div className="field span-2">
                <label htmlFor="svc-image">Image URL</label>
                <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                  <input id="svc-image" className="input" style={{ flex: "1 1 200px" }} value={form.image_url} placeholder="https://… or /uploads/…" onChange={(e) => set("image_url", e.target.value)} aria-invalid={Boolean(errors.image_url) || undefined} />
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setPickerOpen(true)}>
                    <ImageIcon size={15} aria-hidden="true" /> Choose media
                  </button>
                  {form.image_url && (
                    <button type="button" className="btn-icon" onClick={() => set("image_url", "")} aria-label="Remove image">
                      <X size={15} />
                    </button>
                  )}
                </div>
                {form.image_url && (
                  <img src={form.image_url} alt="" style={{ marginTop: "0.4rem", maxHeight: 110, maxWidth: 240, objectFit: "cover", borderRadius: 10, border: "1px solid var(--line)" }} />
                )}
                <FieldError message={errors.image_url} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Relationships</div>
            <div className="form-stack">
              <div>
                <div className="field-label" style={{ marginBottom: "0.4rem" }}>Related portfolio categories</div>
                {projectCategories.length === 0 ? (
                  <p className="muted" style={{ fontSize: "0.85rem" }}>No portfolio categories exist yet.</p>
                ) : (
                  <div className="checkbox-card-grid">
                    {projectCategories.map((category) => {
                      const checked = form.related_project_category_ids.includes(category.id);
                      return (
                        <label key={category.id} className={`checkbox-card${checked ? " checked" : ""}`}>
                          <input type="checkbox" checked={checked} onChange={() => toggleId("related_project_category_ids", category.id)} />
                          <span>
                            {category.name}
                            <small>Used to show related projects on this service page</small>
                          </span>
                        </label>
                      );
                    })}
                  </div>
                )}
                <FieldError message={errors.related_project_category_ids} />
              </div>
              <div>
                <div className="field-label" style={{ marginBottom: "0.4rem" }}>Technologies used</div>
                {technologies.length === 0 ? (
                  <p className="muted" style={{ fontSize: "0.85rem" }}>
                    No technologies exist yet. Add them in the Technologies section to assign them here.
                  </p>
                ) : (
                  <div className="checkbox-card-grid">
                    {technologies.map((tech) => {
                      const checked = form.technology_ids.includes(tech.id);
                      return (
                        <label key={tech.id} className={`checkbox-card${checked ? " checked" : ""}`}>
                          <input type="checkbox" checked={checked} onChange={() => toggleId("technology_ids", tech.id)} />
                          <span>
                            {tech.name}
                            <small>{tech.category || "Technology"}{tech.is_public ? "" : " · hidden publicly"}</small>
                          </span>
                        </label>
                      );
                    })}
                  </div>
                )}
                <FieldError message={errors.technology_ids} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Publishing</div>
            <div className="form-grid-admin two">
              <div className="toggle-row">
                <div className="tr-text">
                  <strong>Published</strong>
                  <span>Visible on the public services pages when its category is also published.</span>
                </div>
                <button type="button" role="switch" aria-checked={form.is_published} aria-label="Published" className="switch" onClick={() => set("is_published", !form.is_published)} />
              </div>
              <div className="toggle-row">
                <div className="tr-text">
                  <strong>Featured service</strong>
                  <span>Mark this service as a highlight where featured services are shown.</span>
                </div>
                <button type="button" role="switch" aria-checked={form.is_featured} aria-label="Featured service" className="switch" onClick={() => set("is_featured", !form.is_featured)} />
              </div>
              <div className="toggle-row">
                <div className="tr-text">
                  <strong>Archived</strong>
                  <span>Hides the service from public pages and admin pickers without deleting it.</span>
                </div>
                <button type="button" role="switch" aria-checked={form.is_archived} aria-label="Archived" className="switch" onClick={() => set("is_archived", !form.is_archived)} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Search metadata</div>
            <div className="form-grid-admin two">
              <div className="field span-2">
                <label htmlFor="svc-meta-title">Meta title</label>
                <input id="svc-meta-title" className="input" value={form.meta_title} onChange={(e) => set("meta_title", e.target.value)} placeholder="Optional. Defaults to the service name." />
                <FieldError message={errors.meta_title} />
              </div>
              <div className="field span-2">
                <label htmlFor="svc-meta-desc">Meta description</label>
                <textarea id="svc-meta-desc" className="textarea" style={{ minHeight: 80 }} value={form.meta_description} onChange={(e) => set("meta_description", e.target.value)} placeholder="Optional. Defaults to the short description." />
                <FieldError message={errors.meta_description} />
              </div>
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.6rem", borderTop: "1px solid var(--line)", paddingTop: "1rem", flexWrap: "wrap" }}>
            <Link to="/admin/services" className="btn btn-secondary">Cancel</Link>
            <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving || categories.length === 0}>
              {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} {isEdit ? "Save changes" : "Create service"}
            </button>
          </div>
        </div>
      </form>

      <MediaPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        mediaType="image"
        title="Choose service image"
        onSelect={(selected) => {
          if (selected[0]) set("image_url", selected[0].url);
        }}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete service?"
        message="This permanently removes the service and removes it from any packages that include it. A revision is kept in history. If you only want to hide it, turn off Published instead."
        confirmLabel={deleting ? "Deleting…" : "Delete service"}
        danger
        busy={deleting}
        onConfirm={() => void onDelete()}
        onClose={() => setDeleteOpen(false)}
      />
    </>
  );
}

export const SERVICE_EDITOR_UNUSED = { ACCENTS };
