"""Authentication and authorization helpers.

Everything token- and permission-related lives here: decoding the
Bearer token, building tokens, and the owner/admin ownership check that
replaced the old inline BE104 checks inside each route.
"""
import jwt
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import g, request

from .config import JWT_ALGORITHM, JWT_SECRET, TOKEN_TTL_HOURS


class AuthError(Exception):
    """Raised when authentication or authorization fails."""

    def __init__(self, message, status=401):
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass(frozen=True)
class AuthUser:
    id: int
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def create_token(user_id: int, role: str) -> str:
    payload = {
        "sub": str(user_id),
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS)).timestamp()),
        "role": role,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and verify a JWT, translating failures into AuthError."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AuthError("token expired, please login again")
    except jwt.PyJWTError:
        raise AuthError("invalid token")


def user_from_payload(payload: dict) -> AuthUser:
    """Validate the token payload shape and build an AuthUser."""
    raw = payload.get("sub")
    if isinstance(raw, bool) or not isinstance(raw, (str, int)):
        raise AuthError("invalid token payload")
    try:
        user_id = int(raw)
    except ValueError:
        raise AuthError("invalid token payload")
    return AuthUser(id=user_id, role=payload.get("role"))


def bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header.removeprefix("Bearer ").strip()
    return None


def authenticate_request(optional: bool = False) -> AuthUser | None:
    """Authenticate the Bearer token and return an AuthUser.

    Raises AuthError when auth fails. With optional=True and no
    Authorization header, returns None (anonymous access).
    """
    token = bearer_token()
    if token is None:
        if optional:
            return None
        raise AuthError("missing or invalid Authorization header")
    return user_from_payload(decode_token(token))


def authorize_recipe_access(recipe, user: AuthUser) -> None:
    """Ownership check: allow the owner or an admin, nothing else."""
    if recipe.owner_id != user.id and not user.is_admin:
        raise AuthError("you do not own this recipe", 403)


def require_auth(view_func):
    """Decorator: authenticate, then expose the user as g.user."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        g.user = authenticate_request()
        return view_func(*args, **kwargs)

    return wrapped


def require_owner_or_admin(view_func):
    """Decorator: authenticate, load the recipe, run the ownership check."""

    @wraps(view_func)
    @require_auth
    def wrapped(recipe_id: int, *args, **kwargs):
        from .extensions import db
        from .models import Recipe

        recipe = db.session.get(Recipe, recipe_id)
        if recipe is None:
            raise AuthError("recipe not found", 404)
        authorize_recipe_access(recipe, g.user)
        g.recipe = recipe
        return view_func(recipe_id, *args, **kwargs)

    return wrapped
