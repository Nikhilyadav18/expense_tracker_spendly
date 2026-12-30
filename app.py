import re
import sqlite3
from flask import Flask, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash
from database.db import create_user, get_db, init_db, seed_db

app = Flask(__name__)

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


@app.route("/login")
def login():
    return render_template("login.html")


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
    return "Logout — coming in Step 3"


@app.route("/profile")
def profile():
    return "Profile page — coming in Step 4"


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
