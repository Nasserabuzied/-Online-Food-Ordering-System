"""Shared controller helpers: session user, role checks and flash helpers (NFR-05)."""
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for

from models.user import User

HOME_BY_ROLE = {
    "customer": "discovery.restaurants",
    "restaurant": "restaurant_ops.orders",
    "driver": "delivery.deliveries",
    "admin": "admin.dashboard",
}


def load_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id:
        user = User.get(user_id)
        if user is None or user["status"] != "active":  # a blocked user loses access at once (BR-04)
            session.clear()
        else:
            g.user = user


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def home_for(user):
    return url_for(HOME_BY_ROLE[user["role"]])
