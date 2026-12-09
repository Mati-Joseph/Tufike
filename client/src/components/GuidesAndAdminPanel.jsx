import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../context/useAuth";
import { api, fetchDestinations } from "../services/api";

export default function GuidesAndAdminPanel() {
  const { isAuthenticated, user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [guides, setGuides] = useState([]);
  const [adminGuides, setAdminGuides] = useState([]);
  const [destinations, setDestinations] = useState([]);
  const [destId, setDestId] = useState("");
  const [title, setTitle] = useState("");
  const [guideType, setGuideType] = useState("itinerary");
  const [content, setContent] = useState("");
  const [ratingDestId, setRatingDestId] = useState("");
  const [ratingScore, setRatingScore] = useState("5");
  const [ratingComment, setRatingComment] = useState("");
  const [feeIdInput, setFeeIdInput] = useState("");
  const [feeSourceUrl, setFeeSourceUrl] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [guidesRes, destData] = await Promise.all([
        api.get("/api/v1/guides"),
        fetchDestinations({ page: 1, per_page: 50 }),
      ]);
      setGuides(guidesRes.data?.data || []);
      const destItems = destData.items || [];
      setDestinations(destItems);
      if (destItems.length > 0) {
        const firstId = String(destItems[0].id);
        setDestId((prev) => prev || firstId);
        setRatingDestId((prev) => prev || firstId);
      }
      if (isAdmin) {
        const adminRes = await api.get("/api/v1/admin/guides");
        setAdminGuides(adminRes.data?.data || []);
      }
    } catch (err) {
      setError(err.message || "Failed to load guides.");
    }
  }, [isAdmin]);

  useEffect(() => {
    let active = true;

    async function fetchPanelData() {
      try {
        const [guidesRes, destData] = await Promise.all([
          api.get("/api/v1/guides"),
          fetchDestinations({ page: 1, per_page: 50 }),
        ]);
        if (!active) return;

        setGuides(guidesRes.data?.data || []);
        const destItems = destData.items || [];
        setDestinations(destItems);
        if (destItems.length > 0) {
          const firstId = String(destItems[0].id);
          setDestId((prev) => prev || firstId);
          setRatingDestId((prev) => prev || firstId);
        }
        if (isAdmin) {
          const adminRes = await api.get("/api/v1/admin/guides");
          if (active) setAdminGuides(adminRes.data?.data || []);
        }
      } catch (err) {
        if (active) setError(err.message || "Failed to load guides.");
      }
    }

    fetchPanelData();
    return () => {
      active = false;
    };
  }, [isAdmin]);

  async function handleCreateGuide(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.post("/api/v1/guides", {
        destination_id: Number(destId),
        title,
        guide_type: guideType,
        content,
      });
      setTitle("");
      setContent("");
      setMessage("Guide submitted for admin review.");
      await loadData();
    } catch (err) {
      setError(err.message || "Could not submit guide.");
    }
  }

  async function handleSubmitRating(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(
        `/api/v1/destinations/${Number(ratingDestId)}/ratings`,
        {
          score: Number(ratingScore),
          comment: ratingComment,
        },
      );
      setRatingComment("");
      setMessage(
        `Rating saved. Average: ${data.summary?.rating_avg ?? "—"} (${data.summary?.rating_count ?? 0} reviews).`,
      );
    } catch (err) {
      setError(err.message || "Could not save rating.");
    }
  }

  async function handleModerate(guideId, nextStatus) {
    setError("");
    setMessage("");
    try {
      await api.patch(`/api/v1/admin/guides/${guideId}/moderate`, {
        status: nextStatus,
      });
      setMessage(`Guide marked ${nextStatus}.`);
      await loadData();
    } catch (err) {
      setError(err.message || "Moderation action failed.");
    }
  }

  async function handleVerifyFee(e) {
    e.preventDefault();
    if (!feeIdInput) return;
    setError("");
    setMessage("");
    try {
      await api.patch(`/api/v1/admin/fees/${Number(feeIdInput)}/verify`, {
        verification_status: "verified",
        source_url: feeSourceUrl.trim() || null,
      });
      setFeeIdInput("");
      setFeeSourceUrl("");
      setMessage("Fee marked as verified.");
    } catch (err) {
      setError(err.message || "Could not verify fee.");
    }
  }

  return (
    <section aria-labelledby="guides-panel-heading" className="detail-view">
      <div className="detail-card">
        <h2 id="guides-panel-heading">
          Community Guides, Ratings &amp; Moderation
        </h2>

        {error && (
          <div role="alert" className="state-box state-error">
            <p>{error}</p>
          </div>
        )}
        {message && (
          <p role="status" aria-live="polite" className="subtle-meta">
            {message}
          </p>
        )}

        <div className="detail-section">
          <h3>Published Guides</h3>
          {guides.length === 0 ? (
            <p className="subtle-meta">No published community guides yet.</p>
          ) : (
            <ul className="card-list">
              {guides.map((g) => (
                <li key={g.id} className="sub-card">
                  <div className="sub-card-top">
                    <strong>{g.title}</strong>
                    <span className="tag">{g.guide_type}</span>
                  </div>
                  <p className="subtle-meta">
                    {g.destination_name} · By{" "}
                    {g.author_name || `User #${g.author_id}`}
                  </p>
                  <p>{g.content}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        {isAuthenticated && (
          <>
            <div className="detail-section">
              <h3>Submit a Guide Post</h3>
              <form onSubmit={handleCreateGuide} className="filter-bar">
                <div className="field">
                  <label htmlFor="guide-dest">Destination</label>
                  <select
                    id="guide-dest"
                    value={destId}
                    onChange={(e) => setDestId(e.target.value)}
                  >
                    {destinations.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="guide-title">Title</label>
                  <input
                    id="guide-title"
                    type="text"
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="guide-type">Type</label>
                  <select
                    id="guide-type"
                    value={guideType}
                    onChange={(e) => setGuideType(e.target.value)}
                  >
                    <option value="itinerary">Itinerary</option>
                    <option value="safety">Safety</option>
                    <option value="budget">Budget</option>
                  </select>
                </div>
                <div className="field field-grow">
                  <label htmlFor="guide-content">Guide Content</label>
                  <input
                    id="guide-content"
                    type="text"
                    required
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                  />
                </div>
                <div className="field field-actions">
                  <button type="submit" className="btn-primary">
                    Submit Guide
                  </button>
                </div>
              </form>
            </div>

            <div className="detail-section">
              <h3>Rate a Destination (1–5)</h3>
              <form onSubmit={handleSubmitRating} className="filter-bar">
                <div className="field">
                  <label htmlFor="rating-dest">Destination</label>
                  <select
                    id="rating-dest"
                    value={ratingDestId}
                    onChange={(e) => setRatingDestId(e.target.value)}
                  >
                    {destinations.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field field-sm">
                  <label htmlFor="rating-score">Score</label>
                  <select
                    id="rating-score"
                    value={ratingScore}
                    onChange={(e) => setRatingScore(e.target.value)}
                  >
                    <option value="5">5</option>
                    <option value="4">4</option>
                    <option value="3">3</option>
                    <option value="2">2</option>
                    <option value="1">1</option>
                  </select>
                </div>
                <div className="field field-grow">
                  <label htmlFor="rating-comment">Comment</label>
                  <input
                    id="rating-comment"
                    type="text"
                    value={ratingComment}
                    onChange={(e) => setRatingComment(e.target.value)}
                  />
                </div>
                <div className="field field-actions">
                  <button type="submit" className="btn-secondary">
                    Save Rating
                  </button>
                </div>
              </form>
            </div>
          </>
        )}

        {isAdmin && (
          <div className="detail-section">
            <h3>Admin Moderation Queue</h3>
            <ul className="card-list">
              {adminGuides.map((g) => (
                <li key={g.id} className="sub-card">
                  <div className="sub-card-top">
                    <strong>
                      {g.title} ({g.status})
                    </strong>
                    <div className="category-row">
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleModerate(g.id, "published")}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => handleModerate(g.id, "rejected")}
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                  <p>{g.content}</p>
                </li>
              ))}
            </ul>

            <form onSubmit={handleVerifyFee} className="filter-bar">
              <div className="field field-sm">
                <label htmlFor="admin-fee-id">Fee ID</label>
                <input
                  id="admin-fee-id"
                  type="number"
                  min="1"
                  required
                  value={feeIdInput}
                  onChange={(e) => setFeeIdInput(e.target.value)}
                />
              </div>
              <div className="field field-grow">
                <label htmlFor="admin-fee-source">Source URL</label>
                <input
                  id="admin-fee-source"
                  type="url"
                  placeholder="https://..."
                  value={feeSourceUrl}
                  onChange={(e) => setFeeSourceUrl(e.target.value)}
                />
              </div>
              <div className="field field-actions">
                <button type="submit" className="btn-secondary">
                  Verify Fee
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </section>
  );
}
