import { useEffect, useState, type FormEvent } from "react";
import { ImageIcon, Save, X } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { SiteSettings } from "../../lib/types";
import { AdminPageHead, FieldError, FormAlert, Spinner } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";
import { MediaPicker } from "../../components/admin/MediaPicker";

const EMPTY: SiteSettings = {
  team_name: "",
  tagline: "",
  welcome_kicker: "",
  welcome_headline: "",
  welcome_statement: "",
  primary_cta_label: "",
  logo_url: "",
  meta_title: "",
  meta_description: "",
  og_image_url: "",
  footer_text: "",
  contact_email: "",
  contact_phone: "",
  contact_notes: "",
  contact_form_enabled: true,
};

export function SitePage() {
  const toast = useToast();
  const state = useAsync<{ settings: SiteSettings }>((signal) => adminApi.get("/site", signal), []);
  const [form, setForm] = useState<SiteSettings>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [picker, setPicker] = useState<"logo" | "og" | null>(null);

  useEffect(() => {
    if (state.data?.settings) setForm({ ...EMPTY, ...state.data.settings });
  }, [state.data]);

  const set = <K extends keyof SiteSettings>(key: K, value: SiteSettings[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => {
      if (!current[key as string]) return current;
      const next = { ...current };
      delete next[key as string];
      return next;
    });
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    try {
      const payload = { ...form };
      delete (payload as Partial<SiteSettings>).updated_at;
      const res = await adminApi.put<{ settings: SiteSettings }>("/site", payload);
      setForm({ ...EMPTY, ...res.settings });
      toast.success("Website identity and settings saved. A revision was recorded.");
      state.reload();
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setErrors(map);
        setFormError(err.message);
      } else {
        setFormError(errorMessage(err));
      }
      toast.error("Settings could not be saved. Review the highlighted fields.");
    } finally {
      setSaving(false);
    }
  };

  if (state.loading && !state.data) return <AdminLoading label="Loading site settings…" />;
  if (state.error && !state.data) return <AdminError error={state.error} onRetry={state.reload} />;

  return (
    <>
      <AdminPageHead
        title="Site Identity"
        description="Control the welcome copy, brand details, contact information and search metadata shown across the public website."
      />

      <form className="panel" onSubmit={onSubmit} noValidate>
        <div className="panel-head">
          <div>
            <h2>Website content & settings</h2>
            <p>Saving creates a revision so you can review or restore earlier content.</p>
          </div>
          <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
            {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} Save changes
          </button>
        </div>
        <div className="panel-body form-stack">
          {formError && <FormAlert kind="error">{formError}</FormAlert>}

          <div>
            <div className="form-section-title">Brand & Welcome</div>
            <div className="form-grid-admin two">
              <div className="field">
                <label htmlFor="site-team-name">Team name *</label>
                <input id="site-team-name" className="input" value={form.team_name} onChange={(e) => set("team_name", e.target.value)} aria-invalid={Boolean(errors.team_name) || undefined} />
                <FieldError message={errors.team_name} />
              </div>
              <div className="field">
                <label htmlFor="site-tagline">Tagline *</label>
                <input id="site-tagline" className="input" value={form.tagline} onChange={(e) => set("tagline", e.target.value)} aria-invalid={Boolean(errors.tagline) || undefined} />
                <FieldError message={errors.tagline} />
              </div>
              <div className="field">
                <label htmlFor="site-kicker">Welcome kicker *</label>
                <input id="site-kicker" className="input" value={form.welcome_kicker} onChange={(e) => set("welcome_kicker", e.target.value)} aria-invalid={Boolean(errors.welcome_kicker) || undefined} />
                <span className="hint">Small label above the main welcome headline.</span>
                <FieldError message={errors.welcome_kicker} />
              </div>
              <div className="field">
                <label htmlFor="site-cta">Primary button label *</label>
                <input id="site-cta" className="input" value={form.primary_cta_label} onChange={(e) => set("primary_cta_label", e.target.value)} aria-invalid={Boolean(errors.primary_cta_label) || undefined} />
                <FieldError message={errors.primary_cta_label} />
              </div>
              <div className="field span-2">
                <label htmlFor="site-headline">Welcome headline *</label>
                <input id="site-headline" className="input" value={form.welcome_headline} onChange={(e) => set("welcome_headline", e.target.value)} aria-invalid={Boolean(errors.welcome_headline) || undefined} />
                <FieldError message={errors.welcome_headline} />
              </div>
              <div className="field span-2">
                <label htmlFor="site-statement">Welcome statement *</label>
                <textarea id="site-statement" className="textarea" rows={4} value={form.welcome_statement} onChange={(e) => set("welcome_statement", e.target.value)} aria-invalid={Boolean(errors.welcome_statement) || undefined} />
                <span className="hint">Minimum 20 characters. Shown on the Welcome page and in the footer area.</span>
                <FieldError message={errors.welcome_statement} />
              </div>
              <div className="field span-2">
                <label htmlFor="site-footer">Footer text *</label>
                <textarea id="site-footer" className="textarea" style={{ minHeight: 90 }} value={form.footer_text} onChange={(e) => set("footer_text", e.target.value)} aria-invalid={Boolean(errors.footer_text) || undefined} />
                <FieldError message={errors.footer_text} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Brand imagery</div>
            <div className="form-grid-admin two">
              <ImageField
                id="logo"
                label="Logo image"
                hint="Optional. When empty, the built-in original abstract emblem is used."
                url={form.logo_url}
                error={errors.logo_url}
                onChange={(url) => set("logo_url", url)}
                onPick={() => setPicker("logo")}
              />
              <ImageField
                id="og"
                label="Default social share image"
                hint="Optional. Used as the Open Graph image on pages without their own cover."
                url={form.og_image_url}
                error={errors.og_image_url}
                onChange={(url) => set("og_image_url", url)}
                onPick={() => setPicker("og")}
              />
            </div>
          </div>

          <div>
            <div className="form-section-title">Contact details</div>
            <div className="form-grid-admin two">
              <div className="field">
                <label htmlFor="site-email">Public contact email</label>
                <input id="site-email" className="input" type="email" value={form.contact_email} onChange={(e) => set("contact_email", e.target.value)} placeholder="Leave blank to hide" aria-invalid={Boolean(errors.contact_email) || undefined} />
                <span className="hint">Leave blank if you do not want an email shown publicly.</span>
                <FieldError message={errors.contact_email} />
              </div>
              <div className="field">
                <label htmlFor="site-phone">Public contact phone</label>
                <input id="site-phone" className="input" value={form.contact_phone} onChange={(e) => set("contact_phone", e.target.value)} placeholder="Leave blank to hide" aria-invalid={Boolean(errors.contact_phone) || undefined} />
                <FieldError message={errors.contact_phone} />
              </div>
              <div className="field span-2">
                <label htmlFor="site-notes">Contact notes</label>
                <textarea id="site-notes" className="textarea" style={{ minHeight: 90 }} value={form.contact_notes} onChange={(e) => set("contact_notes", e.target.value)} placeholder="Optional notes shown alongside contact details" />
                <FieldError message={errors.contact_notes} />
              </div>
              <div className="field span-2">
                <div className="toggle-row">
                  <div className="tr-text">
                    <strong>Contact form enabled</strong>
                    <span>When turned off, visitors see a notice instead of the form and submissions are refused.</span>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={form.contact_form_enabled}
                    aria-label="Contact form enabled"
                    className="switch"
                    onClick={() => set("contact_form_enabled", !form.contact_form_enabled)}
                  />
                </div>
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Search & social metadata</div>
            <div className="form-grid-admin two">
              <div className="field span-2">
                <label htmlFor="site-meta-title">Meta title *</label>
                <input id="site-meta-title" className="input" value={form.meta_title} onChange={(e) => set("meta_title", e.target.value)} aria-invalid={Boolean(errors.meta_title) || undefined} />
                <FieldError message={errors.meta_title} />
              </div>
              <div className="field span-2">
                <label htmlFor="site-meta-desc">Meta description *</label>
                <textarea id="site-meta-desc" className="textarea" style={{ minHeight: 90 }} value={form.meta_description} onChange={(e) => set("meta_description", e.target.value)} aria-invalid={Boolean(errors.meta_description) || undefined} />
                <span className="hint">Aim for roughly 150–160 characters for search results.</span>
                <FieldError message={errors.meta_description} />
              </div>
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.6rem", flexWrap: "wrap", borderTop: "1px solid var(--line)", paddingTop: "1rem" }}>
            <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
              {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} Save changes
            </button>
          </div>
        </div>
      </form>

      <MediaPicker
        open={picker !== null}
        onClose={() => setPicker(null)}
        mediaType="image"
        title={picker === "logo" ? "Choose logo image" : "Choose social share image"}
        onSelect={(selected) => {
          const asset = selected[0];
          if (!asset) return;
          if (picker === "logo") set("logo_url", asset.url);
          if (picker === "og") set("og_image_url", asset.url);
        }}
      />
    </>
  );
}

