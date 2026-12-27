GET / → 200; returns service info and paths
POST /register → 201, 400, 409; returns user JSON on 201
POST /login → 200, 400, 401; returns {user, token} JSON on 200
GET /recipes → 200; returns list of recipes visible to caller (filtered by auth/role)
GET /recipes/<id> → 200, 401, 404; returns single recipe JSON on 200
POST /recipes → 201, 400, 409, 401; returns recipe JSON on 201
PATCH /recipes/<id> → 200, 400, 403, 404, 409; returns updated recipe JSON on 200
DELETE /recipes/<id> → 204, 403, 404; no body on 204



