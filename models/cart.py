"""Model: Cart. Temporary, kept in the session; one restaurant at a time (FR-06, BR-08)."""
from decimal import Decimal

from models.restaurant import MenuItem


class CartError(ValueError):
    pass


class Cart:
    def __init__(self, session):
        self.session = session
        self.data = session.setdefault("cart", {"restaurant_id": None, "items": {}})

    @property
    def restaurant_id(self):
        return self.data["restaurant_id"]

    @property
    def is_empty(self):
        return not self.data["items"]

    def _save(self):
        self.session["cart"] = self.data
        self.session.modified = True

    def clear(self):
        self.data = {"restaurant_id": None, "items": {}}
        self._save()

    def add(self, item, quantity, max_quantity):
        if not item["available"]:
            raise CartError("This item is unavailable.")
        self._check_quantity(quantity, max_quantity)
        if self.restaurant_id not in (None, item["restaurant_id"]) and not self.is_empty:
            raise CartError("Your cart holds items from another restaurant.")
        self.data["restaurant_id"] = item["restaurant_id"]
        key = str(item["id"])
        total = self.data["items"].get(key, 0) + quantity
        self._check_quantity(total, max_quantity)
        self.data["items"][key] = total
        self._save()

    def set_quantity(self, item_id, quantity, max_quantity):
        key = str(item_id)
        if key not in self.data["items"]:
            raise CartError("That item is not in your cart.")
        if quantity == 0:
            return self.remove(item_id)
        self._check_quantity(quantity, max_quantity)
        self.data["items"][key] = quantity
        self._save()

    def remove(self, item_id):
        self.data["items"].pop(str(item_id), None)
        if not self.data["items"]:
            self.data["restaurant_id"] = None
        self._save()

    @staticmethod
    def _check_quantity(quantity, max_quantity):
        if not isinstance(quantity, int) or quantity < 1 or quantity > max_quantity:
            raise CartError(f"Choose a quantity from 1 to {max_quantity}.")

    def lines(self):
        """Current lines with live prices and a recalculated total."""
        result = []
        for key, quantity in self.data["items"].items():
            item = MenuItem.get(int(key))
            if item is None:
                continue
            result.append({"item": item, "quantity": quantity, "line_total": item["price"] * quantity})
        return result

    def total(self):
        return sum((line["line_total"] for line in self.lines()), Decimal("0.00"))
