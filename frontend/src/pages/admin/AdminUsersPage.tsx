import { useState, type FormEvent } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { AdminUser } from "../../lib/types";
import { AdminPageHead, ConfirmDialog, FieldError, FormAlert, Modal } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

interface Draft {
  id: string | null;
  full_name: string;
  email: string;
  password: string;
  is_active: boolean;
}

export function AdminUsersPage() {
  const toast = useToast();
  const state = useAsync<{ users: AdminUser[] }>((s) => adminApi.get("/users", s), []);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState<Draft>({ id: null, full_name: "", email: "", password: "", is_active: true });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [modalError, setModalError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const items = state.data?.users || [];

  const openNew = () => {
    setForm({ id: null, full_name: "", email: "", password: "", is_active: true });
    setErrors({});
    setModalError("");
    setModal(true);
  };

  const openEdit = (user: AdminUser) => {
    setForm({ id: user.id, full_name: user.full_name, email: user.email, password: "", is_active: user.is_active });
    setErrors({});
    setModalError("");
    setModal(true);
  };

  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    try {
      const payload = { ...form };
      if (form.password) payload.password = form.password;
      if (form.id) await adminApi.patch(`/users/${form.id}`, payload);
      else await adminApi.post("/users", payload);
      toast.success(form.id ? "Administrator updated." : "Administrator added.");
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
      await adminApi.delete(`/users/${deleteTarget.id}`);
      toast.success("Administrator removed.");
      setDeleteTarget(null);
      state.reload();
    } catch (err) {
      toast.error(errorMessage(err));
      setDeleteTarget(null);
    }
  };

  return (
    <>
      <AdminPageHead title="Administrators" description="Manage admin accounts that can sign in." actions={<button className="btn btn-primary btn-sm" onClick={openNew}><Plus size={15} aria-hidden="true" /> Add administrator</button>} />
      <section className="panel">
        <div className="panel-head"><div><h2>Users</h2><p>{items.length} administrator(s).</p></div></div>
        <div className="panel-body flush">
          {state.loading && !state.data ? <div className="panel-pad"><AdminLoading /></div> : state.error ? <div className="panel-pad"><AdminError error={state.error} onRetry={state.reload} /></div> : items.length === 0 ? (
            <div className="panel-pad"><div className="empty-state glass"><h3>No administrators</h3><p>Create an admin account to sign in.</p></div></div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th>Last login</th><th style={{ textAlign: "right" }}>Actions</th></tr></thead>
                <tbody>
                  {items.map((user) => (
                    <tr key={user.id}>
                      <td className="cell-title">{user.full_name}</td>
                      <td>{user.email}</td>
                      <td>{user.role}</td>
                      <td>{user.is_active ? "Yes" : "No"}</td>
                      <td className="muted">{user.last_login_at ? new Date(user.last_login_at).toLocaleString() : "—"}</td>
                      <td>
                        <div className="cell-actions">
                          <button className="btn-icon" onClick={() => openEdit(user)} aria-label={`Edit ${user.full_name}`} title="Edit"><Pencil size={15} /></button>
                          <button className="btn-icon danger" onClick={() => setDeleteTarget(user)} aria-label={`Delete ${user.full_name}`} title="Delete"><Trash2 size={15} /></button>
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
      <Modal open={modal} onClose={() => setModal(false)} title={form.id ? "Edit administrator" : "New administrator"} footer={<><button className="btn btn-secondary btn-sm" onClick={() => setModal(false)}>Cancel</button><button type="submit" form="user-form" className="btn btn-primary btn-sm">Save</button></>}>
        <form id="user-form" className="form-stack" onSubmit={save} noValidate>
          {modalError && <FormAlert kind="error">{modalError}</FormAlert>}
          <div className="form-grid-admin two">
            <div className="field">
              <label>Full name *</label>
              <input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} aria-invalid={Boolean(errors.full_name) || undefined} />
              <FieldError message={errors.full_name} />
            </div>
            <div className="field">
              <label>Email *</label>
              <input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} aria-invalid={Boolean(errors.email) || undefined} />
              <FieldError message={errors.email} />
            </div>
          </div>
          <div className="form-grid-admin two">
            <div className="field">
              <label>Password (min 10 chars)</label>
              <input className="input" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <div className="toggle-row">
              <div className="tr-text"><strong>Active</strong></div>
              <button type="button" role="switch" aria-checked={form.is_active} className="switch" onClick={() => setForm({ ...form, is_active: !form.is_active })} />
            </div>
          </div>
        </form>
      </Modal>
      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete administrator?" message={deleteTarget ? `Delete ${deleteTarget.full_name}?` : ""} confirmLabel="Delete" danger onConfirm={() => void remove()} onClose={() => setDeleteTarget(null)} />
    </>
  );
}
