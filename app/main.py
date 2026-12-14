from flask import Blueprint, abort, render_template, request
from sqlalchemy import or_
from sqlalchemy.orm import selectinload

from . import db
from .models import Category, FoodItem

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    featured_items = db.session.scalars(
        db.select(FoodItem)
        .where(FoodItem.is_available.is_(True))
        .options(selectinload(FoodItem.categories))
        .order_by(FoodItem.id)
        .limit(3)
    ).all()
    categories = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()
    return render_template(
        "home.html",
        featured_items=featured_items,
        categories=categories,
    )


@main_bp.get("/about")
def about():
    return render_template("about.html")


@main_bp.get("/menu")
def menu():
    search_query = request.args.get("q", "").strip()[:100]
    category_slug = request.args.get("category", "").strip().lower()
    active_category = None

    statement = (
        db.select(FoodItem)
        .where(FoodItem.is_available.is_(True))
        .options(selectinload(FoodItem.categories))
    )

    if category_slug:
        active_category = db.session.scalar(
            db.select(Category).where(Category.slug == category_slug)
        )
        if active_category is None:
            abort(404)
        statement = statement.where(
            FoodItem.categories.any(Category.id == active_category.id)
        )

    if search_query:
        escaped_query = (
            search_query.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped_query}%"
        statement = statement.where(
            or_(
                FoodItem.name.ilike(search_pattern, escape="\\"),
                FoodItem.description.ilike(search_pattern, escape="\\"),
                FoodItem.categories.any(
                    Category.name.ilike(search_pattern, escape="\\")
                ),
            )
        )

    food_items = db.session.scalars(statement.order_by(FoodItem.name)).all()
    categories = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()
    return render_template(
        "menu.html",
        food_items=food_items,
        categories=categories,
        search_query=search_query,
        active_category=active_category,
    )


@main_bp.get("/categories")
def categories():
    all_categories = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()
    return render_template("categories.html", categories=all_categories)


@main_bp.get("/food/<int:food_id>")
def food_detail(food_id):
    food = db.session.scalar(
        db.select(FoodItem)
        .where(
            FoodItem.id == food_id,
            FoodItem.is_available.is_(True),
        )
        .options(selectinload(FoodItem.categories))
    )
    if food is None:
        abort(404)
    return render_template("food_detail.html", food=food)
