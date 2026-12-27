"""Entry point: flask --app wsgi run --port 5001"""
from app import create_app

app = create_app()
