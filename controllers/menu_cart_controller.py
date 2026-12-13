"""M3 - Menu and cart: menu display, availability and cart management (FR-05, FR-06)."""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from controllers.common import login_required
from models.cart import Cart, CartError
from models.order import Rating
from models.restaurant import MenuItem, Restaurant

bp = Blueprint("menu_cart", __name__)


def _int(name, default=None):
    try:
        return int(request.form.get(name, ""))
    except ValueError:
        return default


@bp.route("/restaurants/<int:restaurant_id>")
@login_required("customer")
def menu(restaurant_id):
    restaurant = Restaurant.get(restaurant_id)
    if restaurant is None:
        abort(404)
    return render_template(
        "menu/menu.html",
        restaurant=restaurant,
        items=MenuItem.for_restaurant(restaurant_id),
        average=Rating.average_for_restaurant(restaurant_id),
        orderable=restaurant["status"] == "active",
    )


@bp.route("/cart")
@login_required("customer")
def view_cart():
    cart = Cart(session)
    restaurant = Restaurant.get(cart.restaurant_id) if cart.restaurant_id else None
    return render_template("menu/cart.html", lines=cart.lines(), total=cart.total(), restaurant=restaurant)


@bp.route("/cart/add", methods=["POST"])
@login_required("customer")
def add():
    cart, max_q = Cart(session), current_app.config["MAX_LINE_QUANTITY"]
    item = MenuItem.get(_int("item_id", 0))
    if item is None:
        abort(404)
    restaurant = Restaurant.get(item["restaurant_id"])
    if restaurant["status"] != "active":
        flash("This restaurant is not taking orders.", "danger")
        return redirect(url_for("menu_cart.menu", restaurant_id=restaurant["id"]))
    quantity = _int("quantity", 1)
    if cart.restaurant_id not in (None, item["restaurant_id"]) and not cart.is_empty:
        if request.form.get("confirm_switch") != "yes":  # ask before clearing the current cart (UC-04)
            return render_template("menu/switch_restaurant.html", item=item, quantity=quantity, restaurant=restaurant)
        cart.clear()
    try:
        cart.add(item, quantity, max_q)
        flash(f"{item['name']} added to your cart.", "success")
    except CartError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("menu_cart.menu", restaurant_id=item["restaurant_id"])), 303
    return redirect(url_for("menu_cart.menu", restaurant_id=item["restaurant_id"]))


@bp.route("/cart/update", methods=["POST"])
@login_required("customer")
def update():
    try:
        Cart(session).set_quantity(_int("item_id", 0), _int("quantity", -1), current_app.config["MAX_LINE_QUANTITY"])
    except CartError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("menu_cart.view_cart"))


@bp.route("/cart/remove", methods=["POST"])
@login_required("customer")
def remove():
    Cart(session).remove(_int("item_id", 0))
    return redirect(url_for("menu_cart.view_cart"))
