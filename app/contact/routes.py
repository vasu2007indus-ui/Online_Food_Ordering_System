from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user

from .. import db
from ..models import ContactMessage
from .forms import ContactForm

contact_bp = Blueprint("contact", __name__, url_prefix="/contact")


@contact_bp.route("/", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if current_user.is_authenticated and not form.is_submitted():
        form.name.data = current_user.full_name
        form.email.data = current_user.email

    if form.validate_on_submit():
        message = ContactMessage(
            name=form.name.data,
            email=form.email.data,
            subject=form.subject.data,
            message=form.message.data,
        )
        db.session.add(message)
        db.session.commit()
        flash("Thanks for contacting us. Your message has been received.", "success")
        return redirect(url_for("contact.contact"))

    return render_template("contact.html", form=form)
