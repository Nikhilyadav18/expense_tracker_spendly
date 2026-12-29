# Implementation Plan: Step 1 — Database Setup

## Goal Description
Replace the stub in `database/db.py` with a working SQLite data layer (`get_db()`, `init_db()`, `seed_db()`) and wire database initialization and seeding into `app.py` on startup, as specified in `.agents/specs/01-database-setup,md`.

This establishes the data layer foundation (`users` and `expenses` tables, foreign key enforcement, and idempotent demo seeding) for all subsequent features (authentication, profile, and expense tracking).

---

## User Review Required

> [!IMPORTANT]
> **Database Filename (`expense_tracker.db` vs `spendly.db`)**:
> Section 5A of the spec allows `spendly.db` or `expense_tracker.db` in the project root. Currently, `.gitignore` already ignores `expense_tracker.db` (and does not ignore `spendly.db`).
> **Proposed decision**: Use `expense_tracker.db` in the project root so the generated database file is automatically gitignored without modifying `.gitignore`. Let me know if you prefer `spendly.db` instead.

> [!NOTE]
> **Spec Filename Typo**:
> The spec file in the repository is named `.agents/specs/01-database-setup,md` (with a comma instead of a dot). This plan was generated from that file.

---

## Proposed Changes

### Component 1: Database Layer (`database/db.py`)

#### [MODIFY] [db.py](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/database/db.py)

1. **Constants & Path Resolution**:
   - Resolve `DB_PATH` relative to the project root (`os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`) pointing to `expense_tracker.db`.
   - Define `CATEGORIES` as the fixed list: `("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other")`.

2. **`get_db()`**:
   - Open a connection via `sqlite3.connect(DB_PATH)`.
   - Set `conn.row_factory = sqlite3.Row` for dictionary-like row access.
   - Execute `PRAGMA foreign_keys = ON` on every connection.
   - Return `conn`.

3. **`init_db()`**:
   - Obtain a connection via `get_db()` and ensure it is closed in a `finally` block.
   - Execute `CREATE TABLE IF NOT EXISTS users (...)`:
     - `id INTEGER PRIMARY KEY AUTOINCREMENT`
     - `name TEXT NOT NULL`
     - `email TEXT UNIQUE NOT NULL`
     - `password_hash TEXT NOT NULL`
     - `created_at TEXT DEFAULT (datetime('now'))`
   - Execute `CREATE TABLE IF NOT EXISTS expenses (...)`:
     - `id INTEGER PRIMARY KEY AUTOINCREMENT`
     - `user_id INTEGER NOT NULL`
     - `amount REAL NOT NULL`
     - `category TEXT NOT NULL`
     - `date TEXT NOT NULL`
     - `description TEXT`
     - `created_at TEXT DEFAULT (datetime('now'))`
     - `FOREIGN KEY (user_id) REFERENCES users (id)`
   - Commit the transaction.

4. **`seed_db()`**:
   - Obtain a connection via `get_db()` and ensure it is closed in a `finally` block.
   - Check `SELECT COUNT(*) FROM users`. If `> 0`, return early to prevent duplicate seed data.
   - Hash `"demo123"` using `werkzeug.security.generate_password_hash`.
   - Insert the demo user (`"Demo User"`, `"demo@spendly.com"`, `password_hash`) with a parameterized `INSERT` and capture `cursor.lastrowid` as `user_id`.
   - Build 8 sample expenses for the current month (`YYYY-MM-DD` format using `datetime.date.today()` with safe day offsets `1..min(today.day, 28)` or `1..28` within the current month) covering all 7 fixed categories (`Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`, plus one additional `Food` entry) with `float` amounts.
   - Insert all 8 expenses using parameterized `executemany` and commit.

```python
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
```

---

### Component 2: Application Startup (`app.py`)

#### [MODIFY] [app.py](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/app.py)

- Import `get_db`, `init_db`, `seed_db` from `database.db`.
- Call `init_db()` and `seed_db()` inside `with app.app_context():` right after `app = Flask(__name__)` so the database is initialized and seeded before any routes are used (including when run via `flask run` or `gunicorn`).
- Keep all existing routes and placeholder routes unchanged.

```python
from flask import Flask, render_template
from database.db import get_db, init_db, seed_db

app = Flask(__name__)

with app.app_context():
    init_db()
    seed_db()
```

---

## Verification Plan

### Automated Verification
Run a verification command using the project virtual environment (`./venvv/bin/python`) after applying changes:
1. **Schema & Idempotency**:
   - Call `init_db()` twice and verify `users` and `expenses` tables exist with the expected columns.
   - Call `seed_db()` twice and verify `users` has 1 row (`demo@spendly.com`) and `expenses` has 8 rows covering all 7 categories (`Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`), all with `float` amounts and `YYYY-MM-DD` dates in the current month.
2. **Password Hashing**:
   - Verify `werkzeug.security.check_password_hash(user["password_hash"], "demo123")` returns `True`.
3. **Constraint Enforcement**:
   - Verify inserting a duplicate email raises `sqlite3.IntegrityError`.
   - Verify inserting an expense with a non-existent `user_id` (e.g., `99999`) raises `sqlite3.IntegrityError` (confirming `PRAGMA foreign_keys = ON`).
4. **App Startup & Routes**:
   - Use Flask's `app.test_client()` to verify `GET /` returns HTTP 200 without errors.

### Manual Verification
- Run `./venvv/bin/python app.py` and confirm the server starts cleanly on `http://127.0.0.1:5001` and `expense_tracker.db` is created in the project root.
