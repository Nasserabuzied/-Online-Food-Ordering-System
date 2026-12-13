"""M4 - Order management: checkout, order history, tracking and cancellation (FR-07, FR-14, FR-15)."""
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for

from controllers.common import login_required
from models.cart import Cart
from models.order import Order, Payment, Rating
from services import order_service

bp = Blueprint("orders", __name__)


@bp.route("/checkout", methods=["GET", "POST"])
@login_required("customer")
def checkout():
    cart = Cart(session)
    if request.method == "POST":
        try:
            order_id, created = order_service.place_order(
                g.user["id"], cart, request.form.get("address"), request.form.get("checkout_ref", ""),
                current_app.config["MAX_LINE_QUANTITY"],
            )
        except order_service.OrderError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("orders.checkout")), 303
        session.pop("checkout_ref", None)
        if created:
            flash("Order placed. Choose how to pay.", "success")
        return redirect(url_for("payment.pay_page", order_id=order_id))
    if cart.is_empty:
        flash("Add items to your cart before checking out.", "warning")
        return redirect(url_for("discovery.restaurants"))
    ref = session.setdefault("checkout_ref", order_service.new_checkout_ref())
    return render_template("orders/checkout.html", lines=cart.lines(), total=cart.total(), checkout_ref=ref)


def _own_order(order_id):
    order = Order.get(order_id)
    if order is None or order["customer_id"] != g.user["id"]:
        abort(404)  # an unrelated order is unavailable to the customer (UC-14)
    return order


@bp.route("/orders")
@login_required("customer")
def history():
    return render_template("orders/orders.html", orders=Order.for_customer(g.user["id"]))


@bp.route("/orders/<int:order_id>")
@login_required("customer")
def detail(order_id):
    order = _own_order(order_id)
    return render_template(
        "orders/order_detail.html", order=order, items=Order.items(order_id),
        payment=Payment.by_order(order_id), rating=Rating.by_order(order_id),
    )


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@login_required("customer")
def cancel(order_id):
    _own_order(order_id)
    try:
        order_service.cancel(order_id, g.user["id"])
        flash("Order cancelled.", "success")
    except order_service.OrderError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("orders.detail", order_id=order_id))
