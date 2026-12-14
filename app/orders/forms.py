from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, ValidationError


def validate_phone_number(_form, field):
    value = field.data.strip()
    if any(character not in "+0123456789 ().-" for character in value):
        raise ValidationError("Use digits and standard phone punctuation only.")
    if value.count("+") > 1 or ("+" in value and not value.startswith("+")):
        raise ValidationError("Place the country-code plus sign at the beginning.")

    digit_count = sum(character.isdigit() for character in value)
    if not 7 <= digit_count <= 15:
        raise ValidationError("Enter a phone number containing 7 to 15 digits.")


class CheckoutForm(FlaskForm):
    delivery_address = TextAreaField(
        "Delivery address",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(min=10, max=1000)],
    )
    delivery_phone = StringField(
        "Delivery phone",
        filters=[lambda value: (value or "").strip()],
        validators=[
            DataRequired(),
            Length(min=7, max=30),
            validate_phone_number,
        ],
    )
    submit = SubmitField("Place order")
