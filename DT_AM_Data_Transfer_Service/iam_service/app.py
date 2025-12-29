# app.py
from flask import Flask
from config import Config
from extensions import init_extensions
from routes_auth import auth_bp
from rate_limit import init_limiter

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    init_extensions(app)
    init_limiter(app)          # <-- add this

    app.register_blueprint(auth_bp)

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)
