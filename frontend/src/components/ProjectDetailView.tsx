import { useCallback, useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Code2,
  Copy,
  Check,
  ExternalLink,
  FolderKanban,
  ImageOff,
  Link2,
  PlayCircle,
  Quote,
  Share2,
  Sparkles,
  Target,
  X,
} from "lucide-react";
import type { ProjectDetail, PublicSite } from "../lib/types";
import { formatDate, formatHours, statusLabel } from "../lib/format";
import { useBodyLock, useCopy } from "../lib/hooks";
import { ProjectCard } from "./ProjectCard";
import { statusBadgeClass } from "./PublicBits";

function paragraphs(text: string): string[] {
  return text
    .split(/\n{2,}/)
    .map((part) => part.trim())
    .filter(Boolean);
}

function Prose({ text }: { text: string }) {
  const parts = paragraphs(text);
  return (
    <>
      {parts.map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </>
  );
}

function MetaBox({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) {
  return (
    <div className="meta-box">
      <div className="k">{label}</div>
      <div className="v">{value}</div>
      {sub && <div className="s">{sub}</div>}
    </div>
  );
}

export function ProjectDetailView({ project, site, preview = false }: { project: ProjectDetail; site: PublicSite; preview?: boolean }) {
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const { copied, copy } = useCopy();
  const publicPath = `/projects/${project.slug}`;
  const absoluteUrl = typeof window !== "undefined" ? `${window.location.origin}${publicPath}` : publicPath;
  const approvedLinks = project.links.filter((link) => link.is_approved);
  const gallery = project.gallery || [];
  const cover = project.cover;

  useBodyLock(lightboxIndex !== null);

  const closeLightbox = useCallback(() => setLightboxIndex(null), []);
  const stepLightbox = useCallback(
    (delta: number) => {
      setLightboxIndex((current) => {
        if (current === null || gallery.length === 0) return current;
        return (current + delta + gallery.length) % gallery.length;
      });
    },
    [gallery.length],
  );

  useEffect(() => {
    if (lightboxIndex === null) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") closeLightbox();
      if (event.key === "ArrowRight") stepLightbox(1);
      if (event.key === "ArrowLeft") stepLightbox(-1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lightboxIndex, closeLightbox, stepLightbox]);

  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({ title: project.title, text: project.short_description, url: absoluteUrl });
        return;
      } catch {
        // User dismissed the share sheet; fall back to copying below.
      }
    }
    await copy(absoluteUrl);
  };

  const metaBoxes: ReactNode[] = [];
  metaBoxes.push(<MetaBox key="category" label="Category" value={project.category?.name || "Uncategorised"} />);
  metaBoxes.push(<MetaBox key="status" label="Status" value={statusLabel(project.status)} />);
  if (project.calendar_days !== null && project.calendar_days !== undefined) {
    metaBoxes.push(
      <MetaBox
        key="timeline"
        label="Timeline"
        value={`${project.calendar_days} day${project.calendar_days === 1 ? "" : "s"}`}
        sub={
          project.start_date || project.completion_date
            ? [project.start_date ? formatDate(project.start_date) : null, project.completion_date ? formatDate(project.completion_date) : null]
                .filter(Boolean)
                .join(" – ")
            : undefined
        }
      />,
    );
  }
  if (project.working_hours !== null && project.working_hours !== undefined) {
    metaBoxes.push(
      <MetaBox
        key="hours"
        label={project.hours_type === "estimated" ? "Estimated effort" : "Working hours"}
        value={formatHours(project.working_hours, project.hours_type)}
      />,
    );
  }

  const lightboxItem = lightboxIndex !== null ? gallery[lightboxIndex] : null;

  return (
    <div className="container-page">
      <div className="breadcrumb" style={{ paddingTop: "1.25rem" }}>
        <Link to="/">Home</Link>
        <ChevronRight aria-hidden="true" />
        <Link to="/portfolio">Portfolio</Link>
        <ChevronRight aria-hidden="true" />
        <span aria-current="page" style={{ color: "var(--ink-soft)" }}>
          {project.title}
        </span>
      </div>

      <article>
        <header className="project-hero">
          <div className="project-hero-media">
            {cover && cover.media_type === "image" ? (
              <img src={cover.url} alt={cover.alt_text || `${project.title} cover image`} />
            ) : cover && cover.media_type === "video" ? (
              <video
                src={cover.url}
                poster={cover.thumbnail_url || undefined}
                controls
                playsInline
                preload="metadata"
                aria-label={`${project.title} cover video`}
              />
            ) : (
              <div className="cover-placeholder" aria-hidden="true">
                <FolderKanban />
              </div>
            )}
            <div className="project-hero-overlay" aria-hidden="true" />
          </div>
          <div className="project-hero-content">
            <div className="project-hero-badges">
              {preview && (
                <span className={`badge ${project.publication_state === "published" ? "badge-emerald" : "badge-amber"}`}>
                  Preview · {statusLabel(project.publication_state)}
                </span>
              )}
              {project.is_featured && (
                <span className="badge badge-amber">
                  <Sparkles size={11} aria-hidden="true" /> Featured
                </span>
              )}
              <span className={`badge ${statusBadgeClass(project.status)}`}>{statusLabel(project.status)}</span>
              {project.category && <span className="badge badge-violet">{project.category.name}</span>}
            </div>
            <h1 className="display">{project.title}</h1>
            <p className="lead">{project.short_description}</p>
            {!preview && (
              <div className="hero-actions" style={{ marginTop: "0.25rem" }}>
                <Link to={`/contact?project=${encodeURIComponent(project.title)}`} className="btn btn-primary">
                  Start a similar project <ArrowUpRight size={17} aria-hidden="true" />
                </Link>
                <Link to="/portfolio" className="btn btn-secondary">
                  <ArrowLeft size={16} aria-hidden="true" /> All projects
                </Link>
              </div>
            )}
          </div>
        </header>

        <div className="container-page" style={{ paddingInline: 0 }}>
          <div className="project-meta-grid">{metaBoxes}</div>
        </div>

        <div className="article-layout">
          <div className="article-main">
            {project.overview && (
              <section className="content-block glass" aria-labelledby="project-overview">
                <span className="kicker">Overview</span>
                <h2 id="project-overview">Project Overview</h2>
                <Prose text={project.overview} />
                {project.objectives.length > 0 && (
                  <>
                    <h3 style={{ marginTop: "1.4rem" }}>Objectives</h3>
                    <ul className="check-list">
                      {project.objectives.map((item, index) => (
                        <li key={index}>
                          <span className="tick" aria-hidden="true">
                            <Target />
                          </span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </section>
            )}

            {project.challenge && (
              <section className="content-block glass" aria-labelledby="project-challenge">
                <span className="kicker">The Challenge</span>
                <h2 id="project-challenge">What Needed to Be Solved</h2>
                <Prose text={project.challenge} />
              </section>
            )}

            {project.solution && (
              <section className="content-block glass" aria-labelledby="project-solution">
                <span className="kicker">Our Solution</span>
                <h2 id="project-solution">How We Approached It</h2>
                <Prose text={project.solution} />
                {project.features.length > 0 && (
                  <>
                    <h3 style={{ marginTop: "1.6rem", marginBottom: "0.9rem" }}>Key Features</h3>
                    <div className="feature-grid">
                      {project.features.map((feature, index) => (
                        <div className="feature-item" key={index}>
                          <span className="num">FEATURE {String(index + 1).padStart(2, "0")}</span>
                          <h3>{feature.title}</h3>
                          {feature.description && <p>{feature.description}</p>}
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </section>
            )}

            {project.outcome && (
              <section className="content-block glass" aria-labelledby="project-outcome">
                <span className="kicker">Project Outcome</span>
                <h2 id="project-outcome">The Result</h2>
                <Prose text={project.outcome} />
              </section>
            )}

            {gallery.length > 0 && (
              <section className="content-block glass" aria-labelledby="project-gallery">
                <span className="kicker">Gallery</span>
                <h2 id="project-gallery">Inside the Project</h2>
                <div className="gallery-grid">
                  {gallery.map((item, index) => {
                    const caption = item.caption || item.media.title || `${project.title} image ${index + 1}`;
                    return (
                      <button
                        type="button"
                        className="gallery-item"
                        key={item.id}
                        onClick={() => setLightboxIndex(index)}
                        aria-label={`Open gallery item ${index + 1}: ${caption}`}
                      >
                        {item.media.media_type === "video" ? (
                          <>
                            {item.media.thumbnail_url ? (
                              <img src={item.media.thumbnail_url} alt={item.alt_text || caption} loading="lazy" />
                            ) : (
                              <video src={item.media.url} muted playsInline preload="metadata" aria-hidden="true" />
                            )}
                            <span className="play-badge" aria-hidden="true">
                              <span>
                                <PlayCircle size={26} />
                              </span>
                            </span>
                          </>
                        ) : (
                          <img src={item.media.url} alt={item.alt_text || caption} loading="lazy" />
                        )}
                        {item.caption && <span className="gallery-cap">{item.caption}</span>}
                      </button>
                    );
                  })}
                </div>
              </section>
            )}
          </div>

          <aside className="article-side" aria-label="Project details and links">
            {approvedLinks.length > 0 && (
              <div className="aside-card glass">
                <h3>Project Links</h3>
                <div className="link-list">
                  {approvedLinks.map((link, index) => {
                    const Icon = link.link_type === "source" ? Code2 : link.link_type === "demo" ? PlayCircle : link.link_type === "live" ? ExternalLink : Link2;
                    return (
                      <a
                        key={link.id || index}
                        className="link-item"
                        href={link.url}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                      >
                        <span className="lt">
                          <Icon size={16} aria-hidden="true" />
                          <span>{link.label}</span>
                        </span>
                        <ArrowUpRight size={15} aria-hidden="true" />
                      </a>
                    );
                  })}
                </div>
              </div>
            )}

            {project.technologies.length > 0 && (
              <div className="aside-card glass">
                <h3>Technologies Used</h3>
                <div className="pill-list">
                  {project.technologies.map((tech) => {
                    const safeColor = /^#[0-9a-fA-F]{3,8}$/.test(tech.color) ? tech.color : undefined;
                    const inner = (
                      <>
                        <span className="tech-dot" style={safeColor ? ({ "--accent": safeColor } as React.CSSProperties) : undefined} />
                        {tech.name}
                      </>
                    );
                    return tech.website_url ? (
                      <a
                        key={tech.id}
                        className="tech-chip"
                        href={tech.website_url}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                      >
                        {inner}
                      </a>
                    ) : (
                      <span key={tech.id} className="tech-chip">
                        {inner}
                      </span>
                    );
                  })}
                </div>
              </div>
            )}

            {project.objectives.length > 0 && (
              <div className="aside-card glass">
                <h3>At a Glance</h3>
                <div className="kv-grid" style={{ gridTemplateColumns: "1fr" }}>
                  {project.completion_date && (
                    <div className="kv-item">
                      <div className="k">Completed</div>
                      <div className="v">{formatDate(project.completion_date)}</div>
                    </div>
                  )}
                  {project.published_at && (
                    <div className="kv-item">
                      <div className="k">Published</div>
                      <div className="v">{formatDate(project.published_at)}</div>
                    </div>
                  )}
                  <div className="kv-item">
                    <div className="k">Category</div>
                    <div className="v">{project.category?.name || "Uncategorised"}</div>
                  </div>
                </div>
              </div>
            )}

            {preview ? (
              <div className="aside-card glass">
                <h3>Preview Mode</h3>
                <p>
                  {project.publication_state === "published"
                    ? "This project is published. Public visitors can open it at the live URL below."
                    : `This project is currently ${project.publication_state}. Only signed-in administrators can see this preview.`}
                </p>
                <span className="code-inline" style={{ overflowWrap: "anywhere" }}>
                  {publicPath}
                </span>
              </div>
            ) : (
              <div className="aside-card glass">
                <h3>Share This Project</h3>
                <p>Send this case study to a teammate or save the link for later.</p>
                <div className="share-row">
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => void copy(absoluteUrl)}>
                    {copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
                    {copied ? "Link copied" : "Copy link"}
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => void handleShare()}>
                    <Share2 size={15} aria-hidden="true" /> Share
                  </button>
                </div>
              </div>
            )}
          </aside>
        </div>
      </article>

      {project.related_projects && project.related_projects.length > 0 && (
        <section className="section-tight" aria-labelledby="related-projects">
          <div className="section-head" style={{ marginBottom: "1.5rem" }}>
            <span className="kicker">Keep exploring</span>
            <h2 id="related-projects" className="display-md">
              More Projects
            </h2>
          </div>
          <div className="project-grid">
            {project.related_projects.map((item) => (
              <ProjectCard key={item.id} project={item} />
            ))}
          </div>
        </section>
      )}

      <section className="section-tight" aria-labelledby="project-cta">
        <div className="cta-panel">
          <span className="kicker no-rule" style={{ justifyContent: "center" }}>
            <Quote size={14} aria-hidden="true" /> Your project could be next
          </span>
          <h2 id="project-cta" className="display">
            Have a similar idea in mind?
          </h2>
          <p>
            Tell {site.settings.team_name} what you want to build. We will review your requirement and explore the right
            combination of services for it.
          </p>
          <div className="hero-actions">
            <Link to={`/contact?project=${encodeURIComponent(project.title)}`} className="btn btn-primary btn-lg">
              Start a conversation <ArrowUpRight size={18} aria-hidden="true" />
            </Link>
            <Link to="/about-services" className="btn btn-secondary btn-lg">
              Explore our services
            </Link>
          </div>
        </div>
      </section>

      {lightboxItem &&
        createPortal(
          <div
            className="lightbox"
            role="dialog"
            aria-modal="true"
            aria-label={`Gallery viewer: ${lightboxItem.caption || lightboxItem.media.title || project.title}`}
            onMouseDown={(event) => {
              if (event.target === event.currentTarget) closeLightbox();
            }}
          >
            <button type="button" className="btn-icon lightbox-close" onClick={closeLightbox} aria-label="Close gallery">
              <X size={20} />
            </button>
            {gallery.length > 1 && (
              <>
                <button type="button" className="btn-icon lightbox-nav prev" onClick={() => stepLightbox(-1)} aria-label="Previous media">
                  <ChevronLeft size={22} />
                </button>
                <button type="button" className="btn-icon lightbox-nav next" onClick={() => stepLightbox(1)} aria-label="Next media">
                  <ChevronRight size={22} />
                </button>
              </>
            )}
            <div className="lightbox-media">
              {lightboxItem.media.media_type === "video" ? (
                <video
                  key={lightboxItem.id}
                  src={lightboxItem.media.url}
                  poster={lightboxItem.media.thumbnail_url || undefined}
                  controls
                  autoPlay
                  playsInline
                />
              ) : (
                <img
                  key={lightboxItem.id}
                  src={lightboxItem.media.url}
                  alt={lightboxItem.alt_text || lightboxItem.caption || `${project.title} gallery image`}
                />
              )}
            </div>
            <div className="lightbox-caption">
              {lightboxItem.caption || lightboxItem.media.title || project.title}
            </div>
            <div className="lightbox-count" aria-live="polite">
              {String((lightboxIndex ?? 0) + 1).padStart(2, "0")} / {String(gallery.length).padStart(2, "0")}
            </div>
          </div>,
          document.body,
        )}
    </div>
  );
}
