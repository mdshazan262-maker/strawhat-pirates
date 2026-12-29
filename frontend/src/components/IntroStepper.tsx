import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";

export const INTRO_STEPS = [
  { step: 1, path: "/", label: "Welcome", nextLabel: "Next: About Our Team" },
  { step: 2, path: "/about-team", label: "About Our Team", nextLabel: "Next: About Our Services" },
  { step: 3, path: "/about-services", label: "About Our Services", nextLabel: "Next: View Portfolio" },
  { step: 4, path: "/portfolio", label: "Portfolio", nextLabel: "Explore the portfolio" },
] as const;

export function IntroStepper({ current, nextPath }: { current: 1 | 2 | 3; nextPath: string }) {
  const total = INTRO_STEPS.length;
  const step = INTRO_STEPS[current - 1];
  const previous = current > 1 ? INTRO_STEPS[current - 2] : null;
  return (
    <nav className="intro-stepper" aria-label="Intro tour navigation">
      <div className="stepper-top">
        <div className="stepper-dots" aria-hidden="true">
          {INTRO_STEPS.map((item) => (
            <span
              key={item.step}
              className={`stepper-dot${item.step === current ? " active" : ""}${item.step < current ? " done" : ""}`}
            />
          ))}
        </div>
        <span className="stepper-count" aria-live="off">
          Step <strong>0{current}</strong> / 0{total} · {step.label}
        </span>
      </div>
      <div className="stepper-actions">
        {previous ? (
          <Link to={previous.path} className="btn btn-secondary btn-sm">
            <ArrowLeft size={15} aria-hidden="true" /> Back: {previous.label}
          </Link>
        ) : (
          <span className="chip">
            <Check size={13} aria-hidden="true" /> Start of the tour
          </span>
        )}
        <span className="spacer" />
        <Link to={nextPath} className="btn btn-primary btn-sm" data-tour-nav="true">
          {step.nextLabel} <ArrowRight size={15} aria-hidden="true" />
        </Link>
      </div>
    </nav>
  );
}
