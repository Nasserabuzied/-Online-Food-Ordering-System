"""Model: Restaurant and MenuItem (M2, M3, M6)."""
from database import get_db


class Restaurant:
    @staticmethod
    def get(restaurant_id):
        return get_db().execute("SELECT * FROM Restaurant WHERE id = ?", (restaurant_id,)).fetchone()

    @staticmethod
    def search(term=""):
        """Active restaurants whose name, cuisine or area matches the term (FR-04)."""
        like = f"%{term.strip()}%"
        return get_db().execute(
            """SELECT r.*, (SELECT ROUND(AVG(g.score), 1) FROM Rating g JOIN Orders o ON o.id = g.order_id
                            WHERE o.restaurant_id = r.id) AS avg_rating
               FROM Restaurant r
               WHERE r.status = 'active'
                 AND (r.name LIKE ? OR r.cuisine LIKE ? OR r.address LIKE ?)
               ORDER BY r.name""",
            (like, like, like),
        ).fetchall()

    @staticmethod
    def by_owner(owner_id):
        return get_db().execute("SELECT * FROM Restaurant WHERE owner_id = ? ORDER BY id", (owner_id,)).fetchall()

    @staticmethod
    def list_all():
        return get_db().execute(
            "SELECT r.*, u.name AS owner_name FROM Restaurant r JOIN User u ON u.id = r.owner_id ORDER BY r.id"
        ).fetchall()

    @staticmethod
    def create(owner_id, name, cuisine, address):
        return get_db().execute(
            "INSERT INTO Restaurant (owner_id, name, cuisine, address) VALUES (?,?,?,?)",
            (owner_id, name.strip(), cuisine.strip(), address.strip()),
        ).lastrowid

    @staticmethod
    def set_status(restaurant_id, status):
        get_db().execute("UPDATE Restaurant SET status = ? WHERE id = ?", (status, restaurant_id))

    @staticmethod
    def has_orders(restaurant_id):
        return get_db().execute("SELECT COUNT(*) FROM Orders WHERE restaurant_id = ?", (restaurant_id,)).fetchone()[0] > 0

    @staticmethod
    def delete(restaurant_id):
        db = get_db()
        db.execute("DELETE FROM MenuItem WHERE restaurant_id = ?", (restaurant_id,))
        db.execute("DELETE FROM Restaurant WHERE id = ?", (restaurant_id,))


class MenuItem:
    @staticmethod
    def get(item_id):
        return get_db().execute("SELECT * FROM MenuItem WHERE id = ?", (item_id,)).fetchone()

    @staticmethod
    def for_restaurant(restaurant_id):
        return get_db().execute("SELECT * FROM MenuItem WHERE restaurant_id = ? ORDER BY id", (restaurant_id,)).fetchall()

    @staticmethod
    def create(restaurant_id, name, description, price):
        return get_db().execute(
            "INSERT INTO MenuItem (restaurant_id, name, description, price) VALUES (?,?,?,?)",
            (restaurant_id, name.strip(), (description or "").strip(), price),
        ).lastrowid

    @staticmethod
    def update(item_id, name, description, price):
        get_db().execute(
            "UPDATE MenuItem SET name = ?, description = ?, price = ? WHERE id = ?",
            (name.strip(), (description or "").strip(), price, item_id),
        )

    @staticmethod
    def set_available(item_id, available):
        get_db().execute("UPDATE MenuItem SET available = ? WHERE id = ?", (1 if available else 0, item_id))

    @staticmethod
    def is_referenced(item_id):
        return get_db().execute("SELECT COUNT(*) FROM OrderItem WHERE menu_item_id = ?", (item_id,)).fetchone()[0] > 0

    @staticmethod
    def delete(item_id):
        get_db().execute("DELETE FROM MenuItem WHERE id = ?", (item_id,))
