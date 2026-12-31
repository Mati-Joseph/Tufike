import { useEffect, useState } from "react";
import "./App.css";
import AccountPanel from "./components/AccountPanel";
import AuthDialog from "./components/AuthDialog";
import DestinationDetail from "./components/DestinationDetail";
import GuidesAndAdminPanel from "./components/GuidesAndAdminPanel";
import HomeIntro from "./components/HomeIntro";
import ThemeToggle from "./components/ThemeToggle";
import TripBuilder from "./components/TripBuilder";
import { useAuth } from "./context/useAuth";
import { DESTINATION_PHOTOS } from "./data/homePhotos";
import {
  fetchCategories,
  fetchCounties,
  fetchDestinations,
  safeExternalUrl,
} from "./services/api";

const INITIAL_FILTERS = {
  q: "",
  county: "",
  category: "",
  visitor_category: "",
  min_price: "",
  max_price: "",
  sort: "name",
  page: 1,
  per_page: 9,
};

function getInitialInviteToken() {
  try {
    const params = new URLSearchParams(window.location.search);
    return (params.get("invite") || "").trim();
  } catch {
    return "";
  }
}

function getInitialTheme() {
  try {
    const savedTheme = window.localStorage.getItem("tufike-theme");
    if (savedTheme === "light" || savedTheme === "dark") return savedTheme;
    return window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  } catch {
    return "light";
  }
}

