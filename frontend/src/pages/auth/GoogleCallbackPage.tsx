import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { KeyRound, ShieldCheck } from "lucide-react";
import { AuthShell } from "../../components/AuthShell";
import { FormAlert, Spinner } from "../../components/ui";
import { authApi, errorMessage } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { googleErrorMessage, googleStartUrl } from "../../lib/google";
import type { AdminUser } from "../../lib/types";

interface SignedInResponse {
  status: "signed_in";
  access_token: string;
  user: AdminUser;
  next?: string;
}

interface SetPasswordResponse {
  status: "set_password";
  email: string;
  full_name: string;
  next?: string;
}

type ExchangeResponse = SignedInResponse | SetPasswordResponse;

function safeNext(value?: string): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/admin";
  return value;
}

export function GoogleCallbackPage() {
  const [params] = useSearchParams();
  const ticket = params.get("ticket") || "";
  const navigate = useNavigate();
  const { applySession } = useAuth();
  const startedRef = useRef(false);

  const [phase, setPhase] = useState<"loading" | "set_password" | "error">(ticket ? "loading" : "error");
  const [error, setError] = useState(ticket ? "" : "Google sign-in ticket is missing. Please start again.");
  const [account, setAccount] = useState<SetPasswordResponse | null>(null);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!ticket || startedRef.current) return;
    startedRef.current = true;
    (async () => {
      try {
        const data = await authApi.googleExchange<ExchangeResponse>(ticket);
        if (data.status === "signed_in") {
          applySession(data.access_token, data.user);
          navigate(safeNext(data.next), { replace: true });
        } else {
          setAccount(data);
          setPhase("set_password");
        }
      } catch (err) {
        setError(errorMessage(err));
        setPhase("error");
      }
    })();
  }, [ticket, applySession, navigate]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (password.length < 10) {
      setError("Password must be at least 10 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const data = await authApi.googleComplete<SignedInResponse>(ticket, password);
      applySession(data.access_token, data.user);
      navigate(safeNext(data.next || account?.next), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (phase === "loading") {
    return (
      <AuthShell
        kicker="Google sign-in"
        title="Completing sign-in"
        description="Verifying your Google account and preparing your session…"
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <Spinner large />
          <span>Please wait a moment…</span>
        </div>
      </AuthShell>
    );
  }

  if (phase === "error") {
    return (
      <AuthShell
        kicker="Google sign-in"
        title="Could not sign you in"
        description="The Google sign-in could not be completed."
        footer={
          <Link to="/admin/login" className="link-inline">
            Back to sign in
          </Link>
        }
      >
        <FormAlert kind="error">{error || googleErrorMessage("google_error")}</FormAlert>
        <a className="btn btn-google btn-block" href={googleStartUrl("/admin")}>
          Try Continue with Google again
        </a>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      kicker="Almost there"
      title="Set your password"
      description={
        account
          ? `Choose a password for ${account.email}. You can use this email and password to sign in later after signing out.`
          : "Choose a password so you can sign in later with your email and password."
      }
      footer={
        <Link to="/admin/login" className="link-inline">
          Back to sign in
        </Link>
      }
    >
      <form className="auth-form" onSubmit={submit} noValidate>
        {error && <FormAlert kind="error">{error}</FormAlert>}
        {account && (
          <div className="auth-account-chip">
            <ShieldCheck size={16} aria-hidden="true" />
            <span>{account.full_name} · {account.email}</span>
          </div>
        )}
        <div className="field">
          <label htmlFor="google-set-password">New password</label>
          <input
            id="google-set-password"
            className="input"
            type="password"
            autoComplete="new-password"
            minLength={10}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 10 characters"
          />
          <span className="hint">Use at least 10 characters. You will use this password with your email to sign in again.</span>
        </div>
        <div className="field">
          <label htmlFor="google-confirm-password">Confirm password</label>
          <input
            id="google-confirm-password"
            className="input"
            type="password"
            autoComplete="new-password"
            minLength={10}
            required
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
          />
        </div>
        <button type="submit" className="btn btn-blue btn-block" disabled={busy}>
          {busy ? <Spinner /> : <KeyRound size={16} aria-hidden="true" />} Save password &amp; continue
        </button>
      </form>
      <p className="auth-note">
        <KeyRound size={14} aria-hidden="true" />
        Your password is stored securely using scrypt hashing.
      </p>
    </AuthShell>
  );
}
