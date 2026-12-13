"""Application factory: wires models, controllers (blueprints) and views together."""
import hmac
import secrets
from decimal import Decimal

from flask import Flask, abort, g, redirect, render_template, request, session, url_for

import database
from config import Config
from controllers import (admin_controller, auth_controller, delivery_controller, discovery_controller,
                         menu_cart_controller, order_controller, payment_controller, rating_controller,
                         restaurant_ops_controller)
from controllers.common import load_user
from models.cart import Cart
from services.payment_provider import SimulatedPaymentProvider

STATUS_STYLE = {
    "placed": "secondary", "preparing": "warning", "ready": "info", "picked_up": "primary",
    "delivered": "success", "cancelled": "dark", "rejected": "danger",
    "pending": "secondary", "paid": "success", "failed": "danger",
    "refund_pending": "warning", "refunded": "info", "refund_failed": "danger",
    "active": "success", "blocked": "danger",
}


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    app.extensions["payment_provider"] = SimulatedPaymentProvider()
    database.init_db(app.config["DATABASE"])
    app.teardown_appcontext(database.close_db)

    for module in (auth_controller, discovery_controller, menu_cart_controller, order_controller, payment_controller,
                   restaurant_ops_controller, delivery_controller, rating_controller, admin_controller):
        app.register_blueprint(module.bp)

    @app.before_request
    def before():
        load_user()
        if request.method == "POST" and request.endpoint != "payment.provider_notification":
            sent = request.form.get("csrf_token", "")
            if not hmac.compare_digest(sent, session.get("_csrf", "")) or not sent:
                abort(400)

    @app.context_processor
    def inject():
        def csrf_token():
            if "_csrf" not in session:
                session["_csrf"] = secrets.token_hex(16)
            return session["_csrf"]

        cart_count = sum(Cart(session).data["items"].values()) if g.get("user") and g.user["role"] == "customer" else 0
        return {"csrf_token": csrf_token, "cart_count": cart_count, "currency": app.config["CURRENCY"],
                "max_quantity": app.config["MAX_LINE_QUANTITY"]}

    @app.template_filter("money")
    def money(value):
        return f"{Decimal(str(value)).quantize(Decimal('0.01')):,.2f}"

    @app.template_filter("label")
    def label(value):
        return str(value).replace("_", " ").capitalize()

    @app.template_filter("badge")
    def badge(value):
        return STATUS_STYLE.get(value, "secondary")

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, message="Your account cannot open this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="We could not find that page."), 404

    @app.errorhandler(400)
    def bad_request(_e):
        return render_template("error.html", code=400, message="That request could not be checked. Go back and try again."), 400

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
