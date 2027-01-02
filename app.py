import calendar
import datetime
import math
import os
import re
import sqlite3
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from database.db import (
    CATEGORIES,
    create_user,
    get_db,
    get_user_by_email,
    get_user_by_id,
    get_user_expense_summary,
    init_db,
    seed_db,
)
from database.queries import (
    delete_expense as delete_expense_query,
    get_analytics_category_breakdown,
    get_analytics_summary,
    get_expense_by_id,
    get_monthly_spending,
    get_top_expenses,
    get_weekday_spending,
    insert_expense,
    update_expense,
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
        return (
            render_template("register.html", error=error, name=name, email=email),
            400,
        )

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


def _parse_iso_date(value: str | None) -> str | None:
    """Validate YYYY-MM-DD date string; return normalized string or None."""
    if not value:
        return None
    cleaned = value.strip()
    try:
        return datetime.datetime.strptime(cleaned, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        return None


def _subtract_months(ref_date: datetime.date, months: int) -> datetime.date:
    """Return ref_date shifted back by `months` calendar months."""
    total_months = ref_date.year * 12 + (ref_date.month - 1) - months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    day = min(ref_date.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def _compute_date_presets() -> dict[str, dict[str, str]]:
    """Compute preset date ranges relative to today."""
    today = datetime.date.today()
    today_str = today.strftime("%Y-%m-%d")
    return {
        "this_month": {
            "date_from": today.replace(day=1).strftime("%Y-%m-%d"),
            "date_to": today_str,
        },
        "last_3_months": {
            "date_from": _subtract_months(today, 3).strftime("%Y-%m-%d"),
            "date_to": today_str,
        },
        "last_6_months": {
            "date_from": _subtract_months(today, 6).strftime("%Y-%m-%d"),
            "date_to": today_str,
        },
    }


def _resolve_profile_date_filter(args) -> tuple[str | None, str | None]:
    """Parse date_from/date_to query params; fall back to None on missing/invalid."""
    date_from = _parse_iso_date(args.get("date_from"))
    date_to = _parse_iso_date(args.get("date_to"))

    if not date_from or not date_to:
        return None, None

    if date_from > date_to:
        flash("Start date must be before end date.")
        return None, None

    return date_from, date_to


# ------------------------------------------------------------------ #
# Profile Section 1: Transaction History (Subagent 1)                 #
# ------------------------------------------------------------------ #


def _get_profile_transactions(
    user_id: int,
    limit: int = 10,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return recent transactions formatted for the profile view and API."""
    from database.queries import get_recent_transactions

    return [
        {
            **tx,
            "badge_class": f"cat-badge--{(tx['category'] or 'other').lower()}",
        }
        for tx in get_recent_transactions(
            user_id, limit=limit, date_from=date_from, date_to=date_to
        )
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


def _get_profile_summary(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict | None:
    """Build profile summary context for a user from database.queries."""
    from database.queries import (
        get_summary_stats,
        get_user_by_id as _get_query_user_by_id,
    )

    user = _get_query_user_by_id(user_id)
    if user is None:
        return None

    stats = get_summary_stats(user_id, date_from=date_from, date_to=date_to)
    initials = (
        "".join(part[0].upper() for part in (user["name"] or "").split()[:2]) or "U"
    )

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


def _get_profile_categories(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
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
        for item in get_category_breakdown(
            user_id, date_from=date_from, date_to=date_to
        )
    ]


@app.route("/profile/categories")
def profile_categories():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    return {"categories": _get_profile_categories(user_id)}


def _resolve_active_preset(
    date_from: str | None,
    date_to: str | None,
    presets: dict[str, dict[str, str]],
) -> str:
    """Return the matching preset key for (date_from, date_to), 'custom', or 'all_time'."""
    if not (date_from and date_to):
        return "all_time"
    for key, bounds in presets.items():
        if date_from == bounds["date_from"] and date_to == bounds["date_to"]:
            return key
    return "custom"


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    date_from, date_to = _resolve_profile_date_filter(request.args)
    presets = _compute_date_presets()
    active_preset = _resolve_active_preset(date_from, date_to, presets)

    summary = _get_profile_summary(user_id, date_from=date_from, date_to=date_to)
    if not summary:
        session.clear()
        return redirect(url_for("login"))

    recent_transactions = _get_profile_transactions(
        user_id, date_from=date_from, date_to=date_to
    )
    category_breakdown = _get_profile_categories(
        user_id, date_from=date_from, date_to=date_to
    )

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
        date_from=date_from,
        date_to=date_to,
        presets=presets,
        active_preset=active_preset,
    )


@app.route("/analytics")
def analytics():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    date_from, date_to = _resolve_profile_date_filter(request.args)
    presets = _compute_date_presets()
    active_preset = _resolve_active_preset(date_from, date_to, presets)

    summary = get_analytics_summary(user_id, date_from=date_from, date_to=date_to)
    monthly_spending = get_monthly_spending(
        user_id, date_from=date_from, date_to=date_to
    )
    category_breakdown = get_analytics_category_breakdown(
        user_id, date_from=date_from, date_to=date_to
    )
    weekday_spending = get_weekday_spending(
        user_id, date_from=date_from, date_to=date_to
    )
    top_expenses = get_top_expenses(
        user_id, limit=5, date_from=date_from, date_to=date_to
    )
    peak_weekday = next((day for day in weekday_spending if day["is_peak"]), None)

    return render_template(
        "analytics.html",
        summary=summary,
        monthly_spending=monthly_spending,
        category_breakdown=category_breakdown,
        weekday_spending=weekday_spending,
        peak_weekday=peak_weekday,
        top_expenses=top_expenses,
        date_from=date_from,
        date_to=date_to,
        presets=presets,
        active_preset=active_preset,
    )


def _validate_expense_form(
    amount_raw: str,
    category: str,
    date_raw: str,
    description_raw: str,
) -> tuple[dict | None, str | None]:
    """Validate add-expense form inputs; return (cleaned_data, None) or (None, error)."""
    amount_str = amount_raw.strip()
    if not amount_str:
        return None, "Please enter an amount."
    try:
        amount = float(amount_str)
    except ValueError:
        return None, "Please enter a valid number for amount."
    if not math.isfinite(amount):
        return None, "Please enter a valid number for amount."
    rounded_amount = round(amount, 2)
    if rounded_amount <= 0:
        return None, "Amount must be greater than ₹0."

    if category not in CATEGORIES:
        return None, "Please select a valid category."

    parsed_date = _parse_iso_date(date_raw)
    if not parsed_date:
        return None, "Please enter a valid date (YYYY-MM-DD)."

    cleaned_desc = description_raw.strip()
    if len(cleaned_desc) > 200:
        return None, "Description must be 200 characters or fewer."
    description = cleaned_desc or None

    return {
        "amount": rounded_amount,
        "category": category,
        "date": parsed_date,
        "description": description,
    }, None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            date=datetime.date.today().isoformat(),
            amount="",
            category="",
            description="",
            error=None,
        )

    amount_raw = request.form.get("amount", "")
    category = request.form.get("category", "").strip()
    date_raw = request.form.get("date", "")
    description_raw = request.form.get("description", "")

    cleaned, error = _validate_expense_form(
        amount_raw, category, date_raw, description_raw
    )
    if error:
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
            error=error,
        )

    insert_expense(
        user_id=user_id,
        amount=cleaned["amount"],
        category=cleaned["category"],
        date=cleaned["date"],
        description=cleaned["description"],
    )
    flash(f"Added ₹{cleaned['amount']:.2f} ({cleaned['category']}) expense.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            expense_id=id,
            categories=CATEGORIES,
            amount=f"{expense['amount']:.2f}",
            category=expense["category"],
            date=expense["date"],
            description=expense["description"] or "",
            error=None,
        )

    amount_raw = request.form.get("amount", "")
    category = request.form.get("category", "").strip()
    date_raw = request.form.get("date", "")
    description_raw = request.form.get("description", "")

    cleaned, error = _validate_expense_form(
        amount_raw, category, date_raw, description_raw
    )
    if error:
        return render_template(
            "edit_expense.html",
            expense_id=id,
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
            error=error,
        )

    update_expense(
        expense_id=id,
        user_id=user_id,
        amount=cleaned["amount"],
        category=cleaned["category"],
        date=cleaned["date"],
        description=cleaned["description"],
    )
    flash(
        f"Updated ₹{cleaned['amount']:.2f} ({cleaned['category']}) expense.", "success"
    )
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    delete_expense_query(id, user_id)
    flash(
        f"Deleted ₹{expense['amount']:.2f} ({expense['category']}) expense.", "success"
    )
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
