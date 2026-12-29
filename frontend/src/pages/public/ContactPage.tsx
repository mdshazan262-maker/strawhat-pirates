import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useOutletContext, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Mail,
  MessageSquareText,
  Phone,
  Send,
  ShieldCheck,
} from "lucide-react";
import type { PublicOutletContext } from "../../components/PublicLayout";
import { SocialIcon, platformLabel } from "../../components/SocialIcon";
import { FieldError, FormAlert, LoadingBlock, Spinner } from "../../components/ui";
import { useAsync, useSeo } from "../../lib/hooks";
import { ApiError, errorMessage, publicApi } from "../../lib/api";
import type { ComboPackage, Service, Testimonial } from "../../lib/types";

interface ContactResponse {
  message: string;
  reference: string;
  id?: string;
}

const CONTACT_METHODS = ["Email", "Phone", "Video call", "Any"];

export function ContactPage() {
  const { site } = useOutletContext<PublicOutletContext>();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const { settings, socials } = site;

  const servicesState = useAsync<{ categories: { services?: Service[] }[] }>(
    (signal) => publicApi.get("/services", signal),
    [],
  );
  const packagesState = useAsync<{ packages: ComboPackage[] }>((signal) => publicApi.get("/packages", signal), []);
  const testimonialsState = useAsync<{ testimonials: Testimonial[] }>(
    (signal) => publicApi.get("/testimonials", signal),
    [],
  );

  useSeo({
    title: `Contact — ${settings.team_name}`,
    description: `Start a conversation with ${settings.team_name}. Share your project requirement through the contact form.`,
  });

  const packageSlug = searchParams.get("package") || "";
  const serviceParam = searchParams.get("service") || "";
  const projectParam = searchParams.get("project") || "";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [serviceInterest, setServiceInterest] = useState(serviceParam);
  const [preferred, setPreferred] = useState("Email");
  const [description, setDescription] = useState("");
  const [website, setWebsite] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<ContactResponse | null>(null);
  const prefilledRef = useRef(false);

  const serviceOptions: string[] = [];
  for (const category of servicesState.data?.categories || []) {
    for (const service of category.services || []) {
      if (!serviceOptions.includes(service.name)) serviceOptions.push(service.name);
    }
  }
  const selectedPackage = packagesState.data?.packages.find((pkg) => pkg.slug === packageSlug);

  useEffect(() => {
    if (prefilledRef.current) return;
    if (packageSlug && !packagesState.data) return;
    prefilledRef.current = true;
    const parts: string[] = [];
    if (selectedPackage) {
      setServiceInterest(selectedPackage.title);
      parts.push(`I'm interested in the ${selectedPackage.title} package.`);
      const included = selectedPackage.services.filter((s) => !s.is_optional).map((s) => s.name);
      const optional = selectedPackage.services.filter((s) => s.is_optional).map((s) => s.name);
      if (included.length > 0) parts.push(`Included services: ${included.join(", ")}.`);
      if (optional.length > 0) parts.push(`Optional services: ${optional.join(", ")}.`);
    } else if (serviceParam) {
      setServiceInterest(serviceParam);
      parts.push(`I'd like to discuss the ${serviceParam} service.`);
    } else if (projectParam) {
      parts.push(`I'd like to discuss a project similar to "${projectParam}".`);
    }
    if (parts.length > 0) setDescription(parts.join("\n\n") + "\n\n");
  }, [packageSlug, serviceParam, projectParam, selectedPackage, packagesState.data]);

  const clearFieldError = (field: string) => {
    setErrors((current) => {
      if (!current[field]) return current;
      const next = { ...current };
      delete next[field];
      return next;
    });
  };

  const validate = (): boolean => {
    const next: Record<string, string> = {};
    if (name.trim().length < 2) next.name = "Enter your name (at least 2 characters).";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) next.email = "Enter a valid email address.";
    if (description.trim().length < 20) next.project_description = "Describe your requirement in at least 20 characters.";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError("");
    if (!validate()) return;
    setSubmitting(true);
    try {
      const response = await publicApi.post<ContactResponse>("/contact", {
        name: name.trim(),
        email: email.trim(),
        company: company.trim(),
        service_interest: serviceInterest.trim(),
        project_description: description.trim(),
        preferred_contact_method: preferred,
        source_page: `${location.pathname}${location.search}`,
        website,
      });
      setResult(response);
    } catch (err) {
      if (err instanceof ApiError) {
        const map: Record<string, string> = {};
        for (const item of err.errors) map[item.field] = item.message;
        setErrors(map);
        setFormError(err.message);
      } else {
        setFormError(errorMessage(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const resetForm = () => {
    setResult(null);
    setDescription("");
    setServiceInterest("");
    setFormError("");
    setErrors({});
    setName("");
    setEmail("");
    setCompany("");
  };

  const formDisabled = !settings.contact_form_enabled;
  const testimonials = testimonialsState.data?.testimonials || [];

  return (
    <>
      <section className="page-hero">
        <div className="container-page">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">Contact</span>
          </nav>
          <span className="kicker">Contact</span>
          <h1 className="display display-lg text-balance">Tell us what you want to build.</h1>
          <p className="lead">
            Share your idea, problem or requirement. We will review it and respond using your preferred contact method.
          </p>
        </div>
      </section>

      <section className="section-tight">
        <div className="container-page">
          <div className="contact-layout">
            <div>
              {result ? (
                <div className="glass content-block" role="status">
                  <div className="icon-tile" style={{ marginBottom: "1rem" }}>
                    <CheckCircle2 size={22} />
                  </div>
                  <span className="kicker">Message received</span>
                  <h2 style={{ fontSize: "clamp(1.4rem, 3vw, 1.9rem)", marginBottom: "0.75rem" }}>
                    Thank you — your enquiry has been recorded.
                  </h2>
                  <p style={{ color: "var(--ink-soft)", lineHeight: 1.75 }}>
                    {result.message || "We have received your message and will review it soon."}
                  </p>
                  <div className="kv-grid" style={{ marginTop: "1.25rem", maxWidth: 420 }}>
                    <div className="kv-item">
                      <div className="k">Reference</div>
                      <div className="v" style={{ fontFamily: "var(--font-mono)", fontSize: "0.82rem" }}>
                        {result.reference}
                      </div>
                    </div>
                    <div className="kv-item">
                      <div className="k">Preferred contact</div>
                      <div className="v">{preferred}</div>
                    </div>
                  </div>
                  <div className="hero-actions" style={{ marginTop: "1.4rem" }}>
                    <button type="button" className="btn btn-primary" onClick={resetForm}>
                      Send another message
                    </button>
                    <Link to="/portfolio" className="btn btn-secondary">
                      Browse portfolio
                    </Link>
                  </div>
                </div>
              ) : (
                <form className="glass content-block" onSubmit={onSubmit} noValidate aria-label="Contact form">
                  <span className="kicker">Project enquiry</span>
                  <h2 style={{ fontSize: "clamp(1.4rem, 3vw, 1.9rem)", marginBottom: "0.4rem" }}>Start a conversation</h2>
                  <p style={{ color: "var(--muted)", fontSize: "0.92rem", marginBottom: "1.25rem" }}>
                    Fields marked with <span aria-hidden="true">*</span> are required.
                  </p>

                  {packageSlug && (
                    <div className="info-callout" style={{ marginBottom: "1rem" }}>
                      <ShieldCheck size={18} aria-hidden="true" />
                      <div>
                        {selectedPackage ? (
                          <>
                            Enquiring about the <strong>{selectedPackage.title}</strong> package. You can edit the
                            message below before sending.
                          </>
                        ) : packagesState.loading ? (
                          "Loading package details…"
                        ) : (
                          <>
                            The selected package was not found, but you can still send your requirement.{" "}
                            <Link to="/about-services" className="link-inline">
                              Browse packages
                            </Link>
                          </>
                        )}
                      </div>
                    </div>
                  )}

                  {formDisabled && (
                    <FormAlert kind="error">
                      The contact form is temporarily unavailable. Please try again later.
                    </FormAlert>
                  )}
                  {formError && (
                    <FormAlert kind="error">
                      {formError}
                      {Object.keys(errors).length > 0 && (
                        <ul style={{ marginTop: "0.4rem", paddingLeft: "1.1rem", listStyle: "disc" }}>
                          {Object.entries(errors).map(([field, message]) => (
                            <li key={field}>{message}</li>
                          ))}
                        </ul>
                      )}
                    </FormAlert>
                  )}

                  <fieldset disabled={formDisabled || submitting} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
                    <div className="form-grid">
                      <div className="field">
                        <label htmlFor="contact-name">
                          Your name <span aria-hidden="true">*</span>
                        </label>
                        <input
                          id="contact-name"
                          className="input"
                          autoComplete="name"
                          value={name}
                          onChange={(event) => {
                            setName(event.target.value);
                            clearFieldError("name");
                          }}
                          aria-invalid={errors.name ? "true" : undefined}
                          aria-describedby={errors.name ? "contact-name-error" : undefined}
                          required
                        />
                        <span id="contact-name-error">
                          <FieldError message={errors.name} />
                        </span>
                      </div>
                      <div className="field">
                        <label htmlFor="contact-email">
                          Email address <span aria-hidden="true">*</span>
                        </label>
                        <input
                          id="contact-email"
                          className="input"
                          type="email"
                          autoComplete="email"
                          value={email}
                          onChange={(event) => {
                            setEmail(event.target.value);
                            clearFieldError("email");
                          }}
                          aria-invalid={errors.email ? "true" : undefined}
                          required
                        />
                        <FieldError message={errors.email} />
                      </div>
                      <div className="field">
                        <label htmlFor="contact-company">Company or organisation</label>
                        <input
                          id="contact-company"
                          className="input"
                          autoComplete="organization"
                          value={company}
                          onChange={(event) => setCompany(event.target.value)}
                        />
                      </div>
                      <div className="field">
                        <label htmlFor="contact-service">Service or package of interest</label>
                        <input
                          id="contact-service"
                          className="input"
                          list="contact-service-options"
                          placeholder="e.g. Web Development or a package name"
                          value={serviceInterest}
                          onChange={(event) => setServiceInterest(event.target.value)}
                        />
                        <datalist id="contact-service-options">
                          {(packagesState.data?.packages || []).map((pkg) => (
                            <option key={pkg.id} value={pkg.title} />
                          ))}
                          {serviceOptions.map((nameOption) => (
                            <option key={nameOption} value={nameOption} />
                          ))}
                        </datalist>
                      </div>
                      <div className="field">
                        <label htmlFor="contact-preferred">Preferred contact method</label>
                        <select
                          id="contact-preferred"
                          className="select"
                          value={preferred}
                          onChange={(event) => setPreferred(event.target.value)}
                        >
                          {CONTACT_METHODS.map((method) => (
                            <option key={method} value={method}>
                              {method}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="field span-2">
                        <label htmlFor="contact-description">
                          Project requirement <span aria-hidden="true">*</span>
                        </label>
                        <textarea
                          id="contact-description"
                          className="textarea"
                          rows={7}
                          placeholder="What are you trying to build or improve? Include goals, features and any timeline you have in mind."
                          value={description}
                          onChange={(event) => {
                            setDescription(event.target.value);
                            clearFieldError("project_description");
                          }}
                          aria-invalid={errors.project_description ? "true" : undefined}
                          required
                        />
                        <span className="hint" style={{ display: "flex", justifyContent: "space-between", gap: "1rem" }}>
                          <span>At least 20 characters.</span>
                          <span className="mono">{description.trim().length} / 5000</span>
                        </span>
                        <FieldError message={errors.project_description} />
                      </div>
                    </div>

                    <div className="hp-field" aria-hidden="true">
                      <label htmlFor="contact-website">Leave this field empty</label>
                      <input
                        id="contact-website"
                        name="website"
                        tabIndex={-1}
                        autoComplete="off"
                        value={website}
                        onChange={(event) => setWebsite(event.target.value)}
                      />
                    </div>

                    <div className="hero-actions" style={{ marginTop: "1.25rem" }}>
                      <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
                        {submitting ? <Spinner /> : <Send size={17} aria-hidden="true" />}
                        {submitting ? "Sending…" : "Send enquiry"}
                      </button>
                      <span className="muted" style={{ fontSize: "0.82rem", display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                        <ShieldCheck size={14} aria-hidden="true" /> Your details are only used to respond to this enquiry.
                      </span>
                    </div>
                  </fieldset>
                </form>
              )}
            </div>

            <aside className="contact-aside" aria-label="Contact details">
              <div className="aside-card glass">
                <h3>Contact details</h3>
                {settings.contact_email && (
                  <div className="contact-row">
                    <Mail size={18} aria-hidden="true" />
                    <div>
                      <span className="k">Email</span>
                      <a href={`mailto:${settings.contact_email}`} className="link-inline" style={{ overflowWrap: "anywhere" }}>
                        {settings.contact_email}
                      </a>
                    </div>
                  </div>
                )}
                {settings.contact_phone && (
                  <div className="contact-row">
                    <Phone size={18} aria-hidden="true" />
                    <div>
                      <span className="k">Phone</span>
                      <a href={`tel:${settings.contact_phone.replace(/[^+\d]/g, "")}`}>{settings.contact_phone}</a>
                    </div>
                  </div>
                )}
                {settings.contact_notes && (
                  <div className="contact-row">
                    <MessageSquareText size={18} aria-hidden="true" />
                    <div>
                      <span className="k">Notes</span>
                      <span className="soft" style={{ fontSize: "0.9rem", lineHeight: 1.65 }}>{settings.contact_notes}</span>
                    </div>
                  </div>
                )}
                <div className="contact-row">
                  <Clock size={18} aria-hidden="true" />
                  <div>
                    <span className="k">Response</span>
                    <span className="soft" style={{ fontSize: "0.9rem", lineHeight: 1.65 }}>
                      We review every enquiry and reply using the contact method you choose. No response time is guaranteed.
                    </span>
                  </div>
                </div>
              </div>

              {socials.length > 0 && (
                <div className="aside-card glass">
                  <h3>Profiles</h3>
                  <div className="aside-links">
                    {socials.map((social) => (
                      <a
                        key={social.id}
                        className="aside-link"
                        href={social.profile_url}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                      >
                        <SocialIcon name={social.icon || social.platform} size={17} />
                        <span>{social.display_name || platformLabel(social.platform)}</span>
                        <ArrowUpRight size={15} aria-hidden="true" />
                      </a>
                    ))}
                  </div>
                </div>
              )}

              {testimonials.length > 0 && (
                <div className="aside-card glass">
                  <h3>What clients say</h3>
                  <blockquote className="soft" style={{ fontSize: "0.92rem", lineHeight: 1.7, fontStyle: "italic" }}>
                    “{testimonials[0].quote}”
                  </blockquote>
                  <p className="muted" style={{ fontSize: "0.84rem" }}>
                    — {testimonials[0].client_name}
                    {testimonials[0].company ? `, ${testimonials[0].company}` : ""}
                  </p>
                </div>
              )}

              {servicesState.loading && !servicesState.data && !formDisabled && (
                <LoadingBlock label="Loading service names…" />
              )}
            </aside>
          </div>
        </div>
      </section>
    </>
  );
}
