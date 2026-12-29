import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Plus, Trash2 } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { ProjectCategory } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading, ReorderButtons } from "../../components/admin/AdminBits";

interface Draft {
  id: string | null;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  is_published: boolean;
  is_archived: boolean;
  reassign_to: string;
}

const EMPTY: Draft = { id: null, name: "", slug: "", description: "", image_url: "", is_published: true, is_archived: false, reassign_to: "" };

export function ProjectCategoriesPage() {
  const toast = useToast();
  const state = useAsync<{ categories: ProjectCategory[] }>((s) => adminApi.get("/project-categories", s), []);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<ProjectCategory | null>(null);
  const [reorderBusy, setReorderBusy] = useState(false);
  const categories = state.data?.categories || [];
  const load = () => state.reload();

  const openNew = () => {
    setForm(EMPTY);
    setErrors({});
    setModalError("");
    setModal(true);
  };
  const openEdit = (category: ProjectCategory) => {
    setForm({ id: category.id, name: category.name, slug: category.slug, description: category.description || "", image_url: category.image_url || "", is_published: category.is_published, is_archived: category.is_archived, reassign_to: "" });
    setErrors({});
    setModalError("");
    setModal(true);
  };

  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form, image_url: form.image_url };
      if (form.id) await adminApi.patch(`/project-categories/${form.id}`, payload);
      else await adminApi.post("/project-categories", payload);
      toast.success(form.id ? "Category updated." : "Category created.");
      setModal(false);
      state.reload();
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setErrors(map);
        setModalError(err.message);
      } else setModalError(errorMessage(err));
    }
  };

  const remove = async () => {
    if (!deleteTarget) return;
    try {
      let path = `/project-categories/${deleteTarget.id}`;
      if (deleteTarget.project_count) {
        const other = categories.find((category) => category.id !== deleteTarget.id);
        if (!other) return;
        path += `?reassign_to=${encodeURIComponent(other.id)}`;
      }
      await adminApi.delete(path);
      toast.success(deleteTarget.project_count ? "Category deleted. Projects were reassigned." : "Category deleted.");
      setDeleteTarget(null);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
      setDeleteTarget(null);
    }
  };

  const move = async (from: number, to: number) => {
    if (to < 0 || to >= categories.length) return;
    const next = [...categories];
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item);
    setReorderBusy(true);
    try {
      await adminApi.post("/project-categories/reorder", { ids: next.map((c) => c.id) });
      toast.success("Category order saved.");
      state.reload();
    } finally { setReorderBusy(false); }
  };

  return (
    <>
      <AdminPageHead title="Portfolio Categories" description="Manage the categories used by projects on the public portfolio." actions={<button className="btn btn-primary btn-sm" onClick={openNew}><Plus size={15} aria-hidden="true" /> New category</button>} />
      <section className="panel">
        <div className="panel-head"><div><h2>Categories</h2><p>{categories.length} category/categories. A category with projects requires reassignment before deletion.</p></div></div>
        <div className="panel-body flush">
          {state.loading && !state.data ? <div className="panel-pad"><AdminLoading /></div> : state.error ? <div className="panel-pad"><AdminError error={state.error} onRetry={load} /></div> : categories.length === 0 ? <EmptyState icon={<Plus size={28} />} title="No categories yet" description="Create your first portfolio category." /> : (
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Name</th><th>Slug</th><th>Projects</th><th>Status</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead>
                <tbody>
                  {categories.map((category, index) => (
                    <tr key={category.id}>
                      <td className="cell-title">{category.name}</td>
                      <td className="mono muted">{category.slug}</td>
                      <td>{category.project_count}</td>
                      <td><span className={`badge ${category.is_archived ? "badge-rose" : category.is_published ? "badge-emerald" : "badge-slate"}`}>{category.is_archived ? "Archived" : category.is_published ? "Published" : "Hidden"}</span></td>
                      <td>
                        <div className="cell-actions">
                          <ReorderButtons index={index} count={categories.length} onMove={move} busy={reorderBusy} />
                          <button type="button" className="btn-icon" onClick={() => openEdit(category)} aria-label={`Edit ${category.name}`} title="Edit"><Plus size={0} style={{ display: "none" }} />Edit</button>
                          <button type="button" className="btn-icon danger" onClick={() => setDeleteTarget(category)} aria-label={`Delete ${category.name}`} title="Delete"><Trash2 size={15} /></button>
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
      <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit category" : "New category"} footer={<><button type="button" className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="category-form" className="btn btn-primary btn-sm">{form.id ? "Save changes" : "Create category"}</button></>}>
        <form id="category-form" className="form-stack" onSubmit={save} noValidate>
          {modalError && <FormAlert kind="error">{modalError}</FormAlert>}
          <div className="form-grid-admin two">
            <div className="field"><label>Name *</label><input className="input" value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} aria-invalid={Boolean(errors.name) || undefined} /><FieldError message={errors.name} /></div>
            <div className="field"><label>Slug</label><input className="input" value={form.slug} onChange={(e) => setForm({...form, slug: e.target.value})} /><FieldError message={errors.slug} /></div>
          </div>
          <div className="field"><label>Description</label><textarea className="textarea" value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} /></div>
          <div className="field"><label>Image URL</label><input className="input" value={form.image_url} onChange={(e) => setForm({...form, image_url: e.target.value})} aria-invalid={Boolean(errors.image_url) || undefined} /><FieldError message={errors.image_url} /></div>
          <div className="form-grid-admin two">
            <div className="toggle-row"><div className="tr-text"><strong>Published</strong></div><button type="button" role="switch" aria-checked={form.is_published} className="switch" onClick={() => setForm({...form, is_published: !form.is_published})} /></div>
            <div className="toggle-row"><div className="tr-text"><strong>Archived</strong></div><button type="button" role="switch" aria-checked={form.is_archived} className="switch" onClick={() => setForm({...form, is_archived: !form.is_archived})} /></div>
          </div>
        </form>
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete category?" message={deleteTarget?.project_count ? "This category contains projects. Select the category to reassign them to." : "This category has no projects."} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
