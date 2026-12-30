import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app import app
from extensions import db
from models import (
    Activity,
    Category,
    County,
    Destination,
    DestinationImage,
    Fee,
    Guide,
    Pitstop,
)

SEED_DIR = Path(__file__).resolve().parent / "seed_data"


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"true", "1", "yes", "y"}


def _parse_int(val: str | None) -> int | None:
    if val is None or val.strip() == "":
        return None
    return int(float(val.strip()))


def _parse_float(val: str | None) -> float | None:
    if val is None or val.strip() == "":
        return None
    return float(val.strip())


def _parse_decimal(val: str | None) -> Decimal | None:
    if val is None or val.strip() == "":
        return None
    try:
        return Decimal(val.strip().replace(",", ""))
    except InvalidOperation:
        return None


def _clean_str(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = val.strip()
    return cleaned if cleaned != "" else None


def _slug_to_name(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-") if part)


def _read_csv(filename: str) -> list[dict[str, str]]:
    path = SEED_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing seed CSV: {path}")
    with path.open(mode="r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def seed_all(seed_dir: Path = SEED_DIR) -> dict[str, int]:
    global SEED_DIR
    SEED_DIR = Path(seed_dir)

    counts = {
        "counties": 0,
        "categories": 0,
        "destinations": 0,
        "activities": 0,
        "fees": 0,
        "destination_images": 0,
        "guides": 0,
        "pitstops": 0,
    }

    # 1. Counties
    counties_by_slug: dict[str, County] = {}
    for row in _read_csv("counties.csv"):
        slug = row["slug"].strip()
        county = db.session.scalar(db.select(County).filter_by(slug=slug))
        if county is None:
            county = County(
                code=row["code"].strip(),
                slug=slug,
                name=row["name"].strip(),
                region=row["region"].strip(),
                capital=row["capital"].strip(),
                lat=_parse_float(row.get("lat")),
                lng=_parse_float(row.get("lng")),
            )
            db.session.add(county)
            counts["counties"] += 1
        else:
            county.code = row["code"].strip()
            county.name = row["name"].strip()
            county.region = row["region"].strip()
            county.capital = row["capital"].strip()
            county.lat = _parse_float(row.get("lat"))
            county.lng = _parse_float(row.get("lng"))
        counties_by_slug[slug] = county

    db.session.flush()

    # 2. Categories (collected from pipe-separated slugs in destinations.csv)
    categories_by_slug: dict[str, Category] = {}
    raw_destinations = _read_csv("destinations.csv")
    for row in raw_destinations:
        raw_cats = _clean_str(row.get("categories")) or ""
        for cat_slug in [c.strip() for c in raw_cats.split("|") if c.strip()]:
            if cat_slug not in categories_by_slug:
                cat = db.session.scalar(db.select(Category).filter_by(slug=cat_slug))
                if cat is None:
                    cat = Category(slug=cat_slug, name=_slug_to_name(cat_slug))
                    db.session.add(cat)
                    counts["categories"] += 1
                categories_by_slug[cat_slug] = cat

    db.session.flush()

    # 3. Destinations
    destinations_by_slug: dict[str, Destination] = {}
    for row in raw_destinations:
        slug = row["slug"].strip()
        county_slug = row["county_slug"].strip()
        county = counties_by_slug.get(county_slug) or db.session.scalar(
            db.select(County).filter_by(slug=county_slug)
        )
        if county is None:
            raise ValueError(
                f"Unknown county_slug '{county_slug}' for destination '{slug}'"
            )

        dest = db.session.scalar(db.select(Destination).filter_by(slug=slug))
        if dest is None:
            dest = Destination(
                slug=slug,
                name=row["name"].strip(),
                county_id=county.id,
                description=row["description"].strip(),
                best_season=_clean_str(row.get("best_season")),
                duration=_clean_str(row.get("duration")),
                difficulty=_clean_str(row.get("difficulty")),
                distance_from_nairobi_km=_parse_int(
                    row.get("distance_from_nairobi_km")
                ),
                lat=_parse_float(row.get("lat")),
                lng=_parse_float(row.get("lng")),
                managing_authority=_clean_str(row.get("managing_authority")),
                status=_clean_str(row.get("status")) or "published",
            )
            db.session.add(dest)
            counts["destinations"] += 1
        else:
            dest.name = row["name"].strip()
            dest.county_id = county.id
            dest.description = row["description"].strip()
            dest.best_season = _clean_str(row.get("best_season"))
            dest.duration = _clean_str(row.get("duration"))
            dest.difficulty = _clean_str(row.get("difficulty"))
            dest.distance_from_nairobi_km = _parse_int(
                row.get("distance_from_nairobi_km")
            )
            dest.lat = _parse_float(row.get("lat"))
            dest.lng = _parse_float(row.get("lng"))
            dest.managing_authority = _clean_str(row.get("managing_authority"))
            dest.status = _clean_str(row.get("status")) or "published"

        raw_cats = _clean_str(row.get("categories")) or ""
        cat_objs = [
            categories_by_slug[c.strip()]
            for c in raw_cats.split("|")
            if c.strip() and c.strip() in categories_by_slug
        ]
        dest.categories = cat_objs
        destinations_by_slug[slug] = dest

    db.session.flush()

    def _get_dest(slug: str) -> Destination:
        dest = destinations_by_slug.get(slug) or db.session.scalar(
            db.select(Destination).filter_by(slug=slug)
        )
        if dest is None:
            raise ValueError(f"Unknown destination_slug '{slug}'")
        return dest

    # 4. Activities
    for row in _read_csv("activities.csv"):
        dest = _get_dest(row["destination_slug"].strip())
        name = row["name"].strip()
        existing = db.session.scalar(
            db.select(Activity).filter_by(destination_id=dest.id, name=name)
        )
        if existing is None:
            db.session.add(
                Activity(
                    destination_id=dest.id,
                    name=name,
                    category=_clean_str(row.get("category")),
                    duration=_clean_str(row.get("duration")),
                    difficulty=_clean_str(row.get("difficulty")),
                    extra_fee_required=_parse_bool(
                        row.get("extra_fee_required"), False
                    ),
                    notes=_clean_str(row.get("notes")),
                )
            )
            counts["activities"] += 1

    # 5. Fees
    for row in _read_csv("fees.csv"):
        dest = _get_dest(row["destination_slug"].strip())
        visitor_category = row["visitor_category"].strip()
        age_group = row["age_group"].strip()
        season_tier = _clean_str(row.get("season_tier")) or "regular"
        existing = db.session.scalar(
            db.select(Fee).filter_by(
                destination_id=dest.id,
                visitor_category=visitor_category,
                age_group=age_group,
                season_tier=season_tier,
            )
        )
        parsed_amount = _parse_decimal(row.get("amount"))
        if existing is None:
            db.session.add(
                Fee(
                    destination_id=dest.id,
                    visitor_category=visitor_category,
                    age_group=age_group,
                    amount=parsed_amount,
                    currency=_clean_str(row.get("currency")) or "KES",
                    season_tier=season_tier,
                    verification_status=_clean_str(row.get("verification_status"))
                    or "unverified",
                    notes=_clean_str(row.get("notes")),
                    source_url=_clean_str(row.get("source_url")),
                    verified_at=_clean_str(row.get("verified_at")),
                )
            )
            counts["fees"] += 1
        elif existing.amount is None and parsed_amount is not None:
            existing.amount = parsed_amount

    # 6. Destination Images
    for row in _read_csv("destination_images.csv"):
        dest = _get_dest(row["destination_slug"].strip())
        image_url = row["image_url"].strip()
        commons_page_url = _clean_str(row.get("commons_page_url"))
        existing = db.session.scalar(
            db.select(DestinationImage).filter_by(
                destination_id=dest.id,
                image_url=image_url,
                commons_page_url=commons_page_url,
            )
        )
        if existing is None:
            db.session.add(
                DestinationImage(
                    destination_id=dest.id,
                    image_url=image_url,
                    commons_page_url=commons_page_url,
                    author=_clean_str(row.get("author")),
                    licence=_clean_str(row.get("licence")),
                    attribution_text=_clean_str(row.get("attribution_text")),
                    is_primary=_parse_bool(row.get("is_primary"), False),
                )
            )
            counts["destination_images"] += 1

    # 7. Guides
    for row in _read_csv("guides.csv"):
        dest = _get_dest(row["destination_slug"].strip())
        guide_type = row["guide_type"].strip()
        title = row["title"].strip()
        existing = db.session.scalar(
            db.select(Guide).filter_by(
                destination_id=dest.id, guide_type=guide_type, title=title
            )
        )
        if existing is None:
            db.session.add(
                Guide(
                    destination_id=dest.id,
                    guide_type=guide_type,
                    title=title,
                    content=row["content"].strip(),
                    source_url=_clean_str(row.get("source_url")),
                    verified_at=_clean_str(row.get("verified_at")),
                )
            )
            counts["guides"] += 1

    # 8. Pitstops
    for row in _read_csv("pitstops.csv"):
        slug = row["slug"].strip()
        county_slug = row["county_slug"].strip()
        county = counties_by_slug.get(county_slug) or db.session.scalar(
            db.select(County).filter_by(slug=county_slug)
        )
        if county is None:
            raise ValueError(
                f"Unknown county_slug '{county_slug}' for pitstop '{slug}'"
            )

        existing = db.session.scalar(db.select(Pitstop).filter_by(slug=slug))
        if existing is None:
            db.session.add(
                Pitstop(
                    slug=slug,
                    route_slug=row["route_slug"].strip(),
                    name=row["name"].strip(),
                    county_id=county.id,
                    pitstop_type=row["pitstop_type"].strip(),
                    km_from_nairobi=_parse_int(row.get("km_from_nairobi")),
                    lat=_parse_float(row.get("lat")),
                    lng=_parse_float(row.get("lng")),
                    notes=_clean_str(row.get("notes")),
                    verification_status=_clean_str(row.get("verification_status"))
                    or "unverified",
                )
            )
            counts["pitstops"] += 1

    db.session.commit()
    return counts


if __name__ == "__main__":
    with app.app_context():
        result = seed_all()
        print("Seed summary (newly inserted rows):", result)