function ImageField({
  id,
  label,
  hint,
  url,
  error,
  onChange,
  onPick,
}: {
  id: string;
  label: string;
  hint: string;
  url: string;
  error?: string;
  onChange: (url: string) => void;
  onPick: () => void;
}) {
  return (
    <div className="field">
      <label htmlFor={`site-${id}`}>{label}</label>
      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
        <input id={`site-${id}`} className="input" style={{ flex: "1 1 180px" }} value={url} onChange={(e) => onChange(e.target.value)} placeholder="https://… or /uploads/…" aria-invalid={Boolean(error) || undefined} />
        <button type="button" className="btn btn-secondary btn-sm" onClick={onPick}>
          <ImageIcon size={15} aria-hidden="true" /> Choose
        </button>
        {url && (
          <button type="button" className="btn-icon" onClick={() => onChange("")} aria-label={`Remove ${label}`}>
            <X size={15} />
          </button>
        )}
      </div>
      {url && (
        <img
          src={url}
          alt=""
          style={{ marginTop: "0.4rem", maxHeight: 110, maxWidth: 240, objectFit: "contain", borderRadius: 10, border: "1px solid var(--line)", background: "rgba(0,0,0,0.25)", padding: 6 }}
        />
      )}
      <span className="hint">{hint}</span>
      <FieldError message={error} />
    </div>
  );
}
