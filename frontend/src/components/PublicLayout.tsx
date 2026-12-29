import { useEffect } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Briefcase,
  Home,
  Layers,
  Mail,
  Users,
} from "lucide-react";
import type { PublicSite } from "../lib/types";
import { invalidatePublicCache, publicApi } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { introStepForPath, useIntro } from "../lib/intro";
import { useAuth } from "../lib/auth";
import { BrandMark } from "./Brand";
import { HeaderMenu } from "./HeaderMenu";
import { Aurora } from "./Aurora";
import { IntroTourBar } from "./IntroTourBar";
import { ErrorBlock, LoadingBlock } from "./ui";
import { SocialIcon, platformLabel } from "./SocialIcon";

export interface PublicOutletContext {
  site: PublicSite;
  reloadSite: () => void;
}

export const NAV_ITEMS = [
  { to: "/", label: "Home", longLabel: "Home", icon: Home, end: true },
  { to: "/about-team", label: "Our Team", longLabel: "About Our Team", icon: Users, end: false },
  { to: "/about-services", label: "Services", longLabel: "About Our Services", icon: Layers, end: false },
  { to: "/portfolio", label: "Portfolio", longLabel: "Portfolio", icon: Briefcase, end: false },
  { to: "/contact", label: "Contact", longLabel: "Contact", icon: Mail, end: false },
] as const;

export function isNavActive(pathname: string, to: string): boolean {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (to === "/") return path === "/";
  if (to === "/about-team") return path === "/about-team" || path === "/about";
  if (to === "/about-services") return path === "/about-services" || path === "/services" || path.startsWith("/services/");
  if (to === "/portfolio") return path === "/portfolio" || path.startsWith("/projects/");
  if (to === "/contact") return path === "/contact";
  return path === to || path.startsWith(`${to}/`);
}

