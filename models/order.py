"""Model: Orders, OrderItem, Payment and Rating (M4, M5, M7, M8)."""
from database import get_db

ORDER_SELECT = """SELECT o.*, r.name AS restaurant_name, c.name AS customer_name, d.name AS driver_name,
                         p.method AS pay_method, p.status AS pay_status
                  FROM Orders o
                  JOIN Restaurant r ON r.id = o.restaurant_id
                  JOIN User c ON c.id = o.customer_id
                  LEFT JOIN User d ON d.id = o.driver_id
                  LEFT JOIN Payment p ON p.order_id = o.id"""


class Order:
    @staticmethod
    def get(order_id):
        return get_db().execute(ORDER_SELECT + " WHERE o.id = ?", (order_id,)).fetchone()

    @staticmethod
    def by_checkout_ref(ref):
        return get_db().execute("SELECT * FROM Orders WHERE checkout_ref = ?", (ref,)).fetchone()

    @staticmethod
    def create(customer_id, restaurant_id, address, total, checkout_ref, lines):
        db = get_db()
        order_id = db.execute(
            "INSERT INTO Orders (customer_id, restaurant_id, address, total, checkout_ref) VALUES (?,?,?,?,?)",
            (customer_id, restaurant_id, address, total, checkout_ref),
        ).lastrowid
        for menu_item_id, quantity, unit_price in lines:
            db.execute(
                "INSERT INTO OrderItem (order_id, menu_item_id, quantity, unit_price) VALUES (?,?,?,?)",
                (order_id, menu_item_id, quantity, unit_price),
            )
        return order_id

    @staticmethod
    def items(order_id):
        return get_db().execute(
            """SELECT oi.*, m.name AS item_name FROM OrderItem oi
               JOIN MenuItem m ON m.id = oi.menu_item_id WHERE oi.order_id = ? ORDER BY oi.id""",
            (order_id,),
        ).fetchall()

    @staticmethod
    def for_customer(customer_id):
        return get_db().execute(ORDER_SELECT + " WHERE o.customer_id = ? ORDER BY o.id DESC", (customer_id,)).fetchall()

    @staticmethod
    def for_restaurants(restaurant_ids):
        """Only orders already released to the restaurant (FR-09, BR-06)."""
        if not restaurant_ids:
            return []
        marks = ",".join("?" * len(restaurant_ids))
        return get_db().execute(
            ORDER_SELECT + f" WHERE o.restaurant_id IN ({marks}) AND o.restaurant_notified_at IS NOT NULL ORDER BY o.id DESC",
            tuple(restaurant_ids),
        ).fetchall()

    @staticmethod
    def for_driver(driver_id):
        return get_db().execute(ORDER_SELECT + " WHERE o.driver_id = ? ORDER BY o.id DESC", (driver_id,)).fetchall()

    @staticmethod
    def all():
        return get_db().execute(ORDER_SELECT + " ORDER BY o.id DESC").fetchall()

    @staticmethod
    def set_status(order_id, status):
        get_db().execute("UPDATE Orders SET status = ? WHERE id = ?", (status, order_id))

    @staticmethod
    def mark_notified(order_id):
        """Set the first notification time only; returns True when this call did it (FR-09)."""
        cur = get_db().execute(
            "UPDATE Orders SET restaurant_notified_at = CURRENT_TIMESTAMP WHERE id = ? AND restaurant_notified_at IS NULL",
            (order_id,),
        )
        return cur.rowcount == 1

    @staticmethod
    def ready_unassigned():
        return get_db().execute(
            "SELECT * FROM Orders WHERE status = 'ready' AND driver_id IS NULL ORDER BY id"
        ).fetchall()

    @staticmethod
    def assign_driver(order_id, driver_id):
        get_db().execute("UPDATE Orders SET driver_id = ? WHERE id = ?", (driver_id, order_id))

    @staticmethod
    def mark_driver_accepted(order_id):
        get_db().execute("UPDATE Orders SET driver_accepted_at = CURRENT_TIMESTAMP WHERE id = ?", (order_id,))

    @staticmethod
    def driver_has_active(driver_id):
        return get_db().execute(
            "SELECT COUNT(*) FROM Orders WHERE driver_id = ? AND status IN ('ready','picked_up')", (driver_id,)
        ).fetchone()[0] > 0

    @staticmethod
    def available_drivers():
        return get_db().execute(
            "SELECT * FROM User WHERE role = 'driver' AND status = 'active' AND driver_available = 1 ORDER BY id"
        ).fetchall()


class Payment:
    @staticmethod
    def by_order(order_id):
        return get_db().execute("SELECT * FROM Payment WHERE order_id = ?", (order_id,)).fetchone()

    @staticmethod
    def by_provider_ref(ref):
        return get_db().execute("SELECT * FROM Payment WHERE provider_payment_ref = ?", (ref,)).fetchone()

    @staticmethod
    def save(order_id, method, amount, status, provider_payment_ref=None):
        """One payment record per order; a retry reuses it (SRS 6.3)."""
        db = get_db()
        if Payment.by_order(order_id):
            db.execute(
                "UPDATE Payment SET method = ?, amount = ?, status = ?, provider_payment_ref = ? WHERE order_id = ?",
                (method, amount, status, provider_payment_ref, order_id),
            )
        else:
            db.execute(
                "INSERT INTO Payment (order_id, method, amount, status, provider_payment_ref) VALUES (?,?,?,?,?)",
                (order_id, method, amount, status, provider_payment_ref),
            )

    @staticmethod
    def set_status(order_id, status):
        get_db().execute("UPDATE Payment SET status = ? WHERE order_id = ?", (status, order_id))

    @staticmethod
    def record_refund(order_id, status, refund_ref=None):
        get_db().execute(
            """UPDATE Payment SET status = ?, provider_refund_ref = COALESCE(?, provider_refund_ref),
               refunded_at = CASE WHEN ? = 'refunded' THEN CURRENT_TIMESTAMP ELSE refunded_at END WHERE order_id = ?""",
            (status, refund_ref, status, order_id),
        )


class Rating:
    @staticmethod
    def by_order(order_id):
        return get_db().execute("SELECT * FROM Rating WHERE order_id = ?", (order_id,)).fetchone()

    @staticmethod
    def create(order_id, score, comment):
        get_db().execute("INSERT INTO Rating (order_id, score, comment) VALUES (?,?,?)", (order_id, score, comment or None))

    @staticmethod
    def average_for_restaurant(restaurant_id):
        row = get_db().execute(
            "SELECT AVG(g.score) FROM Rating g JOIN Orders o ON o.id = g.order_id WHERE o.restaurant_id = ?",
            (restaurant_id,),
        ).fetchone()
        return row[0]

    @staticmethod
    def average_for_driver(driver_id):
        row = get_db().execute(
            "SELECT AVG(g.score) FROM Rating g JOIN Orders o ON o.id = g.order_id WHERE o.driver_id = ?", (driver_id,)
        ).fetchone()
        return row[0]
