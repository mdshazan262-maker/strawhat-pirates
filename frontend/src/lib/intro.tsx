import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "./auth";

const STORAGE_KEY = "sp_intro_unlocked";

export const STAGE_DURATION_SEC: Record<number, number> = {
  1: 8, // Welcome: logo, name, welcome line (within 5-10s)
  2: 10, // About Our Team (within 5-10s)
  3: 9, // About Our Services & features (within 5-10s)
};

const NEXT_STAGE_PATH: Record<number, string> = {
  1: "/about-team",
  2: "/about-services",
  3: "/portfolio",
};

export function introStepForPath(pathname: string): number {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (path === "/") return 1;
  if (path === "/about-team" || path === "/about") return 2;
  if (path === "/about-services" || path === "/services") return 3;
  if (path === "/portfolio") return 4;
  return 0;
}

function readUnlock(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || !window.matchMedia) return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export type TourStatus = "auto" | "paused" | "manual";

interface UnlockContextValue {
  unlocked: boolean;
  unlock: () => void;
}

interface TourContextValue {
  tourStatus: TourStatus;
  currentStep: number; // 1..4 on intro pages, 0 elsewhere
  remainingSec: number;
  stageDurationSec: number;
  pauseTour: () => void;
  resumeTour: () => void;
  stopTour: () => void;
  startTour: (path?: string) => void;
}

const UnlockContext = createContext<UnlockContextValue | null>(null);
const TourContext = createContext<TourContextValue | null>(null);

