"""M8 - Ratings: submit one overall rating for a delivered order (FR-17)."""
from flask import Blueprint, flash, g, redirect, request, url_for

from controllers.common import login_required
from services import order_service

bp = Blueprint("ratings", __name__)


@bp.route("/orders/<int:order_id>/rate", methods=["POST"])
@login_required("customer")
def rate(order_id):
    try:
        order_service.submit_rating(order_id, g.user["id"], request.form.get("score"), request.form.get("comment"))
        flash("Thanks for rating your order.", "success")
    except order_service.OrderError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("orders.detail", order_id=order_id))
