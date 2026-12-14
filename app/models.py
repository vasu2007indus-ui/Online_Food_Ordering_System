from datetime import datetime, timezone
from decimal import Decimal

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from . import db


ORDER_STATUSES = (
    "Pending",
    "Confirmed",
    "Preparing",
    "Out for Delivery",
    "Delivered",
    "Cancelled",
)
PAYMENT_STATUSES = ("Pending", "Paid", "Failed", "Refunded")


food_item_categories = db.Table(
    "food_item_categories",
    db.Column(
        "food_item_id",
        db.Integer,
        db.ForeignKey("food_items.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "category_id",
        db.Integer,
        db.ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(30))
    address = db.Column(db.Text)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    cart_items = db.relationship(
        "CartItem",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    orders = db.relationship("Order", back_populates="user")

    @validates("email")
    def normalize_email(self, _key, email):
        return email.strip().lower()

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    slug = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)

    food_items = db.relationship(
        "FoodItem",
        secondary=food_item_categories,
        back_populates="categories",
    )


class FoodItem(db.Model):
    __tablename__ = "food_items"
    __table_args__ = (
        CheckConstraint("price >= 0", name="check_food_item_price_nonnegative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    price = db.Column(db.Numeric(10, 2), nullable=False)
    image_url = db.Column(db.String(500))
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    categories = db.relationship(
        "Category",
        secondary=food_item_categories,
        back_populates="food_items",
    )
    cart_items = db.relationship(
        "CartItem",
        back_populates="food_item",
        cascade="all, delete-orphan",
    )


class CartItem(db.Model):
    __tablename__ = "cart"
    __table_args__ = (
        UniqueConstraint("user_id", "food_item_id", name="unique_user_cart_food"),
        CheckConstraint("quantity > 0", name="check_cart_quantity_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    food_item_id = db.Column(
        db.Integer,
        db.ForeignKey("food_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="cart_items")
    food_item = db.relationship("FoodItem", back_populates="cart_items")


class Order(db.Model):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN (" + ", ".join(f"'{status}'" for status in ORDER_STATUSES) + ")",
            name="check_order_status",
        ),
        CheckConstraint("subtotal >= 0", name="check_order_subtotal_nonnegative"),
        CheckConstraint(
            "delivery_fee >= 0",
            name="check_order_delivery_fee_nonnegative",
        ),
        CheckConstraint("total_amount >= 0", name="check_order_total_nonnegative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(32), nullable=False, unique=True, index=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    delivery_fee = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    delivery_address = db.Column(db.Text, nullable=False)
    delivery_phone = db.Column(db.String(30), nullable=False, default="")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="orders")
    details = db.relationship(
        "OrderDetail",
        back_populates="order",
        cascade="all, delete-orphan",
    )
    payment = db.relationship(
        "Payment",
        back_populates="order",
        cascade="all, delete-orphan",
        uselist=False,
    )


class OrderDetail(db.Model):
    __tablename__ = "order_details"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="check_order_detail_quantity_positive"),
        CheckConstraint(
            "unit_price >= 0",
            name="check_order_detail_price_nonnegative",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    food_item_id = db.Column(
        db.Integer,
        db.ForeignKey("food_items.id", ondelete="SET NULL"),
    )
    food_name = db.Column(db.String(160), nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    order = db.relationship("Order", back_populates="details")
    food_item = db.relationship("FoodItem")


class Payment(db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "status IN (" + ", ".join(f"'{status}'" for status in PAYMENT_STATUSES) + ")",
            name="check_payment_status",
        ),
        CheckConstraint("amount >= 0", name="check_payment_amount_nonnegative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    method = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    transaction_reference = db.Column(db.String(120), unique=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    paid_at = db.Column(db.DateTime(timezone=True))

    order = db.relationship("Order", back_populates="payment")


class ContactMessage(db.Model):
    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False, index=True)
    subject = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class SeedRecord(db.Model):
    __tablename__ = "seed_records"

    key = db.Column(db.String(80), primary_key=True)


DEFAULT_CATEGORIES = (
    ("Vegetarian", "vegetarian"),
    ("Non-Vegetarian", "non-vegetarian"),
    ("Breakfast", "breakfast"),
    ("Lunch", "lunch"),
    ("Dinner", "dinner"),
    ("Snacks", "snacks"),
    ("Desserts", "desserts"),
    ("Beverages", "beverages"),
)


DEFAULT_FOOD_ITEMS = (
    {
        "name": "Masala Dosa",
        "description": "Crisp rice crepe filled with spiced potato, served with coconut chutney.",
        "price": "189.00",
        "image_url": "images/masala-dosa.svg",
        "categories": ("vegetarian", "breakfast"),
    },
    {
        "name": "Paneer Tikka Bowl",
        "description": "Smoky paneer, seasonal vegetables, and fragrant basmati rice.",
        "price": "249.00",
        "image_url": "images/paneer-tikka.svg",
        "categories": ("vegetarian", "lunch", "dinner"),
    },
    {
        "name": "Herb Grilled Chicken",
        "description": "Tender grilled chicken with herbs and a fresh garden salad.",
        "price": "329.00",
        "image_url": "images/grilled-chicken.svg",
        "categories": ("non-vegetarian", "lunch", "dinner"),
    },
    {
        "name": "Garden Crunch Salad",
        "description": "Crisp greens, cucumber, tomato, and a bright lemon dressing.",
        "price": "199.00",
        "image_url": "images/garden-salad.svg",
        "categories": ("vegetarian", "lunch"),
    },
    {
        "name": "Gulab Jamun",
        "description": "Soft milk dumplings soaked in a delicate cardamom syrup.",
        "price": "99.00",
        "image_url": "images/gulab-jamun.svg",
        "categories": ("vegetarian", "desserts"),
    },
    {
        "name": "Mango Lassi",
        "description": "A cool, creamy yogurt drink blended with ripe mango.",
        "price": "89.00",
        "image_url": "images/mango-lassi.svg",
        "categories": ("vegetarian", "beverages"),
    },
)


def seed_initial_data():
    if db.session.get(SeedRecord, "default_categories") is None:
        if db.session.scalar(db.select(Category.id).limit(1)) is None:
            for name, slug in DEFAULT_CATEGORIES:
                db.session.add(Category(name=name, slug=slug))
        db.session.add(SeedRecord(key="default_categories"))
        db.session.flush()

    if db.session.get(SeedRecord, "starter_menu") is None:
        if db.session.scalar(db.select(FoodItem.id).limit(1)) is None:
            categories = {
                category.slug: category
                for category in db.session.scalars(db.select(Category)).all()
            }

            for item in DEFAULT_FOOD_ITEMS:
                db.session.add(
                    FoodItem(
                        name=item["name"],
                        description=item["description"],
                        price=Decimal(item["price"]),
                        image_url=item["image_url"],
                        categories=[
                            categories[slug] for slug in item["categories"]
                        ],
                    )
                )
        db.session.add(SeedRecord(key="starter_menu"))

    db.session.commit()
