"""M6 - Restaurant operations: order handling and menu maintenance (FR-10, FR-11, BR-06)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from controllers.common import login_required
from models.order import Order
from models.restaurant import MenuItem, Restaurant
from services import order_service

bp = Blueprint("restaurant_ops", __name__, url_prefix="/restaurant")


def _my_restaurants():
    return Restaurant.by_owner(g.user["id"])


@bp.route("/orders")
@login_required("restaurant")
def orders():
    mine = _my_restaurants()
    rows = Order.for_restaurants([r["id"] for r in mine])
    return render_template("restaurant/orders.html", orders=rows, restaurants=mine,
                           items={o["id"]: Order.items(o["id"]) for o in rows})


@bp.route("/orders/<int:order_id>/<action>", methods=["POST"])
@login_required("restaurant")
def order_action(order_id, action):
    if action not in ("accept", "reject", "ready"):
        abort(404)
    try:
        order_service.restaurant_action(order_id, g.user["id"], action)
        flash({"accept": "Order accepted. It is now Preparing.", "reject": "Order rejected.", "ready": "Order marked Ready."}[action], "success")
    except order_service.OrderError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("restaurant_ops.orders"))


def _own_item(item_id):
    item = MenuItem.get(item_id)
    owned = {r["id"] for r in _my_restaurants()}
    if item is None or item["restaurant_id"] not in owned:
        abort(403)  # access to another restaurant is rejected (UC-08)
    return item


@bp.route("/menu")
@login_required("restaurant")
def menu():
    mine = _my_restaurants()
    return render_template("restaurant/menu.html", restaurants=mine,
                           menus={r["id"]: MenuItem.for_restaurant(r["id"]) for r in mine})


def _read_item_form():
    name = request.form.get("name", "").strip()
    if not name or len(name) > 120:
        raise order_service.OrderError("Enter an item name of up to 120 characters.")
    return name, request.form.get("description", ""), order_service.parse_price(request.form.get("price", ""))


@bp.route("/menu/add", methods=["POST"])
@login_required("restaurant")
def add_item():
    owned = {r["id"] for r in _my_restaurants()}
    try:
        restaurant_id = int(request.form.get("restaurant_id", ""))
        if restaurant_id not in owned:
            abort(403)
        name, description, price = _read_item_form()
        MenuItem.create(restaurant_id, name, description, price)
        flash("Menu item added.", "success")
    except (order_service.OrderError, ValueError) as exc:
        flash(str(exc) if isinstance(exc, order_service.OrderError) else "Choose one of your restaurants.", "danger")
    return redirect(url_for("restaurant_ops.menu"))


@bp.route("/menu/<int:item_id>/edit", methods=["GET", "POST"])
@login_required("restaurant")
def edit_item(item_id):
    item = _own_item(item_id)
    if request.method == "POST":
        try:
            name, description, price = _read_item_form()
        except order_service.OrderError as exc:
            flash(str(exc), "danger")
            return render_template("restaurant/menu_form.html", item=item), 400
        MenuItem.update(item_id, name, description, price)
        flash("Menu item saved.", "success")
        return redirect(url_for("restaurant_ops.menu"))
    return render_template("restaurant/menu_form.html", item=item)


@bp.route("/menu/<int:item_id>/availability", methods=["POST"])
@login_required("restaurant")
def availability(item_id):
    item = _own_item(item_id)
    MenuItem.set_available(item_id, not item["available"])
    return redirect(url_for("restaurant_ops.menu"))


@bp.route("/menu/<int:item_id>/delete", methods=["POST"])
@login_required("restaurant")
def delete_item(item_id):
    _own_item(item_id)
    if MenuItem.is_referenced(item_id):  # keep order history (BR-10)
        flash("This item appears in past orders, so it cannot be deleted. Mark it unavailable instead.", "warning")
    else:
        MenuItem.delete(item_id)
        flash("Menu item deleted.", "success")
    return redirect(url_for("restaurant_ops.menu"))
