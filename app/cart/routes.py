from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import selectinload

from .. import db
from ..models import CartItem, FoodItem
from .forms import CartQuantityForm, MAX_CART_QUANTITY

cart_bp = Blueprint("cart", __name__, url_prefix="/cart")


@cart_bp.get("/")
@login_required
def view_cart():
    cart_items = db.session.scalars(
        db.select(CartItem)
        .where(CartItem.user_id == current_user.id)
        .options(selectinload(CartItem.food_item))
        .order_by(CartItem.created_at)
    ).all()
    subtotal = sum(
        (
            item.food_item.price * item.quantity
            for item in cart_items
            if item.food_item.is_available
        ),
        Decimal("0.00"),
    )
    has_unavailable_items = any(
        not item.food_item.is_available for item in cart_items
    )
    delivery_fee = current_app.config["DELIVERY_FEE"]
    return render_template(
        "cart.html",
        cart_items=cart_items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        estimated_total=subtotal + delivery_fee,
        has_unavailable_items=has_unavailable_items,
        max_quantity=MAX_CART_QUANTITY,
    )


@cart_bp.post("/add/<int:food_id>")
@login_required
def add_to_cart(food_id):
    food = db.session.scalar(
        db.select(FoodItem).where(
            FoodItem.id == food_id,
            FoodItem.is_available.is_(True),
        )
    )
    if food is None:
        abort(404)

    form = CartQuantityForm()
    if not form.validate_on_submit():
        flash("Choose a whole-number quantity from 1 to 100.", "error")
        return redirect(url_for("main.menu"))

    cart_item = db.session.scalar(
        db.select(CartItem).where(
            CartItem.user_id == current_user.id,
            CartItem.food_item_id == food.id,
        )
    )
    new_quantity = form.quantity.data + (cart_item.quantity if cart_item else 0)
    if new_quantity > MAX_CART_QUANTITY:
        flash(
            f"You can add at most {MAX_CART_QUANTITY} of each dish to your cart.",
            "error",
        )
        return redirect(url_for("main.menu"))

    if cart_item:
        cart_item.quantity = new_quantity
    else:
        db.session.add(
            CartItem(
                user_id=current_user.id,
                food_item_id=food.id,
                quantity=form.quantity.data,
            )
        )
    db.session.commit()
    flash(f"{food.name} was added to your cart.", "success")
    return redirect(url_for("cart.view_cart"))


@cart_bp.post("/update/<int:cart_item_id>")
@login_required
def update_cart_item(cart_item_id):
    cart_item = db.session.scalar(
        db.select(CartItem)
        .where(
            CartItem.id == cart_item_id,
            CartItem.user_id == current_user.id,
        )
        .options(selectinload(CartItem.food_item))
    )
    if cart_item is None:
        abort(404)

    if not cart_item.food_item.is_available:
        flash("This dish is unavailable. Remove it from your cart.", "error")
        return redirect(url_for("cart.view_cart"))

    form = CartQuantityForm()
    if not form.validate_on_submit():
        flash("Choose a whole-number quantity from 1 to 100.", "error")
        return redirect(url_for("cart.view_cart"))

    cart_item.quantity = form.quantity.data
    db.session.commit()
    flash("Your cart was updated.", "success")
    return redirect(url_for("cart.view_cart"))


@cart_bp.post("/remove/<int:cart_item_id>")
@login_required
def remove_cart_item(cart_item_id):
    cart_item = db.session.scalar(
        db.select(CartItem).where(
            CartItem.id == cart_item_id,
            CartItem.user_id == current_user.id,
        )
    )
    if cart_item is None:
        abort(404)

    db.session.delete(cart_item)
    db.session.commit()
    flash("The dish was removed from your cart.", "success")
    return redirect(url_for("cart.view_cart"))
