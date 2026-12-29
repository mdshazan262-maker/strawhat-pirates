import { Link } from "react-router-dom";
import { ArrowUpRight, CalendarDays, Clock, FolderOpen, ImageOff, Sparkles } from "lucide-react";
import type { ProjectSummary } from "../lib/types";
import { formatDate, formatHours, statusLabel } from "../lib/format";

const STATUS_BADGE: Record<string, string> = {
  completed: "badge-emerald",
  live: "badge-cyan",
  demo: "badge-violet",
  personal: "badge-slate",
  experimental: "badge-amber",
  in_progress: "badge-magenta",
};

export function ProjectCard({ project, headingLevel = 3 }: { project: ProjectSummary; headingLevel?: 2 | 3 }) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  const cover = project.cover;
  const hours = formatHours(project.working_hours, project.hours_type);
  return (
    <article className="holo-card project-card">
      <Link to={`/projects/${project.slug}`} className="project-cover" aria-label={`View project: ${project.title}`} tabIndex={-1}>
        {cover ? (
          <img
            src={cover.url}
            alt={cover.alt_text || `${project.title} cover image`}
            loading="lazy"
            decoding="async"
          />
        ) : (
          <div className="cover-placeholder" aria-hidden="true">
            <ImageOff />
          </div>
        )}
        <div className="project-cover-top">
          <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
            {project.is_featured && (
              <span className="badge badge-amber">
                <Sparkles size={11} aria-hidden="true" /> Featured
              </span>
            )}
          </div>
          <span className={`badge ${STATUS_BADGE[project.status] || "badge-slate"}`}>{statusLabel(project.status)}</span>
        </div>
        <div className="project-cover-bottom">
          {project.category && <span>{project.category.name}</span>}
        </div>
      </Link>
      <div className="project-body">
        {project.category && (
          <span className="kicker no-rule" style={{ fontSize: "0.64rem" }}>
            {project.category.name}
          </span>
        )}
        <Heading>
          <Link to={`/projects/${project.slug}`} style={{ color: "inherit" }}>
            {project.title}
          </Link>
        </Heading>
        <p>{project.short_description}</p>
        <div className="project-meta">
          {hours && (
            <span>
              <Clock size={13} aria-hidden="true" /> {hours}
            </span>
          )}
          {project.calendar_days !== null && project.calendar_days !== undefined && (
            <span>
              <CalendarDays size={13} aria-hidden="true" /> {project.calendar_days} day{project.calendar_days === 1 ? "" : "s"}
            </span>
          )}
          {project.completion_date && <span>{formatDate(project.completion_date)}</span>}
        </div>
        <Link to={`/projects/${project.slug}`} className="project-more" aria-label={`View case study: ${project.title}`}>
          View case study <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
      </div>
    </article>
  );
}

export function ProjectCardSkeleton() {
  return (
    <div className="holo-card project-card no-lift" aria-hidden="true">
      <div className="skeleton" style={{ aspectRatio: "16 / 10", borderRadius: 0 }} />
      <div className="project-body">
        <div className="skeleton" style={{ height: 12, width: "32%" }} />
        <div className="skeleton" style={{ height: 22, width: "76%" }} />
        <div className="skeleton" style={{ height: 12, width: "100%" }} />
        <div className="skeleton" style={{ height: 12, width: "88%" }} />
        <div className="skeleton" style={{ height: 12, width: "54%" }} />
      </div>
    </div>
  );
}

export function ProjectEmptyIcon() {
  return <FolderOpen size={30} />;
}
