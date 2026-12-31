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


# ------------------------------------------------------------------ #
# Profile Section 1: Transaction History (Subagent 1)                 #
# ------------------------------------------------------------------ #


def _get_profile_transactions(user_id: int, limit: int = 10) -> list[dict]:
    """Return recent transactions formatted for the profile view and API."""
    from database.queries import get_recent_transactions

    return [
        {
            **tx,
            "badge_class": f"cat-badge--{(tx['category'] or 'other').lower()}",
        }
        for tx in get_recent_transactions(user_id, limit=limit)
    ]


@app.route("/profile/transactions")
def profile_transactions():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    return {"transactions": _get_profile_transactions(user_id)}


# ------------------------------------------------------------------ #
# Profile Section 2: Summary Stats (Subagent 2)                       #
# ------------------------------------------------------------------ #


def _get_profile_summary(user_id: int) -> dict | None:
    """Build profile summary context for a user from database.queries."""
    from database.queries import get_summary_stats, get_user_by_id as _get_query_user_by_id

    user = _get_query_user_by_id(user_id)
    if user is None:
        return None

    stats = get_summary_stats(user_id)
    initials = "".join(part[0].upper() for part in (user["name"] or "").split()[:2]) or "U"

    return {
        "user": user,
        "initials": initials,
        "member_since": user["member_since"],
        "expense_count": stats["transaction_count"],
        "total_spent": stats["total_spent"],
        "top_category": stats["top_category"],
    }


@app.route("/profile/summary")
def profile_summary():
    from flask import jsonify
    from database.queries import get_summary_stats

    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    return jsonify(get_summary_stats(user_id))


# ------------------------------------------------------------------ #
# Profile Section 3: Category Breakdown (Subagent 3)                  #
# ------------------------------------------------------------------ #


def _get_profile_categories(user_id: int) -> list[dict]:
    """Return category breakdown formatted for the profile view and API."""
    from database.queries import get_category_breakdown

    return [
        {
            "name": item["name"],
            "amount": item["amount"],
            "pct": item["pct"],
            "percent": item["pct"],
            "bar_class": f"cat-fill--{item['name'].lower()}",
        }
        for item in get_category_breakdown(user_id)
    ]


@app.route("/profile/categories")
def profile_categories():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    return {"categories": _get_profile_categories(user_id)}


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    summary = _get_profile_summary(user_id)
    if not summary:
        session.clear()
        return redirect(url_for("login"))

    recent_transactions = _get_profile_transactions(user_id)
    category_breakdown = _get_profile_categories(user_id)

    return render_template(
        "profile.html",
        user=summary["user"],
        initials=summary["initials"],
        member_since=summary["member_since"],
        expense_count=summary["expense_count"],
        total_spent=summary["total_spent"],
        top_category=summary["top_category"],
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
