"""M5 - Payment and refund: payment selection and provider notifications (FR-08, FR-09, FR-16)."""
from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from controllers.common import login_required
from models.order import Order, Payment
from services import payment_service

bp = Blueprint("payment", __name__)


@bp.route("/orders/<int:order_id>/pay", methods=["GET", "POST"])
@login_required("customer")
def pay_page(order_id):
    order = Order.get(order_id)
    if order is None or order["customer_id"] != g.user["id"]:
        abort(404)
    if request.method == "POST":
        try:
            outcome = payment_service.pay(order_id, g.user["id"], request.form.get("method"), request.form.get("token"))
        except payment_service.PaymentError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("payment.pay_page", order_id=order_id)), 303
        messages = {
            "paid": ("Payment confirmed. The restaurant has your order.", "success"),
            "recorded_cash": ("Cash on delivery recorded. The restaurant has your order.", "success"),
            "pending": ("The provider has not confirmed the payment yet. The restaurant is notified after confirmation.", "warning"),
            "failed": ("The payment failed and no money was taken. Try again or pay with cash.", "danger"),
            "confirmed_earlier_payment": ("Your earlier payment was confirmed. The restaurant has your order.", "success"),
        }
        text, level = messages[outcome]
        flash(text, level)
        return redirect(url_for("orders.detail", order_id=order_id))
    return render_template(
        "payment/pay.html", order=order, payment=Payment.by_order(order_id),
        tokens=current_app.extensions["payment_provider"].TOKENS, items=Order.items(order_id),
    )


@bp.route("/payments/provider-notification", methods=["POST"])
def provider_notification():
    """Server-to-server call from the payment provider; protected by a shared secret, not a CSRF token."""
    try:
        outcome = payment_service.handle_provider_notification(
            request.headers.get("X-Provider-Secret"), request.get_json(silent=True) or {}
        )
    except payment_service.PaymentError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"result": outcome})
