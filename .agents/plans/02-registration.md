# Implementation Plan: Step 02 — Registration

## Goal Description
Implement full user registration for Spendly on `GET /register` and `POST /register` in accordance with `.agents/specs/02-registration.md`.

Currently, `GET /register` in `app.py` only renders the static `templates/register.html` template and does not accept `POST` requests or persist users. Note that `GET /login` (`def login():` in `app.py`) already exists and renders `templates/login.html`, so `redirect(url_for("login"))` will resolve cleanly. This plan wires up:
1. A dedicated `create_user(name, email, password_hash)` data-access helper in `database/db.py`.
2. Authoritative server-side input cleaning, ordered validation, Werkzeug password hashing, and `sqlite3.IntegrityError` duplicate-email handling in `app.py`.
3. Form action/method alignment and error-state value preservation (`name`, `email`, never `password`) in `templates/register.html`.

---

## User Review Required

> [!NOTE]
> **Test Suite Location**:
> The spec lists `Files to create: None`. By default, automated verification can run via `venvv/bin/python` using an isolated temporary SQLite database and `app.test_client()` without adding new files to the repository. If you prefer a permanent `tests/test_registration.py` file, confirm when approving and I will include it.

> [!IMPORTANT]
> **Client-side HTML attributes vs. Server-side authority**:
> `templates/register.html` currently has `required` and `type="email"` on its inputs. Keeping them provides basic browser UX while `app.py` enforces every rule server-side regardless of what a client sends (verified directly via `test_client` / `curl`).

---

## Architecture & Request Flow

```mermaid
sequenceDiagram
    actor User
    participant Browser as Client / curl
    participant App as Flask (app.py)
    participant DB as SQLite (database/db.py)

    User->>Browser: Open /register
    Browser->>App: GET /register
    App-->>Browser: 200 OK (register.html)

    User->>Browser: Submit name, email, password
    Browser->>App: POST /register
    App->>App: Clean inputs (strip name, strip+lower email, raw password)
    App->>App: _validate_registration(name, email, password)
    alt Validation fails
        App-->>Browser: 400 Bad Request (register.html + error, name, email; password empty)
    else Validation passes
        App->>App: generate_password_hash(password)
        App->>DB: create_user(name, email, password_hash)
        alt Duplicate email (sqlite3.IntegrityError)
            DB-->>App: IntegrityError
            App-->>Browser: 400 Bad Request (register.html + duplicate error, name, email)
        else Insert succeeds
            DB-->>App: new user id
            App-->>Browser: 302 Redirect -> /login
        end
    end
```

---

## Proposed Changes

### Component 1: Database Layer (`database/db.py`)

#### [MODIFY] `database/db.py`

Add `create_user(name, email, password_hash)` at the end of `database/db.py` so all SQL stays in the database module:

```diff
             conn.executemany(
                 """
                 INSERT INTO expenses (user_id, amount, category, date, description)
                 VALUES (?, ?, ?, ?, ?)
                 """,
                 [(user_id, amt, cat, dt, desc) for amt, cat, dt, desc in sample_expenses],
             )
     finally:
         conn.close()
+
+
+def create_user(name: str, email: str, password_hash: str) -> int:
+    """Insert a new user record and return its primary key ID.
+
+    Raises sqlite3.IntegrityError if the email already exists.
+    """
+    conn = get_db()
+    try:
+        with conn:
+            cursor = conn.execute(
+                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
+                (name, email, password_hash),
+            )
+            return cursor.lastrowid
+    finally:
+        conn.close()
```

**Design & Safety Notes**:
- Uses `get_db()` which sets `sqlite3.Row` and `PRAGMA foreign_keys = ON`.
- Uses `with conn:` for transaction commit/rollback and `finally: conn.close()` to guarantee connection closure even on `IntegrityError`.
- Parameterised `?` placeholders only; no string interpolation or ORM.
- Does not pre-query `SELECT` before `INSERT` as the sole check; relies on the `UNIQUE` constraint on `users.email` so concurrent requests cannot race past validation.

---

### Component 2: Registration Route & Server-Side Validation (`app.py`)

#### [MODIFY] `app.py`

1. **Input Cleaning**:
   - `name = request.form.get("name", "").strip()`
   - `email = request.form.get("email", "").strip().lower()`
   - `password = request.form.get("password", "")` (preserved verbatim — never stripped or mutated)

