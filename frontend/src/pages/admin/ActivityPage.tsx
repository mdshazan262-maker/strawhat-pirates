import { useState } from "react";
import { Search } from "lucide-react";
import { adminApi } from "../../lib/api";
import { useAsync } from "../../lib/hooks";
import type { ActivityItem } from "../../lib/types";
import { AdminPageHead, EmptyState } from "../../components/ui";
import { AdminError, AdminLoading } from "../../components/admin/AdminBits";

export function ActivityPage() {
  const state = useAsync<{ activity: ActivityItem[] }>((s) => adminApi.get("/activity", s), []);
  const [query, setQuery] = useState("");
  const items = state.data?.activity || [];
  return (
    <>
      <AdminPageHead title="Activity Log" description="Record of admin actions with user, entity and IP address." />
      <section className="panel">
        <div className="panel-head"><div><h2>Activity</h2><p>{items.length} shown.</p></div></div>
        <div className="panel-body">
          {state.loading && !state.data ? <AdminLoading label="Loading activity…" /> : state.error ? <AdminError error={state.error} onRetry={state.reload} /> : items.length === 0 ? <EmptyState title="No activity yet" /> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Action</th><th>Summary</th><th>User</th><th>Entity</th><th>IP</th><th>Created</th></tr></thead><tbody>{items.map((item) => (<tr key={item.id}><td className="mono">{item.action}</td><td>{item.summary}</td><td>{item.user_name || item.user_email || "—"}</td><td className="mono">{item.entity_type}</td><td className="mono">{item.ip_address || "—"}</td><td className="muted">{new Date(item.created_at).toLocaleString()}</td></tr>))}</tbody></table></div>
          )}
        </div>
      </section>
    </>
  );
}
