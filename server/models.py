from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


destination_categories = Table(
    "destination_categories",
    db.Model.metadata,
    Column(
        "destination_id",
        Integer,
        ForeignKey("destinations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        Integer,
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class County(db.Model):
    __tablename__ = "counties"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    capital: Mapped[str] = mapped_column(String(100), nullable=False)
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    destinations: Mapped[list["Destination"]] = relationship(
        back_populates="county", cascade="all, delete-orphan"
    )
    pitstops: Mapped[list["Pitstop"]] = relationship(
        back_populates="county", cascade="all, delete-orphan"
    )


class Category(db.Model):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    destinations: Mapped[list["Destination"]] = relationship(
        secondary=destination_categories, back_populates="categories"
    )


class Destination(db.Model):
    __tablename__ = "destinations"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    county_id: Mapped[int] = mapped_column(
        ForeignKey("counties.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    best_season: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    duration: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    difficulty: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    distance_from_nairobi_km: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    managing_authority: Mapped[Optional[str]] = mapped_column(
        String(160), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="published")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    county: Mapped["County"] = relationship(back_populates="destinations")
    categories: Mapped[list["Category"]] = relationship(
        secondary=destination_categories, back_populates="destinations"
    )
    activities: Mapped[list["Activity"]] = relationship(
        back_populates="destination", cascade="all, delete-orphan"
    )
    fees: Mapped[list["Fee"]] = relationship(
        back_populates="destination", cascade="all, delete-orphan"
    )
    images: Mapped[list["DestinationImage"]] = relationship(
        back_populates="destination", cascade="all, delete-orphan"
    )
    guides: Mapped[list["Guide"]] = relationship(
        back_populates="destination", cascade="all, delete-orphan"
    )


class Activity(db.Model):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    duration: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    difficulty: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    extra_fee_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    destination: Mapped["Destination"] = relationship(back_populates="activities")


class Fee(db.Model):
    __tablename__ = "fees"

    id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visitor_category: Mapped[str] = mapped_column(String(40), nullable=False)
    age_group: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="KES")
    season_tier: Mapped[str] = mapped_column(
        String(40), nullable=False, default="regular"
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unverified"
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    verified_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    destination: Mapped["Destination"] = relationship(back_populates="fees")


class DestinationImage(db.Model):
    __tablename__ = "destination_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    commons_page_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    licence: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    attribution_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    destination: Mapped["Destination"] = relationship(back_populates="images")


class Guide(db.Model):
    __tablename__ = "guides"

    id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    guide_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    verified_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    destination: Mapped["Destination"] = relationship(back_populates="guides")


class Pitstop(db.Model):
    __tablename__ = "pitstops"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    route_slug: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    county_id: Mapped[int] = mapped_column(
        ForeignKey("counties.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    pitstop_type: Mapped[str] = mapped_column(String(60), nullable=False)
    km_from_nairobi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unverified"
    )

    county: Mapped["County"] = relationship(back_populates="pitstops")


VALID_ROLES = ("user", "guide", "admin")


class User(db.Model):
    __tablename__ = "users"

    serialize_rules = ("-password_hash",)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(
        String(180), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    privacy_consent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    consent_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_safe_dict(self) -> dict:
        excluded = {
            rule.lstrip("-") for rule in self.serialize_rules if rule.startswith("-")
        }
        raw = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "password_hash": self.password_hash,
            "role": self.role,
            "privacy_consent": self.privacy_consent,
            "consent_timestamp": (
                self.consent_timestamp.isoformat() if self.consent_timestamp else None
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        return {k: v for k, v in raw.items() if k not in excluded}


class Trip(db.Model):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    start_date: Mapped[str] = mapped_column(String(32), nullable=False)
    end_date: Mapped[str] = mapped_column(String(32), nullable=False)
    visitor_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="citizen"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    owner: Mapped["User"] = relationship("User")
    destination: Mapped["Destination"] = relationship("Destination")
    members: Mapped[list["TripMember"]] = relationship(
        "TripMember", back_populates="trip", cascade="all, delete-orphan"
    )
    invites: Mapped[list["Invite"]] = relationship(
        "Invite", back_populates="trip", cascade="all, delete-orphan"
    )
    trip_activities: Mapped[list["TripActivity"]] = relationship(
        "TripActivity", back_populates="trip", cascade="all, delete-orphan"
    )
    trip_pitstops: Mapped[list["TripPitstop"]] = relationship(
        "TripPitstop", back_populates="trip", cascade="all, delete-orphan"
    )


class TripMember(db.Model):
    __tablename__ = "trip_members"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_role: Mapped[str] = mapped_column(
        String(24), nullable=False, default="member"
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    trip: Mapped["Trip"] = relationship("Trip", back_populates="members")
    user: Mapped["User"] = relationship("User")


class Invite(db.Model):
    __tablename__ = "trip_invites"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    token: Mapped[str] = mapped_column(
        String(120), unique=True, nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    accepted_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    trip: Mapped["Trip"] = relationship("Trip", back_populates="invites")


class TripActivity(db.Model):
    __tablename__ = "trip_activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    selected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    currency: Mapped[str] = mapped_column(String(12), nullable=False, default="KES")

    trip: Mapped["Trip"] = relationship("Trip", back_populates="trip_activities")
    activity: Mapped["Activity"] = relationship("Activity")


# class Pitstop(db.Model):
#     __tablename__ = "pitstops"

#     id: Mapped[int] = mapped_column(primary_key=True)
#     route_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
#     name: Mapped[str] = mapped_column(String(160), nullable=False)
#     county_id: Mapped[Optional[int]] = mapped_column(
#         ForeignKey("counties.id", ondelete="SET NULL"), nullable=True
#     )
#     lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
#     lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
#     notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

#     county: Mapped[Optional["County"]] = relationship("County")


class TripPitstop(db.Model):
    __tablename__ = "trip_pitstops"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pitstop_id: Mapped[int] = mapped_column(
        ForeignKey("pitstops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    selected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    trip: Mapped["Trip"] = relationship("Trip", back_populates="trip_pitstops")
    pitstop: Mapped["Pitstop"] = relationship("Pitstop")


VALID_GUIDE_STATUSES = ("pending", "published", "rejected")


class GuidePost(db.Model):
    __tablename__ = "guide_posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    guide_type: Mapped[str] = mapped_column(
        String(48), nullable=False, default="itinerary"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    author: Mapped["User"] = relationship("User")
    destination: Mapped["Destination"] = relationship("Destination")


class DestinationRating(db.Model):
    __tablename__ = "destination_ratings"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "destination_id", name="uq_rating_user_destination"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    user: Mapped["User"] = relationship("User")
    destination: Mapped["Destination"] = relationship("Destination")
