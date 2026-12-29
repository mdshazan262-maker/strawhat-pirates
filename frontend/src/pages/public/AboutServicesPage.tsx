import { Link, useOutletContext } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Quote, Sparkles } from "lucide-react";
import type { PublicOutletContext } from "../../components/PublicLayout";
import { IntroStepper } from "../../components/IntroStepper";
import { EmptyState, EntityIcon, ErrorBlock, LoadingBlock, Reveal } from "../../components/ui";
import { Paragraphs } from "../../components/PublicBits";
import { useAsync, useSeo } from "../../lib/hooks";
import { publicApi } from "../../lib/api";
import type { ComboPackage, ServiceCategory, Testimonial } from "../../lib/types";

function PackageCta({ pkg }: { pkg: ComboPackage }) {
  const label = pkg.cta_label || "Request a custom solution";
  const url = pkg.cta_url || "/contact";
  if (url.startsWith("/")) {
    return (
      <Link to={url} className="btn btn-primary btn-sm">
        {label} <ArrowUpRight size={15} aria-hidden="true" />
      </Link>
    );
  }
  if (url.startsWith("http://") || url.startsWith("https://")) {
    return (
      <a href={url} className="btn btn-primary btn-sm" target="_blank" rel="noopener noreferrer">
        {label} <ArrowUpRight size={15} aria-hidden="true" />
      </a>
    );
  }
  return null;
}

export function PackageGrid({ packages }: { packages: ComboPackage[] }) {
  return (
    <div className="package-grid">
      {packages.map((pkg, index) => (
        <Reveal key={pkg.id} delay={Math.min(index * 0.05, 0.3)} as="article" className="holo-card package-card">
          <span className="badge badge-violet" style={{ width: "fit-content" }}>
            {pkg.services.some((s) => s.is_optional) ? "Customisable package" : "Combined package"}
          </span>
          <h3>{pkg.title}</h3>
          <p>{pkg.short_description}</p>
          {pkg.description && <p className="package-desc">{pkg.description}</p>}
          {pkg.services.length > 0 && (
            <div className="package-services" aria-label={`Services in ${pkg.title}`}>
              {pkg.services.map((service) => (
                <Link key={service.id} to={`/services/${service.slug}`} className="chip">
                  {service.name}
                  {service.is_optional && <span className="soft" style={{ fontSize: "0.68rem" }}>optional</span>}
                </Link>
              ))}
            </div>
          )}
          <PackageCta pkg={pkg} />
        </Reveal>
      ))}
    </div>
  );
}

