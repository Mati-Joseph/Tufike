from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import joinedload, selectinload

from extensions import db
from models import Category, County, Destination, DestinationRating, Fee
from schemas import (
    CategorySchema,
    CountySchema,
    DestinationDetailSchema,
    DestinationSummarySchema,
)

catalog_bp = Blueprint("catalog", __name__, url_prefix="/api/v1")

MAX_PER_PAGE = 50
DEFAULT_PER_PAGE = 10

county_schema = CountySchema()
counties_schema = CountySchema(many=True)
categories_schema = CategorySchema(many=True)
destination_summary_schema = DestinationSummarySchema(many=True)
destination_detail_schema = DestinationDetailSchema()


def _parse_positive_int(
    raw_value: str | None, default: int, max_value: int | None = None
) -> int:
    if raw_value is None or raw_value.strip() == "":
        return default
    try:
        val = int(raw_value.strip())
    except ValueError:
        return default
    if val < 1:
        return default
    if max_value is not None:
        return min(val, max_value)
    return val


def _parse_decimal_param(param_name: str) -> Decimal | None:
    raw = request.args.get(param_name)
    if raw is None or raw.strip() == "":
        return None
    try:
        val = Decimal(raw.strip())
    except InvalidOperation:
        raise ValueError(f"Invalid decimal value for '{param_name}'")
    if not val.is_finite() or val < 0:
        raise ValueError(f"'{param_name}' must be a non-negative finite number")
    return val


@catalog_bp.get("/counties")
def list_counties():
    stmt = select(County).order_by(asc(County.name))
    counties = db.session.scalars(stmt).all()
    return (
        jsonify({"data": counties_schema.dump(counties), "count": len(counties)}),
        200,
    )


@catalog_bp.get("/categories")
def list_categories():
    stmt = select(Category).order_by(asc(Category.name))
    categories = db.session.scalars(stmt).all()
    return (
        jsonify({"data": categories_schema.dump(categories), "count": len(categories)}),
        200,
    )


@catalog_bp.get("/destinations")
def list_destinations():
    page = _parse_positive_int(request.args.get("page"), default=1, max_value=10000)
    per_page = _parse_positive_int(
        request.args.get("per_page"), default=DEFAULT_PER_PAGE, max_value=MAX_PER_PAGE
    )

    county_slug = (request.args.get("county") or "").strip().lower()
    category_slug = (request.args.get("category") or "").strip().lower()
    visitor_category = (
        (request.args.get("visitor_category") or "")
        .strip()
        .lower()
        .replace("-", "_")
    )
    search_q = (request.args.get("q") or "").strip()[:120]
    sort_param = (request.args.get("sort") or "name").strip().lower()

    try:
        min_price = _parse_decimal_param("min_price")
        max_price = _parse_decimal_param("max_price")
    except ValueError as exc:
        return (
            jsonify(
                {"error": {"code": 400, "name": "Bad Request", "message": str(exc)}}
            ),
            400,
        )

    base_stmt = select(Destination).where(Destination.status == "published")

    if county_slug:
        base_stmt = base_stmt.join(Destination.county).where(
            func.lower(County.slug) == county_slug
        )

    if category_slug:
        base_stmt = base_stmt.join(Destination.categories).where(
            func.lower(Category.slug) == category_slug
        )

    if search_q:
        escaped_q = (
            search_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped_q}%"
        base_stmt = base_stmt.where(
            Destination.name.ilike(pattern, escape="\\")
            | Destination.description.ilike(pattern, escape="\\")
        )

    needs_fee_join = (
        bool(visitor_category)
        or (min_price is not None)
        or (max_price is not None)
        or (sort_param.lstrip("-") == "price")
    )

    if needs_fee_join:
        fee_conditions = [Fee.destination_id == Destination.id]
        if visitor_category:
            fee_conditions.append(
                func.replace(func.lower(Fee.visitor_category), "-", "_")
                == visitor_category
            )
        if min_price is not None:
            fee_conditions.extend([Fee.amount.is_not(None), Fee.amount >= min_price])
        if max_price is not None:
            fee_conditions.extend([Fee.amount.is_not(None), Fee.amount <= max_price])

        if visitor_category or min_price is not None or max_price is not None:
            matching_dest_ids = (
                select(Fee.destination_id)
                .where(*fee_conditions)
                .distinct()
                .scalar_subquery()
            )
            base_stmt = base_stmt.where(Destination.id.in_(matching_dest_ids))

    ids_subq = base_stmt.with_only_columns(Destination.id).distinct().subquery()
    total = db.session.scalar(select(func.count()).select_from(ids_subq)) or 0

    descending = sort_param.startswith("-")
    sort_field = sort_param.lstrip("-")
    direction_fn = desc if descending else asc

    if sort_field == "distance":
        order_exprs = [
            direction_fn(Destination.distance_from_nairobi_km).nulls_last(),
            asc(Destination.name),
        ]
    elif sort_field == "price":
        price_conditions = [
            Fee.destination_id == Destination.id,
            Fee.amount.is_not(None),
        ]
        if visitor_category:
            price_conditions.append(
                func.replace(func.lower(Fee.visitor_category), "-", "_")
                == visitor_category
            )
        min_fee_subq = (
            select(func.min(Fee.amount))
            .where(*price_conditions)
            .correlate(Destination)
            .scalar_subquery()
        )
        order_exprs = [direction_fn(min_fee_subq).nulls_last(), asc(Destination.name)]
    else:
        order_exprs = [direction_fn(Destination.name)]

    paged_ids_stmt = (
        select(ids_subq.c.id)
        .join(Destination, Destination.id == ids_subq.c.id)
        .order_by(*order_exprs)
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    paged_ids = db.session.scalars(paged_ids_stmt).all()

    if not paged_ids:
        items = []
    else:
        items_stmt = (
            select(Destination)
            .options(
                joinedload(Destination.county),
                selectinload(Destination.categories),
                selectinload(Destination.fees),
                selectinload(Destination.images),
            )
            .where(Destination.id.in_(paged_ids))
        )
        fetched = db.session.scalars(items_stmt).unique().all()
        by_id = {d.id: d for d in fetched}
        items = [by_id[dest_id] for dest_id in paged_ids if dest_id in by_id]

    total_pages = (total + per_page - 1) // per_page if total > 0 else 0

    return (
        jsonify(
            {
                "data": destination_summary_schema.dump(items),
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "max_per_page": MAX_PER_PAGE,
                    "total": total,
                    "total_pages": total_pages,
                },
            }
        ),
        200,
    )


