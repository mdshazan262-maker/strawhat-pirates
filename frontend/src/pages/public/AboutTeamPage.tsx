import { Link, useOutletContext } from "react-router-dom";
import { ArrowRight, Compass, Handshake, ListChecks, Sparkles } from "lucide-react";
import type { PublicOutletContext } from "../../components/PublicLayout";
import { IntroStepper } from "../../components/IntroStepper";
import { Reveal } from "../../components/ui";
import { Paragraphs } from "../../components/PublicBits";
import { SocialIcon, platformLabel } from "../../components/SocialIcon";
import { useSeo } from "../../lib/hooks";

export function AboutTeamPage() {
  const { site } = useOutletContext<PublicOutletContext>();
  const { team, socials, settings } = site;
  useSeo({
    title: `About Our Team — ${settings.team_name}`,
    description: team.who_body.slice(0, 180),
  });

  return (
    <>
      <section className="page-hero">
        <div className="container-page stagger-hero">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">About Our Team</span>
          </nav>
          <span className="kicker">About Our Team</span>
          <h1 className="display display-lg text-balance">{team.who_title}</h1>
          <p className="lead">Who we are, how we work together and what you can expect when we build with you.</p>
        </div>
      </section>

      <section className="section-tight">
        <div className="container-page">
          <div className="two-col">
            <Reveal>
              <div className="content-block glass">
                <span className="kicker">Who We Are</span>
                <h2>{team.who_title}</h2>
                <Paragraphs text={team.who_body} />
              </div>
            </Reveal>
            <Reveal delay={0.08}>
              <div className="content-block glass">
                <span className="kicker">Our Mission</span>
                <h2>{team.mission_title}</h2>
                <Paragraphs text={team.mission_body} />
              </div>
            </Reveal>
          </div>
        </div>
      </section>

      <section className="section-tight" aria-labelledby="how-we-work">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <div className="section-head">
            <span className="kicker">Ways of working</span>
            <h2 id="how-we-work" className="display display-md">
              How We Work
            </h2>
          </div>
          <div className="pillar-grid">
            {team.how_we_work.map((point, index) => (
              <Reveal key={index} delay={index * 0.06}>
                <article className="holo-card pillar-card">
                  <div className="icon-tile sm">
                    {index % 3 === 0 ? <Handshake size={20} /> : index % 3 === 1 ? <Compass size={20} /> : <ListChecks size={20} />}
                  </div>
                  <p style={{ color: "var(--ink-soft)" }}>{point}</p>
                </article>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      <section className="section-tight" aria-labelledby="our-approach">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <div className="section-head">
            <span className="kicker">From idea to delivery</span>
            <h2 id="our-approach" className="display display-md">
              Our Approach
            </h2>
          </div>
          <ol className="approach-grid" style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {team.approach.map((step, index) => (
              <Reveal key={index} delay={index * 0.05} as="li">
                <div className="approach-step" style={{ height: "100%" }}>
                  <span className="approach-num">{String(index + 1).padStart(2, "0")}</span>
                  <h3>{step}</h3>
                </div>
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      <section className="section-tight" aria-labelledby="expectations">
        <div className="container-page">
          <div className="content-block glass">
            <span className="kicker">Working together</span>
            <h2 id="expectations">What You Can Expect</h2>
            <ul className="check-list">
              {team.expectations.map((item, index) => (
                <li key={index}>
                  <span className="tick" aria-hidden="true">
                    <Sparkles />
                  </span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {socials.length > 0 && (
        <section className="section-tight" aria-labelledby="team-profiles">
          <div className="container-page">
            <div className="content-block glass">
              <span className="kicker">Find us online</span>
              <h2 id="team-profiles">Profiles</h2>
              <div className="pill-list">
                {socials.map((social) => (
                  <a
                    key={social.id}
                    className="tech-chip"
                    href={social.profile_url}
                    target="_blank"
                    rel="noopener noreferrer nofollow"
                  >
                    <SocialIcon name={social.icon || social.platform} size={15} />
                    {social.display_name || platformLabel(social.platform)}
                  </a>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}

      <div className="container-page" style={{ paddingBottom: "2rem" }}>
        <IntroStepper current={2} nextPath="/about-services" />
      </div>

      <section className="section-tight intro-bottom-spacer">
        <div className="container-page">
          <div className="cta-panel">
            <span className="kicker no-rule" style={{ justifyContent: "center" }}>
              Next in the introduction
            </span>
            <h2 className="display display-md">See what we can build together</h2>
            <p>Explore our service categories, individual capabilities and combined packages.</p>
            <div className="hero-actions">
              <Link to="/about-services" className="btn btn-primary btn-lg">
                About our services <ArrowRight size={18} aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
