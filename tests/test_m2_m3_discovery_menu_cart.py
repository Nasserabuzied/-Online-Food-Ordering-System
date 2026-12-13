from models.restaurant import Restaurant
from tests.base import AppTest, case


class M2Discovery(AppTest):
    @case("TC-M2-01", "FR-04, BR-04", "Open Restaurants after one restaurant is blocked", "Customer session",
          "Active restaurants are listed and blocked ones are hidden")
    def test_list_hides_blocked(self):
        with self.app.app_context():
            Restaurant.set_status(self.r2, "blocked")
        page = self.client("cust@t.com").get("/restaurants").get_data(as_text=True)
        self.assertIn("Nile Grill", page)
        self.assertNotIn("Pasta Corner", page)
        self.actual = "Nile Grill shown; blocked Pasta Corner not shown"

    @case("TC-M2-02", "FR-04", "Search by name, cuisine and area", "'nile', 'Italian', 'Maadi'",
          "Each search returns the matching restaurant only")
    def test_search_fields(self):
        c = self.client("cust@t.com")
        by_name = c.get("/restaurants?q=nile").get_data(as_text=True)
        by_cuisine = c.get("/restaurants?q=Italian").get_data(as_text=True)
        by_area = c.get("/restaurants?q=Maadi").get_data(as_text=True)
        self.assertTrue("Nile Grill" in by_name and "Pasta Corner" not in by_name)
        self.assertTrue("Pasta Corner" in by_cuisine and "Nile Grill" not in by_cuisine)
        self.assertTrue("Pasta Corner" in by_area and "Nile Grill" not in by_area)
        self.actual = "Name, cuisine and area searches each returned only the matching restaurant"

    @case("TC-M2-03", "FR-04", "Search for something that does not exist", "'zzz'",
          "A clear no-match message is shown")
    def test_no_match(self):
        page = self.client("cust@t.com").get("/restaurants?q=zzz").get_data(as_text=True)
        self.assertIn("No restaurants match", page)
        self.actual = "Page shows 'No restaurants match \"zzz\"'"

    @case("TC-M2-04", "FR-04, NFR-06", "Search with SQL characters", "' OR '1'='1",
          "The text is treated as plain text: no error and no extra results")
    def test_sql_injection_safe(self):
        r = self.client("cust@t.com").get("/restaurants?q=%27%20OR%20%271%27%3D%271")
        page = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("Nile Grill", page)
        self.actual = f"HTTP {r.status_code}; no restaurants returned for the injection text"


class M3MenuCart(AppTest):
    @case("TC-M3-01", "FR-05", "Open a restaurant menu", "Restaurant 'Nile Grill'",
          "Items show name and price; unavailable items are marked and cannot be added")
    def test_menu_display(self):
        page = self.client("cust@t.com").get(f"/restaurants/{self.r1}").get_data(as_text=True)
        self.assertIn("Koshary bowl", page)
        self.assertIn("45.00", page)
        self.assertIn("Unavailable", page)
        self.actual = "Menu lists Koshary bowl at 45.00; Sold out dish is marked Unavailable"

    @case("TC-M3-02", "FR-06", "Add an item with quantity 2 and open the cart", "Koshary bowl x 2",
          "Cart shows quantity 2 and total 90.00")
    def test_add_to_cart(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=2)
        page = c.get("/cart").get_data(as_text=True)
        self.assertEqual(self.cart(c)["items"][str(self.koshary)], 2)
        self.assertIn("90.00", page)
        self.actual = "Cart holds Koshary bowl x 2; page total 90.00"

    @case("TC-M3-03", "FR-05, FR-06", "Add an unavailable item", "Sold out dish",
          "The item is refused and the cart stays empty")
    def test_unavailable_rejected(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.soldout, quantity=1)
        self.assertEqual(self.cart(c)["items"], {})
        self.actual = "Cart is still empty after adding the unavailable item"

    @case("TC-M3-04", "FR-06", "Add quantity 0 and quantity 21 (limit is 20)", "0 and 21",
          "Both are refused and the cart is unchanged")
    def test_quantity_limits(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=0)
        self.post(c, "/cart/add", item_id=self.koshary, quantity=21)
        self.assertEqual(self.cart(c)["items"], {})
        self.actual = "Cart is empty after both invalid quantities"

    @case("TC-M3-05", "FR-06", "Change a quantity, then remove the item", "Koshary x 2 changed to 3, then removed",
          "Total recalculates to 135.00, then the cart is empty")
    def test_update_and_remove(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=2)
        self.post(c, "/cart/update", item_id=self.koshary, quantity=3)
        total = c.get("/cart").get_data(as_text=True)
        self.assertIn("135.00", total)
        self.post(c, "/cart/remove", item_id=self.koshary)
        self.assertEqual(self.cart(c)["items"], {})
        self.actual = "After update the page total was 135.00; after remove the cart is empty"

    @case("TC-M3-06", "FR-06, BR-08", "Add an item from a second restaurant, first without then with confirmation", "Penne after Koshary",
          "System asks before clearing; after confirming the cart holds only the new restaurant's item")
    def test_switch_restaurant(self):
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.koshary, quantity=1)
        ask = self.post(c, "/cart/add", item_id=self.penne, quantity=1)
        self.assertIn("Start a new cart?", ask.get_data(as_text=True))
        self.assertEqual(list(self.cart(c)["items"]), [str(self.koshary)])
        self.post(c, "/cart/add", item_id=self.penne, quantity=1, confirm_switch="yes")
        self.assertEqual(list(self.cart(c)["items"]), [str(self.penne)])
        self.actual = "Confirmation page shown first; after confirming only Penne arrabbiata is in the cart"

    @case("TC-M3-07", "FR-06, BR-04", "Add an item from a blocked restaurant", "Penne from blocked Pasta Corner",
          "The item is refused")
    def test_blocked_restaurant(self):
        with self.app.app_context():
            Restaurant.set_status(self.r2, "blocked")
        c = self.client("cust@t.com")
        self.post(c, "/cart/add", item_id=self.penne, quantity=1)
        self.assertEqual(self.cart(c)["items"], {})
        self.actual = "Cart is empty; restaurant is not taking orders"
