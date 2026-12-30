import { useEffect, useState } from "react";
import {
  fetchDestinationById,
  fetchDestinationRatings,
  fetchPublishedGuides,
  safeExternalUrl,
} from "../services/api";

function formatFeeAmount(fee) {
  if (fee.amount === null || fee.amount === undefined || fee.amount === "") {
    return "Unverified / Confirm at gate";
  }
  const numeric = Number(fee.amount);
  if (Number.isNaN(numeric)) {
    return `${fee.amount} ${fee.currency || "KES"}`;
  }
  return `${fee.currency || "KES"} ${numeric.toLocaleString("en-KE", {
    minimumFractionDigits: numeric % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  })}`;
}

export default function DestinationDetail({
  destinationId,
  onBack,
  onPlanTrip,
}) {
  const [destination, setDestination] = useState(null);
  const [communityGuides, setCommunityGuides] = useState([]);
  const [ratingsData, setRatingsData] = useState({
    items: [],
    summary: { rating_avg: null, rating_count: 0 },
  });
  const [heroHidden, setHeroHidden] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const [item, guides, ratings] = await Promise.all([
          fetchDestinationById(destinationId),
          fetchPublishedGuides(destinationId).catch(() => []),
          fetchDestinationRatings(destinationId).catch(() => ({
            items: [],
            summary: { rating_avg: null, rating_count: 0 },
          })),
        ]);
        if (!active) return;
        setError("");
        setHeroHidden(false);
        setDestination(item);
        setCommunityGuides(guides);
        setRatingsData({
          items: ratings.items || [],
          summary: item.rating_summary ||
            ratings.summary || { rating_avg: null, rating_count: 0 },
        });
      } catch (err) {
        if (!active) return;
        setError(err.message || "Could not load destination details.");
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [destinationId, retryTick]);

  const heroImageUrl = safeExternalUrl(destination?.primary_image?.image_url);

  return (
    <section
      aria-labelledby="destination-detail-heading"
      className="detail-view"
    >
      <div className="detail-toolbar">
        <button type="button" className="btn-secondary" onClick={onBack}>
          ← Back to destinations
        </button>
        {destination && onPlanTrip && (
          <button
            type="button"
            className="btn-accent"
            onClick={() => onPlanTrip(destination.id)}
          >
            Plan a trip here →
          </button>
        )}
      </div>

      {loading && (
        <div role="status" aria-live="polite" className="state-box">
          Loading destination details, fees, and guides…
        </div>
      )}

      {!loading && error && (
        <div role="alert" className="state-box state-error">
          <p>{error}</p>
          <button
            type="button"
            className="btn-primary"
            onClick={() => {
              setLoading(true);
              setRetryTick((n) => n + 1);
            }}
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && destination && (
        <article className="detail-card">
          {heroImageUrl && !heroHidden && (
            <img
              src={heroImageUrl}
              alt={destination.name}
              className="detail-hero-img"
              loading="lazy"
              onError={() => setHeroHidden(true)}
            />
          )}

          <header className="detail-header">
            <div>
              <p className="eyebrow">
                {destination.county?.name || "Kenya"}
                {destination.county?.region
                  ? ` · ${destination.county.region}`
                  : ""}
              </p>
              <h2 id="destination-detail-heading">{destination.name}</h2>
            </div>
            <div className="meta-pills">
              {ratingsData.summary.rating_count > 0 && (
                <span className="pill rating-pill">
                  ★ {ratingsData.summary.rating_avg} (
                  {ratingsData.summary.rating_count}{" "}
                  {ratingsData.summary.rating_count === 1 ? "review" : "reviews"}
                  )
                </span>
              )}
              {destination.distance_from_nairobi_km != null && (
                <span className="pill">
                  {destination.distance_from_nairobi_km} km from Nairobi
                </span>
              )}
              {destination.duration && (
                <span className="pill">{destination.duration}</span>
              )}
              {destination.difficulty && (
                <span className="pill">{destination.difficulty}</span>
              )}
              {destination.best_season && (
                <span className="pill">Best: {destination.best_season}</span>
              )}
            </div>
          </header>

          <p className="detail-description">{destination.description}</p>

          {destination.managing_authority && (
            <p className="subtle-meta">
              <strong>Managing authority:</strong>{" "}
              {destination.managing_authority}
            </p>
          )}

          {destination.categories?.length > 0 && (
            <div className="category-row" aria-label="Categories">
              {destination.categories.map((cat) => (
                <span key={cat.id ?? cat.slug} className="tag">
                  {cat.name}
                </span>
              ))}
            </div>
          )}

          <section aria-labelledby="fees-heading" className="detail-section">
            <h3 id="fees-heading">Entry &amp; Conservation Fees</h3>
            <p className="subtle-meta">
              Always verify current rates before travel. Rows marked unverified
              do not have confirmed figures yet.
            </p>

            {destination.fees?.length > 0 ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Visitor</th>
                      <th scope="col">Age Group</th>
                      <th scope="col">Season</th>
                      <th scope="col">Amount</th>
                      <th scope="col">Status</th>
                      <th scope="col">Last Verified &amp; Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {destination.fees.map((fee) => (
                      <tr key={fee.id}>
                        <td>{fee.visitor_category}</td>
                        <td>{fee.age_group}</td>
                        <td>{fee.season_tier || "regular"}</td>
                        <td>{formatFeeAmount(fee)}</td>
                        <td>
                          <span
                            className={`status-badge status-${
                              fee.verification_status === "verified"
                                ? "verified"
                                : "unverified"
                            }`}
                          >
                            {fee.verification_status || "unverified"}
                          </span>
                        </td>
                        <td>
                          <span>
                            {fee.verified_at
                              ? `Verified ${fee.verified_at}`
                              : "Last verified: Not recorded"}
                          </span>
                          {safeExternalUrl(fee.source_url) && (
                            <>
                              {" · "}
                              <a
                                href={safeExternalUrl(fee.source_url)}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                Source
                              </a>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="subtle-meta">
                No fee entries recorded for this destination.
              </p>
            )}
          </section>

          <section
            aria-labelledby="activities-heading"
            className="detail-section"
          >
            <h3 id="activities-heading">Activities</h3>
            {destination.activities?.length > 0 ? (
              <ul className="card-list">
                {destination.activities.map((act) => (
                  <li key={act.id} className="sub-card">
                    <div className="sub-card-top">
                      <strong>{act.name}</strong>
                      {act.extra_fee_required && (
                        <span className="pill pill-warn">
                          Extra fee may apply
                        </span>
                      )}
                    </div>
                    <p className="subtle-meta">
                      {[act.category, act.duration, act.difficulty]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                    {act.notes && <p>{act.notes}</p>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="subtle-meta">No activities listed yet.</p>
            )}
          </section>

          <section aria-labelledby="guides-heading" className="detail-section">
            <h3 id="guides-heading">Field Notes &amp; Safety Guides</h3>
            {destination.guides?.length > 0 || communityGuides.length > 0 ? (
              <ul className="card-list">
                {destination.guides?.map((guide) => (
                  <li key={`ref-${guide.id}`} className="sub-card">
                    <div className="sub-card-top">
                      <strong>{guide.title}</strong>
                      <span className="tag">{guide.guide_type}</span>
                    </div>
                    <p>{guide.content}</p>
                    {(guide.verified_at ||
                      safeExternalUrl(guide.source_url)) && (
                      <p className="subtle-meta">
                        {guide.verified_at
                          ? `Verified ${guide.verified_at}`
                          : ""}
                        {safeExternalUrl(guide.source_url) && (
                          <>
                            {guide.verified_at ? " · " : ""}
                            <a
                              href={safeExternalUrl(guide.source_url)}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              Reference link
                            </a>
                          </>
                        )}
                      </p>
                    )}
                  </li>
                ))}
                {communityGuides.map((post) => (
                  <li key={`post-${post.id}`} className="sub-card">
                    <div className="sub-card-top">
                      <strong>{post.title}</strong>
                      <span className="tag">
                        Community · {post.guide_type}
                      </span>
                    </div>
                    <p className="subtle-meta">
                      By {post.author_name || `User #${post.author_id}`}
                    </p>
                    <p>{post.content}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="subtle-meta">
                No guides published for this destination yet.
              </p>
            )}
          </section>

          <section
            aria-labelledby="ratings-heading"
            className="detail-section"
          >
            <h3 id="ratings-heading">Traveller Ratings</h3>
            {ratingsData.items.length > 0 ? (
              <ul className="card-list">
                {ratingsData.items.map((r) => (
                  <li key={r.id} className="sub-card">
                    <div className="sub-card-top">
                      <strong>{r.author_name || "Traveller"}</strong>
                      <span className="pill rating-pill">★ {r.score} / 5</span>
                    </div>
                    {r.comment && <p>{r.comment}</p>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="subtle-meta">
                No traveller ratings yet. You can add a rating in Guides &amp;
                Admin.
              </p>
            )}
          </section>

          {destination.images?.length > 0 && (
            <section
              aria-labelledby="credits-heading"
              className="detail-section"
            >
              <h3 id="credits-heading">Image Credits &amp; Licences</h3>
              <ul className="subtle-list">
                {destination.images.map((img) => (
                  <li key={img.id}>
                    {img.attribution_text || img.author || "Media entry"}
                    {img.licence ? ` (${img.licence})` : ""}
                    {safeExternalUrl(img.commons_page_url) && (
                      <>
                        {" — "}
                        <a
                          href={safeExternalUrl(img.commons_page_url)}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Media source
                        </a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </article>
      )}
    </section>
  );
}
