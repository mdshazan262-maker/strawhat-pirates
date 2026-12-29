/**
 * Static pre-rendered gradient atmosphere.
 * Uses CSS radial gradients only — no animated blur(90px) layers, no backdrop-filter,
 * and no SVG noise overlays — so scrolling and transitions stay at native refresh rate
 * even on entry-level mobile GPUs.
 */
export function Aurora() {
  return (
    <div className="aurora-bg" aria-hidden="true">
      <div className="aurora-grid-lines" />
    </div>
  );
}
