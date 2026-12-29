import type { ReactNode } from "react";
import { BrandMark } from "./Brand";

/**
 * Lightweight original 3D-styled orbital emblem.
 * Built with HTML/SVG and hardware-accelerated CSS transforms only:
 * zero WebGL contexts, zero canvas frame loops, zero blur filters.
 */
export function OrbitalLogo({
  logoUrl,
  name = "Strawhat Pirates",
  compact = false,
}: {
  logoUrl?: string;
  name?: string;
  compact?: boolean;
}) {
  return (
    <div className={`orbital-logo-stage${compact ? " compact" : ""}`} aria-hidden="true">
      <div className="ol-glow" />
      <div className="ol-halo-ring r-outer" />
      <div className="ol-halo-ring r-inner" />

      <div className="ol-orbit-plane plane-1">
        <div className="ol-orbit-spin spin-a">
          <span className="ol-orbit-circle c-violet" />
          <span className="ol-satellite sat-cyan" style={{ top: "0%", left: "50%" }} />
        </div>
      </div>

      <div className="ol-orbit-plane plane-2">
        <div className="ol-orbit-spin spin-b">
          <span className="ol-orbit-circle c-cyan" />
          <span className="ol-satellite sat-violet" style={{ top: "50%", left: "100%" }} />
        </div>
      </div>

      <div className="ol-orbit-plane plane-3">
        <div className="ol-orbit-spin spin-c">
          <span className="ol-orbit-circle c-blue" />
          <span className="ol-satellite sat-magenta" style={{ top: "14%", left: "14%" }} />
        </div>
      </div>

      <div className="ol-core-float">
        <div className="ol-core-badge">
          {logoUrl ? (
            <img className="ol-custom-logo" src={logoUrl} alt="" width={120} height={120} />
          ) : (
            <BrandMark className="ol-logo-svg" />
          )}
          <span className="ol-core-sheen" />
        </div>
      </div>
      <span className="sr-only">{name}</span>
    </div>
  );
}

export function OrbitalCenterpiece({ children }: { children?: ReactNode }) {
  return (
    <div className="stage-wrap stage-wrap-css" role="img" aria-label="Orbital emblem representing connected software, automation and creative technology">
      <OrbitalLogo />
      <span className="stage-badge tl">Build · Automate · Create</span>
      <span className="stage-badge br">Two developers. One vision.</span>
      {children}
    </div>
  );
}
