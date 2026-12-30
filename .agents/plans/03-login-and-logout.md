# Implementation Plan: Step 03 — Login and Logout

## Goal Description
Implement session-based user authentication (`GET /login`, `POST /login`, `GET /logout`) and session-aware navigation for Spendly in accordance with `.agents/specs/03-login-and-logout.md`.

Currently, `GET /login` in `app.py` only renders the static `templates/login.html` template, `GET /logout` returns a placeholder string, and `app.secret_key` is not configured. This plan wires up:
1. A `get_user_by_email(email)` data-access helper in `database/db.py`.
2. Flask session configuration (`app.secret_key`), server-side input cleaning/validation, `werkzeug.security.check_password_hash` verification, session management, and redirects to `/` (`landing`) in `app.py`.
3. Form action/method alignment and `email` value preservation on error in `templates/login.html`.
4. Session-aware navbar links in `templates/base.html`.

---

## User Review Required

> [!IMPORTANT]
> **Redirect target after login & logout**:
> Per the updated spec, `POST /login` (on success), `GET /login` (when already logged in), and `GET /logout` all redirect to `/` (`landing`). Once a `/dashboard` route is added in a later step, the logged-in redirect target can be updated to `/dashboard`.

> [!NOTE]
> **Mobile Navbar CSS**:
> In `static/css/style.css` (line 590), `@media` hides `.nav-links a:not(.nav-cta)` on small screens. Giving the `Sign out` link `class="nav-cta"` (or keeping it styled as a primary nav action) ensures logged-in users can still sign out on mobile viewports.

---

## Open Questions

> [!IMPORTANT]
> Please clarify the following before implementation begins:
> 1. **Missing `email` or `password` error messages**: When `email` or `password` is empty on `POST /login`, should it return specific messages (`"Please enter your email."` / `"Please enter your password."`) or the single generic `"Invalid email or password."` message?
> 2. **Logged-in navbar links**: In `templates/base.html`, should the logged-in navbar show `Profile` (`/profile`) and `Sign out` (`/logout`), or also show the user's name (e.g., `session.get("user_name")`)?
> 3. **Permanent test file**: Should we run automated tests via an in-memory/temp-DB script without creating new files (matching `Files to create: None` in the spec), or add a permanent `tests/test_auth.py` file?

---

## Architecture & Request Flow

```mermaid
sequenceDiagram
    actor User
    participant Browser as Client / curl
    participant App as Flask (app.py)
    participant DB as SQLite (database/db.py)

    User->>Browser: Open /login
    Browser->>App: GET /login
    alt Already logged in (session["user_id"])
        App-->>Browser: 302 Redirect -> /
    else Logged out
        App-->>Browser: 200 OK (login.html)
    end

    User->>Browser: Submit email & password
    Browser->>App: POST /login
    App->>App: Clean email (strip + lower), raw password
    alt Empty email or password
        App-->>Browser: 400 Bad Request (login.html + error, email)
    else Non-empty inputs
        App->>DB: get_user_by_email(email)
        DB-->>App: user Row or None
        alt User not found or check_password_hash fails
            App-->>Browser: 400 Bad Request ("Invalid email or password.", email)
        else Password matches
            App->>App: Set session["user_id"], session["user_name"]
            App-->>Browser: 302 Redirect -> /
        end
    end

    User->>Browser: Click Sign out (/logout)
    Browser->>App: GET /logout
    App->>App: session.clear()
    App-->>Browser: 302 Redirect -> /
```

---

## Proposed Changes

### Component 1: Database Layer (`database/db.py`)

#### [MODIFY] `database/db.py`

Add `get_user_by_email(email)` at the end of `database/db.py`:

```diff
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
+
+
+def get_user_by_email(email: str):
+    """Return the user row matching email, or None if not found."""
+    conn = get_db()
+    try:
+        return conn.execute(
+            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
+            (email,),
+        ).fetchone()
+    finally:
+        conn.close()
```

**Design & Safety Notes**:
- Uses `get_db()` (`sqlite3.Row` and `PRAGMA foreign_keys = ON`).
- Uses `?` parameterised query only.
- Closes connection in `finally` block.

---

### Component 2: Authentication Routes & Session Configuration (`app.py`)

#### [MODIFY] `app.py`

1. Import `os`, `session` from `flask`, `check_password_hash` from `werkzeug.security`, and `get_user_by_email` from `database.db`.
2. Set `app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")`.
3. Update `login()` to handle `GET` and `POST`:
   - On `GET`: if `session.get("user_id")`, return `redirect(url_for("landing"))`; otherwise render `login.html`.
   - On `POST`:
     - `email = request.form.get("email", "").strip().lower()`
     - `password = request.form.get("password", "")` (never stripped)
     - Validate non-empty `email` and `password`.
     - Look up `user = get_user_by_email(email)`.
     - Verify `user and check_password_hash(user["password_hash"], password)`.
     - On failure: return `render_template("login.html", error="Invalid email or password.", email=email), 400`.
     - On success: `session["user_id"] = user["id"]`, `session["user_name"] = user["name"]`, and `return redirect(url_for("landing"))`.
