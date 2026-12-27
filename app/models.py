"""SQLAlchemy models. Replaces every raw sqlite3 query in the old app.py."""
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.mapped_column(db.Integer, primary_key=True)
    username = db.mapped_column(db.Text, nullable=False, unique=True)
    email = db.mapped_column(db.Text, unique=True)
    password_hash = db.mapped_column(db.Text, nullable=False)
    role = db.mapped_column(db.Text, nullable=False, default="user", server_default="user")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role": self.role,
        }


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.mapped_column(db.Integer, primary_key=True)
    title = db.mapped_column(db.Text, nullable=False, unique=True)
    ingredients = db.mapped_column(db.Text, nullable=False)
    instructions = db.mapped_column(db.Text, nullable=False, default="", server_default="")
    is_public = db.mapped_column(db.Integer, nullable=False, default=True, server_default="1")
    owner_id = db.mapped_column(db.Integer, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "ingredients": self.ingredients,
            "instructions": self.instructions,
            "is_public": bool(self.is_public),
        }
