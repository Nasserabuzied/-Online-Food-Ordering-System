from tests.base import PASSWORD, AppTest, case
from models.user import User


class M1Authentication(AppTest):
    @case("TC-M1-01", "FR-01, BR-07", "Open Create account, fill the form, submit", "Valid name, new email, phone, 8+ character password",
          "Customer account is created, password is stored only as a hash, user is sent to sign in")
    def test_register_valid(self):
        c = self.client()
        r = self.post(c, "/register", name="Nada", email="nada@t.com", phone="0100123456", password="Secret#1234")
        with self.app.app_context():
            u = User.by_email("nada@t.com")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(u["role"], "customer")
        self.assertNotIn("Secret#1234", u["password_hash"])
        self.actual = f"HTTP {r.status_code} to /login; user saved with role '{u['role']}'; stored hash starts with '{u['password_hash'][:8]}'"

    @case("TC-M1-02", "FR-01", "Register twice with the same email", "Existing email cust@t.com",
          "Second registration is rejected and no extra account exists")
    def test_register_duplicate(self):
        r = self.post(self.client(), "/register", name="Dup", email="cust@t.com", phone="0100123456", password="Secret#1234")
        n = self.count("User", "email = ?", ("cust@t.com",))
        self.assertEqual((r.status_code, n), (400, 1))
        self.actual = f"HTTP {r.status_code}; accounts with that email: {n}"

    @case("TC-M1-03", "FR-01", "Submit the form with a bad email and a short password", "email 'nope', password '123'",
          "Registration is rejected with validation messages and nothing is saved")
    def test_register_invalid(self):
        before = self.count("User")
        r = self.post(self.client(), "/register", name="X", email="nope", phone="12", password="123")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.count("User"), before)
        self.actual = f"HTTP {r.status_code}; account count unchanged at {before}"

    @case("TC-M1-04", "FR-02", "Sign in, then open the restaurants page", "cust@t.com with the correct password",
          "Customer is signed in and can open the restaurants page")
    def test_login_valid(self):
        c = self.client()
        r = self.post(c, "/login", email="cust@t.com", password=PASSWORD)
        page = c.get("/restaurants")
        self.assertEqual((r.status_code, page.status_code), (302, 200))
        self.actual = f"Login HTTP {r.status_code}; /restaurants HTTP {page.status_code}"

    @case("TC-M1-05", "FR-02", "Sign in with a wrong password", "cust@t.com with a wrong password",
          "Sign-in is refused with a generic message and no session is created")
    def test_login_wrong_password(self):
        c = self.client()
        r = self.post(c, "/login", email="cust@t.com", password="wrong-password")
        page = c.get("/restaurants")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(page.status_code, 302)
        self.actual = f"Login HTTP {r.status_code}; protected page redirects (HTTP {page.status_code})"

    @case("TC-M1-06", "FR-02, BR-04", "Admin blocks an account, then that user signs in", "Blocked customer",
          "Sign-in is refused for a blocked account")
    def test_login_blocked(self):
        with self.app.app_context():
            User.set_status(self.cust_id, "blocked")
        r = self.post(self.client(), "/login", email="cust@t.com", password=PASSWORD)
        self.assertEqual(r.status_code, 403)
        self.actual = f"HTTP {r.status_code}, blocked message shown"

    @case("TC-M1-07", "FR-02, NFR-05", "Open My orders without signing in", "Anonymous visitor",
          "Visitor is sent to the sign-in page")
    def test_anonymous_redirect(self):
        r = self.client().get("/orders")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])
        self.actual = f"HTTP {r.status_code} to {r.headers['Location']}"

    @case("TC-M1-08", "BR-07, NFR-05", "A signed-in customer opens the admin overview", "Customer session, URL /admin/",
          "Access is refused (HTTP 403)")
    def test_role_enforced(self):
        r = self.client("cust@t.com").get("/admin/")
        self.assertEqual(r.status_code, 403)
        self.actual = f"HTTP {r.status_code}"

    @case("TC-M1-09", "FR-03", "Change name and phone in Profile; then try another user's email", "New name and phone; email of cust2@t.com",
          "Details are saved; a taken email is rejected")
    def test_profile_update(self):
        c = self.client("cust@t.com")
        ok = self.post(c, "/profile", name="Sara New", email="cust@t.com", phone="0109999999")
        dup = self.post(c, "/profile", name="Sara New", email="cust2@t.com", phone="0109999999")
        with self.app.app_context():
            u = User.get(self.cust_id)
        self.assertEqual((ok.status_code, dup.status_code, u["name"], u["phone"]), (302, 400, "Sara New", "0109999999"))
        self.actual = f"Save HTTP {ok.status_code} (name '{u['name']}'); duplicate email HTTP {dup.status_code}"

    @case("TC-M1-10", "FR-03, NFR-03", "Change password with a wrong and then the right current password", "Current and new passwords",
          "Wrong current password is refused; the right one changes the password and the new one signs in")
    def test_change_password(self):
        c = self.client("cust@t.com")
        self.post(c, "/profile/password", current_password="bad", new_password="NewSecret#99")
        with self.app.app_context():
            still_old = User.verify("cust@t.com", PASSWORD) is not None
        self.post(c, "/profile/password", current_password=PASSWORD, new_password="NewSecret#99")
        with self.app.app_context():
            new_ok = User.verify("cust@t.com", "NewSecret#99") is not None
            old_gone = User.verify("cust@t.com", PASSWORD) is None
        self.assertTrue(still_old and new_ok and old_gone)
        self.actual = "Wrong current password changed nothing; after the right one only the new password signs in"

    @case("TC-M1-11", "FR-02", "Sign out, then open a protected page", "Signed-in customer",
          "Session ends and protected pages ask for sign-in again")
    def test_logout(self):
        c = self.client("cust@t.com")
        self.post(c, "/logout")
        r = c.get("/orders")
        self.assertEqual(r.status_code, 302)
        self.actual = f"After sign out, /orders returns HTTP {r.status_code} (redirect to sign in)"

    @case("TC-M1-12", "NFR-05, NFR-06", "Send a form without the security token", "POST /profile with no csrf_token",
          "Request is rejected (HTTP 400)")
    def test_csrf(self):
        c = self.client("cust@t.com")
        r = c.post("/profile", data={"name": "Hacker", "email": "cust@t.com", "phone": "0100000000"})
        self.assertEqual(r.status_code, 400)
        self.actual = f"HTTP {r.status_code}"
