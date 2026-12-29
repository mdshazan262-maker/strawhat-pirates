import {
  useEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type CSSProperties,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Bot,
  Box,
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  Clapperboard,
  Code2,
  Layers,
  Megaphone,
  MessageSquareText,
  MonitorSmartphone,
  PlayCircle,
  PlugZap,
  Plus,
  RefreshCw,
  Scissors,
  Sparkles,
  Workflow,
  X,
  type LucideIcon,
} from "lucide-react";
import { errorMessage } from "../lib/api";
import { useBodyLock } from "../lib/hooks";

// ---------------------------------------------------------------- Icons

const ICONS: Record<string, LucideIcon> = {
  "code-2": Code2,
  sparkles: Sparkles,
  clapperboard: Clapperboard,
  "monitor-smartphone": MonitorSmartphone,
  layers: Layers,
  workflow: Workflow,
  "plug-zap": PlugZap,
  "message-square-text": MessageSquareText,
  "brain-circuit": BrainCircuit,
  scissors: Scissors,
  box: Box,
  megaphone: Megaphone,
  "play-circle": PlayCircle,
  brain: BrainCircuit,
  bot: Bot,
  code: Code2,
  video: Clapperboard,
  layers3: Layers,
};

export function EntityIcon({ name, size = 22 }: { name?: string; size?: number }) {
  const Icon = ICONS[name || ""] || Sparkles;
  return <Icon size={size} aria-hidden="true" />;
}

export const ACCENTS = ["violet", "cyan", "magenta", "blue", "emerald", "amber", "rose"] as const;
export const ICON_NAMES = Object.keys(ICONS);

export function accentClass(accent?: string): string {
  return `accent-${(ACCENTS as readonly string[]).includes(accent || "") ? accent : "violet"}`;
}

// ---------------------------------------------------------------- Loading & states

export function Spinner({ large = false }: { large?: boolean }) {
  return <span className={`spinner${large ? " lg" : ""}`} aria-hidden="true" />;
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="loading-block" role="status" aria-live="polite">
      <Spinner large />
      <span>{label}</span>
    </div>
  );
}

export function ErrorBlock({
  error,
  onRetry,
  title = "Something went wrong",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  return (
    <div className="error-block" role="alert">
      <span className="code">Request failed</span>
      <h2 className="display-sm">{title}</h2>
      <p className="muted" style={{ maxWidth: "48ch" }}>
        {errorMessage(error)}
      </p>
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          <RefreshCw size={15} aria-hidden="true" /> Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  children,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state glass">
      <div className="empty-icon" aria-hidden="true">
        {icon || <Sparkles size={30} />}
      </div>
      <h3>{title}</h3>
      {description && <p>{description}</p>}
      {children && <div className="empty-actions">{children}</div>}
    </div>
  );
}

// ---------------------------------------------------------------- Reveal

export function Reveal({
  children,
  delay = 0,
  className = "",
  as = "div",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  as?: "div" | "section" | "li" | "article";
}) {
  const ref = useRef<HTMLElement | null>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const el = ref.current;
    if (reduce || !el || typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    let done = false;
    const show = () => {
      if (done) return;
      done = true;
      setVisible(true);
    };
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          show();
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -12px 0px", threshold: 0.04 },
    );
    observer.observe(el);
    // Failsafe: content is never left invisible if an observer stalls.
    const failsafe = window.setTimeout(show, 1400);
    return () => {
      done = true;
      observer.disconnect();
      window.clearTimeout(failsafe);
    };
  }, []);

  const Tag = as;
  const style: CSSProperties = { transitionDelay: visible ? `${Math.min(delay, 0.3)}s` : "0s" };
  return (
    <Tag
      ref={ref as never}
      className={`reveal${visible ? " is-visible" : ""}${className ? ` ${className}` : ""}`}
      style={style}
    >
      {children}
    </Tag>
  );
}

