import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowUpRight, FolderOpen, Search, SlidersHorizontal, X } from "lucide-react";
import { useAsync, useDebounced, useSeo } from "../../lib/hooks";
import { publicApi, qs } from "../../lib/api";
import type { PortfolioResponse } from "../../lib/types";
import { EmptyState, ErrorBlock, LoadingBlock, Pagination } from "../../components/ui";
import { ProjectCard, ProjectCardSkeleton } from "../../components/ProjectCard";

const STATUSES = [
  { value: "", label: "Any status" },
  { value: "completed", label: "Completed" },
  { value: "live", label: "Live" },
  { value: "demo", label: "Demo" },
  { value: "personal", label: "Personal" },
  { value: "experimental", label: "Experimental" },
  { value: "in_progress", label: "In progress" },
];

const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title A–Z" },
  { value: "hours", label: "Most working hours" },
];

export function PortfolioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get("q") || "";
  const category = searchParams.get("category") || "";
  const status = searchParams.get("status") || "";
  const sort = searchParams.get("sort") || "newest";
  const featured = searchParams.get("featured") === "1";
  const page = Math.max(1, Number(searchParams.get("page") || "1") || 1);
  const [searchInput, setSearchInput] = useState(q);
  const debouncedSearch = useDebounced(searchInput, 400);

  useSeo({
    title: "Portfolio — Strawhat Pirates",
    description: "Explore published projects and case studies by Strawhat Pirates.",
  });

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  const update = (next: Record<string, string | null>) => {
    const params = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(next)) {
      if (value === null || value === "") params.delete(key);
      else params.set(key, value);
    }
    if (!("page" in next)) params.delete("page");
    setSearchParams(params, { replace: true });
  };

  useEffect(() => {
    if (debouncedSearch !== q) update({ q: debouncedSearch || null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const state = useAsync<PortfolioResponse>(
    (signal) =>
      publicApi.get(
        `/portfolio${qs({
          q,
          category,
          status,
          sort: sort === "newest" ? "" : sort,
          featured: featured ? "1" : "",
          page: page > 1 ? page : "",
          page_size: 24,
        })}`,
        signal,
      ),
    [q, category, status, sort, featured, page],
  );

  const data = state.data;
  const hasFilters = Boolean(q || category || status || featured);
  const clearAll = () => {
    setSearchInput("");
    setSearchParams(new URLSearchParams(), { replace: true });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const submitSearch = (event: FormEvent) => {
    event.preventDefault();
    update({ q: searchInput.trim() || null });
  };

  return (
    <>
      <section className="page-hero">
        <div className="container-page">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/">Home</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">Portfolio</span>
          </nav>
          <span className="kicker">Portfolio</span>
          <h1 className="display display-lg text-balance">Work that solves real problems.</h1>
          <p className="lead">
            Published projects and case studies across software development, AI and automation, and creative
            production. Filter by category, status or keyword.
          </p>
        </div>
      </section>

      <section className="section-tight" aria-label="Portfolio browser">
        <div className="container-page" style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
          <div className="filter-bar">
            <form className="filter-row" onSubmit={submitSearch} role="search">
              <div className="search-field">
                <Search size={17} aria-hidden="true" />
                <input
                  type="search"
                  placeholder="Search projects by title, challenge or solution…"
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                  aria-label="Search projects"
                />
                {searchInput && (
                  <button
                    type="button"
                    className="clear-btn"
                    onClick={() => {
                      setSearchInput("");
                      update({ q: null });
                    }}
                    aria-label="Clear search"
                  >
                    <X size={15} />
                  </button>
                )}
              </div>
              <button type="submit" className="btn btn-secondary btn-sm">
                Search
              </button>
            </form>

            {data && data.categories.length > 0 && (
              <div className="category-chips" role="group" aria-label="Filter by category">
                <button
                  type="button"
                  className={`cat-chip${category === "" ? " active" : ""}`}
                  onClick={() => update({ category: null })}
                >
                  All <span className="count">{data.site_total}</span>
                </button>
                {data.categories.map((cat) => (
                  <button
                    key={cat.id}
                    type="button"
                    className={`cat-chip${category === cat.slug ? " active" : ""}`}
                    onClick={() => update({ category: category === cat.slug ? null : cat.slug })}
                    aria-pressed={category === cat.slug}
                  >
                    {cat.name} <span className="count">{cat.project_count}</span>
                  </button>
                ))}
              </div>
            )}

            <div className="filter-row">
              <label className="sr-only" htmlFor="portfolio-status">
                Filter by project status
              </label>
              <select
                id="portfolio-status"
                className="filter-select"
                value={status}
                onChange={(event) => update({ status: event.target.value || null })}
              >
                {STATUSES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
              <label className="sr-only" htmlFor="portfolio-sort">
                Sort projects
              </label>
              <select
                id="portfolio-sort"
                className="filter-select"
                value={sort}
                onChange={(event) => update({ sort: event.target.value === "newest" ? null : event.target.value })}
              >
                {SORTS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={featured}
                  onChange={(event) => update({ featured: event.target.checked ? "1" : null })}
                />
                Featured only
              </label>
            </div>

            {data && (
              <div className="filter-meta">
                <span>
                  <SlidersHorizontal size={14} aria-hidden="true" /> Showing <strong>{data.total}</strong> of{" "}
                  {data.site_total} published project{data.site_total === 1 ? "" : "s"}
                </span>
                {hasFilters && (
                  <button type="button" className="btn btn-ghost btn-sm" onClick={clearAll}>
                    <X size={14} aria-hidden="true" /> Clear filters
                  </button>
                )}
              </div>
            )}
          </div>

          {state.loading && !data ? (
            <div className="project-grid" aria-busy="true" aria-label="Loading projects">
              {Array.from({ length: 6 }).map((_, index) => (
                <ProjectCardSkeleton key={index} />
              ))}
            </div>
          ) : state.error ? (
            <ErrorBlock error={state.error} onRetry={state.reload} title="We couldn't load the portfolio" />
          ) : data && data.projects.length > 0 ? (
            <>
              <div className={`project-grid${state.loading ? " is-refreshing" : ""}`} aria-busy={state.loading}>
                {data.projects.map((project) => (
                  <ProjectCard key={project.id} project={project} />
                ))}
              </div>
              <Pagination
                page={data.page}
                pages={data.pages}
                onChange={(nextPage) => {
                  update({ page: nextPage > 1 ? String(nextPage) : null });
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
                label="Portfolio pagination"
              />
            </>
          ) : hasFilters ? (
            <EmptyState
              icon={<Search size={30} />}
              title="No projects match these filters"
              description="Try a different keyword, category or status, or clear the filters to see every published project."
            >
              <button type="button" className="btn btn-primary" onClick={clearAll}>
                Clear all filters
              </button>
            </EmptyState>
          ) : (
            <EmptyState
              icon={<FolderOpen size={30} />}
              title="Published case studies will appear here"
              description="No projects have been published yet. We only show real project work once it is ready to share — nothing is invented for this page. Have a project in mind? Let's talk about it."
            >
              <Link to="/contact" className="btn btn-primary">
                Start a conversation <ArrowUpRight size={16} aria-hidden="true" />
              </Link>
              <Link to="/about-services" className="btn btn-secondary">
                Explore our services
              </Link>
            </EmptyState>
          )}
        </div>
      </section>

      <section className="section-tight">
        <div className="container-page">
          <div className="cta-panel">
            <span className="kicker no-rule" style={{ justifyContent: "center" }}>
              Your idea, built properly
            </span>
            <h2 className="display display-md">Want to discuss a project like these?</h2>
            <p>Tell us about your requirement and we will explore a practical combination of services for it.</p>
            <div className="hero-actions">
              <Link to="/contact" className="btn btn-primary btn-lg">
                Start a conversation <ArrowUpRight size={18} aria-hidden="true" />
              </Link>
              <Link to="/about-services" className="btn btn-secondary btn-lg">
                Explore our services
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
