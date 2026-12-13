"""External payment provider, simulated (SRS 3.3, TBD-01).

The real provider and its contract are still to be confirmed in the SRS, so this gateway
models the operations the SRS needs: submit a payment, look up its outcome and request a
refund. Card data never reaches the application (NFR-04); the customer picks a provider
test token instead.
"""
import uuid
from dataclasses import dataclass


@dataclass
class ProviderResult:
    status: str  # captured | failed | pending | refunded
    ref: str


class SimulatedPaymentProvider:
    TOKENS = {
        "tok_approved": "Test card that is approved",
        "tok_declined": "Test card that is declined",
        "tok_pending": "Test card whose result stays pending",
    }

    def __init__(self):
        self._outcomes = {}
        self._refund_fails = set()

    def charge(self, order_id, amount, token):
        ref = "pay_" + uuid.uuid4().hex[:16]
        if token == "tok_approved":
            self._outcomes[ref] = "captured"
        elif token == "tok_declined":
            self._outcomes[ref] = "failed"
        elif token == "tok_pending":
            self._outcomes[ref] = "pending"
        else:
            raise ValueError("Choose one of the provider test cards.")
        return ProviderResult(self._outcomes[ref], ref)

    def lookup(self, ref):
        return ProviderResult(self._outcomes.get(ref, "failed"), ref)

    def settle(self, ref, outcome):
        """Used by tests and the demo to finish a pending payment."""
        self._outcomes[ref] = outcome

    def refund(self, ref):
        if ref in self._refund_fails or self._outcomes.get(ref) != "captured":
            return ProviderResult("failed", "")
        return ProviderResult("refunded", "ref_" + uuid.uuid4().hex[:16])

    def make_refunds_fail(self, ref):
        self._refund_fails.add(ref)

    def allow_refunds(self, ref):
        self._refund_fails.discard(ref)
