from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length


class ContactForm(FlaskForm):
    name = StringField(
        "Your name",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(max=120)],
    )
    email = StringField(
        "Email address",
        filters=[lambda value: (value or "").strip().lower()],
        validators=[DataRequired(), Email(), Length(max=254)],
    )
    subject = StringField(
        "Subject",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(min=3, max=120)],
    )
    message = TextAreaField(
        "Message",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(min=10, max=5000)],
    )
    submit = SubmitField("Send message")
