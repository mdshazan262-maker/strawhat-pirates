/**
 * BrandMark: uses the project's logo image asset.
 * Replace /logo.png (or set logo_url in admin settings) to change the logo.
 */
export function BrandMark({
  className = "brand-mark",
  size = 28,
}: {
  className?: string;
  size?: number;
}) {
  return (
    <img
      src="/logo.png"
      className={className}
      alt="Strawhat Pirates logo"
      draggable={false}
      width={size}
      height={size}
      style={{ display: "block", height: size, width: size, maxWidth: "none", borderRadius: "50%", objectFit: "cover", flex: "0 0 auto" }}
    />
  );
}

export function Brand({
  name,
  compact = false,
}: {
  name?: string;
  compact?: boolean;
}) {
  return (
    <span className="brand">
      <BrandMark size={compact ? 24 : 28} />
      <span className="brand-text">
        <span className="brand-name">{name || "Strawhat Pirates"}</span>
        {!compact && <span className="brand-sub">Build · Automate · Create</span>}
      </span>
    </span>
  );
}