export function AboutServicesPage() {
  const { site } = useOutletContext<PublicOutletContext>();
  const servicesState = useAsync<{ categories: ServiceCategory[] }>((signal) => publicApi.get("/services", signal), []);
  const packagesState = useAsync<{ packages: ComboPackage[] }>((signal) => publicApi.get("/packages", signal), []);
  const testimonialsState = useAsync<{ testimonials: Testimonial[] }>(
    (signal) => publicApi.get("/testimonials", signal),
    [],
  );
  useSeo({
    title: `About Our Services — ${site.settings.team_name}`,
    description: `Explore the services and combined packages offered by ${site.settings.team_name}: software development, AI and automation, and creative production.`,
  });

  return (
    <>
      <section className="page-hero">
        <div className="container-page">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">About Our Services</span>
          </nav>
          <span className="kicker">About Our Services</span>
          <h1 className="display display-lg text-balance">Capabilities built around real requirements.</h1>
          <p className="lead">
            Start with a single service or combine several into a complete package. Every engagement begins by
            understanding the requirement behind the idea.
          </p>
        </div>
      </section>

      <section className="section-tight" aria-labelledby="service-categories">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <div className="section-head">
            <span className="kicker">Explore by category</span>
            <h2 id="service-categories" className="display display-md">
              Service Categories
            </h2>
          </div>
          {servicesState.loading && !servicesState.data ? (
            <LoadingBlock label="Loading services…" />
          ) : servicesState.error ? (
            <ErrorBlock error={servicesState.error} onRetry={servicesState.reload} />
          ) : servicesState.data && servicesState.data.categories.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
              {servicesState.data.categories.map((category, index) => (
                <Reveal key={category.id} delay={index * 0.05}>
                  <article className={`glass category-block accent-${category.accent || "violet"}`}>
                    <div className="category-head">
                      <div className="category-head-left">
                        <div className="icon-tile">
                          <EntityIcon name={category.icon} />
                        </div>
                        <div>
                          <h3>
                            <Link to={`/services/category/${category.slug}`} style={{ color: "inherit" }}>
                              {category.name}
                            </Link>
                          </h3>
                          <p>{category.short_description}</p>
                        </div>
                      </div>
                      <Link to={`/services/category/${category.slug}`} className="btn btn-secondary btn-sm">
                        View category <ArrowRight size={15} aria-hidden="true" />
                      </Link>
                    </div>
                    {category.services && category.services.length > 0 && (
                      <div className="service-mini-grid">
                        {category.services.map((service) => (
                          <Link key={service.id} to={`/services/${service.slug}`} className="service-mini">
                            <h4>
                              <EntityIcon name={service.icon} size={14} />
                              {service.name}
                            </h4>
                            <p>{service.short_description}</p>
                          </Link>
                        ))}
                      </div>
                    )}
                  </article>
                </Reveal>
              ))}
            </div>
          ) : (
            <EmptyState
              title="Services are being prepared"
              description="Our service catalogue is not published yet. Please check back soon or get in touch to discuss your requirement."
            >
              <Link to="/contact" className="btn btn-primary">
                Contact us
              </Link>
            </EmptyState>
          )}
        </div>
      </section>

      <section className="section-tight" aria-labelledby="combined-packages">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <div className="section-head">
            <span className="kicker">Work together</span>
            <h2 id="combined-packages" className="display display-md">
              Combined Packages
            </h2>
            <p>Flexible combinations of services for common goals. Each package can be tailored after a conversation.</p>
          </div>
          {packagesState.loading && !packagesState.data ? (
            <LoadingBlock label="Loading packages…" />
          ) : packagesState.error ? (
            <ErrorBlock error={packagesState.error} onRetry={packagesState.reload} />
          ) : packagesState.data && packagesState.data.packages.length > 0 ? (
            <PackageGrid packages={packagesState.data.packages} />
          ) : (
            <EmptyState
              icon={<Sparkles size={30} />}
              title="Packages are not published yet"
              description="Browse individual services or send us your requirement and we will suggest a suitable combination."
            >
              <Link to="/contact" className="btn btn-primary">
                Request a custom solution
              </Link>
            </EmptyState>
          )}
        </div>
      </section>

      {testimonialsState.data && testimonialsState.data.testimonials.length > 0 && (
        <section className="section-tight" aria-labelledby="testimonials">
          <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            <div className="section-head">
              <span className="kicker">Client feedback</span>
              <h2 id="testimonials" className="display display-md">
                Testimonials
              </h2>
            </div>
            <div className="pillar-grid">
              {testimonialsState.data.testimonials.map((item) => (
                <article key={item.id} className="holo-card pillar-card">
                  <Quote size={22} aria-hidden="true" style={{ color: "var(--accent)" }} />
                  <Paragraphs text={item.quote} compact />
                  <div>
                    <strong style={{ display: "block", color: "#fff" }}>{item.client_name}</strong>
                    <span className="muted" style={{ fontSize: "0.84rem" }}>
                      {[item.client_role, item.company].filter(Boolean).join(" · ")}
                    </span>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>
      )}

      <div className="container-page" style={{ paddingBottom: "2rem" }}>
        <IntroStepper current={3} nextPath="/portfolio" />
      </div>

      <section className="section-tight">
        <div className="container-page">
          <div className="cta-panel">
            <span className="kicker no-rule" style={{ justifyContent: "center" }}>
              Next in the introduction
            </span>
            <h2 className="display display-md">See how these services come together</h2>
            <p>Explore the portfolio to view published projects and case studies.</p>
            <div className="hero-actions">
              <Link to="/portfolio" className="btn btn-primary btn-lg">
                View portfolio <ArrowRight size={18} aria-hidden="true" />
              </Link>
              <Link to="/contact" className="btn btn-secondary btn-lg">
                Start a conversation
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
