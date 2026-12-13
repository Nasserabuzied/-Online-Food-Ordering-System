"""Data layer: SQLite connection, transactions and the seven tables of SRS 6.2."""
import sqlite3
from contextlib import contextmanager
from decimal import Decimal

from flask import current_app, g

sqlite3.register_adapter(Decimal, str)
sqlite3.register_converter("DECIMAL", lambda raw: Decimal(raw.decode()))
sqlite3.register_converter("TIMESTAMP", lambda raw: raw.decode())

SCHEMA = """
CREATE TABLE IF NOT EXISTS User (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer','restaurant','driver','admin')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','blocked')),
    driver_available BOOLEAN NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS Restaurant (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES User(id),
    name VARCHAR(120) NOT NULL,
    cuisine VARCHAR(80) NOT NULL,
    address VARCHAR(255) NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','blocked'))
);
CREATE TABLE IF NOT EXISTS MenuItem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id INTEGER NOT NULL REFERENCES Restaurant(id),
    name VARCHAR(120) NOT NULL,
    description TEXT,
    price DECIMAL(8,2) NOT NULL CHECK (price > 0),
    available BOOLEAN NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS Orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES User(id),
    restaurant_id INTEGER NOT NULL REFERENCES Restaurant(id),
    driver_id INTEGER REFERENCES User(id),
    address VARCHAR(255) NOT NULL,
    status TEXT NOT NULL DEFAULT 'placed'
        CHECK (status IN ('placed','preparing','ready','picked_up','delivered','cancelled','rejected')),
    total DECIMAL(10,2) NOT NULL CHECK (total > 0),
    checkout_ref VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    restaurant_notified_at TIMESTAMP,
    driver_accepted_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS OrderItem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES Orders(id),
    menu_item_id INTEGER NOT NULL REFERENCES MenuItem(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(8,2) NOT NULL CHECK (unit_price > 0)
);
CREATE TABLE IF NOT EXISTS Payment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES Orders(id),
    method TEXT NOT NULL CHECK (method IN ('online','cash')),
    amount DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','paid','failed','refund_pending','refunded','refund_failed')),
    provider_payment_ref VARCHAR(120) UNIQUE,
    provider_refund_ref VARCHAR(120) UNIQUE,
    refunded_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS Rating (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES Orders(id),
    score TINYINT NOT NULL CHECK (score BETWEEN 1 AND 5),
    comment VARCHAR(500)
);
"""


def connect(path):
    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path):
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.close()


@contextmanager
def transaction():
    """Transactional state change (NFR-11). Re-entrant: only the outermost block commits."""
    db = get_db()
    depth = g.get("tx_depth", 0)
    if depth == 0:
        db.execute("BEGIN IMMEDIATE")
    g.tx_depth = depth + 1
    try:
        yield db
    except Exception:
        g.tx_depth -= 1
        if g.tx_depth == 0:
            db.execute("ROLLBACK")
        raise
    else:
        g.tx_depth -= 1
        if g.tx_depth == 0:
            db.execute("COMMIT")
