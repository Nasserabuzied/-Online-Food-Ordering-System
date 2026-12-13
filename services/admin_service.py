"""M9 - Administration: provisioning, moderation, guarded deletion and statistics (FR-18, FR-19, BR-10)."""
from database import get_db, transaction
from models.restaurant import Restaurant
from models.user import User, validate_password, validate_profile


class AdminError(Exception):
    pass


def provision_account(name, email, phone, password, role):
    if role not in ("restaurant", "driver"):
        raise AdminError("Administrators provision restaurant staff and driver accounts only.")
    errors = validate_profile(name, email, phone) + validate_password(password)
    if errors:
        raise AdminError(" ".join(errors))
    if User.by_email(email):
        raise AdminError("That email is already in use.")
    return User.create(name, email, phone, password, role)


def add_restaurant(owner_id, name, cuisine, address):
    owner = User.get(owner_id)
    if owner is None or owner["role"] != "restaurant":
        raise AdminError("Choose a restaurant staff account as the owner.")
    if not (name or "").strip() or not (cuisine or "").strip() or not (address or "").strip():
        raise AdminError("Enter the restaurant name, cuisine and address.")
    return Restaurant.create(owner_id, name, cuisine, address)


def set_user_status(admin_id, user_id, status):
    if user_id == admin_id:
        raise AdminError("You cannot block your own account.")
    if User.get(user_id) is None:
        raise AdminError("Account not found.")
    User.set_status(user_id, status)


def delete_user(admin_id, user_id):
    if user_id == admin_id:
        raise AdminError("You cannot delete your own account.")
    with transaction():
        if User.has_history(user_id):
            raise AdminError("This account has orders or restaurants on record. Block it instead of deleting it.")
        User.delete(user_id)


def delete_restaurant(restaurant_id):
    with transaction():
        if Restaurant.has_orders(restaurant_id):
            raise AdminError("This restaurant has orders on record. Block it instead of deleting it.")
        Restaurant.delete(restaurant_id)


def statistics():
    db = get_db()
    by_status = {row["status"]: row["n"] for row in db.execute("SELECT status, COUNT(*) AS n FROM Orders GROUP BY status")}
    by_role = {row["role"]: row["n"] for row in db.execute("SELECT role, COUNT(*) AS n FROM User GROUP BY role")}
    revenue = db.execute("SELECT COALESCE(SUM(total), 0) FROM Orders WHERE status = 'delivered'").fetchone()[0]
    rating = db.execute("SELECT AVG(score) FROM Rating").fetchone()[0]
    restaurants = db.execute("SELECT COUNT(*) FROM Restaurant").fetchone()[0]
    return {
        "orders_total": sum(by_status.values()),
        "orders_by_status": by_status,
        "users_by_role": by_role,
        "restaurants": restaurants,
        "delivered_revenue": revenue,
        "average_rating": rating,
    }
