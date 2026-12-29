import type { ReactNode } from "react";
import { ArrowDown, ArrowUp, Inbox } from "lucide-react";
import { ErrorBlock, LoadingBlock, Spinner, statusLabel } from "./adminExports";
import { statusBadgeClass } from "../PublicBits";

export function StateBadge({ state }: { state: string }) {
  return <span className={`badge ${statusBadgeClass(state)}`}>{statusLabel(state)}</span>;
}

export function TableEmpty({ colSpan, children }: { colSpan: number; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={colSpan} style={{ padding: "2rem 1rem", textAlign: "center", color: "var(--muted)" }}>
        <Inbox size={22} aria-hidden="true" style={{ marginBottom: "0.4rem", opacity: 0.7 }} />
        <div>{children}</div>
      </td>
    </tr>
  );
}

export function AdminLoading({ label = "Loading…" }: { label?: string }) {
  return <LoadingBlock label={label} />;
}

export function AdminError({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return <ErrorBlock error={error} onRetry={onRetry} />;
}

export function BusyButton({
  busy,
  children,
  className = "btn btn-primary",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { busy?: boolean }) {
  return (
    <button type="button" className={`${className}${busy ? " is-busy" : ""}`} disabled={busy || rest.disabled} {...rest}>
      {busy && <Spinner />}
      {children}
    </button>
  );
}

export function ReorderButtons({
  index,
  count,
  onMove,
  busy,
  label,
}: {
  index: number;
  count: number;
  onMove: (from: number, to: number) => void;
  busy?: boolean;
  label?: string;
}) {
  return (
    <>
      <button
        type="button"
        className="btn-icon"
        disabled={busy || index === 0}
        onClick={() => onMove(index, index - 1)}
        aria-label={`Move ${label || "item"} up`}
        title="Move up"
      >
        <ArrowUp size={15} />
      </button>
      <button
        type="button"
        className="btn-icon"
        disabled={busy || index >= count - 1}
        onClick={() => onMove(index, index + 1)}
        aria-label={`Move ${label || "item"} down`}
        title="Move down"
      >
        <ArrowDown size={15} />
      </button>
    </>
  );
}
