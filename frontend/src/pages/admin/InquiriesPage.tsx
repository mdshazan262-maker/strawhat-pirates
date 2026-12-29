import { useState } from "react";
import { Search } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Inquiry } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function InquiriesPage() {
  const toast = useToast();
  const state = useAsync<{ inquiries: Inquiry[] }>((s) => adminApi.get("/inquiries", s), []);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [detail, setDetail] = useState<Inquiry | null>(null);
  const [note, setNote] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Inquiry | null>(null);
  const items = state.data?.inquiries || [];
  const load = () => state.reload();
  const openDetail = (item: Inquiry) => { setDetail(item); setNote(item.admin_notes || ""); };
  const saveDetail = async () => {
    if (!detail) return;
    try {
      const res = await adminApi.patch(`/inquiries/${detail.id}`, { status: detail.status, admin_notes: note });
      toast.success("Inquiry updated.");
      setDetail(null);
      load();
    } catch (err) { toast.error(errorMessage(err)); }
  };
  const remove = async () => {
    if (!deleteTarget) return;
    try { await adminApi.delete(`/inquiries/${deleteTarget.id}?confirm=true`); toast.success("Inquiry deleted."); setDeleteTarget(null); load(); }
    catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); }
  };
  return (
    <>
      <AdminPageHead title="Inquiries" description="Review contact form enquiries and update their status." />
      <section className="panel">
        <div className="panel-head"><div><h2>Inquiries</h2><p>{items.length} shown.</p></div></div>
        <div className="panel-body form-stack">
          <div className="toolbar"><div className="search-field" style={{ flex: 1 }}><Search size={16} aria-hidden="true" /><input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search inquiries" /></div><select className="select" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status"><option value="">Any status</option><option value="new">New</option><option value="reviewing">Reviewing</option><option value="responded">Responded</option><option value="archived">Archived</option><option value="spam">Spam</option></select></div>
          {state.loading && !state.data ? <AdminLoading label="Loading inquiries…" /> : state.error ? <AdminError error={state.error} onRetry={load} /> : items.length === 0 ? <EmptyState title="No inquiries" description="Contact form submissions will appear here." /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Name</th><th>Contact</th><th>Status</th><th>Received</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{items.map((item) => (<tr key={item.id}><td className="cell-title">{item.name}</td><td>{item.email}{item.company ? ` · ${item.company}` : ""}</td><td><span className={`badge ${item.status === "new" ? "badge-amber" : item.status === "spam" ? "badge-rose" : item.status === "archived" ? "badge-slate" : "badge-emerald"}`}>{item.status}</span></td><td className="muted">{new Date(item.created_at).toLocaleString()}</td><td><div className="cell-actions"><button className="btn-icon" onClick={() => openDetail(item)} aria-label={`Open ${item.name}`} title="Open">Open</button><button className="btn-icon danger" onClick={() => setDeleteTarget(item)} aria-label={`Delete ${item.name}`} title="Delete"><span aria-hidden="true">✕</span></button></div></td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
      <Modal open={Boolean(detail)} onClose={() => setDetail(null)} title={detail ? `Inquiry from ${detail.name}` : ""} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setDetail(null)}>Close</button><button className="btn btn-primary btn-sm" onClick={() => void saveDetail()}>Save notes</button></>}>
        {detail && (<>
          <div className="form-stack">
            <div className="field"><label>Email</label><div>{detail.email}</div></div>
            <div className="field"><label>Company</label><div>{detail.company || "—"}</div></div>
            <div className="field"><label>Service interest</label><div>{detail.service_interest || "—"}</div></div>
            <div className="field"><label>Project description</label><div style={{ whiteSpace: "pre-wrap" }}>{detail.project_description}</div></div>
            <div className="field"><label>Source page</label><div>{detail.source_page}</div></div>
            <div className="field"><label>Status</label><select className="select" value={detail.status} onChange={(e) => setDetail({...detail, status: e.target.value as Inquiry["status"]})}>{["new","reviewing","responded","archived","spam"].map((status) => (<option key={status} value={status}>{status}</option>))}</select></div>
            <div className="field"><label>Admin notes</label><textarea className="textarea" rows={4} value={note} onChange={(e) => setNote(e.target.value)} /></div>
          </div>
        </>)}
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete inquiry?" message={deleteTarget ? `Delete the enquiry from ${deleteTarget.name}?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
