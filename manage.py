"""Command line helpers: python manage.py init | create-admin | seed | run"""
import argparse
import sys

from app import create_app
from database import get_db, transaction
from models.restaurant import MenuItem, Restaurant
from models.user import User


def create_admin(app, email, password, name="Administrator", phone="0000000"):
    with app.app_context():
        if User.by_email(email):
            print("An account with that email already exists.")
            return
        User.create(name, email, phone, password, "admin")
        print(f"Administrator {email} created.")


def seed(app):
    """Demo data: one account per role, three restaurants and menus."""
    with app.app_context():
        if User.by_email("admin@example.com"):
            print("Demo data already exists.")
            return
        with transaction():
            User.create("Site Admin", "admin@example.com", "0100000001", "Admin#1234", "admin")
            User.create("Sara Customer", "customer@example.com", "0100000002", "Customer#1234", "customer")
            owner1 = User.create("Omar Kitchen", "kitchen1@example.com", "0100000003", "Kitchen#1234", "restaurant")
            owner2 = User.create("Laila Kitchen", "kitchen2@example.com", "0100000004", "Kitchen#1234", "restaurant")
            drv = User.create("Karim Driver", "driver@example.com", "0100000005", "Driver#1234", "driver")
            User.set_driver_available(drv, True)
            data = [
                (owner1, "Nile Grill", "Egyptian", "Zamalek", [("Koshary bowl", "Rice, lentils, pasta, crispy onions", "45.00"), ("Grilled chicken plate", "Half chicken with rice", "120.00"), ("Mixed grill", "Kofta, kebab and tarb", "180.00")]),
                (owner1, "Pasta Corner", "Italian", "Maadi", [("Penne arrabbiata", "Tomato, garlic, chili", "85.00"), ("Margherita pizza", "Tomato and mozzarella", "95.50")]),
                (owner2, "Green Leaf", "Vegetarian", "Dokki", [("Falafel wrap", "Falafel, tahini, salad", "30.00"), ("Lentil soup", "Served with lemon", "25.00")]),
            ]
            for owner, name, cuisine, area, items in data:
                rid = Restaurant.create(owner, name, cuisine, area)
                for item_name, desc, price in items:
                    from decimal import Decimal
                    MenuItem.create(rid, item_name, desc, Decimal(price))
        print("Demo data created. Sign in with admin@example.com / Admin#1234 (see README for all accounts).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("create-admin"); p.add_argument("email"); p.add_argument("password")
    sub.add_parser("seed")
    sub.add_parser("run")
    args = parser.parse_args()
    application = create_app()
    if args.cmd == "init":
        print("Database ready.")
    elif args.cmd == "create-admin":
        create_admin(application, args.email, args.password)
    elif args.cmd == "seed":
        seed(application)
    elif args.cmd == "run":
        application.run(host="127.0.0.1", port=5000, debug=False)
