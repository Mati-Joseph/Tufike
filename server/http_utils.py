from urllib.parse import urlparse

from flask import jsonify, request


def error_response(code: int, name: str, message: str):
    """Build a standard JSON error response tuple."""
    return jsonify({"error": {"code": code, "name": name, "message": message}}), code


def get_json_object():
    """Return (payload_dict, None) or (None, 400 error response) for non-object JSON."""
    if not request.data or not request.data.strip():
        return {}, None
    parsed = request.get_json(silent=True)
    if not isinstance(parsed, dict):
        return None, error_response(
            400, "Bad Request", "Request body must be a valid JSON object."
        )
    return parsed, None


def parse_int_field(
    raw_value,
    field_name: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
):
    """Parse an integer field safely, rejecting booleans and out-of-range values."""
    if isinstance(raw_value, bool):
        return None, error_response(
            400, "Bad Request", f"Invalid {field_name}."
        )
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None, error_response(
            400, "Bad Request", f"Invalid {field_name}."
        )
    if min_value is not None and value < min_value:
        return None, error_response(
            400, "Bad Request", f"{field_name} must be at least {min_value}."
        )
    if max_value is not None and value > max_value:
        return None, error_response(
            400, "Bad Request", f"{field_name} must be at most {max_value}."
        )
    return value, None


def is_safe_http_url(url: str) -> bool:
    """Allow only http/https URLs with a non-empty network host."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)
