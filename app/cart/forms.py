from flask_wtf import FlaskForm
from wtforms import IntegerField
from wtforms.validators import InputRequired, NumberRange

MAX_CART_QUANTITY = 100


class CartQuantityForm(FlaskForm):
    quantity = IntegerField(
        "Quantity",
        default=1,
        validators=[
            InputRequired(),
            NumberRange(min=1, max=MAX_CART_QUANTITY),
        ],
    )
