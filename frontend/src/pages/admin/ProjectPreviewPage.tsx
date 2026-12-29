import { Link, useParams } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import { adminApi, publicApi } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import type { ProjectDetail, PublicSite } from "../../lib/types";
import { ProjectDetailView } from "../../components/ProjectDetailView";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function ProjectPreviewPage() {
  const { id } = useParams();
  const projectState = useAsync<{ project: ProjectDetail }>((s) => adminApi.get(`/projects/${id}`, s), [id]);
  const siteState = useAsync<PublicSite>((s) => publicApi.get("/site", s), []);
  if (projectState.loading && !projectState.data) return <AdminLoading label="Loading project preview…" />;
  if (projectState.error || !projectState.data?.project) return <AdminError error={projectState.error || new Error("Project not found.")} onRetry={projectState.reload} />;
  if (siteState.loading && !siteState.data) return <AdminLoading label="Loading website data…" />;
  if (siteState.error || !siteState.data) return <AdminError error={siteState.error} onRetry={siteState.reload} />;
  const project = projectState.data.project;
  return (
    <>
      <div className="form-alert info" role="status">
        <div>This is an admin preview. It shows exactly what the public site renders for this project. <Link to={`/admin/projects/${id}/edit`} className="link-inline">Back to editor</Link> · <a href={`/projects/${project.slug}`} target="_blank" rel="noopener noreferrer">Open live page <ExternalLink size={12} aria-hidden="true" /></a></div>
      </div>
      <ProjectDetailView project={project} site={siteState.data} preview />
    </>
  );
}