export default function App() {
  const { isAuthenticated, user, logout } = useAuth();
  const [initialInviteToken] = useState(getInitialInviteToken);
  const [activeTab, setActiveTab] = useState(() =>
    getInitialInviteToken() || window.location.hash.startsWith("#trip-")
      ? "trips"
      : "catalog",
  );
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [theme, setTheme] = useState(getInitialTheme);
  const [counties, setCounties] = useState([]);
  const [categories, setCategories] = useState([]);
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [searchDraft, setSearchDraft] = useState("");
  const [destinations, setDestinations] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    per_page: 9,
    total: 0,
    total_pages: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [plannedDestinationId, setPlannedDestinationId] = useState(null);
  const [brokenImages, setBrokenImages] = useState({});
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([fetchCounties(), fetchCategories()])
      .then(([countyList, categoryList]) => {
        if (!active) return;
        setCounties(countyList);
        setCategories(categoryList);
      })
      .catch(() => {
        // Filter dropdowns degrade gracefully if lookups fail
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (activeTab !== "catalog" || selectedId !== null) return;
    let active = true;

    async function load() {
      try {
        const { items, pagination: pageInfo } =
          await fetchDestinations(filters);
        if (!active) return;
        setError("");
        setDestinations(items);
        setPagination(pageInfo);
      } catch (err) {
        if (!active) return;
        setError(err.message || "Failed to load destinations.");
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [activeTab, filters, selectedId, retryTick]);

  function updateFilter(key, value) {
    setLoading(true);
    setFilters((prev) => ({
      ...prev,
      [key]: value,
      page: key === "page" ? value : 1,
    }));
  }

  function resetFilters() {
    setLoading(true);
    setFilters(INITIAL_FILTERS);
    setSearchDraft("");
  }

  const hasActiveFilters = Boolean(
    filters.q ||
      filters.county ||
      filters.category ||
      filters.visitor_category ||
      filters.min_price ||
      filters.max_price ||
      filters.sort !== INITIAL_FILTERS.sort ||
      searchDraft !== filters.q,
  );

  function triggerRetry() {
    setLoading(true);
    setRetryTick((n) => n + 1);
  }

  function handleBackToCatalog() {
    setLoading(true);
    setSelectedId(null);
  }

  function handlePlanTripForDestination(destId) {
    setPlannedDestinationId(destId);
    setSelectedId(null);
    setActiveTab("trips");
  }

  function toggleTheme() {
    const nextTheme = theme === "light" ? "dark" : "light";
    setTheme(nextTheme);
    try {
      window.localStorage.setItem("tufike-theme", nextTheme);
    } catch {
      // Theme still changes for this visit if storage is unavailable.
    }
  }

  return (
    <div className="app-shell" data-theme={theme}>
      <header className="site-header">
        <div className="header-inner">
          <a className="brand-lockup" href="/" aria-label="Tufike home">
            <span className="kenya-mark brand-mark" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <h1 className="brand-name">Tufike</h1>
          </a>
          <nav className="site-nav" aria-label="Primary navigation">
            <button
              type="button"
              className="nav-item"
              aria-pressed={activeTab === "catalog"}
              onClick={() => {
                if (activeTab !== "catalog" || selectedId !== null) {
                  setLoading(true);
                  setSelectedId(null);
                  setActiveTab("catalog");
                }
              }}
            >
              Destinations
            </button>
            <button
              type="button"
              className="nav-item"
              aria-pressed={activeTab === "trips"}
              onClick={() => setActiveTab("trips")}
            >
              Trips
            </button>
            <button
              type="button"
              className="nav-item"
              aria-pressed={activeTab === "guides"}
              onClick={() => setActiveTab("guides")}
            >
              Guides
            </button>
            {isAuthenticated ? (
              <div className="nav-user">
                <span className="subtle-meta">
                  {user?.full_name || user?.email}
                  {user?.role === "admin" ? " (Admin)" : ""}
                </span>
                <button
                  type="button"
                  className={
                    activeTab === "account"
                      ? "btn-primary"
                      : "btn-secondary"
                  }
                  onClick={() => setActiveTab("account")}
                >
                  Account
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => logout()}
                >
                  Sign Out
                </button>
              </div>
            ) : (
              <button
                type="button"
                className={authModalOpen ? "btn-primary" : "btn-secondary"}
                onClick={() => setAuthModalOpen(true)}
              >
                Sign In
              </button>
            )}
            <ThemeToggle theme={theme} onToggle={toggleTheme} />
          </nav>
        </div>
      </header>

      <main className="main-content">
        {activeTab === "account" &&
          (isAuthenticated ? (
            <AccountPanel onDeleted={() => setActiveTab("catalog")} />
          ) : (
            <div className="state-box">
              <p>Sign in to manage your account.</p>
              <button
                className="btn-primary"
                onClick={() => setAuthModalOpen(true)}
                type="button"
              >
                Sign in
              </button>
            </div>
          ))}
        {activeTab === "trips" && (
          <TripBuilder
            key={user?.id ?? "guest"}
            onRequestSignIn={() => setAuthModalOpen(true)}
            preselectedDestinationId={plannedDestinationId}
            initialInviteToken={initialInviteToken}
          />
        )}
        {activeTab === "guides" && <GuidesAndAdminPanel />}
        {activeTab === "catalog" &&
          (selectedId !== null ? (
            <DestinationDetail
              destinationId={selectedId}
              onBack={handleBackToCatalog}
              onPlanTrip={handlePlanTripForDestination}
            />
          ) : (
            <>
              <HomeIntro
                destinationCount={pagination.total}
                countyCount={counties.length}
                onPlanTrip={() => setActiveTab("trips")}
              />
              <div className="explore-heading">
                <div>
                  <p className="home-eyebrow">The directory</p>
                  <h2>Choose your next stop</h2>
                </div>
                <p>Search by place, county, activity, or listed fee.</p>
              </div>
              <form
                id="explore"
                className="filter-bar"
                aria-label="Filter destinations"
                aria-busy={loading}
                onSubmit={(e) => {
                  e.preventDefault();
                  const query = searchDraft.trim();
                  if (query === filters.q) {
                    triggerRetry();
                  } else {
                    updateFilter("q", query);
                  }
                }}
              >
                <div
                  className={`filter-search-row${hasActiveFilters ? " has-reset" : ""}`}
                >
                  <div className="field filter-search-field">
                    <label htmlFor="filter-q">Search destinations</label>
                    <input
                      id="filter-q"
                      type="search"
                      placeholder="Place, county, activity…"
                      value={searchDraft}
                      onChange={(e) => setSearchDraft(e.target.value)}
                    />
                  </div>
                  <button className="btn-primary filter-submit" type="submit">
                    Search
                  </button>
                  {hasActiveFilters && (
                    <button
                      type="button"
                      className="btn-secondary filter-reset"
                      onClick={resetFilters}
                    >
                      Reset filters
                    </button>
                  )}
                </div>

                <div className="filter-options">
                  <div className="field">
                    <label htmlFor="filter-county">County</label>
                    <select
                      id="filter-county"
                      value={filters.county}
                      onChange={(e) => updateFilter("county", e.target.value)}
                    >
                      <option value="">All counties</option>
                      {counties.map((c) => (
                        <option key={c.id ?? c.slug} value={c.slug}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="filter-category">Category</label>
                    <select
                      id="filter-category"
                      value={filters.category}
                      onChange={(e) => updateFilter("category", e.target.value)}
                    >
                      <option value="">All categories</option>
                      {categories.map((cat) => (
                        <option key={cat.id ?? cat.slug} value={cat.slug}>
                          {cat.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="filter-visitor">Visitor tier</label>
                    <select
                      id="filter-visitor"
                      value={filters.visitor_category}
                      onChange={(e) =>
                        updateFilter("visitor_category", e.target.value)
                      }
                    >
                      <option value="">Any visitor</option>
                      <option value="citizen">Citizen</option>
                      <option value="resident">Resident</option>
                      <option value="non_resident">Non-resident</option>
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="filter-sort">Sort by</label>
                    <select
                      id="filter-sort"
                      value={filters.sort}
                      onChange={(e) => updateFilter("sort", e.target.value)}
                    >
                      <option value="name">Name (A–Z)</option>
                      <option value="-name">Name (Z–A)</option>
                      <option value="price">Lowest fee first</option>
                      <option value="-price">Highest fee first</option>
                      <option value="distance">Closest to Nairobi</option>
                      <option value="-distance">Farthest from Nairobi</option>
                    </select>
                  </div>

                  <fieldset className="fee-range-field">
                    <legend>Fee range (KES)</legend>
                    <div className="fee-range-inputs">
                      <label htmlFor="filter-min-price">
                        Min
                        <input
                          id="filter-min-price"
                          type="number"
                          min="0"
                          step="50"
                          placeholder="0"
                          value={filters.min_price}
                          onChange={(e) =>
                            updateFilter("min_price", e.target.value)
                          }
                        />
                      </label>
                      <label htmlFor="filter-max-price">
                        Max
                        <input
                          id="filter-max-price"
                          type="number"
                          min="0"
                          step="50"
                          placeholder="Any"
                          value={filters.max_price}
                          onChange={(e) =>
                            updateFilter("max_price", e.target.value)
                          }
                        />
                      </label>
                    </div>
                  </fieldset>
                </div>
              </form>

              {loading && (
                <div
                  role="status"
                  aria-live="polite"
                  className="cards-grid"
                  aria-label="Loading destinations"
                >
                  {Array.from({ length: 6 }).map((_, idx) => (
                    <div
                      key={idx}
                      className="dest-card skeleton-card"
                      aria-hidden="true"
                    >
                      <div className="skeleton-line skeleton-title" />
                      <div className="skeleton-line" />
                      <div className="skeleton-line skeleton-short" />
                    </div>
                  ))}
                </div>
              )}

              {!loading && error && (
                <div role="alert" className="state-box state-error">
                  <p>{error}</p>
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={triggerRetry}
                  >
                    Try again
                  </button>
                </div>
              )}

              {!loading && !error && destinations.length === 0 && (
                <div className="state-box">
                  <p>No destinations match your current filters.</p>
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={resetFilters}
                  >
                    Clear all filters
                  </button>
                </div>
              )}

              {!loading && !error && destinations.length > 0 && (
                <>
                  <div className="results-summary" aria-live="polite">
                    {destinations.length === pagination.total ? (
                      <>
                        Showing all <strong>{pagination.total}</strong>{" "}
                        {pagination.total === 1 ? "destination" : "destinations"}
                      </>
                    ) : (
                      <>
                        Showing{" "}
                        <strong>
                          {(pagination.page - 1) * pagination.per_page + 1}–
                          {(pagination.page - 1) * pagination.per_page +
                            destinations.length}
                        </strong>{" "}
                        of <strong>{pagination.total}</strong> destinations
                      </>
                    )}
                  </div>

                  <div className="cards-grid">
                    {destinations.map((dest) => {
                      const apiThumbUrl = safeExternalUrl(
                        dest.primary_image?.image_url,
                      );
                      const curatedPhoto = DESTINATION_PHOTOS[dest.slug];
                      const thumbUrl = apiThumbUrl || curatedPhoto?.src;
                      return (
                        <article key={dest.id} className="dest-card">
                          {thumbUrl && !brokenImages[dest.id] && (
                            <img
                              src={thumbUrl}
                              alt={curatedPhoto?.alt || dest.name}
                              className="card-thumb"
                              loading="lazy"
                              onError={() =>
                                setBrokenImages((prev) => ({
                                  ...prev,
                                  [dest.id]: true,
                                }))
                              }
                            />
                          )}
                          {curatedPhoto &&
                            !apiThumbUrl &&
                            thumbUrl &&
                            !brokenImages[dest.id] && (
                            <p className="card-image-credit">
                              Photo: <a href={curatedPhoto.source} target="_blank" rel="noreferrer">
                                {curatedPhoto.credit}
                              </a>
                            </p>
                          )}
                          <div className="card-meta-top">
                            <span>{dest.county?.name || "Kenya"}</span>
                            {dest.distance_from_nairobi_km != null && (
                              <span>{dest.distance_from_nairobi_km} km</span>
                            )}
                          </div>

                          <h2>{dest.name}</h2>
                          <p className="card-desc">{dest.description}</p>

                          {dest.categories?.length > 0 && (
                            <div className="category-row">
                              {dest.categories.map((cat) => (
                                <span key={cat.id ?? cat.slug} className="tag">
                                  {cat.name}
                                </span>
                              ))}
                            </div>
                          )}

                          <div className="card-footer">
                            <span className="fee-preview">
                              {dest.min_fee_amount
                                ? `From KES ${Number(dest.min_fee_amount).toLocaleString("en-KE")}`
                                : "Fee unverified"}
                            </span>
                            <button
                              type="button"
                              className="btn-primary"
                              onClick={() => setSelectedId(dest.id)}
                            >
                              View details
                            </button>
                          </div>
                        </article>
                      );
                    })}
                  </div>

                  {pagination.total_pages > 1 && (
                    <nav
                      aria-label="Destination pagination"
                      className="pagination-bar"
                    >
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={pagination.page <= 1}
                        onClick={() =>
                          updateFilter("page", Math.max(1, pagination.page - 1))
                        }
                      >
                        Previous
                      </button>
                      <span>
                        Page <strong>{pagination.page}</strong> of{" "}
                        <strong>{pagination.total_pages}</strong>
                      </span>
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={pagination.page >= pagination.total_pages}
                        onClick={() =>
                          updateFilter(
                            "page",
                            Math.min(
                              pagination.total_pages,
                              pagination.page + 1,
                            ),
                          )
                        }
                      >
                        Next
                      </button>
                    </nav>
                  )}
                </>
              )}
            </>
          ))}
      </main>

      <AuthDialog
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={() => setAuthModalOpen(false)}
      />

      <footer className="site-footer">
        <div className="footer-inner">
          <span>TUFIKE · Kenya Trip Planner</span>
          <span>
            Verify current park &amp; conservation fees with KWS, KFS, NMK, or
            county authorities before travel.
          </span>
          <span className="footer-credit">
            Built by Mati
            <a href="mailto:mati.joseph.dev@gmail.com">
              mati.joseph.dev@gmail.com
            </a>
          </span>
        </div>
      </footer>
    </div>
  );
}