// ---------------------------------------------------------------- Modal

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = "md",
  closeOnBackdrop = true,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  size?: "sm" | "md" | "lg";
  closeOnBackdrop?: boolean;
}) {
  const cardRef = useRef<HTMLDivElement>(null);
  useBodyLock(open);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const timer = window.setTimeout(() => {
      const focusable = cardRef.current?.querySelector<HTMLElement>(
        'input:not([type="hidden"]), select, textarea, button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
      );
      focusable?.focus();
    }, 30);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        onClose();
        return;
      }
      if (event.key === "Tab" && cardRef.current) {
        const nodes = Array.from(
          cardRef.current.querySelectorAll<HTMLElement>(
            'input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
          ),
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (nodes.length === 0) return;
        const first = nodes[0];
        const last = nodes[nodes.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("keydown", onKey);
      previous?.focus?.();
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div
      className="modal-backdrop"
      onMouseDown={(event) => {
        if (closeOnBackdrop && event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={cardRef}
        className={`modal-card${size === "lg" ? " lg" : size === "sm" ? " sm" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="modal-head">
          <div>
            <h2>{title}</h2>
            {description && <p>{description}</p>}
          </div>
          <button type="button" className="btn-icon" onClick={onClose} aria-label="Close dialog">
            <X size={18} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  danger = false,
  busy = false,
  onConfirm,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  message: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
  children?: ReactNode;
}) {
  return (
    <Modal
      open={open}
      onClose={busy ? () => undefined : onClose}
      title={title}
      size="sm"
      footer={
        <>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose} disabled={busy}>
            {cancelLabel}
          </button>
          <button
            type="button"
            className={`btn btn-sm ${danger ? "btn-danger" : "btn-primary"}${busy ? " is-busy" : ""}`}
            onClick={onConfirm}
            disabled={busy}
          >
            {busy && <Spinner />}
            {confirmLabel}
          </button>
        </>
      }
    >
      <div className="soft" style={{ fontSize: "0.92rem", lineHeight: 1.65 }}>
        {message}
      </div>
      {children}
    </Modal>
  );
}

// ---------------------------------------------------------------- Form bits

export function Switch({
  checked,
  onChange,
  label,
  disabled = false,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      className="switch"
      disabled={disabled}
      onClick={() => onChange(!checked)}
    />
  );
}

export function ToggleRow({
  title,
  description,
  checked,
  onChange,
  disabled = false,
}: {
  title: string;
  description?: string;
  checked: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="toggle-row">
      <div className="tr-text">
        <strong>{title}</strong>
        {description && <span>{description}</span>}
      </div>
      <Switch checked={checked} onChange={onChange} label={title} disabled={disabled} />
    </div>
  );
}

export function FormAlert({ kind = "error", children }: { kind?: "error" | "success" | "info"; children: ReactNode }) {
  return (
    <div className={`form-alert ${kind}`} role={kind === "error" ? "alert" : "status"}>
      {kind === "error" && <AlertTriangle size={18} aria-hidden="true" />}
      <div>{children}</div>
    </div>
  );
}

export function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <span className="error-text" role="alert">
      <AlertTriangle size={13} aria-hidden="true" style={{ marginTop: 3, flex: "none" }} />
      {message}
    </span>
  );
}

export function RequiredMark() {
  return (
    <span className="req" aria-label="required">
      *
    </span>
  );
}

// ---------------------------------------------------------------- Pagination

export function Pagination({
  page,
  pages,
  onChange,
  label = "Pagination",
}: {
  page: number;
  pages: number;
  onChange: (page: number) => void;
  label?: string;
}) {
  if (pages <= 1) return null;
  return (
    <nav className="pagination" aria-label={label}>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
      >
        <ChevronLeft size={16} aria-hidden="true" /> Previous
      </button>
      <span className="page-info">
        Page {page} / {pages}
      </span>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        onClick={() => onChange(page + 1)}
        disabled={page >= pages}
      >
        Next <ChevronRight size={16} aria-hidden="true" />
      </button>
    </nav>
  );
}

// ---------------------------------------------------------------- Admin page header

export function AdminPageHead({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="admin-page-head">
      <div>
        <h1 className="display-sm">{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="admin-page-actions">{actions}</div>}
    </div>
  );
}

// ---------------------------------------------------------------- Simple list editor

export function ListEditor({
  items,
  onChange,
  placeholder = "Add an item…",
  addLabel = "Add item",
  textarea = false,
  maxItems = 40,
  error,
}: {
  items: string[];
  onChange: (items: string[]) => void;
  placeholder?: string;
  addLabel?: string;
  textarea?: boolean;
  maxItems?: number;
  error?: string;
}) {
  const [draft, setDraft] = useState("");
  const add = () => {
    const value = draft.trim();
    if (!value || items.includes(value) || items.length >= maxItems) return;
    onChange([...items, value]);
    setDraft("");
  };
  return (
    <div className="form-stack" style={{ gap: "0.6rem" }}>
      <div className="list-editor">
        {items.map((item, index) => (
          <div className="list-editor-row" key={`${index}-${item.slice(0, 12)}`}>
            {textarea ? (
              <textarea
                className="textarea"
                style={{ minHeight: 76 }}
                value={item}
                onChange={(event) => {
                  const next = [...items];
                  next[index] = event.target.value;
                  onChange(next);
                }}
                aria-label={`Item ${index + 1}`}
              />
            ) : (
              <input
                className="input"
                value={item}
                onChange={(event) => {
                  const next = [...items];
                  next[index] = event.target.value;
                  onChange(next);
                }}
                aria-label={`Item ${index + 1}`}
              />
            )}
            <div className="row-tools">
              <button
                type="button"
                className="btn-icon"
                onClick={() => {
                  if (index === 0) return;
                  const next = [...items];
                  [next[index - 1], next[index]] = [next[index], next[index - 1]];
                  onChange(next);
                }}
                disabled={index === 0}
                aria-label={`Move item ${index + 1} up`}
              >
                <ArrowLeft size={15} style={{ transform: "rotate(90deg)" }} />
              </button>
              <button
                type="button"
                className="btn-icon danger"
                onClick={() => onChange(items.filter((_, i) => i !== index))}
                aria-label={`Remove item ${index + 1}`}
              >
                <X size={15} />
              </button>
            </div>
          </div>
        ))}
      </div>
      {items.length < maxItems && (
        <div className="list-editor-row">
          {textarea ? (
            <textarea
              className="textarea"
              style={{ minHeight: 76 }}
              placeholder={placeholder}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              aria-label={placeholder}
            />
          ) : (
            <input
              className="input"
              placeholder={placeholder}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  add();
                }
              }}
              aria-label={placeholder}
            />
          )}
          <button type="button" className="btn btn-secondary btn-sm" onClick={add} disabled={!draft.trim()}>
            <Plus size={15} aria-hidden="true" /> {addLabel}
          </button>
        </div>
      )}
      <FieldError message={error} />
    </div>
  );
}

// ---------------------------------------------------------------- Misc

export function IconButton({
  label,
  children,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button type="button" className={`btn-icon ${className}`} aria-label={label} title={label} {...rest}>
      {children}
    </button>
  );
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <a href={to} className="btn btn-ghost btn-sm" style={{ paddingInline: 0, minHeight: 36 }}>
      <ArrowLeft size={16} aria-hidden="true" /> {children}
    </a>
  );
}

export { ArrowRight, ChevronRight };
