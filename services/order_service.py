"""M4 - Order management, M6 - Restaurant operations and M8 - Ratings (business logic)."""
import uuid
from decimal import Decimal, InvalidOperation

from database import transaction
from models.order import Order, Payment, Rating
from models.restaurant import MenuItem, Restaurant
from services import delivery_service, payment_service
from services.events import OrderEvents
from services.order_state import InvalidTransition, state_of


class OrderError(Exception):
    pass


def new_checkout_ref():
    return uuid.uuid4().hex


def place_order(customer_id, cart, address, checkout_ref, max_quantity):
    """Validate the cart and create a Placed order with the prices confirmed now (FR-07, BR-08).
    Returns (order_id, created). A repeated submission returns the existing order (NFR-07)."""
    existing = Order.by_checkout_ref(checkout_ref)
    if existing:
        if existing["customer_id"] != customer_id:
            raise OrderError("This checkout belongs to another customer.")
        return existing["id"], False
    address = (address or "").strip()
    if len(address) < 5 or len(address) > 255:
        raise OrderError("Enter a delivery address of 5 to 255 characters.")
    if cart.is_empty:
        raise OrderError("Your cart is empty.")
    with transaction():
        restaurant = Restaurant.get(cart.restaurant_id)
        if restaurant is None or restaurant["status"] != "active":
            raise OrderError("This restaurant is not taking orders.")
        lines, total = [], Decimal("0.00")
        for key, quantity in cart.data["items"].items():
            item = MenuItem.get(int(key))
            if item is None or item["restaurant_id"] != restaurant["id"]:
                raise OrderError("An item in your cart is no longer on the menu.")
            if not item["available"]:
                raise OrderError(f"{item['name']} is unavailable. Remove it to continue.")
            if quantity < 1 or quantity > max_quantity:
                raise OrderError(f"Choose a quantity from 1 to {max_quantity} for {item['name']}.")
            lines.append((item["id"], quantity, item["price"]))
            total += item["price"] * quantity
        order_id = Order.create(customer_id, restaurant["id"], address, total, checkout_ref, lines)
    cart.clear()
    return order_id, True


def cancel(order_id, customer_id):
    """Customer cancels their own Placed order; captured online funds are refunded (FR-15, FR-16)."""
    with transaction():
        order = Order.get(order_id)
        if order is None or order["customer_id"] != customer_id:
            raise OrderError("Order not found.")
        try:
            new_status = state_of(order).next("cancel")
        except InvalidTransition:
            raise OrderError("Only an order that is still Placed can be cancelled.")
        Order.set_status(order_id, new_status)
        payment_service.refund_if_captured(order_id)
        OrderEvents.publish("order_status_changed", order_id=order_id, status=new_status)


def _restaurant_order(order_id, staff_id):
    order = Order.get(order_id)
    if order is None:
        raise OrderError("Order not found.")
    owned = {r["id"] for r in Restaurant.by_owner(staff_id)}
    if order["restaurant_id"] not in owned or not order["restaurant_notified_at"]:
        raise OrderError("You can only handle orders released to your own restaurant.")
    return order


def restaurant_action(order_id, staff_id, action):
    """Accept, reject or mark Ready (FR-10, BR-06)."""
    with transaction():
        order = _restaurant_order(order_id, staff_id)
        try:
            new_status = state_of(order).next(action)
        except InvalidTransition as exc:
            raise OrderError(str(exc))
        Order.set_status(order_id, new_status)
        if action == "reject":
            payment_service.refund_if_captured(order_id)
        OrderEvents.publish("order_status_changed", order_id=order_id, status=new_status)
    if action == "ready":
        delivery_service.assign_pending_orders()  # FR-12


def parse_price(raw):
    try:
        price = Decimal(str(raw).strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise OrderError("Enter the price as a number such as 45.50.")
    if price <= 0 or price >= Decimal("100000"):
        raise OrderError("The price must be greater than zero and below 100000.")
    return price


def submit_rating(order_id, customer_id, score_raw, comment):
    """One overall rating per delivered order (FR-17, BR-01)."""
    order = Order.get(order_id)
    if order is None or order["customer_id"] != customer_id:
        raise OrderError("Order not found.")
    if order["status"] != "delivered":
        raise OrderError("You can rate an order only after it is delivered.")
    try:
        score = int(score_raw)
    except (TypeError, ValueError):
        raise OrderError("Choose a score from 1 to 5.")
    if not 1 <= score <= 5:
        raise OrderError("Choose a score from 1 to 5.")
    comment = (comment or "").strip()
    if len(comment) > 500:
        raise OrderError("Keep the comment under 500 characters.")
    if Rating.by_order(order_id):
        raise OrderError("This order already has a rating.")
    Rating.create(order_id, score, comment)
