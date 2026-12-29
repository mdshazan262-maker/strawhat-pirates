import { useEffect, useRef, useState, type FormEvent } from "react";
import { Download, Pencil, Search, Trash2, Upload } from "lucide-react";
import { adminApi, ApiError, errorMessage, qs } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { MediaAsset } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal, Spinner } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

interface Draft { id: string | null; title: string; alt_text: string; tags: string }

export function MediaPage() {
  const toast = useToast();
  const state = useAsync<{ media: MediaAsset[]; total: number; page: number; page_size: number; pages: number }>((s) => adminApi.get("/media", s), []);
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [type, setType] = useState("");
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>({ id: null, title: "", alt_text: "", tags: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<MediaAsset | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query), 300);
    return () => window.clearTimeout(timer);
  }, [query]);
  const media = state.data?.media || [];
  const load = () => state.reload();
  const openEdit = (item: MediaAsset) => { setForm({ id: item.id, title: item.title, alt_text: item.alt_text, tags: item.tags.join(", ") }); setErrors({}); setModalError(""); setModal(true); };
  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form, tags: form.tags.split(",").map((x) => x.trim()).filter(Boolean) };
      if (form.id) await adminApi.patch(`/media/${form.id}`, payload); else await adminApi.post("/media", payload);
      toast.success(form.id ? "Media updated." : "Media uploaded."); setModal(false); load();
    } catch (err) {
      if (err instanceof ApiError) { const map: Record<string,string> = {}; for (const item of err.errors) map[item.field] = item.message; setErrors(map); setModalError(err.message); } else setModalError(errorMessage(err));
    }
  };
  const remove = async () => { if (!deleteTarget) return; try { await adminApi.delete(`/media/${deleteTarget.id}`); toast.success("Media deleted."); setDeleteTarget(null); load(); } catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); } };
  const upload = async (file: File | undefined) => { if (!file) return; setUploading(true); const fd = new FormData(); fd.append("file", file); try { const res = await adminApi.post<{ media: MediaAsset }>("/media", fd); toast.success(`Uploaded “${res.media.title}”.`); load(); } catch (err) { toast.error(errorMessage(err)); } finally { setUploading(false); } };
  return (<>
    <AdminPageHead title="Media Library" description="Upload images and videos, edit metadata, and replace files. Media in use cannot be deleted." actions={<button className="btn btn-primary btn-sm" onClick={() => { setForm({ id: null, title: "", alt_text: "", tags: "" }); setModal(true); }}><Upload size={15} aria-hidden="true" /> Upload</button>} />
    <section className="panel">
      <div className="panel-head"><div><h2>Media assets</h2><p>{state.data?.total ?? 0} assets. Search by title, file or tag.</p></div></div>
      <div className="panel-body form-stack">
        <div className="toolbar"><div className="search-field" style={{ flex: 1 }}><Search size={16} aria-hidden="true" /><input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search media" /></div><select className="select" value={type} onChange={(e) => setType(e.target.value)} aria-label="Filter by type"><option value="">All types</option><option value="image">Images</option><option value="video">Videos</option></select></div>
        {state.loading && !state.data ? <AdminLoading label="Loading media…" /> : state.error ? <AdminError error={state.error} onRetry={load} /> : media.length === 0 ? <EmptyState title="No media found" description="Upload an image or video to use it on projects and pages." /> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Media</th><th>Type</th><th>Size</th><th>Tags</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{media.map((item) => (<tr key={item.id}><td><div className="cell-title">{item.title}</div><div className="cell-sub mono">{item.filename}</div></td><td>{item.media_type}</td><td>{item.size_bytes} bytes</td><td>{item.tags.join(", ")}</td><td><div className="cell-actions"><button className="btn-icon" onClick={() => openEdit(item)} aria-label={`Edit ${item.title}`} title="Edit"><Pencil size={15} /></button><button className="btn-icon danger" onClick={() => setDeleteTarget(item)} aria-label={`Delete ${item.title}`} title="Delete"><Trash2 size={15} /></button></div></td></tr>))}</tbody></table></div>}
      </div>
    </section>
    <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit media" : "New media"} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="media-form" className="btn btn-primary btn-sm">Save</button></>}>
      <form id="media-form" className="form-stack" onSubmit={save} noValidate>{modalError && <FormAlert kind="error">{modalError}</FormAlert>}<div className="field"><label>Title *</label><input className="input" value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} aria-invalid={Boolean(errors.title) || undefined} /><FieldError message={errors.title} /></div><div className="field"><label>Alt text</label><input className="input" value={form.alt_text} onChange={(e) => setForm({...form, alt_text: e.target.value})} /></div><div className="field"><label>Tags (comma separated)</label><input className="input" value={form.tags} onChange={(e) => setForm({...form, tags: e.target.value})} /></div></form>
    </Modal>
    <ConfirmDialog open={Boolean(deleteTarget)} title="Delete media?" message={deleteTarget ? `Delete “${deleteTarget.title}”?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
  </>);
}
