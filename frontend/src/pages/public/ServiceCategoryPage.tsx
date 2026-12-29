import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, ArrowUpRight, Sparkles } from "lucide-react";
import { useAsync, useSeo } from "../../lib/hooks";
import { publicApi } from "../../lib/api";
import type { ServiceCategoryDetail } from "../../lib/types";
import { EmptyState, EntityIcon, ErrorBlock, LoadingBlock, Reveal } from "../../components/ui";
import { Paragraphs } from "../../components/PublicBits";

export function CategoryChips({ categories }: { categories: { id: string; name: string; slug: string }[] }) {
  if (categories.length === 0) return null;
  return (
    <div className="pill-list">
      {categories.map((category) => (
        <Link key={category.id} to={`/services/category/${category.slug}`} className="chip">
          {category.name}
        </Link>
      ))}
    </div>
  );
}

export function ServiceCategoryPage() {
  const { slug = "" } = useParams();
  const state = useAsync<ServiceCategoryDetail>(
    (signal) => publicApi.get(`/services/categories/${encodeURIComponent(slug)}`, signal),
    [slug],
  );
  const category = state.data?.category;
  useSeo({
    title: category ? `${category.name} — Services` : "Service Category",
    description: category?.short_description || category?.description,
  });

  if (state.loading && !state.data) return <div className="container-page"><LoadingBlock label="Loading category…" /></div>;
  if (state.error || !category) {
    return (
      <div className="container-page section-tight">
        <ErrorBlock
          error={state.error || new Error("Service category not found.")}
          onRetry={state.reload}
          title="We couldn't open this service category"
        />
        <div style={{ textAlign: "center", marginTop: "1.5rem" }}>
          <Link to="/about-services" className="btn btn-secondary">
            <ArrowLeft size={16} aria-hidden="true" /> All services
          </Link>
        </div>
      </div>
    );
  }

  const services = category.services || [];
  const others = state.data?.other_categories || [];

  return (
    <>
      <section className={`page-hero accent-${category.accent || "violet"}`}>
        <div className="container-page">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <Link to="/about-services">Services</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">{category.name}</span>
          </nav>
          <div style={{ display: "flex", alignItems: "flex-start", gap: "1rem" }}>
            <div className="icon-tile lg" style={{ marginBottom: "0.5rem" }}>
              <EntityIcon name={category.icon} size={28} />
            </div>
            <div>
              <span className="kicker">Service Category</span>
              <h1 className="display display-lg text-balance">{category.name}</h1>
            </div>
          </div>
          <p className="lead">{category.short_description}</p>
          {category.description && (
            <div style={{ maxWidth: "72ch", marginTop: "0.5rem" }}>
              <Paragraphs text={category.description} compact />
            </div>
          )}
        </div>
      </section>

      <section className="section-tight" aria-labelledby="category-services">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <div className="section-head">
            <span className="kicker">Inside this category</span>
            <h2 id="category-services" className="display display-md">
              {services.length > 0 ? `${services.length} service${services.length === 1 ? "" : "s"}` : "Services"}
            </h2>
          </div>
          {services.length > 0 ? (
            <div className="project-grid">
              {services.map((service, index) => (
                <Reveal key={service.id} delay={Math.min(index * 0.05, 0.3)}>
                  <article className={`holo-card pillar-card accent-${category.accent || "violet"}`} style={{ height: "100%" }}>
                    <div className="icon-tile">
                      <EntityIcon name={service.icon} size={22} />
                    </div>
                    <h3>{service.name}</h3>
                    {service.tagline && <p style={{ color: "#c7d2fe", fontSize: "0.86rem" }}>{service.tagline}</p>}
                    <p>{service.short_description}</p>
                    <Link to={`/services/${service.slug}`} className="pillar-link">
                      View service <ArrowRight size={15} aria-hidden="true" />
                    </Link>
                  </article>
                </Reveal>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={<Sparkles size={30} />}
              title="No services published in this category yet"
              description="This category is live, but its individual services are still being prepared. Tell us what you need and we will respond."
            >
              <Link to="/contact" className="btn btn-primary">
                Contact us <ArrowUpRight size={16} aria-hidden="true" />
              </Link>
            </EmptyState>
          )}
        </div>
      </section>

      {others.length > 0 && (
        <section className="section-tight" aria-labelledby="other-categories">
          <div className="container-page">
            <div className="content-block glass">
              <span className="kicker">Keep browsing</span>
              <h2 id="other-categories">Other Service Categories</h2>
              <CategoryChips categories={others} />
            </div>
          </div>
        </section>
      )}

      <section className="section-tight">
        <div className="container-page">
          <div className="cta-panel">
            <span className="kicker no-rule" style={{ justifyContent: "center" }}>
              Have a requirement?
            </span>
            <h2 className="display display-md">Let's find the right service mix</h2>
            <p>Share the problem you want to solve and we will explore the most practical way to build it.</p>
            <div className="hero-actions">
              <Link to="/contact" className="btn btn-primary btn-lg">
                Start a conversation <ArrowUpRight size={18} aria-hidden="true" />
              </Link>
              <Link to="/about-services" className="btn btn-secondary btn-lg">
                All services
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
