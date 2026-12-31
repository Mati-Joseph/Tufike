import { LANDSCAPE_PHOTO, PHOTO_NOTES } from "../data/homePhotos";

export default function HomeIntro({
  destinationCount,
  countyCount,
  onPlanTrip,
}) {
  return (
    <section className="home-intro" aria-labelledby="home-title">
      <div className="home-intro-copy">
        <p className="home-eyebrow">
          <span className="kenya-mark" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          For the days you want to get out
        </p>
        <h2 id="home-title">
          <span className="home-title-line">Find your next</span>
          <span className="home-title-accent">Destination.</span>
        </h2>
        <p className="home-lede">
          Compare places and listed fees, then make a trip plan your whole crew
          can use.
        </p>
        <div className="home-actions">
          <a className="btn-primary home-browse" href="#explore">
            Explore destinations <span aria-hidden="true">↘</span>
          </a>
          <button className="btn-secondary" type="button" onClick={onPlanTrip}>
            Build a trip
          </button>
        </div>
        <div className="home-facts" aria-label="Tufike directory summary">
          <div>
            <strong>{destinationCount || "—"}</strong>
            <span>places listed</span>
          </div>
          <div>
            <strong>{countyCount || "—"}</strong>
            <span>counties covered</span>
          </div>
          <p>
            Fees vary by visitor type. Check with the managing authority before
            travel.
          </p>
        </div>
      </div>

      <div className="home-intro-visual">
        <figure className="home-landscape">
          <img src={LANDSCAPE_PHOTO.src} alt={LANDSCAPE_PHOTO.alt} />
          <div className="landscape-overlay" aria-hidden="true" />
          <figcaption>
            <span>Start somewhere wide open</span>
            <a href={LANDSCAPE_PHOTO.source} target="_blank" rel="noreferrer">
              Mount Kenya · Photo {LANDSCAPE_PHOTO.credit}
            </a>
          </figcaption>
        </figure>
        <div className="home-photo-notes" aria-label="More Kenyan landscapes">
          {PHOTO_NOTES.map((photo) => (
            <figure
              className={`photo-note photo-note-${photo.tone}`}
              key={photo.title}
            >
              <img src={photo.src} alt={photo.alt} loading="lazy" />
              <figcaption>
                <span>{photo.title}</span>
                <small>
                  {photo.location} ·{" "}
                  <a href={photo.source} target="_blank" rel="noreferrer">
                    {photo.credit}
                  </a>
                </small>
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
    </section>
  );
}
