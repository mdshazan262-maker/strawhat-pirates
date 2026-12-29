import { useState } from "react";
import { useParams } from "react-router-dom";
import { adminApi, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Revision } from "../../lib/types";
import { AdminPageHead } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function RevisionsDetailPage() {
  const { id } = useParams();
  const toast = useToast();
  const state = useAsync<Revision>((s) => adminApi.get(`/revisions/${id}`, s), [id]);
  const [version, setVersion] = useState<"previous" | "current">("previous");

  if (state.loading && !state.data) {
    return (
      <>
        <AdminPageHead title="Revision" description="" />
        <AdminLoading label="Loading revision…" />
      </>
    );
  }
  if (state.error || !state.data) {
    return (
      <>
        <AdminPageHead title="Revision" description="" />
        <AdminError error={state.error} onRetry={state.reload} />
      </>
    );
  }

  const revision = state.data;
  const restore = async () => {
    try {
      await adminApi.post(`/revisions/${id}/restore`, { version });
      toast.success("Revision restored. A new history entry has been recorded.");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <>
      <AdminPageHead title={revision.summary} description={`Revision ${revision.id}`} />
      <section className="panel">
        <div className="panel-head"><div><h2>Revision</h2><p>Summary: {revision.summary}</p></div></div>
        <div className="panel-body form-stack">
          <div className="field"><label>Summary</label><div>{revision.summary}</div></div>
          <div className="field"><label>Entity</label><div>{revision.entity_type} · {revision.entity_id}</div></div>
          <div className="field"><label>Changed by</label><div>{revision.changed_by_name}</div></div>
          <div className="field"><label>Created</label><div>{new Date(revision.created_at).toLocaleString()}</div></div>
          <div className="field"><label>Version</label><select className="select" value={version} onChange={(e) => setVersion(e.target.value as "previous" | "current")}><option value="previous">previous</option><option value="current">current</option></select></div>
          <button className="btn btn-primary btn-sm" onClick={() => void restore()}>Restore this version</button>
          <h3>Previous data</h3>
          <pre className="code-block">{JSON.stringify(revision.previous_data ?? null, null, 2)}</pre>
          <h3>Current data</h3>
          <pre className="code-block">{JSON.stringify(revision.current_data ?? null, null, 2)}</pre>
        </div>
      </section>
    </>
  );
}
