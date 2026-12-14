from pathlib import Path
from urllib.parse import urlsplit

from flask import current_app
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    ValidationError,
)

from ..models import ORDER_STATUSES, PAYMENT_STATUSES


def validate_image_location(_form, field):
    value = field.data
    if not value:
        return

    if value.startswith("https://"):
        parsed_url = urlsplit(value)
        if (
            parsed_url.netloc
            and parsed_url.hostname
            and not parsed_url.username
            and not parsed_url.password
        ):
            return
        raise ValidationError("Enter a valid HTTPS image URL.")

    if value.startswith("images/") and "\\" not in value and ".." not in value.split("/"):
        static_root = Path(current_app.static_folder).resolve()
        image_path = (static_root / value).resolve()
        if static_root in image_path.parents and image_path.is_file():
            return

    raise ValidationError(
        "Use an HTTPS URL or an existing file inside app/static/images, "
        "such as images/dish.jpg."
    )


class FoodForm(FlaskForm):
    name = StringField(
        "Food name",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(max=160)],
    )
    description = TextAreaField(
        "Description",
        filters=[lambda value: (value or "").strip()],
        validators=[Length(max=2000)],
    )
    price = DecimalField(
        "Price",
        places=2,
        validators=[
            InputRequired(),
            NumberRange(min=0, max=99999999.99),
        ],
    )
    image_url = StringField(
        "Image URL or static image path",
        filters=[lambda value: (value or "").strip()],
        validators=[Length(max=500), validate_image_location],
    )
    category_ids = SelectMultipleField(
        "Categories",
        coerce=int,
        validators=[DataRequired(message="Choose at least one category.")],
    )
    is_available = BooleanField("Available for ordering", default=True)
    submit = SubmitField("Save food item")


class CategoryForm(FlaskForm):
    name = StringField(
        "Category name",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(max=80)],
    )
    description = TextAreaField(
        "Description",
        filters=[lambda value: (value or "").strip()],
        validators=[Length(max=1000)],
    )
    submit = SubmitField("Save category")


class OrderStatusForm(FlaskForm):
    status = SelectField(
        "Order status",
        choices=[(status, status) for status in ORDER_STATUSES],
        validators=[DataRequired()],
    )
    submit = SubmitField("Update order status")


class PaymentStatusForm(FlaskForm):
    status = SelectField(
        "Payment status",
        choices=[(status, status) for status in PAYMENT_STATUSES],
        validators=[DataRequired()],
    )
    submit = SubmitField("Update payment status")
