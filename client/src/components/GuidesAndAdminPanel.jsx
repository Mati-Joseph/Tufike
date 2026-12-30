import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../context/useAuth";
import { api, fetchDestinations } from "../services/api";

async function fetchGuidesSnapshot(isAuthenticated, isAdmin) {
  const [guidesRes, destData] = await Promise.all([
    api.get("/api/v1/guides"),
    fetchDestinations({ page: 1, per_page: 50 }),
  ]);

  let myGuides = [];
  if (isAuthenticated) {
    const myRes = await api.get("/api/v1/guides/mine");
    myGuides = myRes.data?.data || [];
  }

  let adminGuides = [];
  let adminFees = [];
  if (isAdmin) {
    const [adminRes, feesRes] = await Promise.all([
      api.get("/api/v1/admin/guides"),
      api.get("/api/v1/admin/fees"),
    ]);
    adminGuides = adminRes.data?.data || [];
    adminFees = feesRes.data?.data || [];
  }

  return {
    guides: guidesRes.data?.data || [],
    destItems: destData.items || [],
    myGuides,
    adminGuides,
    adminFees,
  };
}

export default function GuidesAndAdminPanel() {
  const { isAuthenticated, user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [guides, setGuides] = useState([]);
  const [myGuides, setMyGuides] = useState([]);
  const [adminGuides, setAdminGuides] = useState([]);
  const [adminFees, setAdminFees] = useState([]);
  const [destinations, setDestinations] = useState([]);
  const [destId, setDestId] = useState("");
  const [title, setTitle] = useState("");
  const [guideType, setGuideType] = useState("itinerary");
  const [content, setContent] = useState("");
  const [editingGuideId, setEditingGuideId] = useState(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [ratingDestId, setRatingDestId] = useState("");
  const [ratingScore, setRatingScore] = useState("5");
  const [ratingComment, setRatingComment] = useState("");
  const [feeIdInput, setFeeIdInput] = useState("");
  const [feeSourceUrl, setFeeSourceUrl] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const applySnapshot = useCallback((snapshot) => {
    setGuides(snapshot.guides);
    setDestinations(snapshot.destItems);
    setMyGuides(snapshot.myGuides);
    setAdminGuides(snapshot.adminGuides);
    setAdminFees(snapshot.adminFees);
    if (snapshot.destItems.length > 0) {
      const firstId = String(snapshot.destItems[0].id);
      setDestId((prev) => prev || firstId);
      setRatingDestId((prev) => prev || firstId);
    }
    if (snapshot.adminFees.length > 0) {
      const firstUnverified =
        snapshot.adminFees.find((f) => f.verification_status !== "verified") ||
        snapshot.adminFees[0];
      setFeeIdInput((prev) => prev || String(firstUnverified.id));
    }
  }, []);

  const loadData = useCallback(async () => {
    try {
      const snapshot = await fetchGuidesSnapshot(isAuthenticated, isAdmin);
      applySnapshot(snapshot);
    } catch (err) {
      setError(err.message || "Failed to load guides.");
    }
  }, [applySnapshot, isAuthenticated, isAdmin]);

  useEffect(() => {
    let active = true;

    async function fetchPanelData() {
      try {
        const snapshot = await fetchGuidesSnapshot(isAuthenticated, isAdmin);
        if (active) applySnapshot(snapshot);
      } catch (err) {
        if (active) setError(err.message || "Failed to load guides.");
      }
    }

    fetchPanelData();
    return () => {
      active = false;
    };
  }, [applySnapshot, isAuthenticated, isAdmin]);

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

  async function handleSaveGuideEdit(e) {
    e.preventDefault();
    if (!editingGuideId) return;
    setError("");
    setMessage("");
    try {
      await api.patch(`/api/v1/guides/${editingGuideId}`, {
        title: editTitle,
        content: editContent,
      });
      setEditingGuideId(null);
      setMessage("Guide updated.");
      await loadData();
    } catch (err) {
      setError(err.message || "Could not update guide.");
    }
  }

  async function handleDeleteGuide(guideId) {
    setError("");
    setMessage("");
    try {
      await api.delete(`/api/v1/guides/${guideId}`);
      if (editingGuideId === guideId) setEditingGuideId(null);
      setMessage("Guide deleted.");
      await loadData();
    } catch (err) {
      setError(err.message || "Could not delete guide.");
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
      setFeeSourceUrl("");
      setMessage("Fee marked as verified.");
      await loadData();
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
          <p role="status" aria-live="polite" className="status-banner">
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
              <h3>My Submitted Guides</h3>
              {myGuides.length === 0 ? (
                <p className="subtle-meta">
                  You have not submitted any guides yet.
                </p>
              ) : (
                <ul className="card-list">
                  {myGuides.map((g) => (
                    <li key={g.id} className="sub-card">
                      <div className="sub-card-top">
                        <strong>{g.title}</strong>
                        <div className="inline-row">
                          <span
                            className={`status-badge ${
                              g.status === "published"
                                ? "status-verified"
                                : "status-unverified"
                            }`}
                          >
                            {g.status}
                          </span>
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => {
                              setEditingGuideId(g.id);
                              setEditTitle(g.title);
                              setEditContent(g.content);
                            }}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn-danger"
                            onClick={() => handleDeleteGuide(g.id)}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                      <p className="subtle-meta">
                        {g.destination_name} · {g.guide_type}
                      </p>
                      <p>{g.content}</p>
                    </li>
                  ))}
                </ul>
              )}

              {editingGuideId && (
                <form onSubmit={handleSaveGuideEdit} className="filter-bar">
                  <div className="field">
                    <label htmlFor="edit-guide-title">Edit Title</label>
                    <input
                      id="edit-guide-title"
                      type="text"
                      required
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                    />
                  </div>
                  <div className="field field-grow">
                    <label htmlFor="edit-guide-content">Edit Content</label>
                    <input
                      id="edit-guide-content"
                      type="text"
                      required
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                    />
                  </div>
                  <div className="field field-actions">
                    <div className="inline-row">
                      <button type="submit" className="btn-primary">
                        Save
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => setEditingGuideId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                </form>
              )}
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
            {adminGuides.length === 0 ? (
              <p className="subtle-meta">No community guides submitted yet.</p>
            ) : (
              <ul className="card-list">
                {adminGuides.map((g) => (
                  <li key={g.id} className="sub-card">
                    <div className="sub-card-top">
                      <strong>
                        {g.title} ({g.status})
                      </strong>
                      <div className="inline-row">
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
                    <p className="subtle-meta">
                      {g.destination_name} · By{" "}
                      {g.author_name || `User #${g.author_id}`}
                    </p>
                    <p>{g.content}</p>
                  </li>
                ))}
              </ul>
            )}

            <h3>Verify Entry Fees</h3>
            <form onSubmit={handleVerifyFee} className="filter-bar">
              <div className="field field-grow">
                <label htmlFor="admin-fee-id">Fee Entry</label>
                {adminFees.length > 0 ? (
                  <select
                    id="admin-fee-id"
                    value={feeIdInput}
                    onChange={(e) => setFeeIdInput(e.target.value)}
                  >
                    {adminFees.map((f) => (
                      <option key={f.id} value={f.id}>
                        #{f.id} {f.destination_name} · {f.visitor_category}{" "}
                        {f.age_group} (
                        {f.amount ? `${f.currency} ${f.amount}` : "Unpriced"}) [
                        {f.verification_status}]
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    id="admin-fee-id"
                    type="number"
                    min="1"
                    required
                    value={feeIdInput}
                    onChange={(e) => setFeeIdInput(e.target.value)}
                  />
                )}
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
