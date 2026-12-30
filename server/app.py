import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import HTTPException
from routes_trips import trips_bp

from config import CONFIG_MAP
from extensions import db, limiter, migrate
from http_utils import error_response
import models  # noqa: F401
from routes_auth import auth_bp
from routes_catalog import catalog_bp
from routes_guides_admin import guides_admin_bp

jwt = JWTManager()


def create_app(config_name=None):
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    CORS(app, origins=app.config["CORS_ORIGINS"])
    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    jwt.init_app(app)

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return error_response(401, "Unauthorized", "Token has expired.")

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return error_response(401, "Unauthorized", "Invalid authentication token.")

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return error_response(401, "Unauthorized", "Authentication required.")

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return error_response(401, "Unauthorized", "Token has been revoked.")

    @jwt.needs_fresh_token_loader
    def needs_fresh_token_callback(jwt_header, jwt_payload):
        return error_response(401, "Unauthorized", "Fresh authentication token required.")

    if env == "production":
        if app.config["SECRET_KEY"] in ("", "dev-secret-change-me"):
            raise RuntimeError("SECRET_KEY must be set in production")
        if app.config["JWT_SECRET_KEY"] in ("", "dev-secret-change-me"):
            raise RuntimeError("JWT_SECRET_KEY must be set in production")

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault("X-XSS-Protection", "0")
        if request.path != "/api/v1/docs":
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'",
            )
        if request.path.startswith(
            ("/api/v1/auth", "/api/v1/trips", "/api/v1/admin")
        ):
            response.headers.setdefault("Cache-Control", "no-store")
        if env == "production" or request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        code = err.code or 500
        if code >= 500:
            message = "An unexpected error occurred."
        elif code == 413:
            message = "Request payload is too large."
        else:
            message = err.description
        return error_response(code, err.name, message)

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

    app.register_blueprint(auth_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(trips_bp)
    app.register_blueprint(guides_admin_bp)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", 5000)))
