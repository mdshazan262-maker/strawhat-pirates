import { useState, type FormEvent } from "react";
import { KeyRound, Save } from "lucide-react";
import { authApi } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { AdminUser } from "../../lib/types";
import { AdminPageHead, FieldError, FormAlert } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function AccountPage() {
  const toast = useToast();
  const meState = useAsync<{ user: AdminUser }>(() => authApi.me<{ user: AdminUser }>(), []);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [profileError, setProfileError] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordError, setPasswordError] = useState("");
  if (meState.loading && !meState.data) return <AdminLoading label="Loading account…" />;
  if (meState.error || !meState.data) return <AdminError error={meState.error} onRetry={meState.reload} />;
  const user = meState.data.user;
  const saveProfile = async (event: FormEvent) => {
    event.preventDefault();
    setProfileError("");
    try {
      await authApi.updateMe({ full_name: fullName || user.full_name, email: email || user.email });
      toast.success("Profile updated.");
      meState.reload();
    } catch (err) { setProfileError(String(err instanceof Error ? err.message : err)); }
  };
  const savePassword = async (event: FormEvent) => {
    event.preventDefault();
    setPasswordError("");
    try {
      await authApi.changePassword({ current_password: currentPassword, new_password: newPassword });
      toast.success("Password updated. Other sessions have been signed out.");
      setCurrentPassword("");
      setNewPassword("");
    } catch (err) { setPasswordError(String(err instanceof Error ? err.message : err)); }
  };
  return (
    <>
      <AdminPageHead title="My Account" description="Update your administrator profile and password." />
      <section className="panel"><div className="panel-head"><div><h2>Profile</h2><p>Signed in as {user.email}</p></div><button className="btn btn-primary btn-sm" onClick={async () => { setFullName(user.full_name); setEmail(user.email); }}>Load current</button></div><div className="panel-body form-stack">
        {profileError && <FormAlert kind="error">{profileError}</FormAlert>}
        <form onSubmit={saveProfile}><div className="form-grid-admin two"><div className="field"><label>Full name</label><input className="input" value={fullName} onChange={(e) => setFullName(e.target.value)} /><FieldError message={profileError} /></div><div className="field"><label>Email</label><input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></div></div><button className="btn btn-primary btn-sm" type="submit"><Save size={14} aria-hidden="true" /> Save profile</button></form>
      </div></section>
      <section className="panel"><div className="panel-head"><div><h2>Change password</h2><p>Requires your current password.</p></div></div><div className="panel-body form-stack">
        {passwordError && <FormAlert kind="error">{passwordError}</FormAlert>}
        <form onSubmit={savePassword}><div className="field"><label>Current password</label><input className="input" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} required /></div><div className="field"><label>New password (at least 10 characters)</label><input className="input" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required /></div><button className="btn btn-primary btn-sm" type="submit"><KeyRound size={14} aria-hidden="true" /> Update password</button></form>
      </div></section>
    </>
  );
}
