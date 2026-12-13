"""M2 - Restaurant discovery: listing and search by name, cuisine or area (FR-04)."""
from flask import Blueprint, redirect, render_template, request, url_for

from controllers.common import login_required
from models.restaurant import Restaurant

bp = Blueprint("discovery", __name__)


@bp.route("/")
def index():
    return redirect(url_for("discovery.restaurants"))


@bp.route("/restaurants")
@login_required("customer")
def restaurants():
    term = request.args.get("q", "")
    return render_template("discovery/restaurants.html", restaurants=Restaurant.search(term), term=term)