4. Update `logout()` to call `session.clear()` and `return redirect(url_for("landing"))`.

```diff
+import os
 import re
 import sqlite3
-from flask import Flask, redirect, render_template, request, url_for
-from werkzeug.security import generate_password_hash
-from database.db import create_user, get_db, init_db, seed_db
+from flask import Flask, redirect, render_template, request, session, url_for
+from werkzeug.security import check_password_hash, generate_password_hash
+from database.db import create_user, get_db, get_user_by_email, init_db, seed_db
 
 app = Flask(__name__)
+app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
```

```diff
-@app.route("/login")
+@app.route("/login", methods=["GET", "POST"])
 def login():
-    return render_template("login.html")
+    if request.method == "GET":
+        if session.get("user_id"):
+            return redirect(url_for("landing"))
+        return render_template("login.html")
+
+    email = request.form.get("email", "").strip().lower()
+    password = request.form.get("password", "")
+
+    if not email or not password:
+        return (
+            render_template(
+                "login.html",
+                error="Please enter your email and password.",
+                email=email,
+            ),
+            400,
+        )
+
+    user = get_user_by_email(email)
+    if not user or not check_password_hash(user["password_hash"], password):
+        return (
+            render_template(
+                "login.html",
+                error="Invalid email or password.",
+                email=email,
+            ),
+            400,
+        )
+
+    session["user_id"] = user["id"]
+    session["user_name"] = user["name"]
+    return redirect(url_for("landing"))
```

```diff
 @app.route("/logout")
 def logout():
-    return "Logout — coming in Step 3"
+    session.clear()
+    return redirect(url_for("landing"))
```

---

### Component 3: Templates (`templates/login.html` & `templates/base.html`)

#### [MODIFY] `templates/login.html`

```diff
-            <form method="POST" action="/login">
+            <form method="post" action="{{ url_for('login') }}">
                 <div class="form-group">
                     <label for="email">Email address</label>
                     <input type="email" id="email" name="email"
                            class="form-input" placeholder="nitish@example.com"
+                           value="{{ email or '' }}"
                            required autofocus>
                 </div>
```

#### [MODIFY] `templates/base.html`

```diff
             <div class="nav-links">
+                {% if session.get("user_id") %}
+                <a href="{{ url_for('profile') }}">Profile</a>
+                <a href="{{ url_for('logout') }}" class="nav-cta">Sign out</a>
+                {% else %}
                 <a href="{{ url_for('login') }}">Sign in</a>
                 <a href="{{ url_for('register') }}" class="nav-cta">Get started</a>
+                {% endif %}
             </div>
```

---

## Verification Plan

### Automated Tests
Run an automated verification script via `venvv/bin/python` using Flask's `app.test_client()` and a temporary SQLite database (`database.db.DB_PATH` set inside `tempfile.TemporaryDirectory` before importing `app`):

| Test Case | Input / Action | Expected Result |
|---|---|---|
| `GET /login` (logged out) | `GET /login` | Status `200`, form with `method="post"` and `action="/login"` |
| Valid login (demo user) | `POST /login` with `demo@spendly.com` / `demo123` | Status `302` to `/`, `session["user_id"]` set |
| Email normalization | `POST /login` with `"  DEMO@SPENDLY.COM  "` / `demo123` | Status `302` to `/`, `session["user_id"]` set |
| Missing fields | `POST /login` with `{}` or missing `password` | Status `400`, error rendered, no crash |
| Wrong password / unknown email | `POST /login` with wrong password or unregistered email | Status `400`, `"Invalid email or password."`, `email` preserved, `password` empty |
| `GET /login` (logged in) | `GET /login` with active session | Status `302` to `/` |
| `GET /logout` | `GET /logout` with active session | Status `302` to `/`, session cleared |
| Navbar state | `GET /` logged in vs logged out | Logged in shows `Profile` and `Sign out`; logged out shows `Sign in` and `Get started` |

### Manual Verification
1. Run `venvv/bin/python app.py` and open `http://127.0.0.1:5001/login`.
2. Sign in with `demo@spendly.com` / `demo123`, confirm redirect to `/` and navbar shows `Profile` and `Sign out`.
3. Click `Sign out`, confirm redirect to `/` and navbar returns to `Sign in` and `Get started`.
4. Test `curl -i -X POST http://127.0.0.1:5001/login -d "email=wrong@example.com&password=bad"` and verify `400` with `"Invalid email or password."`.
