"""Recipe Box API application factory.

Every extension is created in extensions.py and wired here with
init_app() only, so tests and scripts can build their own app instance
against a different database or cache.
"""
from flask import Flask, jsonify

from .config import JWT_SECRET, Config


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    if not JWT_SECRET:
        raise RuntimeError("JWT_SECRET environment variable is not set")

    _init_extensions(app)  # db, migrate, cache, limiter
    _register_error_handlers(app)
    _register_routes_and_cli(app)
    return app


def _init_extensions(app: Flask) -> None:
    from .extensions import cache, db, limiter, migrate

    db.init_app(app)
    migrate.init_app(app, db)
    cache.init_app(app)
    limiter.init_app(app)


def _register_error_handlers(app: Flask) -> None:
    from .auth import AuthError

    @app.errorhandler(AuthError)
    def handle_auth_error(error):
        return jsonify({"error": error.message}), error.status

    @app.errorhandler(429)
    def handle_rate_limit(error):
        return jsonify({"error": "rate limit exceeded, slow down"}), 429


def _register_routes_and_cli(app: Flask) -> None:
    from . import cli, models  # noqa: F401  models register with db.metadata

    from .routes import bp

    app.register_blueprint(bp)
    cli.register_cli(app)
