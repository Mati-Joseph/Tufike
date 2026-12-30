from marshmallow import EXCLUDE, Schema, fields


class CountySchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    code = fields.Str(required=True)
    slug = fields.Str(required=True)
    name = fields.Str(required=True)
    region = fields.Str(required=True)
    capital = fields.Str(required=True)
    lat = fields.Float(allow_none=True)
    lng = fields.Float(allow_none=True)


class CategorySchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    slug = fields.Str(required=True)
    name = fields.Str(required=True)


class ActivitySchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    destination_id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    category = fields.Str(allow_none=True)
    duration = fields.Str(allow_none=True)
    difficulty = fields.Str(allow_none=True)
    extra_fee_required = fields.Bool(required=True)
    notes = fields.Str(allow_none=True)


class FeeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    destination_id = fields.Int(dump_only=True)
    visitor_category = fields.Str(required=True)
    age_group = fields.Str(required=True)
    amount = fields.Decimal(as_string=True, allow_none=True)
    currency = fields.Str(required=True)
    season_tier = fields.Str(required=True)
    verification_status = fields.Str(required=True)
    notes = fields.Str(allow_none=True)
    source_url = fields.Str(allow_none=True)
    verified_at = fields.Str(allow_none=True)


class DestinationImageSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    destination_id = fields.Int(dump_only=True)
    image_url = fields.Str(required=True)
    commons_page_url = fields.Str(allow_none=True)
    author = fields.Str(allow_none=True)
    licence = fields.Str(allow_none=True)
    attribution_text = fields.Str(allow_none=True)
    is_primary = fields.Bool(required=True)


class GuideSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    destination_id = fields.Int(dump_only=True)
    guide_type = fields.Str(required=True)
    title = fields.Str(required=True)
    content = fields.Str(required=True)
    source_url = fields.Str(allow_none=True)
    verified_at = fields.Str(allow_none=True)


class DestinationSummarySchema(Schema):
    class Meta:
        unknown = EXCLUDE

    id = fields.Int(dump_only=True)
    slug = fields.Str(required=True)
    name = fields.Str(required=True)
    county = fields.Nested(CountySchema, dump_only=True)
    categories = fields.Nested(CategorySchema, many=True, dump_only=True)
    description = fields.Str(required=True)
    best_season = fields.Str(allow_none=True)
    duration = fields.Str(allow_none=True)
    difficulty = fields.Str(allow_none=True)
    distance_from_nairobi_km = fields.Int(allow_none=True)
    lat = fields.Float(allow_none=True)
    lng = fields.Float(allow_none=True)
    managing_authority = fields.Str(allow_none=True)
    status = fields.Str(required=True)
    primary_image = fields.Method("get_primary_image", dump_only=True)
    min_fee_amount = fields.Method("get_min_fee_amount", dump_only=True)

    def get_primary_image(self, obj):
        images = getattr(obj, "images", None) or []
        for img in images:
            if img.is_primary:
                return DestinationImageSchema().dump(img)
        return DestinationImageSchema().dump(images[0]) if images else None

    def get_min_fee_amount(self, obj):
        fees = getattr(obj, "fees", None) or []
        amounts = [f.amount for f in fees if f.amount is not None]
        if not amounts:
            return None
        return str(min(amounts))


class DestinationDetailSchema(DestinationSummarySchema):
    activities = fields.Nested(ActivitySchema, many=True, dump_only=True)
    fees = fields.Nested(FeeSchema, many=True, dump_only=True)
    guides = fields.Nested(GuideSchema, many=True, dump_only=True)
    images = fields.Nested(DestinationImageSchema, many=True, dump_only=True)
