"""M5 - Payment and refund. Design pattern: Strategy (one class per payment method)."""
import hmac
from abc import ABC, abstractmethod
from decimal import Decimal

from flask import current_app

from database import transaction
from models.order import Order, Payment
from services.events import OrderEvents


class PaymentError(Exception):
    pass


class PaymentStrategy(ABC):
    method = ""

    @abstractmethod
    def execute(self, order, token):
        """Return (payment_status, provider_payment_ref)."""


class OnlinePayment(PaymentStrategy):
    method = "online"

    def execute(self, order, token):
        provider = current_app.extensions["payment_provider"]
        try:
            result = provider.charge(order["id"], order["total"], token)
        except ValueError as exc:
            raise PaymentError(str(exc))
        status = {"captured": "paid", "failed": "failed", "pending": "pending"}[result.status]
        return status, result.ref


class CashPayment(PaymentStrategy):
    method = "cash"

    def execute(self, order, token):
        return "pending", None  # paid only after the driver confirms collection (FR-08)


STRATEGIES = {s.method: s() for s in (OnlinePayment, CashPayment)}


def refund_if_captured(order_id):
    """Refund captured online funds for a cancelled or rejected order (FR-16, BR-05)."""
    payment = Payment.by_order(order_id)
    if not payment or payment["method"] != "online" or payment["status"] not in ("paid", "refund_failed"):
        return None
    provider = current_app.extensions["payment_provider"]
    Payment.record_refund(order_id, "refund_pending")
    result = provider.refund(payment["provider_payment_ref"])
    if result.status == "refunded":
        Payment.record_refund(order_id, "refunded", result.ref)
        return "refunded"
    Payment.record_refund(order_id, "refund_failed")
    return "refund_failed"


def _settle_paid(order):
    """A confirmed online capture: release a Placed order once, or refund a closed one (BR-09)."""
    Payment.set_status(order["id"], "paid")
    status = order["status"]
    if status == "placed":
        OrderEvents.publish("order_released", order_id=order["id"])
        return "released"
    if status in ("cancelled", "rejected"):
        refund_if_captured(order["id"])
        return "refunded_late_capture"
    return "paid"


def pay(order_id, customer_id, method, token=None):
    """Select and record payment (UC-06). Returns a short outcome code."""
    if method not in STRATEGIES:
        raise PaymentError("Choose online payment or cash on delivery.")
    with transaction():
        order = Order.get(order_id)
        if order is None or order["customer_id"] != customer_id:
            raise PaymentError("Order not found.")
        if order["status"] != "placed":
            raise PaymentError("Only a Placed order can be paid.")
        existing = Payment.by_order(order_id)
        if existing:
            if existing["status"] == "paid":
                raise PaymentError("This order is already paid.")
            if existing["method"] == "cash":
                raise PaymentError("Cash on delivery is already recorded for this order.")
            if existing["status"] == "pending" and existing["provider_payment_ref"]:
                # Check the earlier attempt before opening a new one (UC-06 exception flow).
                found = current_app.extensions["payment_provider"].lookup(existing["provider_payment_ref"])
                if found.status == "captured":
                    _settle_paid(order)
                    return "confirmed_earlier_payment"
                if found.status == "pending":
                    raise PaymentError("The previous online payment is still pending. Check again shortly.")
                Payment.set_status(order_id, "failed")
        status, ref = STRATEGIES[method].execute(order, token)
        Payment.save(order_id, method, order["total"], status, ref)
        if status == "paid" or method == "cash":
            OrderEvents.publish("order_released", order_id=order_id)
            OrderEvents.publish("order_status_changed", order_id=order_id, status="placed")
        if method == "cash":
            return "recorded_cash"
        return status


def handle_provider_notification(secret, payload):
    """Provider callback (SRS 3.4). Repeated notifications count as the same payment event."""
    if not hmac.compare_digest(secret or "", current_app.config["PROVIDER_CALLBACK_SECRET"]):
        raise PaymentError("Invalid provider signature.")
    with transaction():
        payment = Payment.by_provider_ref(payload.get("provider_payment_ref", ""))
        if payment is None:
            raise PaymentError("Unknown payment reference.")
        order = Order.get(payment["order_id"])
        try:
            amount = Decimal(str(payload.get("amount")))
        except Exception:
            raise PaymentError("Invalid amount.")
        if order["id"] != payload.get("order_id") or amount != payment["amount"]:
            raise PaymentError("The notification does not match the order and amount.")
        outcome = payload.get("status")
        if outcome == "captured":
            if payment["status"] == "paid":
                return "duplicate"
            return _settle_paid(order)
        if outcome == "failed" and payment["status"] == "pending":
            Payment.set_status(order["id"], "failed")
            return "failed"
        return "ignored"
