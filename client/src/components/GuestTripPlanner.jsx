import { useEffect, useState } from "react";
import { api, fetchDestinations } from "../services/api";
import { DESTINATION_PHOTOS } from "../data/homePhotos";

// Kept in memory only: survives tab switches, cleared by a page refresh.
let memory = null;
const remember = (value) => {
  memory = value;
};

const EMPTY = {
  title: "",
  destination_id: "",
  start_date: "",
  end_date: "",
  visitor_category: "citizen",
};

export default function GuestTripPlanner({
  signedIn,
  initialDestinationId,
  onRequestSignIn,
  onSaved,
}) {
  const [draft, setDraft] = useState(() =>
    initialDestinationId
      ? { ...(memory ?? EMPTY), destination_id: String(initialDestinationId) }
      : (memory ?? EMPTY),
  );
  const [destinations, setDestinations] = useState([]);
  const [loadingDestinations, setLoadingDestinations] = useState(true);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;

    fetchDestinations({ page: 1, per_page: 50 })
      .then((res) => {
        if (!active) return;
        setDestinations(res.items ?? []);
      })
      .catch(() => {
        if (active) {
          setError(
            "Could not load destinations. Check your connection and try again.",
          );
        }
      })
      .finally(() => {
        if (active) setLoadingDestinations(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!draft.destination_id) return;
    api
      .get(`/api/v1/destinations/${draft.destination_id}`)
      .then(({ data }) => setDetail(data.data))
      .catch(() => setDetail(null));
  }, [draft.destination_id]);

  function change(e) {
    const { name, value } = e.currentTarget;
    const next = { ...draft, [name]: value };
    remember(next);
    setDraft(next);
  }

  const place = destinations.find((d) => d.id === Number(draft.destination_id));
  const complete = Boolean(
    draft.title.trim() &&
      place &&
      draft.start_date &&
      draft.end_date >= draft.start_date,
  );
  const photo = place && DESTINATION_PHOTOS[place.slug];
  const activities =
    detail && place && detail.id === place.id ? detail.activities ?? [] : [];

  async function save() {
    setError("");
    setSaving(true);
    try {
      const { data } = await api.post("/api/v1/trips", {
        ...draft,
        destination_id: Number(draft.destination_id),
      });
      remember(null);
      setDraft(EMPTY);
      onSaved(data.data);
    } catch (err) {
      setError(err.message || "Could not save the trip.");
    } finally {
      setSaving(false);
    }
  }

  if (signedIn && !memory) return null;

  const field = (name, label, type = "text") => (
    <label>
      {label}
      <input name={name} type={type} value={draft[name]} onChange={change} />
    </label>
  );

  return (
    <div className="detail-section">
      <h3>{signedIn ? "Your unsaved draft" : "Trip details"}</h3>
      {!signedIn && (
        <p>
          This draft is not saved. Refreshing the page clears it. Sign in or
          create an account to keep it and invite others.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="guest-trip-fields">
        {field("title", "Trip title")}
        <label>
          Destination
          <select
            name="destination_id"
            value={draft.destination_id}
            onChange={change}
            disabled={loadingDestinations || destinations.length === 0}
          >
            <option value="">
              {loadingDestinations ? "Loading destinations…" : "Choose…"}
            </option>
            {destinations.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        {field("start_date", "Start date", "date")}
        {field("end_date", "End date", "date")}
        <label>
          Visitor tier
          <select
            name="visitor_category"
            value={draft.visitor_category}
            onChange={change}
          >
            <option value="citizen">Citizen</option>
            <option value="resident">Resident</option>
            <option value="non_resident">Non-resident</option>
          </select>
        </label>
      </div>

      {complete && (
        <article className="trip-plan">
          <h2>{draft.title}</h2>
          <p>
            {place.name}, {place.county?.name} · {draft.start_date} to{" "}
            {draft.end_date}
          </p>
          {photo && (
            <figure>
              <img src={photo.src} alt={photo.alt} />
              <figcaption>Photo: {photo.credit}</figcaption>
            </figure>
          )}
          <p>{place.description}</p>
          {activities.length > 0 && (
            <>
              <h3>Activities</h3>
              <ul>
                {activities.map((a) => (
                  <li key={a.id}>
                    {a.name}
                    {a.duration ? ` (${a.duration})` : ""}
                  </li>
                ))}
              </ul>
            </>
          )}
          <p>Verify current entry fees with the managing authority.</p>
        </article>
      )}

      <div className="guest-trip-actions">
        <button
          type="button"
          className="btn-secondary"
          disabled={!complete}
          onClick={() => window.print()}
        >
          Download PDF
        </button>
        <button
          type="button"
          className="btn-primary"
          disabled={saving || (signedIn && !complete)}
          onClick={signedIn ? save : onRequestSignIn}
        >
          {signedIn ? "Save to my account" : "Sign in to save"}
        </button>
      </div>
    </div>
  );
}
