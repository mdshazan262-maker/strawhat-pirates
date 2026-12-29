import { useState } from "react";
import { Search } from "lucide-react";
import { adminApi, errorMessage } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import type { Revision } from "../../lib/types";
import { AdminPageHead, EmptyState } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function RevisionsPage() {
  const toast = useToast();
  const state = useAsync<{ revisions: Revision[] }>((s) => adminApi.get("/revisions", s), []);
  const [query, setQuery] = useState("");
  const items = state.data?.revisions || [];
  return (
    <>
      <AdminPageHead title="Revisions" description="Every content change keeps a previous and current snapshot." />
      <section className="panel">
        <div className="panel-head"><div><h2>Revisions</h2><p>{items.length} shown.</p></div></div>
        <div className="panel-body">
          {state.loading && !state.data ? <AdminLoading label="Loading revisions…" /> : state.error ? <AdminError error={state.error} onRetry={state.reload} /> : items.length === 0 ? <EmptyState title="No revisions yet" description="Create or edit content to record revisions." /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Summary</th><th>Entity</th><th>Changed by</th><th>Created</th></tr></thead><tbody>{items.map((rev) => (<tr key={rev.id}><td className="cell-title">{rev.summary}</td><td>{rev.entity_type}</td><td>{rev.changed_by_name}</td><td className="muted">{new Date(rev.created_at).toLocaleString()}</td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
    </>
  );
}