export function IntroProvider({ children }: { children: ReactNode }) {
  const [unlocked, setUnlocked] = useState<boolean>(() => readUnlock());
  const [tourStatus, setTourStatus] = useState<TourStatus>(() => {
    const step = introStepForPath(window.location.pathname);
    if (step !== 1) return "manual";
    return prefersReducedMotion() ? "paused" : "auto";
  });
  const [remainingSec, setRemainingSec] = useState<number>(STAGE_DURATION_SEC[1]);
  const [runId, setRunId] = useState(0);

  const location = useLocation();
  const navigate = useNavigate();
  const { booting, firstVisitDone, user } = useAuth();
  const loginGateActive = !firstVisitDone && !user;
  const tourBlocked = booting || loginGateActive;
  const currentStep = introStepForPath(location.pathname);

  const remainingMsRef = useRef<number>(STAGE_DURATION_SEC[1] * 1000);
  const lastPathRef = useRef<string>(window.location.pathname);
  const statusRef = useRef<TourStatus>(tourStatus);
  statusRef.current = tourStatus;

  const unlock = useCallback(() => {
    setUnlocked((current) => {
      if (current) return current;
      try {
        window.localStorage.setItem(STORAGE_KEY, "1");
      } catch {
        // Storage may be blocked in private browsing; keep the in-memory unlock.
      }
      return true;
    });
  }, []);

  // Reaching Portfolio or any project URL unlocks and persists site navigation.
  useEffect(() => {
    const path = location.pathname.replace(/\/+$/, "") || "/";
    if (path === "/portfolio" || path.startsWith("/projects/")) unlock();
  }, [location.pathname, unlock]);

  // Manual clicks on any non-tour link or browser Back/Forward immediately hand control to the user.
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const target = event.target as Element | null;
      const anchor = target?.closest?.("a[href]");
      if (!anchor) return;
      if (anchor.getAttribute("data-tour-nav") === "true") return;
      if (statusRef.current !== "manual") setTourStatus("manual");
    };
    const onPopState = () => {
      if (statusRef.current !== "manual") setTourStatus("manual");
    };
    document.addEventListener("click", onClick, true);
    window.addEventListener("popstate", onPopState);
    return () => {
      document.removeEventListener("click", onClick, true);
      window.removeEventListener("popstate", onPopState);
    };
  }, []);

  // Outside the 3 timed intro stages auto-advance never runs.
  useEffect(() => {
    if (currentStep === 0 || currentStep === 4) {
      if (tourStatus === "auto") setTourStatus("manual");
    }
  }, [currentStep, tourStatus]);

  // Precision timer driving compositor-only progress bars (no per-frame React renders).
  useEffect(() => {
    const durationSec = STAGE_DURATION_SEC[currentStep] || 0;
    const barEls = Array.from(document.querySelectorAll<HTMLElement>("[data-tour-progress]"));
    const paint = (fraction: number) => {
      const value = Math.max(0, Math.min(1, fraction)).toFixed(4);
      for (const el of barEls) el.style.transform = `scaleX(${value})`;
    };

    if (tourBlocked || status !== "auto" || currentStep < 1 || currentStep > 3 || !durationSec) {
      if (durationSec && remainingMsRef.current > 0 && lastPathRef.current === location.pathname) {
        paint(1 - remainingMsRef.current / (durationSec * 1000));
      } else {
        paint(currentStep === 4 ? 1 : 0);
      }
      return;
    }

    if (lastPathRef.current !== location.pathname || remainingMsRef.current <= 0) {
      lastPathRef.current = location.pathname;
      remainingMsRef.current = durationSec * 1000;
    }

    let raf = 0;
    let lastTick = performance.now();
    const durationMs = durationSec * 1000;
    setRemainingSec(Math.max(1, Math.ceil(remainingMsRef.current / 1000)));
    paint(1 - remainingMsRef.current / durationMs);

    const tick = (now: number) => {
      const delta = Math.max(0, now - lastTick);
      lastTick = now;
      if (!document.hidden) {
        remainingMsRef.current = Math.max(0, remainingMsRef.current - delta);
      }
      paint(1 - remainingMsRef.current / durationMs);
      const secondsLeft = Math.max(1, Math.ceil(remainingMsRef.current / 1000));
      setRemainingSec((prev) => (prev === secondsLeft ? prev : secondsLeft));

      if (remainingMsRef.current <= 0) {
        const nextPath = NEXT_STAGE_PATH[currentStep];
        if (nextPath) {
          navigate(nextPath);
          return;
        }
      }
      raf = requestAnimationFrame(tick);
    };

    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [status, currentStep, location.pathname, runId, navigate, tourBlocked]);

  const pauseTour = useCallback(() => {
    if (currentStep >= 1 && currentStep <= 3) setTourStatus("paused");
  }, [currentStep]);

  const resumeTour = useCallback(() => {
    const durationSec = STAGE_DURATION_SEC[currentStep];
    if (!durationSec) return;
    if (remainingMsRef.current <= 0) {
      remainingMsRef.current = durationSec * 1000;
      lastPathRef.current = location.pathname;
    }
    setTourStatus("auto");
  }, [currentStep, location.pathname]);

  const stopTour = useCallback(() => {
    setTourStatus("manual");
  }, []);

  const startTour = useCallback(
    (path = "/") => {
      remainingMsRef.current = 0;
      lastPathRef.current = "";
      setTourStatus(prefersReducedMotion() ? "paused" : "auto");
      setRunId((n) => n + 1);
      const target = path || "/";
      if ((location.pathname.replace(/\/+$/, "") || "/") !== target) {
        navigate(target);
      }
    },
    [location.pathname, navigate],
  );

  const unlockValue = useMemo<UnlockContextValue>(() => ({ unlocked, unlock }), [unlocked, unlock]);
  const tourValue = useMemo<TourContextValue>(
    () => ({
      tourStatus,
      currentStep,
      remainingSec,
      stageDurationSec: STAGE_DURATION_SEC[currentStep] || 0,
      pauseTour,
      resumeTour,
      stopTour,
      startTour,
    }),
    [tourStatus, currentStep, remainingSec, pauseTour, resumeTour, stopTour, startTour],
  );

  return (
    <UnlockContext.Provider value={unlockValue}>
      <TourContext.Provider value={tourValue}>{children}</TourContext.Provider>
    </UnlockContext.Provider>
  );
}

export function useIntro(): UnlockContextValue {
  const ctx = useContext(UnlockContext);
  if (!ctx) throw new Error("useIntro must be used inside IntroProvider");
  return ctx;
}

export function useTour(): TourContextValue {
  const ctx = useContext(TourContext);
  if (!ctx) throw new Error("useTour must be used inside IntroProvider");
  return ctx;
}
