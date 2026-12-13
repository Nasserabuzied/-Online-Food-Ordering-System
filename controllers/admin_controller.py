"""M9 - Administration: accounts, restaurants, all orders and statistics (FR-18, FR-19)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from controllers.common import login_required
from models.order import Order, Payment
from models.restaurant import Restaurant
from models.user import User
from services import admin_service, delivery_service, payment_service

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@login_required("admin")
def dashboard():
    return render_template("admin/dashboard.html", stats=admin_service.statistics())


@bp.route("/users")
@login_required("admin")
def users():
    return render_template("admin/users.html", users=User.list())


@bp.route("/users/provision", methods=["POST"])
@login_required("admin")
def provision():
    try:
        admin_service.provision_account(*(request.form.get(k, "") for k in ("name", "email", "phone", "password", "role")))
        flash("Account created.", "success")
    except admin_service.AdminError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/<action>", methods=["POST"])
@login_required("admin")
def user_action(user_id, action):
    try:
        if action in ("block", "unblock"):
            admin_service.set_user_status(g.user["id"], user_id, "blocked" if action == "block" else "active")
            flash("Account updated.", "success")
        elif action == "delete":
            admin_service.delete_user(g.user["id"], user_id)
            flash("Account deleted.", "success")
    except admin_service.AdminError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.users"))


@bp.route("/restaurants")
@login_required("admin")
def restaurants():
    return render_template("admin/restaurants.html", restaurants=Restaurant.list_all(), owners=User.list("restaurant"))


@bp.route("/restaurants/add", methods=["POST"])
@login_required("admin")
def add_restaurant():
    try:
        owner_id = int(request.form.get("owner_id", ""))
        admin_service.add_restaurant(owner_id, request.form.get("name"), request.form.get("cuisine"), request.form.get("address"))
        flash("Restaurant added.", "success")
    except ValueError:
        flash("Choose a restaurant staff account as the owner.", "danger")
    except admin_service.AdminError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.restaurants"))


@bp.route("/restaurants/<int:restaurant_id>/<action>", methods=["POST"])
@login_required("admin")
def restaurant_action(restaurant_id, action):
    try:
        if action in ("block", "unblock"):
            Restaurant.set_status(restaurant_id, "blocked" if action == "block" else "active")
            flash("Restaurant updated.", "success")
        elif action == "delete":
            admin_service.delete_restaurant(restaurant_id)
            flash("Restaurant deleted.", "success")
    except admin_service.AdminError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.restaurants"))


@bp.route("/orders")
@login_required("admin")
def orders():
    return render_template("admin/orders.html", orders=Order.all())


@bp.route("/orders/<int:order_id>/retry-refund", methods=["POST"])
@login_required("admin")
def retry_refund(order_id):
    result = payment_service.refund_if_captured(order_id)
    flash("Refund requested again." if result else "Nothing to refund for this order.", "info")
    return redirect(url_for("admin.orders"))


@bp.route("/assignments/retry", methods=["POST"])
@login_required("admin")
def retry_assignments():
    done = delivery_service.assign_pending_orders()
    flash(f"{len(done)} order(s) assigned to drivers.", "info")
    return redirect(url_for("admin.orders"))
