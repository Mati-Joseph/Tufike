import os
from flask import Flask, jsonify
from config import CONFIG_MAP
from flask_cors import CORS


def create_app(config_name=None):
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))
    CORS(app, origins=app.config["CORS_ORIGINS"])

    if env == "production" and app.config["SECRET_KEY"] in ("", "dev-secret-change-me"):
        raise RuntimeError("SECRET_KEY must be set in production")

    @app.get("/health")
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
