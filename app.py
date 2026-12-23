"""Recipe Box API — BE104 course skeleton.

A working Flask + SQLite CRUD API for recipes with JWT authentication
and owner/admin authorization.
"""

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET environment variable is not set")

JWT_ALGORITHM = "HS256"
TOKEN_TTL = timedelta(hours=1)
DATABASE = "recipes.db"

app = Flask(__name__)


# Standard New-Connection per Request
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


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
    def is_admin(self):
        return self.role == "admin"


@app.errorhandler(AuthError)
def handle_auth_error(error):
    return jsonify({"error": error.message}), error.status


def authenticate_request(optional=False):
    """Authenticate the Bearer token and return an AuthUser.

    Raises AuthError when auth fails. If optional is True and no
    Authorization header is present, returns None.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header:
        if optional:
            return None
        raise AuthError("missing or invalid Authorization header")
    if not auth_header.startswith("Bearer "):
        raise AuthError("missing or invalid Authorization header")

    token = auth_header.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AuthError("token expired, please login again")
    except jwt.PyJWTError:
        raise AuthError("invalid token")

    user_id_raw = payload.get("sub")
    if not isinstance(user_id_raw, (str, int)) or isinstance(user_id_raw, bool):
        raise AuthError("invalid token payload")
    try:
        user_id = int(user_id_raw)
    except ValueError:
        raise AuthError("invalid token payload")

    return AuthUser(id=user_id, role=payload.get("role"))


def authorize_recipe(recipe, user):
    """Ensure the recipe exists and is owned by the user or accessible to admins."""
    if recipe is None:
        raise AuthError("recipe not found", 404)
    if recipe["owner_id"] != user.id and not user.is_admin:
        raise AuthError("you do not own this recipe", 403)


def create_token(user_id, role):
    exp_ts = int((datetime.now(timezone.utc) + TOKEN_TTL).timestamp())
    payload = {
        "sub": str(user_id),
        "exp": exp_ts,
        "role": role,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def require_auth(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = authenticate_request()
        g.user = user
        g.user_id = user.id
        g.role = user.role
        return view_func(*args, **kwargs)

    return wrapped


def require_owner_or_admin(view_func):
    @wraps(view_func)
    @require_auth
    def wrapped(recipe_id, *args, **kwargs):
        row = get_db().execute(
            "SELECT * FROM recipes WHERE id = ?",
            (recipe_id,),
        ).fetchone()
        authorize_recipe(row, g.user)
        g.recipe = row
        return view_func(recipe_id, *args, **kwargs)

    return wrapped


@app.get("/")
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


@app.post("/register")
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "a JSON body is required"}), 400

    raw_username = data.get("username")
    password = data.get("password")
    raw_email = data.get("email")

    if not isinstance(raw_username, str) or not isinstance(password, str):
        return jsonify({"error": "username and password are required"}), 400

    username = raw_username.strip()
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    if raw_email is not None and not isinstance(raw_email, str):
        return jsonify({"error": "email must be a string"}), 400
    email = raw_email.strip() or None if raw_email is not None else None

    password_hash = generate_password_hash(password)

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, 'user')",
            (username, email, password_hash),
        )
        db.commit()
    except sqlite3.IntegrityError as e:
        if "UNIQUE constraint failed" in str(e):
            return jsonify({"error": "username or email already exists"}), 409
        raise

    user = {
        "id": cur.lastrowid,
        "username": username,
        "email": email,
        "role": "user",
    }
    return jsonify(user), 201


@app.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "a JSON body is required"}), 400

    raw_username = data.get("username")
    password = data.get("password")

    if not isinstance(raw_username, str) or not isinstance(password, str):
        return jsonify({"error": "username and password are required"}), 400

    username = raw_username.strip()
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    row = get_db().execute(
        "SELECT id, username, email, role, password_hash FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        return jsonify({"error": "invalid username or password"}), 401

    user = {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
    }
    token = create_token(row["id"], row["role"])

    return jsonify({"user": user, "token": token}), 200


@app.get("/recipes")
def list_recipes():
    db = get_db()
    user = authenticate_request(optional=True)

    if user is None:
        rows = db.execute(
            "SELECT * FROM recipes WHERE is_public = 1 ORDER BY id"
        ).fetchall()
    elif user.is_admin:
        rows = db.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM recipes WHERE is_public = 1 OR owner_id = ? ORDER BY id",
            (user.id,),
        ).fetchall()

    return jsonify([recipe_to_dict(r) for r in rows])


@app.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    db = get_db()
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,),
    ).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404

    if row["is_public"]:
        return jsonify(recipe_to_dict(row))

    user = authenticate_request()
    authorize_recipe(row, user)
    return jsonify(recipe_to_dict(row))


@app.post("/recipes")
@require_auth
def create_recipe():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "title and ingredients are required"}), 400

    title = data.get("title")
    ingredients = data.get("ingredients")
    instructions = data.get("instructions", "")
    is_public = data.get("is_public", True)

    if (
        not isinstance(title, str)
        or not title.strip()
        or not isinstance(ingredients, str)
        or not ingredients.strip()
    ):
        return jsonify({"error": "title and ingredients are required"}), 400
    if not isinstance(instructions, str):
        return jsonify({"error": "instructions must be a string"}), 400
    if not isinstance(is_public, bool):
        return jsonify({"error": "is_public must be a boolean"}), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO recipes (title, ingredients, instructions, is_public, owner_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                title.strip(),
                ingredients.strip(),
                instructions,
                1 if is_public else 0,
                g.user.id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError as e:
        if "UNIQUE constraint failed" in str(e):
            return jsonify({"error": "a recipe with that title already exists"}), 409
        if "FOREIGN KEY constraint failed" in str(e):
            return jsonify({"error": "invalid token payload"}), 401
        raise

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (cur.lastrowid,),
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201


@app.patch("/recipes/<int:recipe_id>")
@require_owner_or_admin
def update_recipe(recipe_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "a JSON body is required"}), 400

    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            val = data[column]
            if not isinstance(val, str):
                return jsonify({"error": f"{column} must be a string"}), 400
            if column in ("title", "ingredients"):
                val = val.strip()
                if not val:
                    return jsonify({"error": f"{column} cannot be empty"}), 400
            fields.append(f"{column} = ?")
            values.append(val)

    if "is_public" in data:
        if not isinstance(data["is_public"], bool):
            return jsonify({"error": "is_public must be a boolean"}), 400
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)

    if not fields:
        return jsonify({"error": "nothing to update"}), 400

    db = get_db()
    values.append(recipe_id)
    try:
        cur = db.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        db.commit()
    except sqlite3.IntegrityError as e:
        if "UNIQUE constraint failed" in str(e):
            return jsonify({"error": "a recipe with that title already exists"}), 409
        raise

    if cur.rowcount == 0:
        return jsonify({"error": "recipe not found"}), 404

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,),
    ).fetchone()
    return jsonify(recipe_to_dict(row))


@app.delete("/recipes/<int:recipe_id>")
@require_owner_or_admin
def delete_recipe(recipe_id):
    db = get_db()
    cur = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "recipe not found"}), 404

    return "", 204


if __name__ == "__main__":
    app.run(debug=True, port=5001)