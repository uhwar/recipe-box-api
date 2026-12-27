"""All HTTP endpoints. Route bodies stay short: auth lives in auth.py,
validation lives in helpers.py, persistence lives on the models."""
from flask import Blueprint, g, jsonify
from sqlalchemy.exc import IntegrityError

from .auth import (
    authenticate_request,
    authorize_recipe_access,
    create_token,
    require_auth,
    require_owner_or_admin,
)
from .extensions import cache, db, limiter
from .helpers import cleaned_email, credentials, err, json_body, new_recipe_fields, recipe_fields
from .models import Recipe, User

bp = Blueprint("api", __name__)

PUBLIC_LIST_KEY = "recipes:public-list"
WRITE_LIMIT = "30 per minute"
AUTH_LIMIT = "5 per minute"


def visible_recipes(user):
    """Query rows the given (possibly anonymous) user may see."""
    query = db.select(Recipe).order_by(Recipe.id)
    if user is None:
        return query.where(Recipe.is_public)
    if not user.is_admin:
        query = query.where((Recipe.is_public) | (Recipe.owner_id == user.id))
    return db.session.execute(query).scalars().all()


def public_recipe_list() -> list[dict]:
    """Cached read of the anonymous public listing."""
    cached = cache.get(PUBLIC_LIST_KEY)
    if cached is not None:
        return cached
    rows = db.session.execute(
        db.select(Recipe).where(Recipe.is_public).order_by(Recipe.id)
    ).scalars().all()
    listing = [r.to_dict() for r in rows]
    cache.set(PUBLIC_LIST_KEY, listing, timeout=60)
    return listing


def invalidate_public_list() -> None:
    cache.delete(PUBLIC_LIST_KEY)


def load_recipe(recipe_id: int) -> Recipe | None:
    return db.session.get(Recipe, recipe_id)


def save_model(model):
    db.session.add(model)
    db.session.commit()
    return model


@bp.get("/")
def hello():
    return jsonify(
        {
            "message": "Recipe Box API",
            "paths": {
                "register": "/register",
                "login": "/login",
                "recipes": "/recipes",
            },
        }
    )


@bp.post("/register")
@limiter.limit(AUTH_LIMIT)
def register():
    body = json_body()
    creds = credentials(body)
    if creds is None:
        return err("username and password are required", 400)
    username, password = creds
    try:
        email = cleaned_email(body)
    except ValueError:
        return err("email must be a string", 400)

    user = User(username=username, email=email, role="user")
    user.set_password(password)
    try:
        save_model(user)
    except IntegrityError:
        db.session.rollback()
        return err("username or email already exists", 409)
    return jsonify(user.to_dict()), 201


@bp.post("/login")
@limiter.limit(AUTH_LIMIT)
def login():
    creds = credentials(json_body())
    if creds is None:
        return err("username and password are required", 400)
    username, password = creds

    user = db.session.execute(
        db.select(User).where(User.username == username)
    ).scalar_one_or_none()
    if user is None or not user.check_password(password):
        return err("invalid username or password", 401)
    return jsonify({"user": user.to_dict(), "token": create_token(user.id, user.role)}), 200


@bp.get("/recipes")
def list_recipes():
    user = authenticate_request(optional=True)
    if user is None:
        return jsonify(public_recipe_list())
    return jsonify([r.to_dict() for r in visible_recipes(user)])


@bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id: int):
    recipe = load_recipe(recipe_id)
    if recipe is None:
        return err("recipe not found", 404)
    if recipe.is_public:
        return jsonify(recipe.to_dict())
    authorize_recipe_access(recipe, authenticate_request())
    return jsonify(recipe.to_dict())


@bp.post("/recipes")
@require_auth
@limiter.limit(WRITE_LIMIT)
def create_recipe():
    fields = new_recipe_fields(json_body())
    if fields is None:
        return err("title and ingredients are required", 400)
    recipe = Recipe(owner_id=g.user.id, **fields)
    try:
        save_model(recipe)
    except IntegrityError:
        db.session.rollback()
        return err("a recipe with that title already exists", 409)
    invalidate_public_list()
    return jsonify(recipe.to_dict()), 201


@bp.patch("/recipes/<int:recipe_id>")
@require_owner_or_admin
@limiter.limit(WRITE_LIMIT)
def update_recipe(recipe_id: int):
    fields = recipe_fields(json_body())
    if fields is None:
        return err("a JSON body with recipe fields is required", 400)
    if not fields:
        return err("nothing to update", 400)

    recipe = g.recipe
    for name, value in fields.items():
        setattr(recipe, name, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return err("a recipe with that title already exists", 409)
    invalidate_public_list()
    return jsonify(recipe.to_dict())


@bp.delete("/recipes/<int:recipe_id>")
@require_owner_or_admin
@limiter.limit(WRITE_LIMIT)
def delete_recipe(recipe_id: int):
    db.session.delete(g.recipe)
    db.session.commit()
    invalidate_public_list()
    return "", 204