@catalog_bp.get("/destinations/<int:destination_id>")
def get_destination(destination_id: int):
    stmt = (
        select(Destination)
        .options(
            joinedload(Destination.county),
            selectinload(Destination.categories),
            selectinload(Destination.activities),
            selectinload(Destination.fees),
            selectinload(Destination.images),
            selectinload(Destination.guides),
        )
        .where(Destination.id == destination_id)
    )
    destination = db.session.scalar(stmt)
    if destination is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": 404,
                        "name": "Not Found",
                        "message": f"Destination {destination_id} not found.",
                    }
                }
            ),
            404,
        )
    avg_val, count_val = db.session.execute(
        select(
            func.avg(DestinationRating.score), func.count(DestinationRating.id)
        ).where(DestinationRating.destination_id == destination_id)
    ).one()
    rating_count = int(count_val or 0)
    rating_avg = (
        round(float(avg_val), 2) if avg_val is not None and rating_count > 0 else None
    )
    payload = destination_detail_schema.dump(destination)
    payload["rating_summary"] = {
        "rating_avg": rating_avg,
        "rating_count": rating_count,
    }
    return jsonify({"data": payload}), 200


@catalog_bp.get("/openapi.json")
def openapi_spec():
    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "Tufike Catalog API",
            "version": "1.0.0",
            "description": "Catalog endpoints for Kenya counties, categories, and destinations.",
        },
        "paths": {
            "/api/v1/counties": {
                "get": {
                    "summary": "List all counties",
                    "responses": {"200": {"description": "List of counties"}},
                }
            },
            "/api/v1/categories": {
                "get": {
                    "summary": "List all destination categories",
                    "responses": {"200": {"description": "List of categories"}},
                }
            },
            "/api/v1/destinations": {
                "get": {
                    "summary": "List paginated destinations with filters and sorting",
                    "parameters": [
                        {
                            "name": "page",
                            "in": "query",
                            "schema": {"type": "integer", "default": 1},
                        },
                        {
                            "name": "per_page",
                            "in": "query",
                            "schema": {
                                "type": "integer",
                                "default": 10,
                                "maximum": MAX_PER_PAGE,
                            },
                        },
                        {"name": "county", "in": "query", "schema": {"type": "string"}},
                        {
                            "name": "category",
                            "in": "query",
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "visitor_category",
                            "in": "query",
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "min_price",
                            "in": "query",
                            "schema": {"type": "number"},
                        },
                        {
                            "name": "max_price",
                            "in": "query",
                            "schema": {"type": "number"},
                        },
                        {"name": "q", "in": "query", "schema": {"type": "string"}},
                        {
                            "name": "sort",
                            "in": "query",
                            "schema": {
                                "type": "string",
                                "enum": [
                                    "name",
                                    "-name",
                                    "price",
                                    "-price",
                                    "distance",
                                    "-distance",
                                ],
                            },
                        },
                    ],
                    "responses": {
                        "200": {"description": "Paginated destination summaries"},
                        "400": {"description": "Invalid query parameter"},
                    },
                }
            },
            "/api/v1/destinations/{destination_id}": {
                "get": {
                    "summary": "Get destination details with fees, activities, images, and guides",
                    "parameters": [
                        {
                            "name": "destination_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {
                        "200": {"description": "Destination detail"},
                        "404": {"description": "Destination not found"},
                    },
                }
            },
        },
    }
    return jsonify(spec), 200


@catalog_bp.get("/docs")
def swagger_docs():
    html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Tufike Catalog API Docs</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({ url: "/api/v1/openapi.json", dom_id: "#swagger-ui" });
  </script>
</body>
</html>"""
    return html, 200, {"Content-Type": "text/html; charset=utf-8"}
