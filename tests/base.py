"""Shared test fixtures. Every test carries SRS traceability metadata used for the test-case table."""
import os
import re
import tempfile
import unittest
from decimal import Decimal

from app import create_app
from database import get_db
from models.order import Order, Payment
from models.restaurant import MenuItem, Restaurant
from models.user import User

PASSWORD = "Pass#12345"
ADDRESS = "12 Test Street, Cairo"


def case(case_id, req, steps, inputs, expected):
    def decorate(fn):
        fn.meta = {"id": case_id, "req": req, "steps": steps, "input": inputs, "expected": expected}
        return fn
    return decorate


class AppTest(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = create_app({"DATABASE": self.path, "TESTING": True, "SECRET_KEY": "test"})
        self.provider = self.app.extensions["payment_provider"]
        self.actual = ""
        with self.app.app_context():
            self.admin_id = User.create("Admin", "admin@t.com", "0100000001", PASSWORD, "admin")
            self.cust_id = User.create("Sara", "cust@t.com", "0100000002", PASSWORD, "customer")
            self.cust2_id = User.create("Ali", "cust2@t.com", "0100000003", PASSWORD, "customer")
            self.kitchen_id = User.create("Omar", "kitchen@t.com", "0100000004", PASSWORD, "restaurant")
            self.kitchen2_id = User.create("Laila", "kitchen2@t.com", "0100000005", PASSWORD, "restaurant")
            self.driver_id = User.create("Karim", "driver@t.com", "0100000006", PASSWORD, "driver")
            self.driver2_id = User.create("Hana", "driver2@t.com", "0100000007", PASSWORD, "driver")
            self.r1 = Restaurant.create(self.kitchen_id, "Nile Grill", "Egyptian", "Zamalek")
            self.r2 = Restaurant.create(self.kitchen2_id, "Pasta Corner", "Italian", "Maadi")
            self.koshary = MenuItem.create(self.r1, "Koshary bowl", "Rice and lentils", Decimal("45.00"))
            self.chicken = MenuItem.create(self.r1, "Grilled chicken", "Half chicken", Decimal("120.00"))
            self.soldout = MenuItem.create(self.r1, "Sold out dish", "None left", Decimal("30.00"))
            MenuItem.set_available(self.soldout, False)
            self.penne = MenuItem.create(self.r2, "Penne arrabbiata", "Tomato and chili", Decimal("85.00"))

    def tearDown(self):
        os.unlink(self.path)

    # ---- helpers -------------------------------------------------------------------------------
    def client(self, email=None):
        c = self.app.test_client()
        with c.session_transaction() as s:
            s["_csrf"] = "tok"
        if email:
            r = c.post("/login", data={"email": email, "password": PASSWORD, "csrf_token": "tok"})
            assert r.status_code == 302, f"login failed for {email}: {r.status_code}"
        return c

    def post(self, c, url, follow=False, **data):
        with c.session_transaction() as s:
            s["_csrf"] = "tok"
        data["csrf_token"] = "tok"
        return c.post(url, data=data, follow_redirects=follow)

    def cart(self, c):
        with c.session_transaction() as s:
            return s.get("cart", {"restaurant_id": None, "items": {}})

    def make_order(self, c, items=None, address=ADDRESS):
        for item_id, qty in (items or [(self.koshary, 2)]):
            self.post(c, "/cart/add", item_id=item_id, quantity=qty)
        c.get("/checkout")
        with c.session_transaction() as s:
            ref = s["checkout_ref"]
        r = self.post(c, "/checkout", checkout_ref=ref, address=address)
        match = re.search(r"/orders/(\d+)/pay", r.headers.get("Location", ""))
        return int(match.group(1)) if match else None

    def paid_order(self, c, token="tok_approved", method="online", items=None):
        order_id = self.make_order(c, items)
        self.post(c, f"/orders/{order_id}/pay", method=method, token=token)
        return order_id

    def order(self, order_id):
        with self.app.app_context():
            return dict(Order.get(order_id))

    def payment(self, order_id):
        with self.app.app_context():
            row = Payment.by_order(order_id)
            return dict(row) if row else None

    def count(self, table, where="1=1", params=()):
        with self.app.app_context():
            return get_db().execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", params).fetchone()[0]

    def make_ready(self, order_id):
        k = self.client("kitchen@t.com")
        self.post(k, f"/restaurant/orders/{order_id}/accept")
        self.post(k, f"/restaurant/orders/{order_id}/ready")

    def set_driver_available(self, email="driver@t.com", available=True):
        d = self.client(email)
        self.post(d, "/driver/availability", available="yes" if available else "no")
        return d
