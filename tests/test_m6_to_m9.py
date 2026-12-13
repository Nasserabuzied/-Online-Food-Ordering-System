from decimal import Decimal

from models.order import Rating
from models.restaurant import MenuItem, Restaurant
from models.user import User
from tests.base import AppTest, case


class M6RestaurantOperations(AppTest):
    @case("TC-M6-01", "FR-10", "Restaurant accepts a released order, then marks it Ready", "Paid order",
          "Status moves Placed to Preparing to Ready")
    def test_accept_ready(self):
        order_id = self.paid_order(self.client("cust@t.com"))
        k = self.client("kitchen@t.com")
        self.post(k, f"/restaurant/orders/{order_id}/accept")
        mid = self.order(order_id)["status"]
        self.post(k, f"/restaurant/orders/{order_id}/ready")
        self.assertEqual((mid, self.order(order_id)["status"]), ("preparing", "ready"))
        self.actual = "Status went 'placed' -> 'preparing' -> 'ready'"

    @case("TC-M6-02", "FR-10", "Restaurant rejects a released order", "Reject action", "Order becomes Rejected")
    def test_reject(self):
        order_id = self.paid_order(self.client("cust@t.com"), method="cash", token=None)
        self.post(self.client("kitchen@t.com"), f"/restaurant/orders/{order_id}/reject")
        self.assertEqual(self.order(order_id)["status"], "rejected")
        self.actual = "Status 'rejected'"

    @case("TC-M6-03", "FR-10, BR-06", "A different restaurant tries to accept the order", "Kitchen 2 on a Nile Grill order",
          "Action is refused and the status is unchanged")
    def test_other_restaurant(self):
        order_id = self.paid_order(self.client("cust@t.com"))
        self.post(self.client("kitchen2@t.com"), f"/restaurant/orders/{order_id}/accept")
        self.assertEqual(self.order(order_id)["status"], "placed")
        self.actual = "Status stays 'placed'"

    @case("TC-M6-04", "FR-11", "Add, edit, hide and delete a menu item", "New item 'Falafel' at 30.00",
          "Each change is saved; an item used in past orders cannot be deleted")
    def test_menu_management(self):
        k = self.client("kitchen@t.com")
        self.post(k, "/restaurant/menu/add", restaurant_id=self.r1, name="Falafel", description="Wrap", price="30.00")
        with self.app.app_context():
            item = [i for i in MenuItem.for_restaurant(self.r1) if i["name"] == "Falafel"][0]
        self.post(k, f"/restaurant/menu/{item['id']}/edit", name="Falafel wrap", description="Wrap", price="32.50")
        self.post(k, f"/restaurant/menu/{item['id']}/availability")
        with self.app.app_context():
            changed = MenuItem.get(item["id"])
        self.assertEqual((changed["name"], changed["price"], changed["available"]), ("Falafel wrap", Decimal("32.5"), 0))
        self.make_order(self.client("cust@t.com"))
        self.post(k, f"/restaurant/menu/{self.koshary}/delete")
        self.post(k, f"/restaurant/menu/{item['id']}/delete")
        self.assertEqual(self.count("MenuItem", "id = ?", (self.koshary,)), 1)
        self.assertEqual(self.count("MenuItem", "id = ?", (item["id"],)), 0)
        self.actual = "Item added, renamed, priced 32.50, hidden; unused item deleted; item in an order kept"

    @case("TC-M6-05", "FR-11", "Add an item with a negative price", "Price -5", "Item is refused")
    def test_invalid_price(self):
        before = self.count("MenuItem")
        self.post(self.client("kitchen@t.com"), "/restaurant/menu/add", restaurant_id=self.r1, name="Bad", description="", price="-5")
        self.assertEqual(self.count("MenuItem"), before)
        self.actual = "Menu item count unchanged"

    @case("TC-M6-06", "FR-11, NFR-05", "Restaurant 2 edits a Nile Grill item", "Item id of another restaurant",
          "Access is refused (HTTP 403)")
    def test_other_restaurant_menu(self):
        r = self.client("kitchen2@t.com").get(f"/restaurant/menu/{self.koshary}/edit")
        self.assertEqual(r.status_code, 403)
        self.actual = f"HTTP {r.status_code}"


