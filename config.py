"""Application configuration (SRS 2.6, 3.3, TBD-02)."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    DATABASE = os.environ.get("DATABASE", os.path.join(BASE_DIR, "instance", "food.db"))
    CURRENCY = os.environ.get("CURRENCY", "EGP")
    # TBD-02 in the SRS: maximum order quantity is not fixed yet; 20 per line is the working value.
    MAX_LINE_QUANTITY = 20
    # Shared secret that the payment provider sends with its notifications (SRS 3.4).
    PROVIDER_CALLBACK_SECRET = os.environ.get("PROVIDER_CALLBACK_SECRET", "provider-test-secret")
    TESTING = False