2. **Ordered Validation Rules (`_validate_registration`)**:

   | Order | Field | Condition | Error Message Returned |
   |---|---|---|---|
   | 1 | `name` | `not name` | `Please enter your name.` |
   | 2 | `name` | `not (2 <= len(name) <= 100)` | `Name must be 2 to 100 characters.` |
   | 3 | `name` | `not name.isprintable()` | `Name contains invalid characters.` |
   | 4 | `email` | `not email` | `Please enter your email.` |
   | 5 | `email` | `len(email) > 254` | `Email is too long.` |
   | 6 | `email` | `not EMAIL_REGEX.fullmatch(email)` | `Please enter a valid email.` |
   | 7 | `password` | `not password` | `Please enter a password.` |
   | 8 | `password` | `not (8 <= len(password) <= 128)` | `Password must be 8 to 128 characters.` |
   | 9 | `password` | `password.strip() == ""` | `Password cannot be only spaces.` |

   Where `EMAIL_REGEX = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")`.

3. **Exact Diff for `app.py`**:

```diff
-from flask import Flask, render_template
-from database.db import get_db, init_db, seed_db
+import re
+import sqlite3
+from flask import Flask, redirect, render_template, request, url_for
+from werkzeug.security import generate_password_hash
+from database.db import create_user, get_db, init_db, seed_db
 
 app = Flask(__name__)
 
 with app.app_context():
     init_db()
     seed_db()
 
+EMAIL_REGEX = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
+
+
+def _validate_registration(name: str, email: str, password: str) -> str | None:
+    """Validate cleaned registration fields in spec order; return first error or None."""
+    if not name:
+        return "Please enter your name."
+    if not (2 <= len(name) <= 100):
+        return "Name must be 2 to 100 characters."
+    if not name.isprintable():
+        return "Name contains invalid characters."
+    if not email:
+        return "Please enter your email."
+    if len(email) > 254:
+        return "Email is too long."
+    if not EMAIL_REGEX.fullmatch(email):
+        return "Please enter a valid email."
+    if not password:
+        return "Please enter a password."
+    if not (8 <= len(password) <= 128):
+        return "Password must be 8 to 128 characters."
+    if password.strip() == "":
+        return "Password cannot be only spaces."
+    return None
+
 
 # ------------------------------------------------------------------ #
 # Routes                                                              #
 # ------------------------------------------------------------------ #
 
 @app.route("/")
 def landing():
     return render_template("landing.html")
 
 
-@app.route("/register")
+@app.route("/register", methods=["GET", "POST"])
 def register():
-    return render_template("register.html")
+    if request.method == "GET":
+        return render_template("register.html")
+
+    name = request.form.get("name", "").strip()
+    email = request.form.get("email", "").strip().lower()
+    password = request.form.get("password", "")
+
+    error = _validate_registration(name, email, password)
+    if error:
+        return render_template("register.html", error=error, name=name, email=email), 400
+
+    password_hash = generate_password_hash(password)
+    try:
+        create_user(name, email, password_hash)
+    except sqlite3.IntegrityError:
+        return (
+            render_template(
+                "register.html",
+                error="An account with this email already exists.",
+                name=name,
+                email=email,
+            ),
+            400,
+        )
+
+    return redirect(url_for("login"))
```

**Design & Security Notes**:
- Password hashing (`generate_password_hash`) runs **only** after all validation passes.
- Passwords are never logged, printed, or passed back into `render_template`.
- Missing form keys (e.g., `POST /register` with empty body) safely default to `""` via `request.form.get(..., "")`, returning `400` instead of `KeyError` / `400 BadRequestKeyError`.

---

### Component 3: Registration Template (`templates/register.html`)

#### [MODIFY] `templates/register.html`

Align form attributes and preserve `name` and `email` values on error:

```diff
-            <form method="POST" action="/register">
+            <form method="post" action="{{ url_for('register') }}">
                 <div class="form-group">
                     <label for="name">Full name</label>
                     <input type="text" id="name" name="name"
                            class="form-input" placeholder="Nitish Kumar"
+                           value="{{ name or '' }}"
                            required autofocus>
                 </div>
                 <div class="form-group">
                     <label for="email">Email address</label>
                     <input type="email" id="email" name="email"
                            class="form-input" placeholder="nitish@example.com"
+                           value="{{ email or '' }}"
                            required>
                 </div>
                 <div class="form-group">
                     <label for="password">Password</label>
                     <input type="password" id="password" name="password"
                            class="form-input" placeholder="Min. 8 characters"
                            required>
                 </div>
```

