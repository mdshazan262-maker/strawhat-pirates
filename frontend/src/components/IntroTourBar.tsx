import { useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Pause, Play } from "lucide-react";
import { useIntro, useTour } from "../lib/intro";
import { INTRO_STEPS } from "./IntroStepper";

const PREV_PATH: Record<number, string> = {
  2: "/",
  3: "/about-team",
};

const NEXT_PATH: Record<number, string> = {
  1: "/about-team",
  2: "/about-services",
  3: "/portfolio",
};

/**
 * Floating tour controller shown on intro steps 2 and 3 (About Team / About Services).
 * Welcome step renders its own integrated controls inside the hero.
 */
export function IntroTourBar() {
  const { unlocked } = useIntro();
  const { tourStatus, currentStep, remainingSec, pauseTour, resumeTour, startTour } = useTour();
  const navigate = useNavigate();
  const location = useLocation();

  if (currentStep < 2 || currentStep > 3) return null;
  const nextTo = NEXT_PATH[currentStep];
  const prevTo = PREV_PATH[currentStep];
  const stepMeta = INTRO_STEPS[currentStep - 1];
  const isAuto = tourStatus === "auto";

  return (
    <div className={`intro-tour-bar-wrap${unlocked ? " above-dock" : ""}`}>
      <div className="intro-tour-bar" role="region" aria-label="Introduction playback controls">
        <div className="itb-progress-track" aria-hidden="true">
          <div className="itb-progress-fill" data-tour-progress style={{ transform: "scaleX(0)" }} />
        </div>

        <div className="itb-body">
          <div className="itb-info">
            <span className="itb-step-label">
              {String(currentStep).padStart(2, "0")} / 04 · {stepMeta.label}
            </span>
            <span className="itb-status" aria-live="off">
              {isAuto
                ? `Next section in ${remainingSec}s`
                : tourStatus === "paused"
                  ? "Auto-tour paused — read at your pace"
                  : "Exploring manually"}
            </span>
          </div>

          <div className="itb-actions">
            {prevTo && (
              <button
                type="button"
                className="btn btn-ghost btn-sm itb-icon-btn"
                onClick={() => navigate(prevTo)}
                aria-label="Previous intro section"
                title="Previous section"
              >
                <ArrowLeft size={16} aria-hidden="true" />
              </button>
            )}
            {isAuto ? (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={pauseTour}
                aria-label="Pause auto introduction"
              >
                <Pause size={14} aria-hidden="true" /> Pause
              </button>
            ) : tourStatus === "paused" ? (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={resumeTour}
                aria-label="Resume auto introduction"
              >
                <Play size={14} aria-hidden="true" /> Resume
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => startTour()}
                aria-label="Restart full auto introduction"
              >
                <Play size={14} aria-hidden="true" /> Replay
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => navigate(nextTo)}
              data-tour-nav="true"
            >
              {currentStep === 2 ? "Services" : "Portfolio"} <ArrowRight size={14} aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
      <span className="sr-only">Current path {location.pathname}</span>
    </div>
  );
}
