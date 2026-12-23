# Recipe Box API

A small Flask + SQLite API for recipes with JWT authentication and
owner/admin authorization.

## Run it

```bash
python init_db.py
python app.py
```

Requires Python 3.10+ and dependencies from `requirements.txt` (`pip install -r requirements.txt`).

Set a JWT secret before running:

```bash
export JWT_SECRET="change-me"
```

The API runs on `http://127.0.0.1:5001` by default.

## Try it

Register and log in:

```bash
curl -X POST http://127.0.0.1:5001/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"secret","email":"alice@example.com"}'

curl -X POST http://127.0.0.1:5001/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"secret"}'
```

Use the returned token for protected paths:

```bash
TOKEN="<paste-token>"

curl http://127.0.0.1:5001/recipes \
  -H "Authorization: Bearer $TOKEN"

curl -X POST http://127.0.0.1:5001/recipes \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Toast","ingredients":"bread","instructions":"Toast it","is_public":true}'

curl -X PATCH http://127.0.0.1:5001/recipes/1 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"instructions":"Toast until golden"}'

curl -X DELETE http://127.0.0.1:5001/recipes/1 \
  -H "Authorization: Bearer $TOKEN"
```

## Endpoints

| Method | Path | Auth | Success | Errors |
|---|---|---|---|---|
| GET | `/` | No | 200 | - |
| POST | `/register` | No | 201 | 400 bad/invalid body · 409 duplicate username/email |
| POST | `/login` | No | 200 | 400 bad/invalid body · 401 invalid credentials |
| GET | `/recipes` | Optional | 200 | 401 invalid/expired/missing-bearer token when `Authorization` header is sent |
| GET | `/recipes/<id>` | Optional for public, required for private | 200 | 401 invalid token · 403 not owner/admin · 404 not found |
| POST | `/recipes` | Yes (Bearer JWT) | 201 | 400 invalid body · 401 missing/invalid token · 409 duplicate title |
| PATCH | `/recipes/<id>` | Yes (owner or admin) | 200 | 400 invalid body · 401 missing/invalid token · 403 not owner/admin · 404 not found · 409 duplicate title |
| DELETE | `/recipes/<id>` | Yes (owner or admin) | 204 | 401 missing/invalid token · 403 not owner/admin · 404 not found |

## Security behavior

- Passwords are hashed with Werkzeug (`generate_password_hash`) and verified with `check_password_hash`.
- JWTs are signed with `HS256` using `JWT_SECRET` and expire after 1 hour.
- Protected routes require `Authorization: Bearer <token>`.
- `POST /recipes` sets `owner_id` from the authenticated user (`g.user_id`), not from client input.
- `PATCH`/`DELETE` are restricted to the recipe owner or an admin.
- Public recipes (`is_public = true`) are visible to everyone; private recipes are visible only to their owner or an admin.