export function PublicLayout() {
  const { unlocked } = useIntro();
  const { user, booting, firstVisitDone } = useAuth();
  const location = useLocation();
  const siteState = useAsync<PublicSite>((signal) => publicApi.get<PublicSite>("/site", signal), []);

  const introStep = introStepForPath(location.pathname);
  const isWelcome = introStep === 1 && (location.pathname === "/" || location.pathname === "");
  const hasTourBar = introStep === 2 || introStep === 3;
  const loginRequired = !booting && !firstVisitDone && !user;
  const showHeaderMenu = !booting && !loginRequired;

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }, [location.pathname]);

  // Warm route chunks and public API responses while the user is on Welcome,
  // so the 5–10s auto transitions render instantly without loading spinners.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void import("../pages/public/AboutTeamPage");
      void import("../pages/public/AboutServicesPage");
      void import("../pages/public/PortfolioPage");
      void publicApi.get("/services").catch(() => undefined);
      void publicApi.get("/packages").catch(() => undefined);
      void publicApi.get("/testimonials").catch(() => undefined);
      void publicApi.get("/portfolio?page_size=24").catch(() => undefined);
    }, 450);
    return () => window.clearTimeout(timer);
  }, []);

  // First-time visitors must sign in on Welcome before entering any public page.
  if (loginRequired && !isWelcome) {
    return <Navigate to="/" replace />;
  }

  const reloadSite = () => {
    invalidatePublicCache();
    siteState.reload();
  };

  if (siteState.loading && !siteState.data) {
    return (
      <>
        <Aurora />
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>
        <header className="public-header">
          <div className="container-page header-inner">
            <Link to="/" className="brand" aria-label="Strawhat Pirates home">
              <BrandMark />
              <span className="brand-text">
                <span className="brand-name">Strawhat Pirates</span>
              </span>
            </Link>
          </div>
        </header>
        <main id="main-content" className="public-main">
          <LoadingBlock label="Loading the website…" />
        </main>
      </>
    );
  }

  if (siteState.error || !siteState.data) {
    return (
      <>
        <Aurora />
        <main id="main-content" className="public-main">
          <div className="container-narrow">
            <ErrorBlock error={siteState.error} onRetry={reloadSite} title="We couldn't load the website" />
          </div>
        </main>
      </>
    );
  }

  const site = siteState.data;
  const settings = site.settings;
  const year = new Date().getFullYear();
  const socials = site.socials;
  const hasContact = Boolean(settings.contact_email || settings.contact_phone || settings.contact_notes);
  const footerCols = socials.length > 0 ? "footer-grid" : "footer-grid cols-3";

  return (
    <>
      <Aurora />
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <header className="public-header">
        <div className="container-page header-inner">
          <Link to="/" className="brand" aria-label={`${settings.team_name} — home`}>
            {settings.logo_url ? (
              <img className="brand-mark brand-mark-img" src={settings.logo_url} alt="" style={{ height: 32, width: 32, borderRadius: "50%", objectFit: "cover" }} />
            ) : (
              <BrandMark className="brand-mark" />
            )}
            <span className="brand-text">
              <span className="brand-name">{settings.team_name}</span>
            </span>
          </Link>
          {showHeaderMenu && <HeaderMenu />}
        </div>
      </header>

      <main
        id="main-content"
        className={`public-main${unlocked ? " has-dock" : ""}${hasTourBar ? " has-tour-bar" : ""}`}
        tabIndex={-1}
      >
        <div className="route-transition" key={location.pathname}>
          <Outlet context={{ site, reloadSite } satisfies PublicOutletContext} />
        </div>
      </main>

      {!isWelcome && (
        <footer className="public-footer">
          <div className="container-page">
            <div className={footerCols}>
              <div>
                <Link to="/" className="brand" style={{ marginBottom: "0.9rem" }}>
                  {settings.logo_url ? (
                    <img className="brand-mark" src={settings.logo_url} alt="" width={40} height={40} style={{ borderRadius: "50%", objectFit: "cover" }} />
                  ) : (
                    <BrandMark />
                  )}
                  <span className="brand-text">
                    <span className="brand-name">{settings.team_name}</span>
                    <span className="brand-sub">{settings.tagline}</span>
                  </span>
                </Link>
                <p className="muted" style={{ fontSize: "0.9rem", maxWidth: "38ch", lineHeight: 1.7 }}>
                  {settings.footer_text}
                </p>
              </div>

              <div>
                <div className="footer-heading">Navigate</div>
                <div className="footer-links">
                  {NAV_ITEMS.map((item) => (
                    <Link key={item.to} to={item.to}>
                      {item.longLabel}
                    </Link>
                  ))}
                </div>
              </div>

              <div>
                <div className="footer-heading">Start a conversation</div>
                <div className="footer-links">
                  {settings.contact_email && (
                    <a href={`mailto:${settings.contact_email}`} style={{ overflowWrap: "anywhere" }}>
                      {settings.contact_email}
                    </a>
                  )}
                  {settings.contact_phone && (
                    <a href={`tel:${settings.contact_phone.replace(/[^+\d]/g, "")}`}>{settings.contact_phone}</a>
                  )}
                  {settings.contact_notes && (
                    <p className="muted" style={{ fontSize: "0.86rem", lineHeight: 1.65, maxWidth: "34ch" }}>
                      {settings.contact_notes}
                    </p>
                  )}
                  {!hasContact && (
                    <p className="muted" style={{ fontSize: "0.88rem", lineHeight: 1.65, maxWidth: "32ch" }}>
                      Have a project in mind? Share your requirement through the contact form.
                    </p>
                  )}
                  <Link to="/contact" className="link-inline" style={{ width: "fit-content" }}>
                    Go to contact form
                  </Link>
                </div>
              </div>

              {socials.length > 0 && (
                <div>
                  <div className="footer-heading">Profiles</div>
                  <div className="footer-links">
                    {socials.map((social) => (
                      <a
                        key={social.id}
                        href={social.profile_url}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                        style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem" }}
                      >
                        <SocialIcon name={social.icon || social.platform} size={16} />
                        {social.display_name || platformLabel(social.platform)}
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="footer-bottom">
              <span>
                © {year} {settings.team_name}. All rights reserved.
              </span>
            </div>
          </div>
        </footer>
      )}

      <IntroTourBar />

      {unlocked && !loginRequired && (
        <div className="nav-dock-wrap">
          <nav className="nav-dock" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = isNavActive(location.pathname, item.to);
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={`dock-item${active ? " active" : ""}`}
                  aria-current={active ? "page" : undefined}
                >
                  <Icon aria-hidden="true" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>
      )}
      <span hidden aria-hidden="true" data-intro={introStep} />
    </>
  );
}

export function usePublicSite(ctx: PublicOutletContext): PublicSite {
  return ctx.site;
}
