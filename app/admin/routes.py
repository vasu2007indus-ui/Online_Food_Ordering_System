from datetime import datetime, timedelta, timezone
import re

import click
from email_validator import EmailNotValidError, validate_email
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload

from .. import db
from ..auth.forms import LoginForm
from ..models import (
    PAYMENT_STATUSES,
    ORDER_STATUSES,
    Category,
    ContactMessage,
    FoodItem,
    Order,
    OrderDetail,
    Payment,
    User,
)
from .decorators import admin_required
from .forms import (
    CategoryForm,
    FoodForm,
    OrderStatusForm,
    PaymentStatusForm,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated and current_user.is_admin:
        return redirect(url_for("admin.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email))
        if (
            user
            and user.is_admin
            and user.is_active
            and user.check_password(form.password.data)
        ):
            login_user(user, remember=form.remember_me.data)
            flash("Admin sign-in successful.", "success")
            return redirect(url_for("admin.dashboard"))

        flash("Invalid admin email address or password.", "error")

    return render_template("admin/login.html", form=form)


@admin_bp.get("/")
@admin_required
def dashboard():
    customer_count = db.session.scalar(
        db.select(func.count(User.id)).where(User.is_admin.is_(False))
    )
    food_count = db.session.scalar(
        db.select(func.count(FoodItem.id)).where(FoodItem.is_available.is_(True))
    )
    order_count = db.session.scalar(db.select(func.count(Order.id)))
    pending_count = db.session.scalar(
        db.select(func.count(Order.id)).where(Order.status == "Pending")
    )
    unread_message_count = db.session.scalar(
        db.select(func.count(ContactMessage.id)).where(
            ContactMessage.is_read.is_(False)
        )
    )
    return render_template(
        "admin/dashboard.html",
        customer_count=customer_count or 0,
        food_count=food_count or 0,
        order_count=order_count or 0,
        pending_count=pending_count or 0,
        unread_message_count=unread_message_count or 0,
    )


@admin_bp.post("/logout")
@admin_required
def logout():
    logout_user()
    flash("You have been signed out of the admin dashboard.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.get("/foods")
@admin_required
def food_list():
    search_query = request.args.get("q", "").strip()[:100]
    statement = db.select(FoodItem).options(selectinload(FoodItem.categories))
    if search_query:
        escaped_query = search_query.replace("%", "\\%").replace("_", "\\_")
        search_pattern = f"%{escaped_query}%"
        statement = statement.where(
            or_(
                FoodItem.name.ilike(search_pattern, escape="\\"),
                FoodItem.description.ilike(search_pattern, escape="\\"),
            )
        )
    foods = db.session.scalars(statement.order_by(FoodItem.name)).all()
    return render_template(
        "admin/foods.html",
        foods=foods,
        search_query=search_query,
    )


def _set_food_categories(form):
    categories = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()
    form.category_ids.choices = [(category.id, category.name) for category in categories]
    return categories


@admin_bp.route("/foods/new", methods=["GET", "POST"])
@admin_required
def create_food():
    form = FoodForm()
    _set_food_categories(form)
    if form.validate_on_submit():
        food = FoodItem(
            name=form.name.data,
            description=form.description.data or "",
            price=form.price.data,
            image_url=form.image_url.data or None,
            is_available=form.is_available.data,
            categories=db.session.scalars(
                db.select(Category).where(
                    Category.id.in_(form.category_ids.data)
                )
            ).all(),
        )
        db.session.add(food)
        db.session.commit()
        flash("Food item added.", "success")
        return redirect(url_for("admin.food_list"))

    return render_template("admin/food_form.html", form=form, food=None)


@admin_bp.route("/foods/<int:food_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_food(food_id):
    food = db.session.get(FoodItem, food_id)
    if food is None:
        abort(404)

    form = FoodForm()
    _set_food_categories(form)
    if request.method == "GET":
        form.name.data = food.name
        form.description.data = food.description
        form.price.data = food.price
        form.image_url.data = food.image_url or ""
        form.category_ids.data = [category.id for category in food.categories]
        form.is_available.data = food.is_available

    if form.validate_on_submit():
        food.name = form.name.data
        food.description = form.description.data or ""
        food.price = form.price.data
        food.image_url = form.image_url.data or None
        food.is_available = form.is_available.data
        food.categories = db.session.scalars(
            db.select(Category).where(Category.id.in_(form.category_ids.data))
        ).all()
        db.session.commit()
        flash("Food item updated.", "success")
        return redirect(url_for("admin.food_list"))

    return render_template("admin/food_form.html", form=form, food=food)


@admin_bp.post("/foods/<int:food_id>/delete")
@admin_required
def delete_food(food_id):
    food = db.session.get(FoodItem, food_id)
    if food is None:
        abort(404)

    db.session.execute(
        db.update(OrderDetail)
        .where(OrderDetail.food_item_id == food_id)
        .values(food_item_id=None)
    )
    db.session.delete(food)
    db.session.commit()
    flash("Food item deleted.", "success")
    return redirect(url_for("admin.food_list"))


@admin_bp.get("/categories")
@admin_required
def category_list():
    categories = db.session.scalars(
        db.select(Category)
        .options(selectinload(Category.food_items))
        .order_by(Category.name)
    ).all()
    return render_template("admin/categories.html", categories=categories)


def _slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _validate_category_name(form, category=None):
    name = form.name.data
    slug = _slugify(name)
    if not slug:
        form.name.errors.append("Use at least one letter or number in the name.")
        return None

    statement = db.select(Category).where(Category.slug == slug)
    if category:
        statement = statement.where(Category.id != category.id)
    duplicate = db.session.scalar(statement)
    if duplicate:
        form.name.errors.append("A category with this name already exists.")
        return None
    return slug


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@admin_required
def create_category():
    form = CategoryForm()
    if form.validate_on_submit():
        slug = _validate_category_name(form)
        if slug:
            category = Category(
                name=form.name.data,
                slug=slug,
                description=form.description.data or "",
            )
            db.session.add(category)
            db.session.commit()
            flash("Category added.", "success")
            return redirect(url_for("admin.category_list"))

    return render_template(
        "admin/category_form.html",
        form=form,
        category=None,
    )


@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_category(category_id):
    category = db.session.get(Category, category_id)
    if category is None:
        abort(404)

    form = CategoryForm()
    if request.method == "GET":
        form.name.data = category.name
        form.description.data = category.description or ""

    if form.validate_on_submit():
        slug = _validate_category_name(form, category)
        if slug:
            category.name = form.name.data
            category.slug = slug
            category.description = form.description.data or ""
            db.session.commit()
            flash("Category updated.", "success")
            return redirect(url_for("admin.category_list"))

    return render_template(
        "admin/category_form.html",
        form=form,
        category=category,
    )


@admin_bp.post("/categories/<int:category_id>/delete")
@admin_required
def delete_category(category_id):
    category = db.session.get(Category, category_id)
    if category is None:
        abort(404)

    db.session.delete(category)
    db.session.commit()
    flash("Category deleted.", "success")
    return redirect(url_for("admin.category_list"))


@admin_bp.get("/customers")
@admin_required
def customer_list():
    search_query = request.args.get("q", "").strip()[:100]
    statement = db.select(User).where(User.is_admin.is_(False))
    if search_query:
        escaped_query = search_query.replace("%", "\\%").replace("_", "\\_")
        search_pattern = f"%{escaped_query}%"
        statement = statement.where(
            or_(
                User.full_name.ilike(search_pattern, escape="\\"),
                User.email.ilike(search_pattern, escape="\\"),
            )
        )
    customers = db.session.scalars(
        statement.order_by(User.created_at.desc())
    ).all()
    return render_template(
        "admin/customers.html",
        customers=customers,
        search_query=search_query,
    )


@admin_bp.get("/customers/<int:customer_id>")
@admin_required
def customer_detail(customer_id):
    customer = db.session.scalar(
        db.select(User)
        .where(
            User.id == customer_id,
            User.is_admin.is_(False),
        )
    )
    if customer is None:
        abort(404)
    customer_orders = db.session.scalars(
        db.select(Order)
        .where(Order.user_id == customer.id)
        .order_by(Order.created_at.desc())
    ).all()
    return render_template(
        "admin/customer_detail.html",
        customer=customer,
        orders=customer_orders,
    )


@admin_bp.post("/customers/<int:customer_id>/toggle-status")
@admin_required
def toggle_customer_status(customer_id):
    customer = db.session.scalar(
        db.select(User).where(
            User.id == customer_id,
            User.is_admin.is_(False),
        )
    )
    if customer is None:
        abort(404)

    customer.is_active = not customer.is_active
    db.session.commit()
    state = "activated" if customer.is_active else "deactivated"
    flash(f"Customer account {state}.", "success")
    return redirect(url_for("admin.customer_list"))


@admin_bp.get("/orders")
@admin_required
def order_list():
    status = request.args.get("status", "").strip()
    search_query = request.args.get("q", "").strip()[:100]
    if status and status not in ORDER_STATUSES:
        abort(400)

    statement = (
        db.select(Order)
        .join(Order.user)
        .options(selectinload(Order.user))
    )
    if status:
        statement = statement.where(Order.status == status)
    if search_query:
        escaped_query = search_query.replace("%", "\\%").replace("_", "\\_")
        search_pattern = f"%{escaped_query}%"
        statement = statement.where(
            or_(
                Order.order_number.ilike(search_pattern, escape="\\"),
                User.full_name.ilike(search_pattern, escape="\\"),
                User.email.ilike(search_pattern, escape="\\"),
            )
        )

    orders = db.session.scalars(
        statement.order_by(Order.created_at.desc())
    ).all()
    return render_template(
        "admin/orders.html",
        orders=orders,
        statuses=ORDER_STATUSES,
        active_status=status,
        search_query=search_query,
    )


@admin_bp.get("/orders/<int:order_id>")
@admin_required
def order_detail(order_id):
    order = db.session.scalar(
        db.select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.user),
            selectinload(Order.details),
            selectinload(Order.payment),
        )
    )
    if order is None:
        abort(404)

    status_form = OrderStatusForm()
    status_form.status.data = order.status
    return render_template(
        "admin/order_detail.html",
        order=order,
        status_form=status_form,
    )


@admin_bp.post("/orders/<int:order_id>/status")
@admin_required
def update_order_status(order_id):
    order = db.session.get(Order, order_id)
    if order is None:
        abort(404)

    form = OrderStatusForm()
    if form.validate_on_submit():
        order.status = form.status.data
        db.session.commit()
        flash("Order status updated.", "success")
    else:
        flash("Choose a valid order status.", "error")
    return redirect(url_for("admin.order_detail", order_id=order_id))


@admin_bp.get("/payments")
@admin_required
def payment_list():
    payments = db.session.scalars(
        db.select(Payment)
        .options(
            selectinload(Payment.order).selectinload(Order.user),
        )
        .order_by(Payment.created_at.desc())
    ).all()
    return render_template(
        "admin/payments.html",
        payments=payments,
        statuses=PAYMENT_STATUSES,
    )


@admin_bp.get("/messages")
@admin_required
def message_list():
    messages = db.session.scalars(
        db.select(ContactMessage).order_by(
            ContactMessage.is_read.asc(),
            ContactMessage.created_at.desc(),
        )
    ).all()
    unread_count = sum(not message.is_read for message in messages)
    return render_template(
        "admin/messages.html",
        messages=messages,
        unread_count=unread_count,
    )


@admin_bp.post("/messages/<int:message_id>/toggle-status")
@admin_required
def toggle_message_status(message_id):
    message = db.session.get(ContactMessage, message_id)
    if message is None:
        abort(404)

    message.is_read = not message.is_read
    db.session.commit()
    state = "read" if message.is_read else "unread"
    flash(f"Contact message marked as {state}.", "success")
    return redirect(url_for("admin.message_list"))


@admin_bp.post("/payments/<int:payment_id>/status")
@admin_required
def update_payment_status(payment_id):
    payment = db.session.get(Payment, payment_id)
    if payment is None:
        abort(404)

    form = PaymentStatusForm()
    if form.validate_on_submit():
        payment.status = form.status.data
        if payment.status == "Paid" and payment.paid_at is None:
            payment.paid_at = datetime.now(timezone.utc)
        elif payment.status in {"Pending", "Failed"}:
            payment.paid_at = None
        db.session.commit()
        flash("Payment status updated.", "success")
    else:
        flash("Choose a valid payment status.", "error")
    return redirect(url_for("admin.payment_list"))


@admin_bp.get("/reports")
@admin_required
def sales_report():
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    delivered_orders = Order.status == "Delivered"

    delivered_revenue = db.session.scalar(
        db.select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            delivered_orders
        )
    )
    delivered_count = db.session.scalar(
        db.select(func.count(Order.id)).where(delivered_orders)
    )
    recent_revenue = db.session.scalar(
        db.select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            delivered_orders,
            Order.created_at >= cutoff,
        )
    )
    collected_payments = db.session.scalar(
        db.select(func.coalesce(func.sum(Payment.amount), 0))
        .join(Payment.order)
        .where(
            Payment.status == "Paid",
            Order.status == "Delivered",
        )
    )
    sales_by_day = db.session.execute(
        db.select(
            func.date(Order.created_at).label("sale_date"),
            func.sum(Order.total_amount).label("revenue"),
            func.count(Order.id).label("orders"),
        )
        .where(delivered_orders, Order.created_at >= cutoff)
        .group_by(func.date(Order.created_at))
        .order_by(func.date(Order.created_at).desc())
    ).all()
    top_food_items = db.session.execute(
        db.select(
            OrderDetail.food_name,
            func.sum(OrderDetail.quantity).label("quantity"),
            func.sum(OrderDetail.unit_price * OrderDetail.quantity).label("revenue"),
        )
        .join(OrderDetail.order)
        .where(delivered_orders, Order.created_at >= cutoff)
        .group_by(OrderDetail.food_name)
        .order_by(func.sum(OrderDetail.quantity).desc())
        .limit(5)
    ).all()

    return render_template(
        "admin/reports.html",
        delivered_revenue=delivered_revenue,
        delivered_count=delivered_count or 0,
        recent_revenue=recent_revenue,
        collected_payments=collected_payments,
        sales_by_day=sales_by_day,
        top_food_items=top_food_items,
    )


def register_admin_cli(app):
    @app.cli.command("create-admin")
    def create_admin_command():
        email = click.prompt("Admin email").strip().lower()
        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError as error:
            raise click.ClickException(str(error)) from error

        if db.session.scalar(db.select(User.id).where(User.email == email)):
            raise click.ClickException(
                "That email is already registered. Use a new email for the admin account."
            )

        full_name = click.prompt("Admin name").strip()
        if not full_name or len(full_name) > 120:
            raise click.ClickException("Admin name must be between 1 and 120 characters.")

        password = click.prompt(
            "Admin password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if not 12 <= len(password) <= 128:
            raise click.ClickException(
                "Admin password must contain between 12 and 128 characters."
            )

        user = User(full_name=full_name, email=email, is_admin=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo("Admin account created.")
