import secrets
from decimal import Decimal

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy.orm import selectinload

from .. import db
from ..models import CartItem, Order, OrderDetail, Payment
from .forms import CheckoutForm

orders_bp = Blueprint("orders", __name__)


def _customer_cart_items():
    return db.session.scalars(
        db.select(CartItem)
        .where(CartItem.user_id == current_user.id)
        .options(selectinload(CartItem.food_item))
        .order_by(CartItem.created_at)
    ).all()


def _cart_subtotal(cart_items):
    return sum(
        (item.food_item.price * item.quantity for item in cart_items),
        Decimal("0.00"),
    )


@orders_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_items = _customer_cart_items()
    if not cart_items:
        flash("Your cart is empty. Add a dish before checkout.", "info")
        return redirect(url_for("cart.view_cart"))

    if any(not item.food_item.is_available for item in cart_items):
        flash("Remove unavailable dishes from your cart before checkout.", "error")
        return redirect(url_for("cart.view_cart"))

    form = CheckoutForm()
    if not form.is_submitted():
        form.delivery_address.data = current_user.address or ""
        form.delivery_phone.data = current_user.phone or ""

    subtotal = _cart_subtotal(cart_items)
    delivery_fee = current_app.config["DELIVERY_FEE"]
    total_amount = subtotal + delivery_fee

    if form.validate_on_submit():
        order = Order(
            order_number=f"ORD-{secrets.token_hex(6).upper()}",
            user_id=current_user.id,
            status="Pending",
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total_amount=total_amount,
            delivery_address=form.delivery_address.data,
            delivery_phone=form.delivery_phone.data,
            details=[
                OrderDetail(
                    food_item=item.food_item,
                    food_name=item.food_item.name,
                    unit_price=item.food_item.price,
                    quantity=item.quantity,
                )
                for item in cart_items
            ],
            payment=Payment(
                method="Cash on Delivery",
                status="Pending",
                amount=total_amount,
            ),
        )
        db.session.add(order)
        for item in cart_items:
            db.session.delete(item)
        db.session.commit()

        flash("Your order has been placed.", "success")
        return redirect(url_for("orders.order_detail", order_id=order.id))

    return render_template(
        "checkout.html",
        form=form,
        cart_items=cart_items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total_amount=total_amount,
    )


@orders_bp.get("/orders")
@login_required
def order_history():
    orders = db.session.scalars(
        db.select(Order)
        .where(Order.user_id == current_user.id)
        .options(selectinload(Order.details))
        .order_by(Order.created_at.desc())
    ).all()
    return render_template("orders.html", orders=orders)


@orders_bp.get("/orders/<int:order_id>")
@orders_bp.get("/orders/<int:order_id>/tracking", endpoint="track_order")
@login_required
def order_detail(order_id):
    order = db.session.scalar(
        db.select(Order)
        .where(
            Order.id == order_id,
            Order.user_id == current_user.id,
        )
        .options(
            selectinload(Order.details),
            selectinload(Order.payment),
        )
    )
    if order is None:
        abort(404)
    return render_template("order_detail.html", order=order)
