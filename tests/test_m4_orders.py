from decimal import Decimal

from models.restaurant import MenuItem
from tests.base import AppTest, case


class M4Orders(AppTest):
    @case("TC-M4-01", "FR-07", "Add items, open checkout, enter an address, place the order", "Koshary x 2, address '12 Test Street, Cairo'",
          "A Placed order is created with total 90.00 and the cart is emptied")
    def test_place_order(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        o = self.order(order_id)
        self.assertEqual((o["status"], o["total"]), ("placed", Decimal("90")))
        self.assertEqual(self.cart(c)["items"], {})
        self.assertEqual(self.count("OrderItem", "order_id = ?", (order_id,)), 1)
        self.actual = f"Order #{order_id} status '{o['status']}', total {o['total']}, 1 order line, cart empty"

    @case("TC-M4-02", "FR-07", "Place an order with a missing address", "Empty address",
          "Order is refused and no order is created")
    def test_missing_address(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c, address="")
        self.assertIsNone(order_id)
        self.assertEqual(self.count("Orders"), 0)
        self.actual = "No order created; cart kept so the customer can fix the address"

    @case("TC-M4-03", "FR-07, NFR-07", "Submit the same checkout twice", "Same checkout token sent two times",
          "Only one order exists")
    def test_double_submit(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=1)
        c.get("/checkout")
        with c.session_transaction() as s:
            ref = s["checkout_ref"]
        self.post(c, "/checkout", checkout_ref=ref, address="12 Test Street, Cairo")
        self.post(c, "/checkout", checkout_ref=ref, address="12 Test Street, Cairo")
        self.assertEqual(self.count("Orders"), 1)
        self.actual = "Orders in database after two submissions: 1"

    @case("TC-M4-04", "FR-07, BR-08", "An item becomes unavailable before checkout is submitted", "Koshary set unavailable after adding",
          "Order is refused with a clear message")
    def test_item_unavailable_at_checkout(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=1)
        with self.app.app_context():
            MenuItem.set_available(self.koshary, False)
        c.get("/checkout")
        with c.session_transaction() as s:
            ref = s["checkout_ref"]
        r = self.post(c, "/checkout", checkout_ref=ref, address="12 Test Street, Cairo", follow=True)
        self.assertEqual(self.count("Orders"), 0)
        self.assertIn("unavailable", r.get_data(as_text=True))
        self.actual = "No order created; page says the item is unavailable"

    @case("TC-M4-05", "FR-14", "Customer 2 opens customer 1's order", "Order id of another customer",
          "Order is not shown (HTTP 404) and each customer sees only their own history")
    def test_history_and_privacy(self):
        c1, c2 = self.client("cust@t.com"), self.client("cust2@t.com")
        order_id = self.make_order(c1)
        mine = c1.get("/orders").get_data(as_text=True)
        other = c2.get(f"/orders/{order_id}")
        theirs = c2.get("/orders").get_data(as_text=True)
        self.assertEqual(other.status_code, 404)
        self.assertIn(f"#{order_id}", mine)
        self.assertNotIn(f"#{order_id}", theirs)
        self.actual = f"Owner sees #{order_id}; other customer gets HTTP {other.status_code} and an empty list"

    @case("TC-M4-06", "FR-15, BR-02", "Cancel an order that is still Placed", "Placed order",
          "Order becomes Cancelled")
    def test_cancel_placed(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/cancel")
        self.assertEqual(self.order(order_id)["status"], "cancelled")
        self.actual = "Order status is 'cancelled'"

    @case("TC-M4-07", "FR-15, BR-02", "Cancel an order after the restaurant accepted it", "Preparing order",
          "Cancellation is refused and the order stays Preparing")
    def test_cancel_preparing_refused(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c, method="cash", token=None)
        self.post(self.client("kitchen@t.com"), f"/restaurant/orders/{order_id}/accept")
        self.post(c, f"/orders/{order_id}/cancel")
        self.assertEqual(self.order(order_id)["status"], "preparing")
        self.actual = "Status remains 'preparing'"

    @case("TC-M4-08", "FR-07", "Change a menu price after an order is placed", "Koshary price changed from 45.00 to 60.00",
          "The existing order keeps its confirmed price and total")
    def test_price_snapshot(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        with self.app.app_context():
            MenuItem.update(self.koshary, "Koshary bowl", "Rice", Decimal("60.00"))
        self.assertEqual(self.order(order_id)["total"], Decimal("90"))
        self.actual = "Order total is still 90 after the menu price change"
