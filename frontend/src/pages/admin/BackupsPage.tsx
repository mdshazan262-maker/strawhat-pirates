import { useState, type FormEvent } from "react";
import { CheckCircle2, DatabaseBackup, Download, Plus, Trash2 } from "lucide-react";
import { adminApi, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Backup } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, EmptyState } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function BackupsPage() {
  const toast = useToast();
  const state = useAsync<{ backups: Backup[]; backup_directory: string; restore_note: string }>((s) => adminApi.get("/backups", s), []);
  const [note, setNote] = useState("");
  const [includesMedia, setIncludesMedia] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<Backup | null>(null);
  const items = state.data?.backups || [];
  const load = () => state.reload();
  const create = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      await adminApi.post("/backups", { includes_media: includesMedia, note });
      toast.success("Backup created and verified.");
      setNote("");
      load();
    } catch (err) { toast.error(errorMessage(err)); }
  };
  const verify = async (item: Backup) => {
    try { const res = await adminApi.post<{ ok: boolean }>(`/backups/${item.id}/verify`); toast.success(res.ok ? "Backup verification passed." : "Backup verification failed."); load(); } catch (err) { toast.error(errorMessage(err)); }
  };
  const download = async (item: Backup) => {
    try {
      const blob = await adminApi.download(`/backups/${item.id}/download`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = item.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      toast.success("Backup downloaded.");
    } catch (err) { toast.error(errorMessage(err)); }
  };
  const remove = async () => {
    if (!deleteTarget) return;
    try { await adminApi.delete(`/backups/${deleteTarget.id}?confirm=true`); toast.success("Backup deleted."); setDeleteTarget(null); load(); }
    catch (err) { toast.error(errorMessage(err)); setDeleteTarget(null); }
  };
  return (
    <>
      <AdminPageHead title="Backups" description="Create verified backup archives of the database and selected media." />
      <section className="panel"><div className="panel-head"><div><h2>Create backup</h2><p>Backups are ZIP archives containing the SQLite database snapshot.</p></div></div><div className="panel-body"><form className="form-stack" onSubmit={create}><div className="field"><label>Note</label><input className="input" value={note} onChange={(e) => setNote(e.target.value)} /></div><label className="checkbox-inline"><input type="checkbox" checked={includesMedia} onChange={(e) => setIncludesMedia(e.target.checked)} /> Include media files</label><button className="btn btn-primary btn-sm" type="submit"><Plus size={14} aria-hidden="true" /> Create backup</button></form></div></section>
      <section className="panel"><div className="panel-head"><div><h2>Backups</h2><p>{items.length} archive(s).</p></div></div><div className="panel-body">
        {state.loading && !state.data ? <AdminLoading label="Loading backups…" /> : state.error ? <AdminError error={state.error} onRetry={load} /> : items.length === 0 ? <EmptyState icon={<DatabaseBackup size={28} />} title="No backups yet" description="Create your first backup." /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Filename</th><th>Status</th><th>Size</th><th>Created</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead><tbody>{items.map((item) => (<tr key={item.id}><td className="mono">{item.filename}</td><td>{item.status}</td><td>{item.size_bytes}</td><td className="muted">{new Date(item.created_at).toLocaleString()}</td><td><div className="cell-actions"><button className="btn btn-secondary btn-sm" onClick={() => void verify(item)}>Verify</button><button className="btn btn-secondary btn-sm" onClick={() => void download(item)}><Download size={14} aria-hidden="true" /></button><button className="btn-icon danger" onClick={() => setDeleteTarget(item)} aria-label={`Delete ${item.filename}`} title="Delete"><Trash2 size={15} /></button></div></td></tr>))}</tbody></table></div>
        )}
      </div></section>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete backup?" message={deleteTarget ? `Delete ${deleteTarget.filename}?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
