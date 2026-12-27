"""Flask CLI commands replacing the old standalone sqlite3 scripts."""
import click
from flask import current_app

from .extensions import db
from .models import User


def register_cli(app):
    @app.cli.command("grant-admin")
    @click.argument("username")
    def grant_admin(username):
        """Promote USERNAME to the admin role."""
        user = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one_or_none()
        if user is None:
            raise click.ClickException(f"no such user: {username}")
        user.role = "admin"
        db.session.commit()
        click.echo(f"{username} is now an admin")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create the alice/admin demo users used in the README curls."""
        for username, email, role in (
            ("alice", "alice@example.com", "user"),
            ("admin", "admin@example.com", "admin"),
        ):
            existing = db.session.execute(
                db.select(User).where(User.username == username)
            ).scalar_one_or_none()
            if existing:
                continue
            user = User(username=username, email=email, role=role)
            user.set_password("secret")
            db.session.add(user)
        db.session.commit()
        current_app.logger.info("demo users ensured")
