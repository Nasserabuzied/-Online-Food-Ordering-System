"""M7 - Delivery management: driver availability, acceptance, pickup and delivery (FR-12, FR-13)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from controllers.common import login_required
from models.order import Order
from services import delivery_service

bp = Blueprint("delivery", __name__, url_prefix="/driver")


@bp.route("/deliveries")
@login_required("driver")
def deliveries():
    return render_template("driver/deliveries.html", orders=Order.for_driver(g.user["id"]))


@bp.route("/availability", methods=["POST"])
@login_required("driver")
def availability():
    delivery_service.set_availability(g.user["id"], request.form.get("available") == "yes")
    return redirect(url_for("delivery.deliveries"))


@bp.route("/orders/<int:order_id>/<action>", methods=["POST"])
@login_required("driver")
def order_action(order_id, action):
    try:
        if action == "accept":
            delivery_service.accept(order_id, g.user["id"])
            flash("Delivery accepted.", "success")
        elif action == "pickup":
            delivery_service.pickup(order_id, g.user["id"])
            flash("Pickup recorded.", "success")
        elif action == "deliver":
            delivery_service.deliver(order_id, g.user["id"], request.form.get("cash_collected") == "yes")
            flash("Delivery completed.", "success")
        else:
            return redirect(url_for("delivery.deliveries")), 404
    except delivery_service.DeliveryError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("delivery.deliveries"))
