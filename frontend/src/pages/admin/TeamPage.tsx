import { useEffect, useState, type FormEvent } from "react";
import { Save } from "lucide-react";
import { adminApi, ApiError, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { TeamContent } from "../../lib/types";
import { AdminPageHead, FieldError, FormAlert, ListEditor, Spinner } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

const EMPTY: TeamContent = {
  who_title: "",
  who_body: "",
  mission_title: "",
  mission_body: "",
  how_we_work: [],
  approach: [],
  expectations: [],
};

export function TeamPage() {
  const toast = useToast();
  const state = useAsync<{ team: TeamContent }>((signal) => adminApi.get("/team", signal), []);
  const [form, setForm] = useState<TeamContent>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (state.data?.team) setForm({ ...EMPTY, ...state.data.team });
  }, [state.data]);

  const set = <K extends keyof TeamContent>(key: K, value: TeamContent[K]) => {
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
      const payload = {
        who_title: form.who_title,
        who_body: form.who_body,
        mission_title: form.mission_title,
        mission_body: form.mission_body,
        how_we_work: form.how_we_work.map((s) => s.trim()).filter(Boolean),
        approach: form.approach.map((s) => s.trim()).filter(Boolean),
        expectations: form.expectations.map((s) => s.trim()).filter(Boolean),
      };
      const res = await adminApi.put<{ team: TeamContent }>("/team", payload);
      setForm({ ...EMPTY, ...res.team });
      toast.success("Team and mission content saved.");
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
      toast.error("Team content could not be saved.");
    } finally {
      setSaving(false);
    }
  };

  if (state.loading && !state.data) return <AdminLoading label="Loading team content…" />;
  if (state.error && !state.data) return <AdminError error={state.error} onRetry={state.reload} />;

  return (
    <>
      <AdminPageHead
        title="Team Content"
        description="Edit the About Our Team page: who you are, your mission, how you work, your approach and what clients can expect."
      />
      <form className="panel" onSubmit={onSubmit} noValidate>
        <div className="panel-head">
          <div>
            <h2>About Our Team content</h2>
            <p>Paragraph breaks are preserved on the public page.</p>
          </div>
          <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
            {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} Save changes
          </button>
        </div>
        <div className="panel-body form-stack">
          {formError && <FormAlert kind="error">{formError}</FormAlert>}

          <div>
            <div className="form-section-title">Who We Are</div>
            <div className="form-stack">
              <div className="field">
                <label htmlFor="team-who-title">Section title *</label>
                <input id="team-who-title" className="input" value={form.who_title} onChange={(e) => set("who_title", e.target.value)} aria-invalid={Boolean(errors.who_title) || undefined} />
                <FieldError message={errors.who_title} />
              </div>
              <div className="field">
                <label htmlFor="team-who-body">Who We Are content *</label>
                <textarea id="team-who-body" className="textarea" rows={10} value={form.who_body} onChange={(e) => set("who_body", e.target.value)} aria-invalid={Boolean(errors.who_body) || undefined} />
                <span className="hint">Separate paragraphs with a blank line. Minimum 30 characters.</span>
                <FieldError message={errors.who_body} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">Our Mission</div>
            <div className="form-stack">
              <div className="field">
                <label htmlFor="team-mission-title">Mission title *</label>
                <input id="team-mission-title" className="input" value={form.mission_title} onChange={(e) => set("mission_title", e.target.value)} aria-invalid={Boolean(errors.mission_title) || undefined} />
                <FieldError message={errors.mission_title} />
              </div>
              <div className="field">
                <label htmlFor="team-mission-body">Mission content *</label>
                <textarea id="team-mission-body" className="textarea" rows={10} value={form.mission_body} onChange={(e) => set("mission_body", e.target.value)} aria-invalid={Boolean(errors.mission_body) || undefined} />
                <span className="hint">Separate paragraphs with a blank line. Minimum 30 characters.</span>
                <FieldError message={errors.mission_body} />
              </div>
            </div>
          </div>

          <div>
            <div className="form-section-title">How We Work</div>
            <ListEditor
              items={form.how_we_work}
              onChange={(items) => set("how_we_work", items)}
              placeholder="Describe a principle or working habit…"
              addLabel="Add point"
              textarea
              error={errors.how_we_work}
            />
          </div>

          <div>
            <div className="form-section-title">Our Approach</div>
            <ListEditor
              items={form.approach}
              onChange={(items) => set("approach", items)}
              placeholder="Add an approach step, e.g. Discover requirements…"
              addLabel="Add step"
              error={errors.approach}
            />
            <span className="hint" style={{ display: "block", marginTop: "0.4rem" }}>Shown as numbered steps in order.</span>
          </div>

          <div>
            <div className="form-section-title">What Clients Can Expect</div>
            <ListEditor
              items={form.expectations}
              onChange={(items) => set("expectations", items)}
              placeholder="Add an expectation…"
              addLabel="Add expectation"
              textarea
              error={errors.expectations}
            />
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", borderTop: "1px solid var(--line)", paddingTop: "1rem" }}>
            <button type="submit" className={`btn btn-primary${saving ? " is-busy" : ""}`} disabled={saving}>
              {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} Save changes
            </button>
          </div>
        </div>
      </form>
    </>
  );
}
