import json

from tests.base import AppTest, case

SECRET = {"X-Provider-Secret": "provider-test-secret"}


class M5Payment(AppTest):
    def notify(self, c, payload, headers=SECRET):
        return c.post("/payments/provider-notification", data=json.dumps(payload),
                      content_type="application/json", headers=headers)

    def kitchen_ids(self):
        page = self.client("kitchen@t.com").get("/restaurant/orders").get_data(as_text=True)
        return page

    @case("TC-M5-01", "FR-08, FR-09", "Choose online payment with the approved test card", "Method online, token tok_approved",
          "Payment is Paid, order stays Placed and the restaurant can now see it")
    def test_online_approved(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c)
        p = self.payment(order_id)
        self.assertEqual((p["status"], p["method"]), ("paid", "online"))
        self.assertIn(f"Order #{order_id}", self.kitchen_ids())
        self.actual = f"Payment '{p['status']}' with provider reference {p['provider_payment_ref']}; order visible to restaurant"

    @case("TC-M5-02", "FR-09, BR-06", "Place an order and do not pay; the restaurant opens its orders", "Unpaid order",
          "The restaurant does not see the order yet")
    def test_not_released_before_payment(self):
        order_id = self.make_order(self.client("cust@t.com"))
        self.assertNotIn(f"Order #{order_id}", self.kitchen_ids())
        self.actual = "Order is not listed for the restaurant"

    @case("TC-M5-03", "FR-08, FR-09", "Choose cash on delivery", "Method cash",
          "Cash payment is recorded as pending and the restaurant is notified")
    def test_cash(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c, method="cash", token=None)
        p = self.payment(order_id)
        self.assertEqual((p["method"], p["status"]), ("cash", "pending"))
        self.assertIn(f"Order #{order_id}", self.kitchen_ids())
        self.actual = "Payment recorded as cash / pending; order visible to restaurant"

    @case("TC-M5-04", "FR-08, BR-05", "Pay with the declined card, then retry with the approved card", "tok_declined then tok_approved",
          "First attempt fails and the restaurant is not notified; the retry succeeds")
    def test_failed_then_retry(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_declined")
        failed = self.payment(order_id)["status"]
        hidden = f"Order #{order_id}" not in self.kitchen_ids()
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_approved")
        self.assertEqual((failed, hidden, self.payment(order_id)["status"]), ("failed", True, "paid"))
        self.actual = "Declined attempt: status 'failed', restaurant did not see the order; retry: status 'paid'"

    @case("TC-M5-05", "FR-08, NFR-07", "Pay with the pending card, retry at once, settle the payment, retry again", "tok_pending",
          "New attempt is blocked while pending; after the provider confirms, the earlier payment is accepted")
    def test_pending_flow(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_pending")
        ref = self.payment(order_id)["provider_payment_ref"]
        blocked = self.post(c, f"/orders/{order_id}/pay", follow=True, method="online", token="tok_approved")
        self.assertIn("still pending", blocked.get_data(as_text=True))
        self.provider.settle(ref, "captured")
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_approved")
        p = self.payment(order_id)
        self.assertEqual((p["status"], p["provider_payment_ref"]), ("paid", ref))
        self.actual = "Second attempt blocked with 'still pending'; after settlement the original payment became paid (no second charge)"

    @case("TC-M5-06", "FR-09, BR-09, NFR-07", "Provider confirms a pending payment, then sends the same notification again", "Two identical notifications",
          "Payment becomes Paid once; the repeat is reported as duplicate")
    def test_notification_idempotent(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_pending")
        p = self.payment(order_id)
        body = {"provider_payment_ref": p["provider_payment_ref"], "order_id": order_id, "amount": "90.00", "status": "captured"}
        first = self.notify(c, body).get_json()["result"]
        second = self.notify(c, body).get_json()["result"]
        self.assertEqual((first, second, self.payment(order_id)["status"]), ("released", "duplicate", "paid"))
        self.actual = f"First notification: '{first}'; repeat: '{second}'; payment status 'paid'"

    @case("TC-M5-07", "NFR-04, NFR-06", "Send provider notifications with a wrong secret and with a wrong amount", "Bad secret; amount 1.00",
          "Both are rejected (HTTP 400) and the payment is unchanged")
    def test_notification_security(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_pending")
        ref = self.payment(order_id)["provider_payment_ref"]
        bad_secret = self.notify(c, {"provider_payment_ref": ref, "order_id": order_id, "amount": "90.00", "status": "captured"},
                                 headers={"X-Provider-Secret": "nope"})
        bad_amount = self.notify(c, {"provider_payment_ref": ref, "order_id": order_id, "amount": "1.00", "status": "captured"})
        self.assertEqual((bad_secret.status_code, bad_amount.status_code, self.payment(order_id)["status"]), (400, 400, "pending"))
        self.actual = "Wrong secret HTTP 400; wrong amount HTTP 400; payment still 'pending'"

    @case("TC-M5-08", "FR-16, BR-05", "Cancel an order that was paid online", "Paid online order",
          "Order is Cancelled and the payment shows Refunded with a refund reference")
    def test_cancel_refund(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c)
        self.post(c, f"/orders/{order_id}/cancel")
        p = self.payment(order_id)
        self.assertEqual((self.order(order_id)["status"], p["status"]), ("cancelled", "refunded"))
        self.assertTrue(p["provider_refund_ref"])
        self.actual = f"Order 'cancelled'; payment 'refunded' (reference {p['provider_refund_ref']})"

    @case("TC-M5-09", "FR-16", "Cancel when the provider cannot refund, then the admin retries after the provider recovers", "Refund failure then retry",
          "Payment shows Refund failed; the admin retry moves it to Refunded")
    def test_refund_failure_retry(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c)
        self.provider.make_refunds_fail(self.payment(order_id)["provider_payment_ref"])
        self.post(c, f"/orders/{order_id}/cancel")
        failed = self.payment(order_id)["status"]
        self.provider.allow_refunds(self.payment(order_id)["provider_payment_ref"])
        self.post(self.client("admin@t.com"), f"/admin/orders/{order_id}/retry-refund")
        self.assertEqual((failed, self.payment(order_id)["status"]), ("refund_failed", "refunded"))
        self.actual = "Status 'refund_failed' first; after the admin retry 'refunded'"

    @case("TC-M5-10", "FR-16, BR-09", "Provider captures money after the order was cancelled", "Late notification",
          "The closed order is not reopened and the money is refunded")
    def test_late_capture(self):
        c = self.client("cust@t.com")
        order_id = self.make_order(c)
        self.post(c, f"/orders/{order_id}/pay", method="online", token="tok_pending")
        ref = self.payment(order_id)["provider_payment_ref"]
        self.post(c, f"/orders/{order_id}/cancel")
        self.provider.settle(ref, "captured")
        r = self.notify(c, {"provider_payment_ref": ref, "order_id": order_id, "amount": "90.00", "status": "captured"})
        self.assertEqual((self.order(order_id)["status"], self.payment(order_id)["status"]), ("cancelled", "refunded"))
        self.actual = f"Notification result '{r.get_json()['result']}'; order stays 'cancelled'; payment 'refunded'"

    @case("TC-M5-11", "FR-08", "Customer 2 tries to pay customer 1's order", "Another customer's order id",
          "Access is refused (HTTP 404)")
    def test_pay_other_customer(self):
        order_id = self.make_order(self.client("cust@t.com"))
        r = self.client("cust2@t.com").get(f"/orders/{order_id}/pay")
        self.assertEqual(r.status_code, 404)
        self.actual = f"HTTP {r.status_code}"

    @case("TC-M5-12", "FR-16, BR-05", "Restaurant rejects an order that was paid online", "Reject action",
          "Order is Rejected and the payment is refunded")
    def test_reject_refund(self):
        c = self.client("cust@t.com")
        order_id = self.paid_order(c)
        self.post(self.client("kitchen@t.com"), f"/restaurant/orders/{order_id}/reject")
        self.assertEqual((self.order(order_id)["status"], self.payment(order_id)["status"]), ("rejected", "refunded"))
        self.actual = "Order 'rejected'; payment 'refunded'"
