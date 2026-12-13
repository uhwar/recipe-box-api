- 2026-12-13: Anonymous GET /recipes 
returns all recipes, including is_public: false (“Secret family hot sauce”) with 200 OK.
- 2026-12-13: Anonymous POST /recipes 
creates a new recipe (“anonymous test recipe”) with 201 Created.

- Schema --
id INTEGER PRIMARY KEY,
username TEXT NOT NULL UNIQUE,
email TEXT UNIQUE,
password_hash TEXT NOT NULL