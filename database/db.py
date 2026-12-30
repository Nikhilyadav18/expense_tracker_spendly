import datetime
import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "expense_tracker.db")

CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)


def get_db():
    """Return a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create database tables if they do not already exist."""
    conn = get_db()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    date TEXT NOT NULL,
                    description TEXT,
                    created_at TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
                """
            )
    finally:
        conn.close()


def seed_db():
    """Insert demo user and 8 sample expenses if the users table is empty."""
    conn = get_db()
    try:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            return

        password_hash = generate_password_hash("demo123")
        today = datetime.date.today()

        def month_date(day: int) -> str:
            return today.replace(day=day).strftime("%Y-%m-%d")

        sample_expenses = [
            (12.50, "Food", month_date(2), "Morning coffee and bagel"),
            (28.00, "Transport", month_date(4), "Metro card top-up"),
            (95.00, "Bills", month_date(6), "Monthly internet bill"),
            (45.00, "Health", month_date(9), "Pharmacy vitamins"),
            (18.99, "Entertainment", month_date(12), "Movie ticket"),
            (64.25, "Shopping", month_date(15), "Running socks and water bottle"),
            (15.00, "Other", month_date(18), "Gift wrapping supplies"),
            (32.40, "Food", month_date(21), "Grocery store essentials"),
        ]

        with conn:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Demo User", "demo@spendly.com", password_hash),
            )
            user_id = cursor.lastrowid
            conn.executemany(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                [(user_id, amt, cat, dt, desc) for amt, cat, dt, desc in sample_expenses],
            )
    finally:
        conn.close()


def create_user(name: str, email: str, password_hash: str) -> int:
    """Insert a new user record and return its primary key ID.

    Raises sqlite3.IntegrityError if the email already exists.
    """
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, password_hash),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_user_by_email(email: str):
    """Return the user row matching email, or None if not found."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id: int):
    """Return public user fields (id, name, email, created_at) for user_id, or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def get_user_expense_summary(user_id: int):
    """Return expense_count and total_spent for user_id."""
    conn = get_db()
    try:
        return conn.execute(
            """
            SELECT COUNT(*) AS expense_count,
                   COALESCE(SUM(amount), 0.0) AS total_spent
            FROM expenses
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
