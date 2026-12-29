import { useState, type FormEvent } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { adminApi, ApiError, errorMessage, qs } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { ProjectSummary, Testimonial } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

interface Draft {
  id: string | null;
  client_name: string;
  client_role: string;
  company: string;
  quote: string;
  project_id: string;
  avatar_url: string;
  is_approved: boolean;
  is_published: boolean;
  is_archived: boolean;
  sort_order: number;
}

const EMPTY: Draft = { id: null, client_name: "", client_role: "", company: "", quote: "", project_id: "", avatar_url: "", is_approved: false, is_published: false, is_archived: false, sort_order: 0 };

export function TestimonialsPage() {
  const toast = useToast();
  const projectsState = useAsync<{ projects: ProjectSummary[] }>((s) => adminApi.get("/projects" + qs({ page: 100, page_size: 100 })), []);
  const state = useAsync<{ testimonials: Testimonial[] }>((s) => adminApi.get("/testimonials", s), []);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Testimonial | null>(null);
  const items = state.data?.testimonials || [];
  const projects = projectsState.data?.projects || [];
  const openNew = () => { setForm({ ...EMPTY, project_id: projects[0]?.id || "" }); setErrors({}); setModalError(""); setModal(true); };
  const openEdit = (item: Testimonial) => { setForm({ id: item.id, client_name: item.client_name, client_role: item.client_role || "", company: item.company || "", quote: item.quote, project_id: item.project_id || "", avatar_url: item.avatar_url || "", is_approved: item.is_approved, is_published: item.is_published, is_archived: item.is_archived, sort_order: item.sort_order }); setErrors({}); setModalError(""); setModal(true); };
  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form };
      if (form.id) await adminApi.patch(`/testimonials/${form.id}`, payload);
      else await adminApi.post("/testimonials", payload);
      toast.success(form.id ? "Testimonial updated." : "Testimonial added.");
      setModal(false);
      state.reload();
    } catch (err) {
      if (err instanceof ApiError) { const map: Record<string,string> = {}; for (const item of err.errors) map[item.field] = item.message; setErrors(map); setModalError(err.message); } else setModalError(errorMessage(err));
    }
  };
  const remove = async () => {
    if (!deleteTarget) return;
    try { await adminApi.delete(`/testimonials/${deleteTarget.id}`); toast.success("Testimonial deleted."); setDeleteTarget(null); state.reload(); }
    catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); }
  };
  return (
    <>
      <AdminPageHead title="Testimonials" description="Manage client testimonials. A testimonial must be approved before it can be published." actions={<button className="btn btn-primary btn-sm" onClick={openNew}><Plus size={15} aria-hidden="true" /> New testimonial</button>} />
      <section className="panel">
        <div className="panel-head"><div><h2>Testimonials</h2><p>{items.length} testimonial/testimonials.</p></div></div>
        <div className="panel-body flush">
          {state.loading && !state.data ? <div className="panel-pad"><AdminLoading /></div> : state.error ? <div className="panel-pad"><AdminError error={state.error} onRetry={state.reload} /></div> : items.length === 0 ? <EmptyState icon={<Plus size={28} />} title="No testimonials yet" description="Add a real client quote once you have one." /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Client</th><th>Quote</th><th>Status</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{items.map((item) => (<tr key={item.id}><td className="cell-title">{item.client_name}</td><td style={{ maxWidth: 320 }}>{item.quote.slice(0, 60)}{item.quote.length > 60 ? "…" : ""}</td><td><span className={`badge ${item.is_archived ? "badge-rose" : item.is_published ? "badge-emerald" : item.is_approved ? "badge-amber" : "badge-slate"}`}>{item.is_archived ? "Archived" : item.is_published ? "Published" : item.is_approved ? "Approved" : "Pending"}</span></td><td><div className="cell-actions"><button className="btn-icon" onClick={() => openEdit(item)} aria-label={`Edit ${item.client_name}`} title="Edit"><Pencil size={15} /></button><button className="btn-icon danger" onClick={() => setDeleteTarget(item)} aria-label={`Delete ${item.client_name}`} title="Delete"><Trash2 size={15} /></button></div></td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
      <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit testimonial" : "New testimonial"} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="testimonial-form" className="btn btn-primary btn-sm">Save</button></>}>
        <form id="testimonial-form" className="form-stack" onSubmit={save} noValidate>{modalError && <FormAlert kind="error">{modalError}</FormAlert>}<div className="form-grid-admin two"><div className="field"><label>Client name *</label><input className="input" value={form.client_name} onChange={(e) => setForm({...form, client_name: e.target.value})} aria-invalid={Boolean(errors.client_name) || undefined} /><FieldError message={errors.client_name} /></div><div className="field"><label>Client role</label><input className="input" value={form.client_role} onChange={(e) => setForm({...form, client_role: e.target.value})} /></div></div><div className="form-grid-admin two"><div className="field"><label>Company</label><input className="input" value={form.company} onChange={(e) => setForm({...form, company: e.target.value})} /></div><div className="field"><label>Project</label><select className="select" value={form.project_id} onChange={(e) => setForm({...form, project_id: e.target.value})}><option value="">None</option>{projects.map((project) => (<option key={project.id} value={project.id}>{project.title}</option>))}</select></div></div><div className="field"><label>Quote *</label><textarea className="textarea" value={form.quote} onChange={(e) => setForm({...form, quote: e.target.value})} aria-invalid={Boolean(errors.quote) || undefined} /><FieldError message={errors.quote} /></div><div className="field"><label>Avatar URL</label><input className="input" value={form.avatar_url} onChange={(e) => setForm({...form, avatar_url: e.target.value})} /></div></form>
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete testimonial?" message={deleteTarget ? `Delete the testimonial from ${deleteTarget.client_name}?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
