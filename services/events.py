"""Design pattern: Observer. Order events notify the subscribers that care about them (FR-09)."""
import logging
from collections import defaultdict

from models.order import Order

log = logging.getLogger("orders")


class OrderEvents:
    _subscribers = defaultdict(list)

    @classmethod
    def subscribe(cls, event, handler):
        if handler not in cls._subscribers[event]:
            cls._subscribers[event].append(handler)

    @classmethod
    def publish(cls, event, **payload):
        for handler in list(cls._subscribers[event]):
            handler(**payload)


def notify_restaurant(order_id):
    """Release the order to the restaurant once; repeated calls change nothing (BR-09)."""
    if Order.mark_notified(order_id):
        log.info("restaurant notified for order %s", order_id)


def audit_status_change(order_id, status):
    log.info("order %s is now %s", order_id, status)


OrderEvents.subscribe("order_released", notify_restaurant)
OrderEvents.subscribe("order_status_changed", audit_status_change)
