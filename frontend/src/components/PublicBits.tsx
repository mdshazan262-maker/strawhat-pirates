import { Fragment } from "react";
import { CheckCircle2 } from "lucide-react";

export function statusBadgeClass(status: string): string {
  const map: Record<string, string> = {
    completed: "badge-emerald",
    live: "badge-cyan",
    demo: "badge-violet",
    personal: "badge-slate",
    experimental: "badge-amber",
    in_progress: "badge-magenta",
    published: "badge-emerald",
    draft: "badge-amber",
    unpublished: "badge-slate",
    archived: "badge-rose",
  };
  return map[status] || "badge-slate";
}

export function Paragraphs({ text, compact = false }: { text: string; compact?: boolean }) {
  const parts = text
    .split(/\n{2,}/)
    .map((part) => part.trim())
    .filter(Boolean);
  return (
    <div className={`prose-block${compact ? " compact" : ""}`}>
      {parts.map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </div>
  );
}

export function TickList({ items }: { items: string[] }) {
  return (
    <ul className="check-list">
      {items.map((item, index) => (
        <li key={`${index}-${item.slice(0, 16)}`}>
          <span className="tick" aria-hidden="true">
            <CheckCircle2 />
          </span>
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

export { Fragment };
