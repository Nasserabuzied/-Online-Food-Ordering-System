"""M1 - Authentication and accounts: register, sign in/out, profile and password (FR-01 to FR-03)."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from controllers.common import home_for, login_required
from models.user import User, validate_password, validate_profile

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email = request.form.get("name", ""), request.form.get("email", "")
        phone, password = request.form.get("phone", ""), request.form.get("password", "")
        errors = validate_profile(name, email, phone) + validate_password(password)
        if not errors and User.by_email(email):
            errors.append("That email is already registered.")
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("auth/register.html", form=request.form), 400
        User.create(name, email, phone, password, "customer")  # public registration creates customers only (BR-07)
        flash("Your account is ready. Sign in to order.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form={})


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.verify(request.form.get("email", ""), request.form.get("password", ""))
        if user is None:
            flash("The email or password is incorrect.", "danger")
            return render_template("auth/login.html", form=request.form), 401
        if user["status"] != "active":
            flash("This account is blocked. Contact an administrator.", "danger")
            return render_template("auth/login.html", form=request.form), 403
        session.clear()
        session["user_id"] = user["id"]
        target = request.args.get("next", "")
        return redirect(target if target.startswith("/") and not target.startswith("//") else home_for(user))
    return render_template("auth/login.html", form={})


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are signed out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required()
def profile():
    if request.method == "POST":
        name, email, phone = (request.form.get(k, "") for k in ("name", "email", "phone"))
        errors = validate_profile(name, email, phone)
        other = User.by_email(email) if not errors else None
        if other and other["id"] != g.user["id"]:
            errors.append("That email is already in use.")
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("auth/profile.html"), 400
        User.update_profile(g.user["id"], name, email, phone)
        flash("Profile saved.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("auth/profile.html")


@bp.route("/profile/password", methods=["POST"])
@login_required()
def change_password():
    current, new = request.form.get("current_password", ""), request.form.get("new_password", "")
    if not User.verify(g.user["email"], current):
        flash("The current password is incorrect.", "danger")
        return redirect(url_for("auth.profile")), 303
    errors = validate_password(new)
    if errors:
        flash(errors[0], "danger")
        return redirect(url_for("auth.profile")), 303
    User.set_password(g.user["id"], new)
    flash("Password changed.", "success")
    return redirect(url_for("auth.profile"))
