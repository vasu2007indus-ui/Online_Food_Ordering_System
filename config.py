import os
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv

load_dotenv()


def _configured_delivery_fee():
    raw_fee = os.environ.get("DELIVERY_FEE", "50.00")
    try:
        fee = Decimal(raw_fee)
    except InvalidOperation as error:
        raise ValueError("DELIVERY_FEE must be a non-negative amount.") from error

    if not fee.is_finite() or fee < 0:
        raise ValueError("DELIVERY_FEE must be a non-negative amount.")

    rounded_fee = fee.quantize(Decimal("0.01"))
    if rounded_fee != fee:
        raise ValueError("DELIVERY_FEE must have no more than two decimal places.")
    return rounded_fee


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    CURRENCY_SYMBOL = os.environ.get("CURRENCY_SYMBOL", "₹")
    DELIVERY_FEE = _configured_delivery_fee()
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///food_ordering.db",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"}
