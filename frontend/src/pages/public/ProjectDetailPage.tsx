import { Link, useOutletContext, useParams } from "react-router-dom";
import { ArrowLeft, FolderOpen } from "lucide-react";
import type { PublicOutletContext } from "../../components/PublicLayout";
import { ProjectDetailView } from "../../components/ProjectDetailView";
import { useAsync, useSeo } from "../../lib/hooks";
import { ApiError, publicApi } from "../../lib/api";
import type { ProjectDetail } from "../../lib/types";
import { EmptyState, ErrorBlock, LoadingBlock } from "../../components/ui";

export function ProjectDetailPage() {
  const { slug = "" } = useParams();
  const { site } = useOutletContext<PublicOutletContext>();
  const state = useAsync<{ project: ProjectDetail }>(
    (signal) => publicApi.get(`/projects/${encodeURIComponent(slug)}`, signal),
    [slug],
  );
  const project = state.data?.project;
  useSeo({
    title: project ? `${project.title} — Portfolio — ${site.settings.team_name}` : "Project",
    description: project?.short_description,
    image: project?.cover?.url || undefined,
    type: "article",
  });

  if (state.loading && !state.data) {
    return (
      <div className="container-page" style={{ paddingBlock: "3rem" }}>
        <LoadingBlock label="Loading case study…" />
      </div>
    );
  }

  if (state.error || !project) {
    const notFound = state.error instanceof ApiError && state.error.status === 404;
    if (notFound) {
      return (
        <div className="container-page section-tight">
          <EmptyState
            icon={<FolderOpen size={30} />}
            title="Project not found"
            description="This project may have been unpublished, moved or removed. Browse the portfolio to see the projects that are currently public."
          >
            <Link to="/portfolio" className="btn btn-primary">
              <ArrowLeft size={16} aria-hidden="true" /> Back to portfolio
            </Link>
          </EmptyState>
        </div>
      );
    }
    return (
      <div className="container-page section-tight">
        <ErrorBlock error={state.error} onRetry={state.reload} title="We couldn't load this project" />
        <div style={{ textAlign: "center", marginTop: "1.5rem" }}>
          <Link to="/portfolio" className="btn btn-secondary">
            <ArrowLeft size={16} aria-hidden="true" /> Back to portfolio
          </Link>
        </div>
      </div>
    );
  }

  return <ProjectDetailView project={project} site={site} />;
}
