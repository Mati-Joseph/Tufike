from flask import request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
def client_ip():
    """Visitor IP: Cloudflare sets this header in front of Render."""
    return request.headers.get("CF-Connecting-IP") or get_remote_address()


limiter = Limiter(
    key_func=client_ip,
    default_limits=["2000 per day", "500 per hour"],
    storage_uri="memory://",
)
