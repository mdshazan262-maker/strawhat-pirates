import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { KeyRound, LogIn } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { errorMessage } from "../../lib/api";
import { googleErrorMessage, googleStartUrl } from "../../lib/google";
import { AuthShell } from "../../components/AuthShell";
import { GoogleButton } from "../../components/GoogleButton";
import { FormAlert, Spinner } from "../../components/ui";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const isAdd = params.get("add") === "1";
  const googleError = googleErrorMessage(params.get("google_error"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(email.trim(), password);
      navigate(user ? "/admin" : "/admin/login", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const shownError = error || googleError;

  return (
    <AuthShell
      kicker={isAdd ? "Add account" : "Private CMS"}
      title={isAdd ? "Add another account" : "Sign in"}
      description={
        isAdd
          ? "Continue with Google to add a new account and choose your password."
          : "Sign in with Google or your email and password to manage the Strawhat Pirates website."
      }
      footer={
        <Link to="/" className="link-inline">
          Back to the public website
        </Link>
      }
    >
      <GoogleButton href={googleStartUrl("/admin")} />
      <div className="auth-divider" role="separator">
        <span>or sign in with email</span>
      </div>

      <form className="auth-form" onSubmit={submit} noValidate>
        {shownError && <FormAlert kind="error">{shownError}</FormAlert>}
        <div className="field">
          <label htmlFor="admin-login-email">Email address</label>
          <input
            id="admin-login-email"
            className="input"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="admin-login-password">Password</label>
          <input
            id="admin-login-password"
            className="input"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <button type="submit" className="btn btn-blue btn-block" disabled={busy}>
          {busy ? <Spinner /> : <LogIn size={16} aria-hidden="true" />} Sign in
        </button>
      </form>

      <p className="auth-note">
        <KeyRound size={14} aria-hidden="true" />
        New here? Continue with Google to create an account and set your password.
      </p>
    </AuthShell>
  );
}
