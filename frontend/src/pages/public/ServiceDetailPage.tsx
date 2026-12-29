import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, ArrowUpRight, CheckCircle2, HelpCircle, Plus, Sparkles } from "lucide-react";
import { useAsync, useSeo } from "../../lib/hooks";
import { publicApi } from "../../lib/api";
import type { Service } from "../../lib/types";
import { EmptyState, EntityIcon, ErrorBlock, LoadingBlock, Reveal } from "../../components/ui";
import { Paragraphs, TickList } from "../../components/PublicBits";
import { ProjectCard } from "../../components/ProjectCard";

export function ServiceDetailPage() {
  const { slug = "" } = useParams();
  const state = useAsync<{ service: Service }>(
    (signal) => publicApi.get(`/services/${encodeURIComponent(slug)}`, signal),
    [slug],
  );
  const service = state.data?.service;
  useSeo({
    title: service?.meta_title || (service ? `${service.name} — Services` : "Service"),
    description: service?.meta_description || service?.short_description,
  });

  if (state.loading && !state.data) {
    return (
      <div className="container-page">
        <LoadingBlock label="Loading service…" />
      </div>
    );
  }
  if (state.error || !service) {
    return (
      <div className="container-page section-tight">
        <ErrorBlock
          error={state.error || new Error("Service not found.")}
          onRetry={state.reload}
          title="We couldn't open this service"
        />
        <div style={{ textAlign: "center", marginTop: "1.5rem" }}>
          <Link to="/about-services" className="btn btn-secondary">
            <ArrowLeft size={16} aria-hidden="true" /> All services
          </Link>
        </div>
      </div>
    );
  }

  const category = service.category;
  const accent = category?.accent || "violet";
  const related = service.related_services || [];
  const relatedProjects = service.related_projects || [];

  return (
    <>
      <section className={`page-hero accent-${accent}`}>
        <div className="container-page">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <Link to="/about-services">Services</Link>
            {category && (
              <>
                <span aria-hidden="true">/</span>
                <Link to={`/services/category/${category.slug}`}>{category.name}</Link>
              </>
            )}
            <span aria-hidden="true">/</span>
            <span aria-current="page">{service.name}</span>
          </nav>
          <div style={{ display: "flex", alignItems: "flex-start", gap: "1rem", flexWrap: "wrap" }}>
            <div className="icon-tile lg">
              <EntityIcon name={service.icon} size={28} />
            </div>
            <div style={{ minWidth: 0 }}>
              {category && (
                <Link to={`/services/category/${category.slug}`} className="kicker">
                  {category.name}
                </Link>
              )}
              <h1 className="display display-lg text-balance">{service.name}</h1>
            </div>
          </div>
          {service.tagline && <p className="lead">{service.tagline}</p>}
          <p className="soft" style={{ marginTop: "0.75rem", maxWidth: "72ch", fontSize: "1rem", lineHeight: 1.75 }}>
            {service.short_description}
          </p>
          <div className="hero-actions" style={{ marginTop: "1.25rem" }}>
            <Link to={`/contact?service=${encodeURIComponent(service.name)}`} className="btn btn-primary">
              Discuss this service <ArrowUpRight size={17} aria-hidden="true" />
            </Link>
            {category && (
              <Link to={`/services/category/${category.slug}`} className="btn btn-secondary">
                <ArrowLeft size={16} aria-hidden="true" /> {category.name}
              </Link>
            )}
          </div>
        </div>
      </section>

      <section className="section-tight">
        <div className="container-page">
          <div className="detail-grid">
            <div className="detail-main">
              <Reveal>
                <div className="content-block glass">
                  <span className="kicker">Introduction</span>
                  <h2>About this service</h2>
                  <Paragraphs text={service.intro} />
                </div>
              </Reveal>

              {service.what_is && (
                <Reveal>
                  <div className="content-block glass">
                    <span className="kicker">What it is</span>
                    <h2>Understanding {service.name}</h2>
                    <Paragraphs text={service.what_is} />
                  </div>
                </Reveal>
              )}

              {service.what_we_can_build.length > 0 && (
                <Reveal>
                  <div className="content-block glass">
                    <span className="kicker">Possibilities</span>
                    <h2>What We Can Build</h2>
                    <div className="tick-grid">
                      {service.what_we_can_build.map((item, index) => (
                        <div key={index} style={{ display: "flex", gap: "0.65rem", alignItems: "flex-start" }}>
                          <span className="tick" aria-hidden="true" style={{ marginTop: 2 }}>
                            <CheckCircle2 />
                          </span>
                          <span className="soft" style={{ lineHeight: 1.65 }}>
                            {item}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </Reveal>
              )}

              {service.problems.length > 0 && (
                <Reveal>
                  <div className="content-block glass">
                    <span className="kicker">Where it helps</span>
                    <h2>Problems It Solves</h2>
                    <TickList items={service.problems} />
                  </div>
                </Reveal>
              )}

              {(service.capabilities.length > 0 || service.deliverables.length > 0) && (
                <Reveal>
                  <div className="content-block glass">
                    <span className="kicker">Scope</span>
                    <h2>Capabilities & Deliverables</h2>
                    <div className="two-col" style={{ alignItems: "start" }}>
                      {service.capabilities.length > 0 && (
                        <div>
                          <h3>Capabilities</h3>
                          <TickList items={service.capabilities} />
                        </div>
                      )}
                      {service.deliverables.length > 0 && (
                        <div>
                          <h3>Deliverables</h3>
                          <TickList items={service.deliverables} />
                        </div>
                      )}
                    </div>
                  </div>
                </Reveal>
              )}

              {service.faqs.length > 0 && (
                <Reveal>
                  <div className="content-block glass">
                    <span className="kicker">Questions</span>
                    <h2>Frequently Asked Questions</h2>
                    <div className="faq-list">
                      {service.faqs.map((faq, index) => (
                        <details className="faq-item" key={index}>
                          <summary>
                            <span style={{ display: "flex", alignItems: "flex-start", gap: "0.6rem" }}>
                              <HelpCircle size={16} aria-hidden="true" style={{ marginTop: 3, flex: "none", color: "#a5f3fc" }} />
                              {faq.question}
                            </span>
                            <Plus size={16} className="faq-icon" aria-hidden="true" />
                          </summary>
                          <div className="faq-answer">{faq.answer}</div>
                        </details>
                      ))}
                    </div>
                  </div>
                </Reveal>
              )}
            </div>

            <aside className="detail-aside" aria-label="Service summary and related links">
              <div className="aside-card glass">
                <h3>Start a project</h3>
                <p>Tell us what you want to build or improve. We will review the requirement and respond with next steps.</p>
                <Link to={`/contact?service=${encodeURIComponent(service.name)}`} className="btn btn-primary btn-block">
                  Request this service <ArrowUpRight size={16} aria-hidden="true" />
                </Link>
              </div>

              {service.technologies && service.technologies.length > 0 && (
                <div className="aside-card glass">
                  <h3>Technologies</h3>
                  <div className="pill-list">
                    {service.technologies.map((tech) => (
                      <span key={tech.id} className="tech-chip">
                        <span
                          className="tech-dot"
                          style={/^#[0-9a-fA-F]{3,8}$/.test(tech.color) ? { background: tech.color } : undefined}
                        />
                        {tech.name}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {category && (
                <div className="aside-card glass">
                  <h3>Category</h3>
                  <div className="aside-links">
                    <Link to={`/services/category/${category.slug}`} className="aside-link">
                      <EntityIcon name={category.icon} size={16} />
                      <span>{category.name}</span>
                      <ArrowRight size={15} aria-hidden="true" />
                    </Link>
                    <Link to="/about-services" className="aside-link">
                      <Sparkles size={16} aria-hidden="true" />
                      <span>All services</span>
                      <ArrowRight size={15} aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              )}
            </aside>
          </div>
        </div>
      </section>

      {related.length > 0 && (
        <section className="section-tight" aria-labelledby="related-services">
          <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            <div className="section-head">
              <span className="kicker">Related services</span>
              <h2 id="related-services" className="display display-md">
                More in {category?.name || "this category"}
              </h2>
            </div>
            <div className="pillar-grid">
              {related.map((item, index) => (
                <Reveal key={item.id} delay={index * 0.05}>
                  <article className={`holo-card pillar-card accent-${accent}`}>
                    <div className="icon-tile sm">
                      <EntityIcon name={item.icon} size={19} />
                    </div>
                    <h3>{item.name}</h3>
                    <p>{item.short_description}</p>
                    <Link to={`/services/${item.slug}`} className="pillar-link">
                      View service <ArrowRight size={15} aria-hidden="true" />
                    </Link>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>
      )}

      {relatedProjects.length > 0 && (
        <section className="section-tight" aria-labelledby="related-projects">
          <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            <div className="section-head">
              <span className="kicker">Portfolio</span>
              <h2 id="related-projects" className="display display-md">
                Related Projects
              </h2>
            </div>
            <div className="project-grid">
              {relatedProjects.map((project) => (
                <ProjectCard key={project.id} project={project} />
              ))}
            </div>
          </div>
        </section>
      )}

      {related.length === 0 && relatedProjects.length === 0 && (
        <section className="section-tight">
          <div className="container-page">
            <EmptyState
              icon={<Sparkles size={30} />}
              title="Have a question about this service?"
              description="Every project starts with a conversation. Share your requirement and we will help you decide whether this service fits."
            >
              <Link to="/contact" className="btn btn-primary">
                Contact us <ArrowUpRight size={16} aria-hidden="true" />
              </Link>
            </EmptyState>
          </div>
        </section>
      )}
    </>
  );
}
