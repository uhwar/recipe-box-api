# Recipe Box API — Security Path Report

**Date:** 2026-12-23  
**Project:** `/Users/war/PycharmProjects/recipe-box-api`  
**Scope:** Review and align API paths/docs with the implemented JWT + owner/admin security model.

## Summary

The API already implements the updated security model in `app.py` (JWT authentication, password hashing, and owner/admin authorization). A path/documentation audit was performed to ensure exposed paths and usage guidance match that security model.

**Result:** All API routes are correctly gated for the implemented security policy. Documentation was updated to reflect the secured paths and correct runtime details.

## Implemented Security Model (from `app.py`)

- **Secret/config:** `JWT_SECRET` is required at startup (`RuntimeError` if missing).
- **Token format:** JWT (`HS256`), 1-hour TTL (`TOKEN_TTL = timedelta(hours=1)`).
- **Password storage:** Werkzeug `generate_password_hash` / `check_password_hash`.
- **Auth helper:** `authenticate_request(optional=False)` reads `Authorization: Bearer <token>`, validates signature/expiry/payload, returns an `AuthUser(id, role)` object, and raises `AuthError` on failure. With `optional=True`, a missing header returns `None` for anonymous access.
- **Authorization helper:** `authorize_recipe(recipe, user)` raises `AuthError(404)` when the recipe is missing and `AuthError(403)` unless the user is the owner or an admin.
- **Token helper:** `create_token(user_id, role)` builds the signed JWT used by `/login`.
- **Auth error handler:** `@app.errorhandler(AuthError)` converts `AuthError` into the JSON error response with its status code.
- **Auth decorator:** `@require_auth` enforces authentication and sets `g.user`, `g.user_id`, `g.role`.
- **Ownership decorator:** `@require_owner_or_admin` enforces auth, loads the recipe, calls `authorize_recipe()`, then sets `g.recipe`.
- **DB safety:** New SQLite connection per request, `sqlite3.Row`, `PRAGMA foreign_keys = ON`.

## Path-by-Path Security Matrix

| Method | Path | Auth required | Authorization / visibility rule | Code reference | Status |
|---|---|---:|---|---|---|
| GET | `/` | No | Public service/index endpoint; returns available API paths. | `hello()` | Updated to include secured auth paths (`/register`, `/login`, `/recipes`) |
| POST | `/register` | No | Creates user with hashed password; role forced to `user`. Validates JSON/body/types; duplicate username/email -> 409. | `register()` | Aligned |
| POST | `/login` | No | Verifies credentials; issues signed JWT containing `sub` (user id) and `role`. Invalid credentials -> 401. | `login()` | Aligned |
| GET | `/recipes` | Optional | If no `Authorization` header: returns only public recipes. If header present: token is validated; admin sees all, non-admin sees public + own recipes. Invalid token -> 401. | `list_recipes()` | Aligned |
| GET | `/recipes/<id>` | Conditional | Public recipe: readable without auth. Private recipe: requires valid token and owner/admin; otherwise 403. Missing recipe -> 404. | `get_recipe()` | Aligned |
| POST | `/recipes` | Yes | `@require_auth`. Owner is taken from `g.user_id` (not client input). Validates types/required fields. Duplicate title -> 409. FK violation mapped to 401 invalid token payload. | `create_recipe()` | Aligned |
| PATCH | `/recipes/<id>` | Yes | `@require_owner_or_admin` (owner or admin only). Validates JSON/types/empty updates/boolean `is_public`. Duplicate title -> 409. | `update_recipe()` | Aligned |
| DELETE | `/recipes/<id>` | Yes | `@require_owner_or_admin` (owner or admin only). Missing recipe -> 404 (via decorator/lookup path), success -> 204. | `delete_recipe()` | Aligned |

## Public vs. Protected Path Classification

### Public paths (no token required)
- `GET /`
- `POST /register`
- `POST /login`
- `GET /recipes` *(public-only view when no `Authorization` header is provided)*
- `GET /recipes/<id>` *(only when the recipe is public)*

### Protected paths (Bearer JWT required)
- `GET /recipes` when an `Authorization` header is supplied (token is validated)
- `GET /recipes/<id>` for private recipes
- `POST /recipes`
- `PATCH /recipes/<id>`
- `DELETE /recipes/<id>`

## Changes Made

### 1) Root path metadata updated
**File:** `app.py`

- Updated `GET /` response to advertise the actual auth-related paths:
  - before: `{"message": "Recipe Box API", "recipes": "/recipes"}`
  - after: includes `paths.register`, `paths.login`, `paths.recipes`

This keeps the API's entry-point path map consistent with the secured API surface.

### 2) README paths/docs updated for security
**File:** `README.md`

- Replaced outdated "no authentication at all" documentation.
- Added `JWT_SECRET` setup and correct default port (`5001`).
- Added register/login/token usage examples.
- Updated endpoint table to include auth requirements and security-relevant error codes.
- Documented security behavior (password hashing, JWT expiry, Bearer auth, owner/admin enforcement, public/private visibility).

### 3) Security report created
**File:** `SECURITY_PATHS_REPORT.md` (this report)

## Verification Performed

- Python compile check (project venv): `./venv/bin/python -m py_compile app.py` ✅
- Route map check (project venv): confirmed registered routes:
  - `GET /`
  - `POST /login`
  - `GET /recipes`
  - `POST /recipes`
  - `GET /recipes/<int:recipe_id>`
  - `PATCH /recipes/<int:recipe_id>`
  - `DELETE /recipes/<int:recipe_id>`
  - `POST /register`

## Notes / Risks (observed, not changed)

- **`security_notes.md` is outdated** (contains early exploratory notes, including anonymous POST observation). It was not modified because the request targeted path/security alignment; consider updating/removing it to avoid confusion.
- **`init_db.py` schema is minimal/inconsistent with runtime expectations:** it creates `recipes` before `users`, does not declare a foreign key on `recipes.owner_id`, and does not seed data. The running app assumes `owner_id`/`is_public` columns exist and enforces ownership in application logic.
- **`grant_admin.py`** is a direct DB admin-promotion script (no auth). This is an operational script, not an API path; handle carefully in real environments.
- **Error mapping detail:** `POST /recipes` maps SQLite foreign-key failures to `401 invalid token payload`; this is defensive but may mask data-integrity issues if the DB schema/data is inconsistent.
- **No automated tests** were found in the repository; verification was limited to compile/route inspection.

## Conclusion

All existing API paths are aligned with the implemented security model: registration/login are public, recipe mutation paths require JWT auth, recipe reads enforce public/private visibility, and owner/admin checks protect modifications. Documentation and the root path index were updated to match this behavior.