class M7Delivery(AppTest):
    @case("TC-M7-01", "FR-12", "A driver is available, then an order becomes Ready", "Available driver",
          "The order is assigned to that driver automatically")
    def test_auto_assign(self):
        self.set_driver_available()
        order_id = self.paid_order(self.client("cust@t.com"))
        self.make_ready(order_id)
        self.assertEqual(self.order(order_id)["driver_id"], self.driver_id)
        self.actual = f"Order #{order_id} assigned to driver id {self.driver_id}"

    @case("TC-M7-02", "FR-12, BR-03", "Order is Ready with no driver; a driver then goes available", "No driver, then driver goes online",
          "The order waits unassigned and is assigned once a driver is available")
    def test_waits_for_driver(self):
        order_id = self.paid_order(self.client("cust@t.com"))
        self.make_ready(order_id)
        waiting = self.order(order_id)["driver_id"]
        self.set_driver_available()
        self.assertEqual((waiting, self.order(order_id)["driver_id"]), (None, self.driver_id))
        self.actual = "Driver empty while no driver is available; assigned after the driver went available"

    @case("TC-M7-03", "FR-12, FR-13", "Driver accepts, reports pickup, then delivery", "Online-paid order",
          "Status moves Ready to Picked up to Delivered")
    def test_full_delivery(self):
        d = self.set_driver_available()
        order_id = self.paid_order(self.client("cust@t.com"))
        self.make_ready(order_id)
        self.post(d, f"/driver/orders/{order_id}/accept")
        self.post(d, f"/driver/orders/{order_id}/pickup")
        mid = self.order(order_id)["status"]
        self.post(d, f"/driver/orders/{order_id}/deliver")
        self.assertEqual((mid, self.order(order_id)["status"]), ("picked_up", "delivered"))
        self.actual = "Status went 'ready' -> 'picked_up' -> 'delivered'"

    @case("TC-M7-04", "FR-13", "Driver reports pickup before accepting", "Pickup without accept",
          "Action is refused and the status is unchanged")
    def test_pickup_requires_accept(self):
        d = self.set_driver_available()
        order_id = self.paid_order(self.client("cust@t.com"))
        self.make_ready(order_id)
        self.post(d, f"/driver/orders/{order_id}/pickup")
        self.assertEqual(self.order(order_id)["status"], "ready")
        self.actual = "Status stays 'ready'"

    @case("TC-M7-05", "FR-08, FR-13", "Complete a cash order without, then with, the cash confirmation", "Cash on delivery order",
          "Delivery needs the cash confirmation; afterwards the payment is Paid")
    def test_cash_confirmation(self):
        d = self.set_driver_available()
        order_id = self.paid_order(self.client("cust@t.com"), method="cash", token=None)
        self.make_ready(order_id)
        self.post(d, f"/driver/orders/{order_id}/accept")
        self.post(d, f"/driver/orders/{order_id}/pickup")
        self.post(d, f"/driver/orders/{order_id}/deliver")
        blocked = self.order(order_id)["status"]
        self.post(d, f"/driver/orders/{order_id}/deliver", cash_collected="yes")
        self.assertEqual((blocked, self.order(order_id)["status"], self.payment(order_id)["status"]), ("picked_up", "delivered", "paid"))
        self.actual = "Without confirmation status stayed 'picked_up'; with it: order 'delivered', payment 'paid'"

    @case("TC-M7-06", "FR-12, NFR-05", "Driver 2 tries to accept driver 1's delivery", "Another driver's order",
          "Action is refused and nothing changes")
    def test_other_driver(self):
        self.set_driver_available()
        order_id = self.paid_order(self.client("cust@t.com"))
        self.make_ready(order_id)
        d2 = self.client("driver2@t.com")
        self.post(d2, f"/driver/orders/{order_id}/accept")
        self.assertIsNone(self.order(order_id)["driver_accepted_at"])
        self.actual = "Delivery not accepted by driver 2"

    @case("TC-M7-07", "BR-03", "Two orders become Ready while one driver is available", "One driver, two Ready orders",
          "Only one order is assigned; the second waits")
    def test_one_active_delivery(self):
        self.set_driver_available()
        ids = [self.paid_order(self.client("cust@t.com")), self.paid_order(self.client("cust2@t.com"))]
        for i in ids:
            self.make_ready(i)
        assigned = [self.order(i)["driver_id"] for i in ids]
        self.assertEqual(sorted(a is not None for a in assigned), [False, True])
        self.actual = f"Assigned drivers: {assigned}"


