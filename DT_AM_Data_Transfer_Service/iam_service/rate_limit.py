# rate_limit.py
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import request, current_app

limiter = Limiter(
    key_func=get_remote_address,          # default IP-based key
    default_limits=[],                    # we’ll set limits per-route
    storage_uri=None,                     # will be set in init_app
)


def init_limiter(app):
    """
    Initialize limiter with app config.
    """
    storage_uri = app.config.get("RATE_LIMIT_STORAGE_URI", "memory://")
    limiter.storage_uri = storage_uri
    limiter.init_app(app)


def login_rate_key():
    """
    Rate limit key for /auth/login:
    Combine username + IP to be more precise.
    """
    data = request.get_json(silent=True) or {}
    username = data.get("username") or "anonymous"
    ip = get_remote_address()
    return f"login:{username}:{ip}"


def register_rate_key():
    """
    Rate limit key for /auth/register:
    Mostly IP-based, but you can mix in username if you want.
    """
    data = request.get_json(silent=True) or {}
    username = data.get("username") or "anonymous"
    ip = get_remote_address()
    return f"register:{username}:{ip}"
