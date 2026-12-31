import { useEffect, useState } from "react";
import { useAuth } from "../context/useAuth";
import { api, fetchDestinations } from "../services/api";
import GuestTripPlanner from "./GuestTripPlanner";

const tripIdFromHash = () =>
  Number(window.location.hash.match(/^#trip-(\d+)$/)?.[1]) || null;

export default function TripBuilder({
  onRequestSignIn,
  preselectedDestinationId = null,
  initialInviteToken = "",
}) {
  const { isAuthenticated, user } = useAuth();
  const [trips, setTrips] = useState([]);
  const [destinations, setDestinations] = useState([]);
  const [pitstops, setPitstops] = useState([]);
  const [activeTripId, setActiveTripId] = useState(tripIdFromHash);
  const [title, setTitle] = useState("");
  const [destinationId, setDestinationId] = useState(
    preselectedDestinationId ? String(preselectedDestinationId) : "",
  );
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [visitorCategory, setVisitorCategory] = useState("citizen");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteTokenInput, setInviteTokenInput] = useState(
    initialInviteToken || "",
  );
  const [invite, setInvite] = useState({ tripId: null, token: "" });
  const [selectedPitstopId, setSelectedPitstopId] = useState("");
  const [priceDrafts, setPriceDrafts] = useState({});
  const [loading, setLoading] = useState(Boolean(isAuthenticated));
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  const activeTrip = trips.find((t) => t.id === activeTripId) || null;
  const lastCreatedToken =
    invite.tripId === activeTrip?.id ? invite.token : "";
  const isOwner = Boolean(
    activeTrip &&
    user &&
    (activeTrip.owner_id === user.id || user.role === "admin"),
  );

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;

    async function load() {
      try {
        const [tripsRes, destData, pitRes] = await Promise.all([
          api.get("/api/v1/trips"),
          fetchDestinations({ page: 1, per_page: 50 }),
          api.get("/api/v1/trips/pitstops"),
        ]);
        if (!active) return;

        const loadedTrips = tripsRes.data?.data || [];
        const loadedDests = destData.items || [];
        const loadedPits = pitRes.data?.data || [];

        setError("");
        setTrips(loadedTrips);
        setDestinations(loadedDests);
        setDestinationId((prev) => {
          if (preselectedDestinationId) {
            return String(preselectedDestinationId);
          }
          return prev || (loadedDests[0] ? String(loadedDests[0].id) : "");
        });
        setPitstops(loadedPits);
        setSelectedPitstopId(
          (prev) => prev || (loadedPits[0] ? String(loadedPits[0].id) : ""),
        );
      } catch (err) {
        if (active) setError(err.message || "Could not load trips.");
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [isAuthenticated, preselectedDestinationId]);

  useEffect(() => {
    const sync = () => setActiveTripId(tripIdFromHash());
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);

  function goToTrip(id) {
    const url = id ? `#trip-${id}` : window.location.pathname;
    window.history.pushState(null, "", url);
    setActiveTripId(id);
  }

  function showTrip(id) {
    setError("");
    setStatusMsg("");
    goToTrip(id);
  }

  function upsertTrip(updated) {
    setTrips((prev) => {
      const exists = prev.some((t) => t.id === updated.id);
      return exists
        ? prev.map((t) => (t.id === updated.id ? updated : t))
        : [updated, ...prev];
    });
    goToTrip(updated.id);
  }

  async function handleCreateTrip(e) {
    e.preventDefault();
    setError("");
    setStatusMsg("");
    try {
      const { data } = await api.post("/api/v1/trips", {
        title,
        destination_id: Number(destinationId),
        start_date: startDate,
        end_date: endDate,
        visitor_category: visitorCategory,
      });
      upsertTrip(data.data);
      setTitle("");
      setStartDate("");
      setEndDate("");
      setStatusMsg("Trip created.");
    } catch (err) {
      setError(err.message || "Failed to create trip.");
    }
  }

  async function handleDeleteTrip() {
    if (!activeTrip) return;
    setError("");
    setStatusMsg("");
    try {
      await api.delete(`/api/v1/trips/${activeTrip.id}`);
      const remaining = trips.filter((t) => t.id !== activeTrip.id);
      setTrips(remaining);
      goToTrip(null);
      setStatusMsg("Trip deleted.");
    } catch (err) {
      setError(err.message || "Failed to delete trip.");
    }
  }

  async function handleCreateInvite(e) {
    e.preventDefault();
    if (!activeTrip) return;
    setError("");
    setStatusMsg("");
    try {
      const { data } = await api.post(
        `/api/v1/trips/${activeTrip.id}/invites`,
        {
          email: inviteEmail.trim() || null,
        },
      );
      const token = data.data?.token || "";
      setInvite({ tripId: activeTrip.id, token });
      setInviteEmail("");
      setStatusMsg("Invite token generated.");
    } catch (err) {
      setError(err.message || "Failed to create invite.");
    }
  }

  async function handleCopyInviteLink() {
    if (!lastCreatedToken) return;
    const shareUrl = `${window.location.origin}/?invite=${encodeURIComponent(lastCreatedToken)}`;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setStatusMsg("Invite link copied to clipboard.");
    } catch {
      window.prompt("Copy this invite link:", shareUrl);
    }
  }

  async function handleAcceptInvite(e) {
    e.preventDefault();
    const tok = inviteTokenInput.trim().split("invite=").pop().split("&")[0];
    if (!tok) return;
    setError("");
    setStatusMsg("");
    try {
      const { data } = await api.post(
        `/api/v1/trips/invites/${encodeURIComponent(tok)}/accept`,
      );
      upsertTrip(data.data);
      setInviteTokenInput("");
      setStatusMsg("Joined trip.");
    } catch (err) {
      setError(err.message || "Could not accept invite.");
    }
  }

  async function handleToggleActivity(tripActivity) {
    if (!activeTrip) return;
    setError("");
    try {
      const { data } = await api.patch(
        `/api/v1/trips/${activeTrip.id}/activities/${tripActivity.id}`,
        { selected: !tripActivity.selected },
      );
      upsertTrip(data.data);
    } catch (err) {
      setError(err.message || "Failed to update activity.");
    }
  }

  async function handleSaveActivityPrice(tripActivity) {
    if (!activeTrip) return;
    const rawDraft =
      priceDrafts[tripActivity.id] ?? tripActivity.price_snapshot ?? "0";
    setError("");
    setStatusMsg("");
    try {
      const { data } = await api.patch(
        `/api/v1/trips/${activeTrip.id}/activities/${tripActivity.id}`,
        { price_snapshot: rawDraft },
      );
      upsertTrip(data.data);
      setStatusMsg(`Updated cost for ${tripActivity.name}.`);
    } catch (err) {
      setError(err.message || "Failed to update activity cost.");
    }
  }

  async function handleAddPitstop(e) {
    e.preventDefault();
    if (!activeTrip || !selectedPitstopId) return;
    setError("");
    try {
      const { data } = await api.post(
        `/api/v1/trips/${activeTrip.id}/pitstops`,
        {
          pitstop_id: Number(selectedPitstopId),
          selected: true,
        },
      );
      upsertTrip(data.data);
      setStatusMsg("Pitstop added to trip.");
    } catch (err) {
      setError(err.message || "Failed to add pitstop.");
    }
  }

  async function handleTogglePitstop(tp) {
    if (!activeTrip) return;
    setError("");
    try {
      const { data } = await api.patch(
        `/api/v1/trips/${activeTrip.id}/pitstops/${tp.id}`,
        { selected: !tp.selected },
      );
      upsertTrip(data.data);
    } catch (err) {
      setError(err.message || "Failed to update pitstop.");
    }
  }

  if (!isAuthenticated) {
    return (
      <section aria-labelledby="trip-builder-heading" className="detail-view">
        <div className="detail-card">
          <h2 id="trip-builder-heading">Plan a trip</h2>
          {initialInviteToken && <p>Sign in to accept your trip invite.</p>}
          <GuestTripPlanner
            initialDestinationId={preselectedDestinationId}
            onRequestSignIn={onRequestSignIn}
          />
        </div>
      </section>
    );
  }

  const activeDest = activeTrip
    ? destinations.find((d) => d.id === activeTrip.destination_id)
    : null;

  return (
    <section aria-labelledby="trip-builder-heading" className="detail-view">
      <div className="detail-card">
        <h2 id="trip-builder-heading">
          {activeTrip ? activeTrip.title : "Group Trip Builder"}
        </h2>
        {activeTrip && (
          <button
            type="button"
            className="btn-secondary"
            onClick={() => showTrip(null)}
          >
            Back to all trips
          </button>
        )}

        {loading && (
          <p role="status" aria-live="polite" className="subtle-meta">
            Loading trips…
          </p>
        )}

        {error && (
          <div role="alert" className="state-box state-error">
            <p>{error}</p>
          </div>
        )}

        {statusMsg && (
          <p role="status" aria-live="polite" className="status-banner">
            {statusMsg}
          </p>
        )}

        {!activeTrip && (
          <>
        <GuestTripPlanner signedIn onSaved={upsertTrip} />
        <form onSubmit={handleCreateTrip} className="filter-bar">
          <div className="field">
            <label htmlFor="trip-title">Trip Title</label>
            <input
              id="trip-title"
              type="text"
              required
              placeholder="e.g. Naivasha Weekend"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="trip-dest">Destination</label>
            <select
              id="trip-dest"
              value={destinationId}
              onChange={(e) => setDestinationId(e.target.value)}
            >
              {destinations.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="trip-start">Start Date</label>
            <input
              id="trip-start"
              type="date"
              required
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="trip-end">End Date</label>
            <input
              id="trip-end"
              type="date"
              required
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="trip-visitor">Visitor Tier</label>
            <select
              id="trip-visitor"
              value={visitorCategory}
              onChange={(e) => setVisitorCategory(e.target.value)}
            >
              <option value="citizen">Citizen</option>
              <option value="resident">Resident</option>
              <option value="non_resident">Non-resident</option>
            </select>
          </div>
          <div className="field field-actions">
            <button type="submit" className="btn-primary">
              Create Trip
            </button>
          </div>
        </form>

        <form onSubmit={handleAcceptInvite} className="filter-bar">
          <div className="field field-grow">
            <label htmlFor="accept-invite-token">Join via Invite Token</label>
            <input
              id="accept-invite-token"
              type="text"
              placeholder="Paste invite token…"
              value={inviteTokenInput}
              onChange={(e) => setInviteTokenInput(e.target.value)}
            />
          </div>
          <div className="field field-actions">
            <button type="submit" className="btn-secondary">
              Accept Invite
            </button>
          </div>
        </form>

        {trips.length > 0 && (
          <div className="detail-section">
            <h3>Your trips</h3>
            <ul className="card-list">
              {trips.map((t) => (
                <li key={t.id} className="sub-card">
                  <div className="sub-card-top">
                    <span>
                      <strong>{t.title}</strong>, {t.destination_name},{" "}
                      {t.start_date} to {t.end_date}
                    </span>
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => showTrip(t.id)}
                    >
                      Open trip
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
          </>
        )}

        {activeTrip && (
          <div className="detail-section">
            <div className="detail-header">
              <div>
                <h3>{activeTrip.destination_name || "Destination"}</h3>
                <p className="subtle-meta">
                  Dates: {activeTrip.start_date} to {activeTrip.end_date} ·
                  Tier: {activeTrip.visitor_category} · Members:{" "}
                  {activeTrip.cost_summary?.member_count} · Total:{" "}
                  <strong>
                    {activeTrip.cost_summary?.currency}{" "}
                    {activeTrip.cost_summary?.total_cost}
                  </strong>{" "}
                  (
                  <strong>
                    {activeTrip.cost_summary?.currency}{" "}
                    {activeTrip.cost_summary?.cost_per_person}
                  </strong>{" "}
                  per person)
                </p>
                {activeDest?.min_fee_amount && (
                  <p className="subtle-meta">
                    Destination entry fee reference: from KES{" "}
                    {Number(activeDest.min_fee_amount).toLocaleString("en-KE")}{" "}
                    (verify at gate).
                  </p>
                )}
              </div>
              {isOwner && (
                <button
                  type="button"
                  className="btn-danger"
                  onClick={handleDeleteTrip}
                >
                  Delete Trip
                </button>
              )}
            </div>

            <div className="detail-section">
              <h4>Members</h4>
              <ul className="subtle-list">
                {(activeTrip.members || []).map((m) => (
                  <li key={m.id}>
                    {m.full_name || `User #${m.user_id}`} ({m.member_role})
                  </li>
                ))}
              </ul>

              {isOwner && (
                <form onSubmit={handleCreateInvite} className="filter-bar">
                  <div className="field field-grow">
                    <label htmlFor="invite-email">
                      Invite by Email (optional)
                    </label>
                    <input
                      id="invite-email"
                      type="email"
                      placeholder="friend@example.com"
                      value={inviteEmail}
                      onChange={(e) => setInviteEmail(e.target.value)}
                    />
                  </div>
                  <div className="field field-actions">
                    <button type="submit" className="btn-secondary">
                      Generate Invite Link/Token
                    </button>
                  </div>
                </form>
              )}

              {lastCreatedToken && (
                <div className="inline-row">
                  <span className="subtle-meta">
                    Invite token: <code>{lastCreatedToken}</code>
                  </span>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={handleCopyInviteLink}
                  >
                    Copy Share Link
                  </button>
                </div>
              )}
            </div>

            <div className="detail-section">
              <h4>Activities &amp; Cost Snapshots</h4>
              <p className="subtle-meta">
                Totals include only the activity costs you enter, not entry fees.
              </p>
              {(activeTrip.activities || []).length === 0 ? (
                <p className="subtle-meta">
                  No destination activities attached.
                </p>
              ) : (
                <ul className="card-list">
                  {activeTrip.activities.map((ta) => (
                    <li key={ta.id} className="sub-card">
                      <div className="sub-card-top">
                        <label className="consent-row">
                          <input
                            type="checkbox"
                            checked={Boolean(ta.selected)}
                            onChange={() => handleToggleActivity(ta)}
                          />
                          <span>
                            <strong>{ta.name}</strong> — {Number(ta.price_snapshot) > 0 ? `${ta.currency} ${ta.price_snapshot}` : "No cost entered"}
                          </span>
                        </label>
                        <div className="inline-row">
                          <input
                            type="number"
                            min="0"
                            step="50"
                            aria-label={`Price for ${ta.name}`}
                            className="price-input"
                            value={
                              priceDrafts[ta.id] ?? ta.price_snapshot ?? "0.00"
                            }
                            onChange={(e) =>
                              setPriceDrafts((prev) => ({
                                ...prev,
                                [ta.id]: e.target.value,
                              }))
                            }
                          />
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => handleSaveActivityPrice(ta)}
                          >
                            Save Cost
                          </button>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="detail-section">
              <h4>Route Pitstops</h4>
              <form onSubmit={handleAddPitstop} className="filter-bar">
                <div className="field field-grow">
                  <label htmlFor="select-pitstop">Add Pitstop</label>
                  <select
                    id="select-pitstop"
                    value={selectedPitstopId}
                    onChange={(e) => setSelectedPitstopId(e.target.value)}
                  >
                    {pitstops.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.route_key})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field field-actions">
                  <button type="submit" className="btn-secondary">
                    Add Pitstop
                  </button>
                </div>
              </form>

              <ul className="card-list">
                {(activeTrip.pitstops || []).map((tp) => (
                  <li key={tp.id} className="sub-card">
                    <div className="sub-card-top">
                      <span>
                        <strong>{tp.name}</strong> ({tp.route_key}) —{" "}
                        {tp.selected ? "Included" : "Skipped"}
                      </span>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => handleTogglePitstop(tp)}
                      >
                        {tp.selected ? "Skip" : "Include"}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
