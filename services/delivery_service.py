"""M7 - Delivery management: assignment, acceptance, pickup and delivery (FR-12, FR-13, BR-03)."""
from database import transaction
from models.order import Order, Payment
from models.user import User
from services.events import OrderEvents
from services.order_state import InvalidTransition, state_of


class DeliveryError(Exception):
    pass


def assign_pending_orders():
    """Give each Ready, unassigned order to an available driver with no active delivery.
    When no driver is eligible the order stays Ready for a later attempt."""
    assigned = []
    with transaction():
        for order in Order.ready_unassigned():
            for driver in Order.available_drivers():
                if not Order.driver_has_active(driver["id"]):
                    Order.assign_driver(order["id"], driver["id"])
                    assigned.append((order["id"], driver["id"]))
                    break
    return assigned


def set_availability(driver_id, available):
    User.set_driver_available(driver_id, available)
    if available:
        assign_pending_orders()


def _own_order(order_id, driver_id):
    order = Order.get(order_id)
    if order is None or order["driver_id"] != driver_id:
        raise DeliveryError("This delivery is not assigned to you.")
    return order


def accept(order_id, driver_id):
    with transaction():
        order = _own_order(order_id, driver_id)
        if order["status"] != "ready" or order["driver_accepted_at"]:
            raise DeliveryError("This delivery cannot be accepted.")
        Order.mark_driver_accepted(order_id)


def pickup(order_id, driver_id):
    with transaction():
        order = _own_order(order_id, driver_id)
        if not order["driver_accepted_at"]:
            raise DeliveryError("Accept the delivery before reporting pickup.")
        try:
            new_status = state_of(order).next("pickup")
        except InvalidTransition as exc:
            raise DeliveryError(str(exc))
        Order.set_status(order_id, new_status)
        OrderEvents.publish("order_status_changed", order_id=order_id, status=new_status)


def deliver(order_id, driver_id, cash_collected=False):
    with transaction():
        order = _own_order(order_id, driver_id)
        try:
            new_status = state_of(order).next("deliver")
        except InvalidTransition as exc:
            raise DeliveryError(str(exc))
        payment = Payment.by_order(order_id)
        if payment and payment["method"] == "cash":
            if not cash_collected:
                raise DeliveryError("Confirm the cash collection before completing a cash order.")
            Payment.set_status(order_id, "paid")
        Order.set_status(order_id, new_status)
        OrderEvents.publish("order_status_changed", order_id=order_id, status=new_status)
    assign_pending_orders()  # the driver is free again