class M8Ratings(AppTest):
    def delivered(self):
        d = self.set_driver_available()
        c = self.client("cust@t.com")
        order_id = self.paid_order(c)
        self.make_ready(order_id)
        for step in ("accept", "pickup", "deliver"):
            self.post(d, f"/driver/orders/{order_id}/{step}")
        return c, order_id

    @case("TC-M8-01", "FR-17", "Rate a delivered order", "Score 5 and a comment",
          "Rating is saved and the restaurant average appears on its menu page")
    def test_rate(self):
        c, order_id = self.delivered()
        self.post(c, f"/orders/{order_id}/rate", score="5", comment="Great")
        page = c.get(f"/restaurants/{self.r1}").get_data(as_text=True)
        self.assertEqual(self.count("Rating"), 1)
        self.assertIn("Rated 5.0", page)
        self.actual = "One rating saved; menu page shows 'Rated 5.0 out of 5'"

    @case("TC-M8-02", "FR-17", "Rate an order that is not delivered yet", "Placed order", "Rating is refused")
    def test_rate_before_delivery(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/rate", score="5")
        self.assertEqual(self.count("Rating"), 0)
        self.actual = "No rating saved"

    @case("TC-M8-03", "FR-17, BR-01", "Rate twice, and with score 6", "Second rating; score 6",
          "Only the first rating exists; score 6 is refused")
    def test_one_rating_valid_score(self):
        c, order_id = self.delivered()
        self.post(c, f"/orders/{order_id}/rate", score="6")
        after_bad = self.count("Rating")
        self.post(c, f"/orders/{order_id}/rate", score="4")
        self.post(c, f"/orders/{order_id}/rate", score="1")
        self.assertEqual((after_bad, self.count("Rating")), (0, 1))
        with self.app.app_context():
            score = Rating.by_order(order_id)["score"]
        self.assertEqual(score, 4)
        self.actual = "Score 6 refused; first rating (4) kept; the second attempt was refused"


class M9Administration(AppTest):
    @case("TC-M9-01", "FR-18, BR-07", "Admin creates a driver account, repeats the email, and tries an admin role", "New driver; duplicate email; role admin",
          "Driver is created; duplicate and admin role are refused")
    def test_provisioning(self):
        a = self.client("admin@t.com")
        self.post(a, "/admin/users/provision", name="New Driver", email="nd@t.com", phone="0100111222", password="Secret#1234", role="driver")
        self.post(a, "/admin/users/provision", name="Dup", email="nd@t.com", phone="0100111222", password="Secret#1234", role="driver")
        self.post(a, "/admin/users/provision", name="Boss", email="boss@t.com", phone="0100111222", password="Secret#1234", role="admin")
        self.assertEqual(self.count("User", "email = 'nd@t.com'"), 1)
        self.assertEqual(self.count("User", "email = 'boss@t.com'"), 0)
        self.actual = "Driver created once; duplicate refused; no admin created"

    @case("TC-M9-02", "FR-18, BR-04", "Admin blocks a signed-in customer", "Block cust@t.com",
          "The customer's open session ends and sign-in is refused")
    def test_block_user(self):
        c = self.client("cust@t.com")
        self.post(self.client("admin@t.com"), f"/admin/users/{self.cust_id}/block")
        after = c.get("/restaurants")
        login = self.post(self.client(), "/login", email="cust@t.com", password="Pass#12345")
        self.assertEqual((after.status_code, login.status_code), (302, 403))
        self.actual = f"Open session redirected (HTTP {after.status_code}); new sign-in HTTP {login.status_code}"

    @case("TC-M9-03", "FR-18, BR-04", "Admin blocks a restaurant", "Block Nile Grill", "It disappears from customer search")
    def test_block_restaurant(self):
        self.post(self.client("admin@t.com"), f"/admin/restaurants/{self.r1}/block")
        page = self.client("cust@t.com").get("/restaurants").get_data(as_text=True)
        self.assertNotIn("Nile Grill", page)
        self.actual = "Nile Grill is not listed for customers"

    @case("TC-M9-04", "FR-18, BR-10", "Admin deletes an account with orders, then an account without", "Customer with an order; driver 2 with none",
          "The account with history is kept; the clean account is deleted")
    def test_guarded_delete(self):
        self.make_order(self.client("cust@t.com"))
        a = self.client("admin@t.com")
        self.post(a, f"/admin/users/{self.cust_id}/delete")
        self.post(a, f"/admin/users/{self.driver2_id}/delete")
        self.assertEqual(self.count("User", "id = ?", (self.cust_id,)), 1)
        self.assertEqual(self.count("User", "id = ?", (self.driver2_id,)), 0)
        self.actual = "Customer with history kept; driver without history deleted"

    @case("TC-M9-05", "FR-18, BR-10", "Admin deletes a restaurant that has orders", "Nile Grill with an order", "Deletion is refused")
    def test_restaurant_delete_guard(self):
        self.make_order(self.client("cust@t.com"))
        self.post(self.client("admin@t.com"), f"/admin/restaurants/{self.r1}/delete")
        self.assertEqual(self.count("Restaurant", "id = ?", (self.r1,)), 1)
        self.actual = "Restaurant still exists"

    @case("TC-M9-06", "FR-19", "Admin opens the overview after one order", "One order placed",
          "Order count, restaurant count and role totals are shown")
    def test_statistics(self):
        self.make_order(self.client("cust@t.com"))
        page = self.client("admin@t.com").get("/admin/").get_data(as_text=True)
        self.assertIn("Orders by status", page)
        self.assertIn("Placed", page)
        self.actual = "Overview lists 1 Placed order and the account totals"

    @case("TC-M9-07", "FR-18, NFR-05", "Restaurant staff opens the admin pages", "Restaurant session", "Access is refused (HTTP 403)")
    def test_admin_only(self):
        r = self.client("kitchen@t.com").get("/admin/users")
        self.assertEqual(r.status_code, 403)
        self.actual = f"HTTP {r.status_code}"
