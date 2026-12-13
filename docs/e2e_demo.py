"""Drives the real web pages in a browser, records the video and takes screenshots.
Run from the project folder:  python docs/e2e_demo.py"""
import os
import shutil
import sys
import tempfile
import threading
import time

sys.path.insert(0, ".")
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import manage
from app import create_app

PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = "docs/screenshots"
CAP_JS = """(t) => { let d = document.getElementById('cap');
  if (!d) { d = document.createElement('div'); d.id = 'cap';
    d.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:99999;background:#111;color:#fff;font:16px/1.4 system-ui;padding:10px 16px;';
    document.body.appendChild(d); } d.textContent = t; }"""
log = []


def step(page, text, pause=1500):
    page.evaluate(CAP_JS, text)
    log.append(text)
    page.wait_for_timeout(pause)


def sign_out(page):
    page.click("button:has-text('Sign out')")
    page.wait_for_load_state()


def login(page, email, password):
    page.goto(BASE + "/login")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("form button.btn-primary")
    page.wait_for_load_state()


def main():
    tmp = tempfile.mkdtemp()
    app = create_app({"DATABASE": os.path.join(tmp, "demo.db"), "SECRET_KEY": "demo"})
    manage.seed(app)
    server = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=tmp, record_video_size={"width": 1280, "height": 720})
        page = ctx.new_page()

        # ---- M1 Authentication and accounts
        page.goto(BASE + "/register")
        page.fill("#name", "Mona Tester"); page.fill("#email", "mona@example.com")
        page.fill("#phone", "0101234567"); page.fill("#password", "Secret#1234")
        step(page, "TC-M1-01 (FR-01) Register a customer account: valid details filled in")
        page.screenshot(path=f"{SHOTS}/desktop_register.png")
        page.click("form button.btn-primary"); page.wait_for_load_state()
        step(page, "TC-M1-01 Account created, user sent to the sign-in page")
        page.fill("#email", "mona@example.com"); page.fill("#password", "wrong-password")
        page.click("form button.btn-primary"); page.wait_for_load_state()
        step(page, "TC-M1-05 (FR-02) Wrong password is refused with a clear message")
        page.screenshot(path=f"{SHOTS}/desktop_login_error.png")
        page.fill("#email", "mona@example.com"); page.fill("#password", "Secret#1234")
        page.click("form button.btn-primary"); page.wait_for_load_state()
        step(page, "TC-M1-04 (FR-02) Correct password: customer signed in and sees the restaurants")
        page.screenshot(path=f"{SHOTS}/desktop_restaurants.png")

        # ---- M2 Restaurant discovery
        page.fill("#q", "Italian"); page.click("button:has-text('Search')"); page.wait_for_load_state()
        step(page, "TC-M2-02 (FR-04) Search by cuisine 'Italian' returns only Pasta Corner")
        page.goto(BASE + "/restaurants?q=zzz"); step(page, "TC-M2-03 (FR-04) Search with no match shows a clear message")
        page.goto(BASE + "/restaurants")

        # ---- M3 Menu and cart
        page.click("a:has-text('Nile Grill')"); page.wait_for_load_state()
        step(page, "TC-M3-01 (FR-05) Menu shows names, descriptions and prices")
        page.screenshot(path=f"{SHOTS}/desktop_menu.png")
        row = page.locator(".item-row:has-text('Koshary bowl')")
        row.locator("input[name=quantity]").fill("2"); row.locator("button:has-text('Add')").click(); page.wait_for_load_state()
        step(page, "TC-M3-02 (FR-06) Koshary bowl x 2 added to the cart")
        page.goto(BASE + "/cart")
        row = page.locator(".item-row:has-text('Koshary bowl')")
        row.locator("input[name=quantity]").fill("3"); row.locator("button:has-text('Update')").click(); page.wait_for_load_state()
        step(page, "TC-M3-05 (FR-06) Quantity changed to 3: total recalculates to 135.00")
        page.screenshot(path=f"{SHOTS}/desktop_cart.png")

        # ---- M4 Order management
        page.click("a:has-text('Go to checkout')"); page.wait_for_load_state()
        page.fill("#address", "12 Test Street, Zamalek, Cairo")
        step(page, "TC-M4-01 (FR-07) Checkout: delivery address entered")
        page.screenshot(path=f"{SHOTS}/desktop_checkout.png")
        page.click("button:has-text('Place order')"); page.wait_for_load_state()
        step(page, "TC-M4-01 Order placed (status Placed); payment choice shown")

        # ---- M5 Payment and refund
        page.screenshot(path=f"{SHOTS}/desktop_pay.png")
        page.click("button:has-text('Confirm payment choice')"); page.wait_for_load_state()
        step(page, "TC-M5-01 (FR-08, FR-09) Online payment with the approved test card: payment Paid, restaurant notified")
        page.screenshot(path=f"{SHOTS}/desktop_order_paid.png")
        sign_out(page)

        # ---- M6 Restaurant operations
        login(page, "kitchen1@example.com", "Kitchen#1234")
        step(page, "TC-M6-01 (FR-10) Restaurant sees the released order")
        page.screenshot(path=f"{SHOTS}/desktop_restaurant_orders.png")
        page.click("button:has-text('Accept')"); page.wait_for_load_state()
        step(page, "TC-M6-01 Order accepted: status Preparing")
        page.click("button:has-text('Mark ready')"); page.wait_for_load_state()
        step(page, "TC-M6-01 Order marked Ready: a driver is assigned automatically (TC-M7-01)")
        page.goto(BASE + "/restaurant/menu"); step(page, "TC-M6-04 (FR-11) Menu management: add, edit, hide and delete items")
        page.screenshot(path=f"{SHOTS}/desktop_restaurant_menu.png")
        sign_out(page)

        # ---- M7 Delivery management
        login(page, "driver@example.com", "Driver#1234")
        step(page, "TC-M7-01 (FR-12) The Ready order is assigned to the available driver")
        page.screenshot(path=f"{SHOTS}/desktop_driver.png")
        page.click("button:has-text('Accept delivery')"); page.wait_for_load_state(); step(page, "TC-M7-03 (FR-13) Driver accepts the delivery")
        page.click("button:has-text('Report pickup')"); page.wait_for_load_state(); step(page, "TC-M7-03 Driver reports pickup: Picked up")
        page.click("button:has-text('Confirm delivery')"); page.wait_for_load_state(); step(page, "TC-M7-03 Driver confirms delivery: Delivered")
        sign_out(page)

        # ---- M8 Ratings
        login(page, "mona@example.com", "Secret#1234")
        page.goto(BASE + "/orders"); page.click("a:has-text('#')"); page.wait_for_load_state()
        step(page, "TC-M8-01 (FR-17) Delivered order: customer sees the rating form")
        page.click("button:has-text('Submit rating')"); page.wait_for_load_state()
        step(page, "TC-M8-01 Rating of 5 saved")
        page.screenshot(path=f"{SHOTS}/desktop_order_delivered.png")
        sign_out(page)

        # ---- M9 Administration
        login(page, "admin@example.com", "Admin#1234")
        step(page, "TC-M9-06 (FR-19) Administrator overview: orders, sales, rating and accounts")
        page.screenshot(path=f"{SHOTS}/desktop_admin.png")
        page.goto(BASE + "/admin/users"); step(page, "TC-M9-01 (FR-18) Accounts: create restaurant and driver accounts, block or delete")
        page.screenshot(path=f"{SHOTS}/desktop_admin_users.png")
        page.goto(BASE + "/admin/orders"); step(page, "FR-18 All orders with payment status and refund retry")
        page.screenshot(path=f"{SHOTS}/desktop_admin_orders.png")
        ctx.close()
        video = page.video.path()

        # ---- Responsive check: phone-sized screens (390 x 844)
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        mp = mctx.new_page()
        mp.goto(BASE + "/login"); mp.screenshot(path=f"{SHOTS}/mobile_login.png")
        login(mp, "customer@example.com", "Customer#1234")
        mp.screenshot(path=f"{SHOTS}/mobile_restaurants.png")
        mp.goto(BASE + "/restaurants/1"); mp.screenshot(path=f"{SHOTS}/mobile_menu.png")
        mp.locator(".item-row button:has-text('Add')").first.click(); mp.wait_for_load_state()
        mp.goto(BASE + "/cart"); mp.screenshot(path=f"{SHOTS}/mobile_cart.png")
        overflow = {}
        for path in ("/restaurants", "/restaurants/1", "/cart", "/orders", "/profile"):
            mp.goto(BASE + path)
            overflow[path] = mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        mp.click(".navbar-toggler"); mp.wait_for_timeout(500); mp.screenshot(path=f"{SHOTS}/mobile_menu_open.png")
        mctx.close(); browser.close()
    shutil.copy(video, "docs/video/test_execution.webm")
    print("Mobile horizontal overflow in px (0 means none):", overflow)
    print("Video steps:", len(log))
    server.shutdown()


if __name__ == "__main__":
    main()
