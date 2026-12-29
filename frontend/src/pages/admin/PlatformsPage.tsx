import { useState } from "react";
import { Pencil, Plus, RefreshCw, Share2, Trash2, Unplug } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { PlatformProfile } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

interface Draft {
  id: string | null;
  platform: string;
  display_name: string;
  profile_url: string;
  icon: string;
  is_public: boolean;
  is_approved: boolean;
  verification_status: string;
}

const PLATFORMS = ["github", "linkedin", "instagram", "youtube", "x", "website", "other"];

export function PlatformsPage() {
  const toast = useToast();
  const state = useAsync<{ platforms: PlatformProfile[]; oauth_providers: Record<string, unknown> }>((s) => adminApi.get("/platforms", s), []);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>({ id: null, platform: "github", display_name: "", profile_url: "", icon: "", is_public: false, is_approved: false, verification_status: "unverified" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<PlatformProfile | null>(null);
  const items = state.data?.platforms || [];
  const providers = ((state.data?.oauth_providers || {}) as Record<string, { available?: boolean; requirement?: string }>)?.github || { available: false };
  const openNew = () => { setForm({ id: null, platform: "github", display_name: "", profile_url: "", icon: "", is_public: false, is_approved: false, verification_status: "unverified" }); setErrors({}); setModalError(""); setModal(true); };
  const openEdit = (item: PlatformProfile) => { setForm({ id: item.id, platform: item.platform, display_name: item.display_name, profile_url: item.profile_url, icon: item.icon || "", is_public: item.is_public, is_approved: item.is_approved, verification_status: item.verification_status }); setErrors({}); setModalError(""); setModal(true); };
  const save = async (event?: React.FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form };
      if (form.id) await adminApi.patch(`/platforms/${form.id}`, payload);
      else await adminApi.post("/platforms", payload);
      toast.success(form.id ? "Platform updated." : "Platform added.");
      setModal(false);
      state.reload();
    } catch (err) {
      if (err instanceof ApiError) { const map: Record<string,string> = {}; for (const item of err.errors) map[item.field] = item.message; setErrors(map); setModalError(err.message); } else setModalError(errorMessage(err));
    }
  };
  const remove = async () => {
    if (!deleteTarget) return;
    try { await adminApi.delete(`/platforms/${deleteTarget.id}`); toast.success("Platform removed."); setDeleteTarget(null); state.reload(); }
    catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); }
  };
  const startGithub = async () => {
    try {
      const res = await adminApi.post<{ authorize_url: string }>("/platforms/oauth/github/start");
      window.location.href = res.authorize_url;
    } catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <>
      <AdminPageHead title="Platforms & OAuth" description="Manage public social profiles and GitHub OAuth connections." actions={<button className="btn btn-primary btn-sm" onClick={openNew}><Plus size={15} aria-hidden="true" /> Add profile</button>} />
      {providers.available === false && <div className="form-alert error">GitHub OAuth is not configured on the server. You can still add profiles manually.</div>}
      <section className="panel">
        <div className="panel-head"><div><h2>Profiles</h2><p>{items.length} platform(s).</p></div></div>
        <div className="panel-body flush">
          {state.loading && !state.data ? <div className="panel-pad"><AdminLoading /></div> : state.error ? <div className="panel-pad"><AdminError error={state.error} onRetry={state.reload} /></div> : items.length === 0 ? <EmptyState icon={<Share2 size={28} />} title="No platform profiles" description="Add public profiles manually or connect GitHub OAuth." /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Profile</th><th>URL</th><th>Status</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{items.map((item) => (<tr key={item.id}><td className="cell-title">{item.display_name}</td><td className="mono muted" style={{ maxWidth: 260, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{item.profile_url}</td><td><span className={`badge ${item.is_approved ? "badge-emerald" : item.verification_status === "admin_reviewed" ? "badge-amber" : "badge-slate"}`}>{item.is_approved ? "Approved" : item.verification_status}</span></td><td><div className="cell-actions"><button className="btn btn-secondary btn-sm" onClick={() => void startGithub()}><Share2 size={14} aria-hidden="true" /> GitHub</button><button className="btn btn-secondary btn-sm" onClick={async () => { try { await adminApi.post(`/platforms/${item.id}/sync`); toast.success("Sync requested."); state.reload(); } catch (err) { toast.error(errorMessage(err)); } }}><RefreshCw size={14} aria-hidden="true" /> Sync</button><button className="btn btn-ghost btn-sm" onClick={async () => { try { await adminApi.post(`/platforms/${item.id}/disconnect`); toast.success("Disconnected."); state.reload(); } catch (err) { toast.error(errorMessage(err)); } }}><Unplug size={14} aria-hidden="true" /> Disconnect</button><button className="btn-icon" onClick={() => openEdit(item)} aria-label={`Edit ${item.display_name}`} title="Edit"><Pencil size={15} /></button><button className="btn-icon danger" onClick={() => setDeleteTarget(item)} aria-label={`Delete ${item.display_name}`} title="Delete"><Trash2 size={15} /></button></div></td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
      <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit platform" : "New platform"} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="platform-form" className="btn btn-primary btn-sm">Save</button></>}>
        <form id="platform-form" className="form-stack" onSubmit={save} noValidate>{modalError && <FormAlert kind="error">{modalError}</FormAlert>}<div className="form-grid-admin two"><div className="field"><label>Platform</label><select className="select" value={form.platform} onChange={(e) => setForm({...form, platform: e.target.value})}>{PLATFORMS.map((p) => (<option key={p} value={p}>{p}</option>))}</select></div><div className="field"><label>Display name *</label><input className="input" value={form.display_name} onChange={(e) => setForm({...form, display_name: e.target.value})} aria-invalid={Boolean(errors.display_name) || undefined} /><FieldError message={errors.display_name} /></div></div><div className="field"><label>Profile URL *</label><input className="input" value={form.profile_url} onChange={(e) => setForm({...form, profile_url: e.target.value})} aria-invalid={Boolean(errors.profile_url) || undefined} /><FieldError message={errors.profile_url} /></div><div className="field"><label>Icon</label><input className="input" value={form.icon} onChange={(e) => setForm({...form, icon: e.target.value})} /></div><div className="form-grid-admin two"><div className="toggle-row"><div className="tr-text"><strong>Public</strong></div><button type="button" role="switch" aria-checked={form.is_public} className="switch" onClick={() => setForm({...form, is_public: !form.is_public})} /></div><div className="toggle-row"><div className="tr-text"><strong>Approved</strong></div><button type="button" role="switch" aria-checked={form.is_approved} className="switch" onClick={() => setForm({...form, is_approved: !form.is_approved})} /></div></div><div className="field"><label>Verification</label><select className="select" value={form.verification_status} onChange={(e) => setForm({...form, verification_status: e.target.value})}><option value="unverified">unverified</option><option value="admin_reviewed">admin_reviewed</option></select></div></form>
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete profile?" message={deleteTarget ? `Delete “${deleteTarget.display_name}”?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
