import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Save } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { MediaAsset, ProjectCategory, ProjectDetail, ProjectState, ProjectStatus, Technology } from "../../lib/types";
import { AdminPageHead, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";
import { MediaPicker } from "../../components/admin/MediaPicker";

interface FeatureInput { title: string; description: string }
interface GalleryInput { media_id: string; caption: string; alt_text: string }
interface LinkInput { label: string; url: string; link_type: "live" | "source" | "demo" | "other"; is_approved: boolean }

interface ProjectForm {
  title: string;
  slug: string;
  category_id: string;
  status: ProjectStatus;
  is_featured: boolean;
  short_description: string;
  overview: string;
  objectives: string[];
  challenge: string;
  solution: string;
  outcome: string;
  development_notes: string;
  features: FeatureInput[];
  cover_media_id: string;
  gallery: GalleryInput[];
  technology_ids: string[];
  links: LinkInput[];
  working_hours: number | null;
  hours_type: "recorded" | "estimated";
  calendar_days: number | null;
  start_date: string;
  completion_date: string;
  publication_state: ProjectState;
}

const EMPTY: ProjectForm = {
  title: "",
  slug: "",
  category_id: "",
  status: "completed",
  is_featured: false,
  short_description: "",
  overview: "",
  objectives: [],
  challenge: "",
  solution: "",
  outcome: "",
  development_notes: "",
  features: [],
  cover_media_id: "",
  gallery: [],
  technology_ids: [],
  links: [],
  working_hours: null,
  hours_type: "recorded",
  calendar_days: null,
  start_date: "",
  completion_date: "",
  publication_state: "draft",
};

const TABS = ["Basics", "Story", "Features", "Media", "Technologies", "Links", "Timeline & Publish"];

export function ProjectEditorPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const toast = useToast();
  const [tab, setTab] = useState(0);
  const [form, setForm] = useState<ProjectForm>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [galleryPickerOpen, setGalleryPickerOpen] = useState(false);

  const loadLookups = useAsync(async (signal) => {
    const [categories, media, technologies] = await Promise.all([
      adminApi.get<{ categories: ProjectCategory[] }>("/project-categories", signal),
      adminApi.get<{ media: MediaAsset[] }>("/media", signal),
      adminApi.get<{ technologies: Technology[] }>("/technologies", signal),
    ]);
    return { categories: categories.categories, media: media.media, technologies: technologies.technologies };
  }, [id]);

  const projectState = useAsync<{ project?: ProjectDetail }>((s) => (id ? adminApi.get<{ project: ProjectDetail }>(`/projects/${id}`, s) : Promise.resolve({})), [id]);
  const existing = projectState.data?.project;

  useEffect(() => {
    if (!loadLookups.data || loaded) return;
    if (isEdit && existing) {
      setForm({
        title: existing.title,
        slug: existing.slug,
        category_id: existing.category_id || "",
        status: existing.status,
        is_featured: existing.is_featured,
        short_description: existing.short_description || "",
        overview: existing.overview || "",
        objectives: existing.objectives || [],
        challenge: existing.challenge || "",
        solution: existing.solution || "",
        outcome: existing.outcome || "",
        development_notes: existing.development_notes || "",
        features: (existing.features || []).map((feature) => ({ title: feature.title, description: feature.description || "" })),
        cover_media_id: existing.cover?.id || "",
        gallery: (existing.gallery || []).map((item) => ({ media_id: item.media_id, caption: item.caption || "", alt_text: item.alt_text || "" })),
        technology_ids: existing.technology_ids || [],
        links: (existing.links || []).map((link) => ({ label: link.label, url: link.url, link_type: link.link_type, is_approved: link.is_approved })),
        working_hours: existing.working_hours,
        hours_type: existing.hours_type || "recorded",
        calendar_days: existing.calendar_days,
        start_date: existing.start_date || "",
        completion_date: existing.completion_date || "",
        publication_state: existing.publication_state,
      });
    } else if (!isEdit) {
      setForm({ ...EMPTY, category_id: loadLookups.data?.categories[0]?.id || "" });
    }
    setLoaded(true);
  }, [loadLookups.data, existing, isEdit, loaded]);

  const set = <K extends keyof ProjectForm>(key: K, value: ProjectForm[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => {
      if (!current[key as string]) return current;
      const next = { ...current };
      delete next[key as string];
      return next;
    });
  };

  const updateFeature = (index: number, patch: Partial<FeatureInput>) => {
    setForm((current) => ({ ...current, features: current.features.map((feature, i) => (i === index ? { ...feature, ...patch } : feature)) }));
  };

  const updateGalleryItem = (index: number, patch: Partial<GalleryInput>) => {
    setForm((current) => ({ ...current, gallery: current.gallery.map((item, i) => (i === index ? { ...item, ...patch } : item)) }));
  };

  const updateLink = (index: number, patch: Partial<LinkInput>) => {
    setForm((current) => ({ ...current, links: current.links.map((link, i) => (i === index ? { ...link, ...patch } : link)) }));
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    const payload = {
      ...form,
      title: form.title.trim(),
      slug: form.slug.trim() || form.title.trim(),
      short_description: form.short_description.trim(),
      overview: form.overview.trim(),
      objectives: form.objectives.map((item) => item.trim()).filter(Boolean),
      challenge: form.challenge.trim(),
      solution: form.solution.trim(),
      outcome: form.outcome.trim(),
      development_notes: form.development_notes.trim(),
      features: form.features.map((feature) => ({ title: feature.title.trim(), description: feature.description.trim() })).filter((feature) => feature.title),
      gallery: form.gallery.map((item) => ({ media_id: item.media_id, caption: item.caption.trim(), alt_text: item.alt_text.trim() })).filter((item) => item.media_id),
      technology_ids: form.technology_ids,
      links: form.links.map((link) => ({ ...link, label: link.label.trim(), url: link.url.trim() })).filter((link) => link.label && link.url),
      working_hours: form.working_hours === null ? null : Number(form.working_hours),
      calendar_days: form.calendar_days === null ? null : Number(form.calendar_days),
      start_date: form.start_date || null,
      completion_date: form.completion_date || null,
    };
    try {
      if (isEdit && id) {
        await adminApi.patch(`/projects/${id}`, payload);
        toast.success("Project updated.");
      } else {
        await adminApi.post("/projects", payload);
        toast.success("Project created.");
      }
      navigate("/admin/projects");
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setErrors(map);
        setFormError(err.message);
      } else setFormError(errorMessage(err));
      toast.error("Project could not be saved.");
    } finally {
      setSaving(false);
    }
  };

  if (!loadLookups.data || !loaded) return <AdminLoading label="Preparing project editor…" />;

  return (
    <>
      <AdminPageHead
        title={isEdit ? `Edit: ${form.title || "Project"}` : "New Project"}
        description="Edit the project in seven steps. Saving sends the complete project content."
        actions={<><button type="button" className="btn btn-secondary btn-sm" onClick={() => navigate("/admin/projects")}><ArrowLeft size={15} aria-hidden="true" /> Back</button><button type="submit" form="project-form" className={`btn btn-primary btn-sm${saving ? " is-busy" : ""}`}>{saving ? <span className="spinner" /> : <Save size={15} aria-hidden="true" />} Save project</button></>}
      />
      <form id="project-form" className="panel" onSubmit={onSubmit} noValidate>
        <div className="panel-head"><div><h2>Project editor</h2><p>Step {tab + 1} of {TABS.length}: {TABS[tab]}</p></div></div>
        <div className="panel-body form-stack">
          <div className="tabs" role="tablist" aria-label="Project editor steps">
            {TABS.map((label, index) => (<button key={label} type="button" role="tab" aria-selected={tab === index} className={`tab${tab === index ? " active" : ""}`} onClick={() => setTab(index)}>{label}</button>))}
          </div>
          {formError && <FormAlert kind="error">{formError}</FormAlert>}
          {tab === 0 && (
            <div className="form-grid-admin two">
              <div className="field"><label>Project name *</label><input className="input" value={form.title} onChange={(e) => set("title", e.target.value)} aria-invalid={Boolean(errors.title) || undefined} /><FieldError message={errors.title} /></div>
              <div className="field"><label>URL slug</label><input className="input" value={form.slug} onChange={(e) => set("slug", e.target.value)} /><FieldError message={errors.slug} /></div>
              <div className="field"><label>Category *</label><select className="select" value={form.category_id} onChange={(e) => set("category_id", e.target.value)} aria-invalid={Boolean(errors.category_id) || undefined}><option value="">Select…</option>{loadLookups.data.categories.map((category) => (<option key={category.id} value={category.id}>{category.name}</option>))}</select><FieldError message={errors.category_id} /></div>
              <div className="form-grid-admin two"><div className="field"><label>Status</label><select className="select" value={form.status} onChange={(e) => set("status", e.target.value as ProjectStatus)}>{["completed","live","demo","personal","experimental","in_progress"].map((status) => (<option key={status} value={status}>{status}</option>))}</select></div><div className="field"><label>Publication state</label><select className="select" value={form.publication_state} onChange={(e) => set("publication_state", e.target.value as ProjectState)}>{["draft","published","unpublished","archived"].map((state) => (<option key={state} value={state}>{state}</option>))}</select></div></div>
              <div className="field span-2"><label>Short description *</label><textarea className="textarea" value={form.short_description} onChange={(e) => set("short_description", e.target.value)} aria-invalid={Boolean(errors.short_description) || undefined} /><FieldError message={errors.short_description} /></div>
              <div className="toggle-row span-2"><div className="tr-text"><strong>Featured</strong></div><button type="button" role="switch" aria-checked={form.is_featured} className="switch" onClick={() => set("is_featured", !form.is_featured)} /></div>
            </div>
          )}
          {tab === 1 && (
            <div className="form-stack">
              <div className="field"><label>Overview *</label><textarea className="textarea" rows={5} value={form.overview} onChange={(e) => set("overview", e.target.value)} aria-invalid={Boolean(errors.overview) || undefined} /><FieldError message={errors.overview} /></div>
              <div className="field"><label>Challenge *</label><textarea className="textarea" rows={4} value={form.challenge} onChange={(e) => set("challenge", e.target.value)} aria-invalid={Boolean(errors.challenge) || undefined} /><FieldError message={errors.challenge} /></div>
              <div className="field"><label>Solution *</label><textarea className="textarea" rows={5} value={form.solution} onChange={(e) => set("solution", e.target.value)} aria-invalid={Boolean(errors.solution) || undefined} /><FieldError message={errors.solution} /></div>
              <div className="field"><label>Outcome *</label><textarea className="textarea" rows={4} value={form.outcome} onChange={(e) => set("outcome", e.target.value)} aria-invalid={Boolean(errors.outcome) || undefined} /><FieldError message={errors.outcome} /></div>
              <ListField label="Objectives" items={form.objectives} onChange={(items) => set("objectives", items)} placeholder="Add an objective" />
              <ListField label="Development notes" items={form.development_notes ? [form.development_notes] : []} onChange={(items) => set("development_notes", items[0] || "")} placeholder="Add development notes" textarea />
            </div>
          )}
          {tab === 2 && (
            <div className="form-stack">
              {form.features.map((feature, index) => (<div key={index} className="card-list-item"><div className="cli-head"><span>Feature {index + 1}</span><button type="button" className="btn-icon danger" onClick={() => setForm((current) => ({ ...current, features: current.features.filter((_, i) => i !== index) }))} aria-label={`Remove feature ${index + 1}`}><span aria-hidden="true">✕</span></button></div><input className="input" placeholder="Title" value={feature.title} onChange={(e) => updateFeature(index, { title: e.target.value })} /><textarea className="textarea" rows={3} placeholder="Description" value={feature.description} onChange={(e) => updateFeature(index, { description: e.target.value })} /></div>))}
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setForm((current) => ({ ...current, features: [...current.features, { title: "", description: "" }] }))}>Add feature</button>
            </div>
          )}
          {tab === 3 && (
            <div className="form-stack">
              <div className="field"><label>Cover media</label><input className="input" value={form.cover_media_id} placeholder="Media id" onChange={(e) => set("cover_media_id", e.target.value)} /><button type="button" className="btn btn-secondary btn-sm" onClick={() => setPickerOpen(true)}>Choose cover</button></div>
              <div className="field"><label>Gallery media (add from library)</label><button type="button" className="btn btn-secondary btn-sm" onClick={() => setGalleryPickerOpen(true)}>Choose gallery items</button></div>
              {form.gallery.map((item, index) => (<div key={index} className="card-list-item"><div className="cli-head"><span>Gallery {index + 1}</span><button type="button" className="btn-icon danger" onClick={() => setForm((current) => ({ ...current, gallery: current.gallery.filter((_, i) => i !== index) }))} aria-label={`Remove gallery ${index + 1}`}><span aria-hidden="true">✕</span></button></div><input className="input" value={item.media_id} placeholder="Media id" onChange={(e) => updateGalleryItem(index, { media_id: e.target.value })} /><input className="input" placeholder="Caption" value={item.caption} onChange={(e) => updateGalleryItem(index, { caption: e.target.value })} /><input className="input" placeholder="Alt text" value={item.alt_text} onChange={(e) => updateGalleryItem(index, { alt_text: e.target.value })} /></div>))}
            </div>
          )}
          {tab === 4 && (
            <div className="form-stack">
              <div className="field-label">Technologies</div>
              {loadLookups.data.technologies.map((tech) => (<label key={tech.id} className={`checkbox-card${form.technology_ids.includes(tech.id) ? " checked" : ""}`}><input type="checkbox" checked={form.technology_ids.includes(tech.id)} onChange={() => setForm((current) => ({ ...current, technology_ids: current.technology_ids.includes(tech.id) ? current.technology_ids.filter((x) => x !== tech.id) : [...current.technology_ids, tech.id] }))} /> <span>{tech.name}</span></label>))}
            </div>
          )}
          {tab === 5 && (
            <div className="form-stack">
              {form.links.map((link, index) => (<div key={index} className="card-list-item"><div className="cli-head"><span>Link {index + 1}</span><button type="button" className="btn-icon danger" onClick={() => setForm((current) => ({ ...current, links: current.links.filter((_, i) => i !== index) }))} aria-label={`Remove link ${index + 1}`}><span aria-hidden="true">✕</span></button></div><input className="input" placeholder="Label" value={link.label} onChange={(e) => updateLink(index, { label: e.target.value })} /><input className="input" placeholder="URL" value={link.url} onChange={(e) => updateLink(index, { url: e.target.value })} /><select className="select" value={link.link_type} onChange={(e) => updateLink(index, { link_type: e.target.value as LinkInput["link_type"] })}><option value="live">live</option><option value="source">source</option><option value="demo">demo</option><option value="other">other</option></select><label className="checkbox-inline"><input type="checkbox" checked={link.is_approved} onChange={(e) => updateLink(index, { is_approved: e.target.checked })} /> Approved</label></div>))}
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setForm((current) => ({ ...current, links: [...current.links, { label: "", url: "", link_type: "other", is_approved: true }] }))}>Add link</button>
            </div>
          )}
          {tab === 6 && (
            <div className="form-grid-admin two">
              <div className="field"><label>Working hours</label><input className="input" type="number" min="0" value={form.working_hours ?? ""} onChange={(e) => set("working_hours", e.target.value === "" ? null : Number(e.target.value))} /></div>
              <div className="field"><label>Hours type</label><select className="select" value={form.hours_type} onChange={(e) => set("hours_type", e.target.value as "recorded" | "estimated")}><option value="recorded">recorded</option><option value="estimated">estimated</option></select></div>
              <div className="field"><label>Calendar days</label><input className="input" type="number" min="0" value={form.calendar_days ?? ""} onChange={(e) => set("calendar_days", e.target.value === "" ? null : Number(e.target.value))} /></div>
              <div className="field"><label>Start date</label><input className="input" type="date" value={form.start_date} onChange={(e) => set("start_date", e.target.value)} /></div>
              <div className="field"><label>Completion date</label><input className="input" type="date" value={form.completion_date} onChange={(e) => set("completion_date", e.target.value)} /></div>
            </div>
          )}
        </div>
      </form>
      <MediaPicker open={pickerOpen} onClose={() => setPickerOpen(false)} title="Choose cover media" onSelect={(selected) => { if (selected[0]) set("cover_media_id", selected[0].id); }} />
      <MediaPicker open={galleryPickerOpen} onClose={() => setGalleryPickerOpen(false)} multiple title="Choose gallery media" onSelect={(selected) => { setForm((current) => ({ ...current, gallery: [...current.gallery, ...selected.map((item) => ({ media_id: item.id, caption: "", alt_text: "" }))] })); }} />
    </>
  );
}

function ListField({ label, items, onChange, placeholder, textarea = false }: { label: string; items: string[]; onChange: (items: string[]) => void; placeholder: string; textarea?: boolean }) {
  return (
    <div className="form-stack">
      <div className="field-label">{label}</div>
      {items.map((item, index) => (<div key={index} className="card-list-item"><div className="cli-head"><span>{index + 1}</span><button type="button" className="btn-icon danger" onClick={() => onChange(items.filter((_, i) => i !== index))} aria-label={`Remove ${label} ${index + 1}`}><span aria-hidden="true">✕</span></button></div>{textarea ? <textarea className="textarea" rows={3} value={item} onChange={(e) => { const next = [...items]; next[index] = e.target.value; onChange(next); }} /> : <input className="input" value={item} onChange={(e) => { const next = [...items]; next[index] = e.target.value; onChange(next); }} />}</div>))}
      <input className="input" placeholder={placeholder} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); const value = (event.target as HTMLInputElement).value.trim(); if (value && !items.includes(value)) onChange([...items, value]); } }} />
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => onChange([...items, ""])}>Add</button>
    </div>
  );
}
