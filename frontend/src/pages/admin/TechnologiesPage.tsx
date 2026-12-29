import { useState, type FormEvent } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Technology } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

interface Draft {
  id: string | null;
  name: string;
  slug: string;
  category: string;
  icon: string;
  color: string;
  description: string;
  website_url: string;
  is_public: boolean;
  sort_order: number;
}

const EMPTY: Draft = { id: null, name: "", slug: "", category: "", icon: "", color: "", description: "", website_url: "", is_public: true, sort_order: 0 };

export function TechnologiesPage() {
  const toast = useToast();
  const state = useAsync<{ technologies: Technology[] }>((s) => adminApi.get("/technologies", s), []);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Technology | null>(null);
  const items = state.data?.technologies || [];

  const openNew = () => { setForm(EMPTY); setErrors({}); setModalError(""); setModal(true); };
  const openEdit = (tech: Technology) => { setForm({ id: tech.id, name: tech.name, slug: tech.slug, category: tech.category || "", icon: tech.icon || "", color: tech.color || "", description: tech.description || "", website_url: tech.website_url || "", is_public: tech.is_public, sort_order: tech.sort_order }); setErrors({}); setModalError(""); setModal(true); };
  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form };
      if (form.id) await adminApi.patch(`/technologies/${form.id}`, payload);
      else await adminApi.post("/technologies", payload);
      toast.success(form.id ? "Technology updated." : "Technology added.");
      setModal(false);
      state.reload();
    } catch (err) {
      if (err instanceof ApiError) { const map: Record<string,string> = {}; for (const item of err.errors) map[item.field] = item.message; setErrors(map); setModalError(err.message); } else setModalError(errorMessage(err));
    }
  };
  const remove = async () => {
    if (!deleteTarget) return;
    try { await adminApi.delete(`/technologies/${deleteTarget.id}`); toast.success("Technology deleted."); setDeleteTarget(null); state.reload(); }
    catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); }
  };
  return (
    <>
      <AdminPageHead title="Technologies" description="Reusable technology tags assigned to services and projects." actions={<button className="btn btn-primary btn-sm" onClick={openNew}><Plus size={15} aria-hidden="true" /> New technology</button>} />
      <section className="panel">
        <div className="panel-head"><div><h2>Technologies</h2><p>{items.length} technology/technologies.</p></div></div>
        <div className="panel-body flush">
          {state.loading && !state.data ? <div className="panel-pad"><AdminLoading /></div> : state.error ? <div className="panel-pad"><AdminError error={state.error} onRetry={state.reload} /></div> : items.length === 0 ? <EmptyState icon={<Plus size={28} />} title="No technologies yet" description="Create a technology to assign to services or projects." /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Name</th><th>Category</th><th>Public</th><th>Uses</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{items.map((tech) => (<tr key={tech.id}><td className="cell-title">{tech.name}</td><td>{tech.category || "—"}</td><td>{tech.is_public ? "Yes" : "No"}</td><td>{tech.project_count ?? 0} projects · {tech.service_count ?? 0} services</td><td><div className="cell-actions"><button className="btn-icon" onClick={() => openEdit(tech)} aria-label={`Edit ${tech.name}`} title="Edit"><Pencil size={15} /></button><button className="btn-icon danger" onClick={() => setDeleteTarget(tech)} aria-label={`Delete ${tech.name}`} title="Delete"><Trash2 size={15} /></button></div></td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
      <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit technology" : "New technology"} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="tech-form" className="btn btn-primary btn-sm">Save</button></>}>
        <form id="tech-form" className="form-stack" onSubmit={save} noValidate>{modalError && <FormAlert kind="error">{modalError}</FormAlert>}<div className="form-grid-admin two"><div className="field"><label>Name *</label><input className="input" value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} aria-invalid={Boolean(errors.name) || undefined} /><FieldError message={errors.name} /></div><div className="field"><label>Category</label><input className="input" value={form.category} onChange={(e) => setForm({...form, category: e.target.value})} /></div></div><div className="form-grid-admin two"><div className="field"><label>Slug</label><input className="input" value={form.slug} onChange={(e) => setForm({...form, slug: e.target.value})} /><FieldError message={errors.slug} /></div><div className="field"><label>Icon</label><input className="input" value={form.icon} onChange={(e) => setForm({...form, icon: e.target.value})} /></div></div><div className="field"><label>Color</label><input className="input" value={form.color} onChange={(e) => setForm({...form, color: e.target.value})} /></div><div className="field"><label>Website URL</label><input className="input" value={form.website_url} onChange={(e) => setForm({...form, website_url: e.target.value})} /></div><div className="field"><label>Description</label><textarea className="textarea" value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} /></div><div className="toggle-row"><div className="tr-text"><strong>Public</strong></div><button type="button" role="switch" aria-checked={form.is_public} className="switch" onClick={() => setForm({...form, is_public: !form.is_public})} /></div></form>
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete technology?" message={deleteTarget ? "This technology is used by services or projects and may not be deleted." : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
