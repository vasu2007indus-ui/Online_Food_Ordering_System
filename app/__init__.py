import os

from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    secret_key = app.config.get("SECRET_KEY")
    if not secret_key or not secret_key.strip() or secret_key == (
        "replace-with-a-random-secret-before-running"
    ):
        raise RuntimeError(
            "SECRET_KEY is missing or still has the example placeholder. "
            "Set a private, random key before starting the app."
        )

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access that page."
    login_manager.login_message_category = "info"
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        from .models import User

        if not user_id.isdecimal():
            return None
        user = db.session.get(User, int(user_id))
        if user is None or not user.is_active:
            return None
        return user

    from .auth.routes import auth_bp
    from .admin.routes import admin_bp, register_admin_cli
    from .cart.routes import cart_bp
    from .contact import contact_bp
    from .main import main_bp
    from .orders.routes import orders_bp

    login_manager.blueprint_login_views["admin"] = "admin.login"
    register_admin_cli(app)
    app.register_blueprint(admin_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(contact_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(orders_bp)

    @app.context_processor
    def inject_cart_quantity_form():
        from .cart.forms import CartQuantityForm

        return {"cart_quantity_form": CartQuantityForm()}

    with app.app_context():
        from .models import seed_initial_data

        db.create_all()
        order_columns = {
            column["name"] for column in inspect(db.engine).get_columns("orders")
        }
        if "delivery_phone" not in order_columns:
            db.session.execute(
                text(
                    "ALTER TABLE orders "
                    "ADD COLUMN delivery_phone VARCHAR(30) NOT NULL DEFAULT ''"
                )
            )
            db.session.commit()
        seed_initial_data()

    @app.get("/health")
    def health_check():
        return {"status": "ok"}, 200

    return app
