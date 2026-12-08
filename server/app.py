import os
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from routes_catalog import catalog_bp

from config import CONFIG_MAP
from extensions import db, limiter, migrate
import models  # noqa: F401


def create_app(config_name=None):
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    CORS(app, origins=app.config["CORS_ORIGINS"])
    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    # Register blueprints
    app.register_blueprint(catalog_bp)

    if env == "production" and app.config["SECRET_KEY"] in ("", "dev-secret-change-me"):
        raise RuntimeError("SECRET_KEY must be set in production")

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return (
            jsonify(
                {
                    "error": {
                        "code": err.code,
                        "name": err.name,
                        "message": err.description,
                    }
                }
            ),
            err.code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_exception(err):
        app.logger.exception("Unhandled server exception: %s", err)
        return (
            jsonify(
                {
                    "error": {
                        "code": 500,
                        "name": "Internal Server Error",
                        "message": "An unexpected error occurred.",
                    }
                }
            ),
            500,
        )

    @app.get("/health")
    @limiter.exempt
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "tufike-api",
                }
            ),
            200,
        )

    @app.get("/")
    def index():
        return jsonify({"message": "Tufike API hello-world"}), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", 5000)))
