import os
import re
import sqlite3
from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from database.db import (
    create_user,
    get_db,
    get_user_by_email,
    get_user_by_id,
    get_user_expense_summary,
    init_db,
    seed_db,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

with app.app_context():
    init_db()
    seed_db()

EMAIL_REGEX = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _validate_registration(
    name: str, email: str, password: str, confirm_password: str
) -> str | None:
    """Validate cleaned registration fields in spec order; return first error or None."""
    if not name:
        return "Please enter your name."
    if not (2 <= len(name) <= 100):
        return "Name must be 2 to 100 characters."
    if not name.isprintable():
        return "Name contains invalid characters."
    if not email:
        return "Please enter your email."
    if len(email) > 254:
        return "Email is too long."
    if not EMAIL_REGEX.fullmatch(email):
        return "Please enter a valid email."
    if not password:
        return "Please enter a password."
    if not (8 <= len(password) <= 128):
        return "Password must be 8 to 128 characters."
    if password.strip() == "":
        return "Password cannot be only spaces."
    if not confirm_password:
        return "Please confirm your password."
    if password != confirm_password:
        return "Passwords do not match."
    return None


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    error = _validate_registration(name, email, password, confirm_password)
    if error:
        return render_template("register.html", error=error, name=name, email=email), 400

    password_hash = generate_password_hash(password)
    try:
        create_user(name, email, password_hash)
    except sqlite3.IntegrityError:
        return (
            render_template(
                "register.html",
                error="An account with this email already exists.",
                name=name,
                email=email,
            ),
            400,
        )

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return (
            render_template(
                "login.html",
                error="Please enter your email and password.",
                email=email,
            ),
            400,
        )

    user = get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password):
        return (
            render_template(
                "login.html",
                error="Invalid email or password.",
                email=email,
            ),
            400,
        )

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    user = get_user_by_id(user_id)
    if not user:
        session.clear()
        return redirect(url_for("login"))

    summary = get_user_expense_summary(user_id)
    expense_count = summary["expense_count"] if summary else 0
    total_spent = summary["total_spent"] if summary else 0.0

    name_parts = (user["name"] or "").split()
    initials = "".join(part[0].upper() for part in name_parts[:2]) or "U"
    member_since = (user["created_at"] or "")[:10] or "—"

    recent_transactions = [
        {"date": "2026-12-21", "description": "Grocery store essentials", "category": "Food", "badge_class": "cat-badge--food", "amount": 32.40},
        {"date": "2026-12-18", "description": "Gift wrapping supplies", "category": "Other", "badge_class": "cat-badge--other", "amount": 15.00},
        {"date": "2026-12-15", "description": "Running socks and water bottle", "category": "Shopping", "badge_class": "cat-badge--shopping", "amount": 64.25},
        {"date": "2026-12-12", "description": "Movie ticket", "category": "Entertainment", "badge_class": "cat-badge--entertainment", "amount": 18.99},
        {"date": "2026-12-06", "description": "Monthly internet bill", "category": "Bills", "badge_class": "cat-badge--bills", "amount": 95.00},
    ]

    category_breakdown = [
        {"name": "Bills", "amount": 95.00, "percent": 31, "bar_class": "cat-fill--bills"},
        {"name": "Shopping", "amount": 64.25, "percent": 21, "bar_class": "cat-fill--shopping"},
        {"name": "Food", "amount": 44.90, "percent": 14, "bar_class": "cat-fill--food"},
        {"name": "Health", "amount": 45.00, "percent": 14, "bar_class": "cat-fill--health"},
        {"name": "Transport", "amount": 28.00, "percent": 9, "bar_class": "cat-fill--transport"},
    ]

    return render_template(
        "profile.html",
        user=user,
        initials=initials,
        member_since=member_since,
        expense_count=expense_count,
        total_spent=total_spent,
        top_category="Bills",
        recent_transactions=recent_transactions,
        category_breakdown=category_breakdown,
    )


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
