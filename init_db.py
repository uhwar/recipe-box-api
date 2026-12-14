"""Create and seed recipes.db. Run once after cloning: python init_db.py"""

SCHEMA = """


"""
import sqlite3

conn = sqlite3.connect("recipes.db")
cur = conn.cursor()

cur.execute(
    """
    CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    ingredients TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1
)
    """
)

conn.commit()
cur.execute(
    """
    CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL
)
    """
)
conn.commit()
conn.close()