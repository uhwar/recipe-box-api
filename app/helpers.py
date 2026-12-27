"""Small request/response helpers shared by the routes, so each route
stays a few lines long instead of repeating validation boilerplate."""
from flask import jsonify, request

STR_FIELDS = ("title", "ingredients", "instructions")


def json_body() -> dict | None:
    """Parsed JSON object, or None when the body is missing or not an object."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def err(message: str, status: int):
    return jsonify({"error": message}), status


def credentials(body: dict | None) -> tuple[str, str] | None:
    """Validated (username, password) pair, or None when unusable."""
    if body is None:
        return None
    username = body.get("username")
    password = body.get("password")
    if isinstance(username, str) and isinstance(password, str) and username.strip() and password:
        return username.strip(), password
    return None


def recipe_fields(body: dict | None) -> dict | None:
    """Validated subset of recipe fields to write, or None when invalid."""
    if body is None:
        return None
    fields = {}
    for name in STR_FIELDS:
        if name in body:
            value = body[name]
            if not isinstance(value, str):
                return None
            value = value.strip()
            if name in ("title", "ingredients") and not value:
                return None
            fields[name] = value
    if "is_public" in body:
        if not isinstance(body["is_public"], bool):
            return None
        fields["is_public"] = body["is_public"]
    if body and not fields and not any(k in body for k in (*STR_FIELDS, "is_public")):
        return {}  # valid body, but nothing to update
    return fields


def new_recipe_fields(body: dict | None) -> dict | None:
    """Validated payload for POST /recipes, or None when invalid."""
    fields = recipe_fields(body)
    if fields is None or "title" not in fields or "ingredients" not in fields:
        return None
    fields.setdefault("instructions", "")
    fields.setdefault("is_public", True)
    return fields


def cleaned_email(body: dict) -> str | None:
    raw = body.get("email")
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("email must be a string")
    return raw.strip() or None
