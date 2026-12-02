import os
from flask import Flask, jsonify
from config import CONFIG_MAP


def create_app(config_name=None):
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    @app.get("/health")
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "tufike-api",
                    "env": env,  # why should I expose the env ?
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