**Design & Styling Notes**:
- Extends `base.html` (unchanged).
- Error banner `{% if error %}<div class="auth-error">{{ error }}</div>{% endif %}` is already present and styled via CSS variables in `static/css/style.css`.
- `#password` intentionally omits `value="..."` so the password field is always empty after an error.

---

## Execution Order
1. Add `create_user` to `database/db.py`.
2. Add `_validate_registration`, `EMAIL_REGEX`, imports, and `GET`/`POST` logic to `register()` in `app.py` (confirming `@app.route("/login")` already exists for `url_for("login")`).
3. Update form attributes and value preservation in `templates/register.html`.
4. Run automated verification against an isolated temporary SQLite database (setting `database.db.DB_PATH` before importing `app`) and verify all Definition of Done items.

---

## Verification Plan

### Automated Verification
Run an automated test script via `venvv/bin/python` using Flask's `app.test_client()`. Because `app.py` calls `init_db()` and `seed_db()` at import time, tests **must** set `database.db.DB_PATH` to a temporary database file inside `tempfile.TemporaryDirectory` **before** importing `app` so `expense_tracker.db` is never touched:

```python
import tempfile, os
import database.db as db_mod

with tempfile.TemporaryDirectory() as tmpdir:
    db_mod.DB_PATH = os.path.join(tmpdir, "test.db")
    import app as app_mod  # init_db() and seed_db() run against tmpdir/test.db
```

Verify every Definition of Done item:

| Test Case | Input / Action | Expected Result |
|---|---|---|
| GET form | `GET /register` | Status `200`, form with `method="post"` and `action="/register"` |
| Valid registration | `name="  Alice  "`, `email="  ALICE@Example.COM  "`, `password="secret123"` | Status `302` to `/login` (confirming `/login` route exists), 1 new row in `users` with `name="Alice"`, `email="alice@example.com"`, `check_password_hash(password_hash, "secret123") == True` |
| Missing fields | `POST /register` with `{}` or missing `email`/`password` | Status `400`, no crash, 0 rows added |
| Name empty / whitespace | `name="   "` | Status `400`, `"Please enter your name."`, 0 rows added |
| Name length bounds | `name="A"` (1 char) and `name="x"*101` (101 chars) | Status `400`, `"Name must be 2 to 100 characters."`, 0 rows added |
| Name non-printable | `name="Alice\x00"` | Status `400`, `"Name contains invalid characters."`, 0 rows added |
| Email empty / too long | `email=""` and `email="a"*249 + "@b.com"` (255 chars) | Status `400`, `"Please enter your email."` / `"Email is too long."`, 0 rows added |
| Invalid emails | `email="abc"`, `email="a@b"`, `email="a b@x.com"` | Status `400`, `"Please enter a valid email."`, 0 rows added |
| Password empty / bounds / spaces | `""`, `"1234567"` (7), `"a"*129` (129), `"        "` (8 spaces) | Status `400`, exact spec error message, 0 rows added |
| Duplicate email (case-insensitive) | `email="DEMO@SPENDLY.COM"` | Status `400`, `"An account with this email already exists."`, 0 rows added |
| Value preservation on error | Any `400` response | `name` and `email` values present in HTML; `password` value absent |

### Manual Verification
1. Start the dev server:
   ```bash
   venvv/bin/python app.py
   ```
2. Open `http://127.0.0.1:5001/register` in a browser, register a new user, and verify redirect to `/login`.
3. Test server-side validation directly with `curl` (bypassing browser HTML validation):
   ```bash
   curl -i -X POST http://127.0.0.1:5001/register -d "name=A&email=abc&password=123"
   ```
   Verify `HTTP/1.1 400 BAD REQUEST` and `"Name must be 2 to 100 characters."` in the response body.
4. Test duplicate email via `curl`:
   ```bash
   curl -i -X POST http://127.0.0.1:5001/register -d "name=Test User&email=DEMO@SPENDLY.COM&password=password123"
   ```
   Verify `HTTP/1.1 400 BAD REQUEST` and `"An account with this email already exists."` in the response body.
