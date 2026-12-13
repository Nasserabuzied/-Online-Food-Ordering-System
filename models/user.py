"""Model: User accounts (M1, M7, M9). Passwords are salted hashes (NFR-03)."""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db

ROLES = ("customer", "restaurant", "driver", "admin")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9]{7,19}$")


def validate_profile(name, email, phone):
    errors = []
    if not name or not name.strip() or len(name) > 100:
        errors.append("Enter a name of up to 100 characters.")
    if not email or len(email) > 150 or not EMAIL_RE.match(email):
        errors.append("Enter a valid email address.")
    if not phone or not PHONE_RE.match(phone.replace(" ", "")):
        errors.append("Enter a phone number with 7 to 20 digits.")
    return errors


def validate_password(password):
    if not password or len(password) < 8:
        return ["Use a password of at least 8 characters."]
    return []


class User:
    @staticmethod
    def get(user_id):
        return get_db().execute("SELECT * FROM User WHERE id = ?", (user_id,)).fetchone()

    @staticmethod
    def by_email(email):
        return get_db().execute("SELECT * FROM User WHERE email = ?", (email.strip().lower(),)).fetchone()

    @staticmethod
    def create(name, email, phone, password, role="customer"):
        if role not in ROLES:
            raise ValueError("Unknown role.")
        cur = get_db().execute(
            "INSERT INTO User (name, email, phone, password_hash, role) VALUES (?,?,?,?,?)",
            (name.strip(), email.strip().lower(), phone.replace(" ", ""), generate_password_hash(password), role),
        )
        return cur.lastrowid

    @staticmethod
    def verify(email, password):
        user = User.by_email(email or "")
        if user and check_password_hash(user["password_hash"], password or ""):
            return user
        return None

    @staticmethod
    def update_profile(user_id, name, email, phone):
        get_db().execute(
            "UPDATE User SET name = ?, email = ?, phone = ? WHERE id = ?",
            (name.strip(), email.strip().lower(), phone.replace(" ", ""), user_id),
        )

    @staticmethod
    def set_password(user_id, password):
        get_db().execute("UPDATE User SET password_hash = ? WHERE id = ?", (generate_password_hash(password), user_id))

    @staticmethod
    def set_status(user_id, status):
        get_db().execute("UPDATE User SET status = ? WHERE id = ?", (status, user_id))

    @staticmethod
    def set_driver_available(user_id, available):
        get_db().execute("UPDATE User SET driver_available = ? WHERE id = ?", (1 if available else 0, user_id))

    @staticmethod
    def list(role=None):
        if role:
            return get_db().execute("SELECT * FROM User WHERE role = ? ORDER BY id", (role,)).fetchall()
        return get_db().execute("SELECT * FROM User ORDER BY id").fetchall()

    @staticmethod
    def has_history(user_id):
        db = get_db()
        orders = db.execute("SELECT COUNT(*) FROM Orders WHERE customer_id = ? OR driver_id = ?", (user_id, user_id)).fetchone()[0]
        owned = db.execute("SELECT COUNT(*) FROM Restaurant WHERE owner_id = ?", (user_id,)).fetchone()[0]
        return orders + owned > 0

    @staticmethod
    def delete(user_id):
        get_db().execute("DELETE FROM User WHERE id = ?", (user_id,))
