import { useState, type FormEvent } from "react";
import { Link, useOutletContext, useSearchParams } from "react-router-dom";
import { LogIn } from "lucide-react";
import { BrandMark } from "../../components/Brand";
import { GoogleButton } from "../../components/GoogleButton";
import { FormAlert, Spinner } from "../../components/ui";
import { useSeo } from "../../lib/hooks";
import { useAuth } from "../../lib/auth";
import { useTour } from "../../lib/intro";
import { errorMessage } from "../../lib/api";
import { googleErrorMessage, googleStartUrl } from "../../lib/google";
import type { PublicOutletContext } from "../../components/PublicLayout";

export function WelcomePage() {
  const { site } = useOutletContext<PublicOutletContext>();
  const { settings } = site;
  const { user, booting, login, firstVisitDone } = useAuth();
  const { startTour } = useTour();
  const [params] = useSearchParams();
  const googleError = googleErrorMessage(params.get("google_error"));

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loginRequired = !firstVisitDone && !user;

  useSeo({
    title: settings.meta_title,
    description: settings.meta_description,
    image: settings.og_image_url || undefined,
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email.trim(), password);
      startTour("/");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="welcome-stage" aria-labelledby="welcome-brand">
      <div className="welcome-container">
        <div className="welcome-logo">
          {settings.logo_url ? (
            <img className="welcome-logo-img" src={settings.logo_url} alt={`${settings.team_name} logo`} />
          ) : (
            <BrandMark className="welcome-logo-svg" size={72} />
          )}
          <h1 id="welcome-brand" className="welcome-title">{settings.team_name}</h1>
        </div>

        <p className="welcome-desc">{settings.welcome_statement}</p>

        <div className="welcome-cta">
          {loginRequired ? (
            booting ? (
              <span className="welcome-login-check" role="status">
                <Spinner /> Checking session…
              </span>
            ) : (
              <div className="welcome-login">
                <span className="kicker">First visit</span>
                <p className="welcome-login-copy">
                  Continue with Google or sign in with your email and password to enter the website.
                </p>
                {(error || googleError) && <FormAlert kind="error">{error || googleError}</FormAlert>}
                <GoogleButton href={googleStartUrl("/")} />
                <div className="auth-divider" role="separator">
                  <span>or sign in with email</span>
                </div>
                <form className="welcome-login-form" onSubmit={submit} noValidate>
                  <div className="field">
                    <label htmlFor="welcome-login-email">Email address</label>
                    <input
                      id="welcome-login-email"
                      className="input"
                      type="email"
                      autoComplete="username"
                      required
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="welcome-login-password">Password</label>
                    <input
                      id="welcome-login-password"
                      className="input"
                      type="password"
                      autoComplete="current-password"
                      required
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                    />
                  </div>
                  <button type="submit" className="btn btn-blue btn-block" disabled={busy}>
                    {busy ? <Spinner /> : <LogIn size={16} aria-hidden="true" />} Sign in &amp; continue
                  </button>
                </form>
              </div>
            )
          ) : (
            <Link to="/about-services" className="btn btn-blue">
              {settings.primary_cta_label || "View Services"}
            </Link>
          )}
        </div>
      </div>
    </section>
  );
}
