# Implementation Plan: Step 07 — Add Expense

## Goal Description
Implement the `GET /expenses/add` and `POST /expenses/add` routes, the `insert_expense()` database helper, the `templates/add_expense.html` form, navbar/profile navigation updates, and `tests/test_add_expense.py` in accordance with `.agents/specs/07-add-expense.md`.

Currently, `/expenses/add` in `app.py` is a GET-only placeholder returning `"Add expense — coming in Step 7"`, and `templates/add_expense.html` does not exist yet. Completing this step enables authenticated users to record expenses (amount in ₹, category, date, and optional description) into SQLite and immediately see them on `/profile`.

---

## Architecture & Request Flow

```mermaid
sequenceDiagram
    actor User
    participant Browser as Client / Browser
    participant App as Flask (app.py)
    participant DB as SQLite (database/queries.py)

    User->>Browser: Click "Add Expense" (/expenses/add)
    Browser->>App: GET /expenses/add
    alt Not authenticated (no session["user_id"])
        App-->>Browser: 302 Redirect -> /login
    else Authenticated
        App-->>Browser: 200 OK (add_expense.html with CATEGORIES & today's date)
    end

    User->>Browser: Submit form (amount, category, date, description)
    Browser->>App: POST /expenses/add
    alt Not authenticated
        App-->>Browser: 302 Redirect -> /login
    else Validation fails (amount <= 0 / non-numeric, bad category, bad date, desc > 200)
        App-->>Browser: 200 OK (re-render add_expense.html with error & entered values)
    else Valid input
        App->>DB: insert_expense(user_id, amount, category, date, description)
        DB-->>App: new expense id
        App-->>Browser: 302 Redirect -> /profile
    end
```

---

## Proposed Changes

### Component 1: Database Layer (`database/queries.py`)

#### [MODIFY] `database/queries.py`
Add `insert_expense(user_id: int, amount: float, category: str, date: str, description: str | None) -> int` using a parameterised `INSERT` statement via `get_db()`:

```python
def insert_expense(
    user_id: int,
    amount: float,
    category: str,
    date: str,
    description: str | None = None,
) -> int:
    """Insert a new expense row for user_id and return its primary key ID."""
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, amount, category, date, description),
            )
            return cursor.lastrowid
    finally:
        conn.close()
```

- Uses raw `sqlite3` via `get_db()` (which sets `PRAGMA foreign_keys = ON`).
- Parameterised `?` placeholders only.
- Stores `NULL` when `description` is `None`.

---

### Component 2: Route Handler & Validation (`app.py`)

#### [MODIFY] `app.py`
1. Import `math` (for `math.isfinite` check on `float(amount)`), `CATEGORIES` from `database.db`, and `insert_expense` from `database.queries`.
2. Add a small validation helper `_validate_expense_form(amount_raw, category, date_raw, description_raw)` that returns `(parsed_data, error_message)`:
   - `amount`: strip whitespace; must be non-empty, parseable with `float()`, finite (`math.isfinite`), and `> 0`. On failure: `"Please enter a valid amount greater than ₹0."`
   - `category`: strip whitespace; must be in `CATEGORIES` (`Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`). On failure: `"Please select a valid category."`
   - `date`: validate using `_parse_iso_date(date_raw)` (which uses `datetime.datetime.strptime(cleaned, "%Y-%m-%d")`). On failure: `"Please enter a valid date (YYYY-MM-DD)."`
   - `description`: strip whitespace; if blank (`""`), normalize to `None`; if `len(description) > 200`, return `"Description must be 200 characters or fewer."`
3. Replace the placeholder `add_expense()` route with:
   - `@app.route("/expenses/add", methods=["GET", "POST"])`
   - Check `user_id = session.get("user_id")`; if missing, `return redirect(url_for("login"))` for both `GET` and `POST`.
   - On `GET`: render `add_expense.html` with `categories=CATEGORIES`, `date=datetime.date.today().strftime("%Y-%m-%d")`, `amount=""`, `category=""`, `description=""`, `error=None`.
   - On `POST`:
     - Validate form fields with `_validate_expense_form(...)`.
     - If `error`: re-render `add_expense.html` (HTTP 200) with `error`, `categories=CATEGORIES`, and the raw submitted values (`amount`, `category`, `date`, `description`) so the form stays pre-populated.
     - If valid: call `insert_expense(user_id, parsed["amount"], parsed["category"], parsed["date"], parsed["description"])` and `return redirect(url_for("profile"))`.

---

### Component 3: Templates & Styling

#### [CREATE] `templates/add_expense.html`
- Extends `base.html`.
- Reuses existing `.auth-section`, `.auth-container`, `.auth-header`, `.auth-title`, `.auth-subtitle`, `.auth-card`, `.auth-error`, `.form-group`, `.form-input`, `.btn-submit`, and `.auth-switch` classes from `static/css/style.css` (all backed by CSS variables, no hardcoded hex values, no inline styles).
- Form uses `method="POST"` and `action="{{ url_for('add_expense') }}"`.
- Fields:
  - `amount`: `<label for="amount">Amount (₹)</label>`, `<input type="number" id="amount" name="amount" class="form-input" step="0.01" min="0.01" value="{{ amount or '' }}" placeholder="0.00" required autofocus>`
  - `category`: `<label for="category">Category</label>`, `<select id="category" name="category" class="form-input" required>` with a disabled/default prompt option and all 7 options from `categories`, marking `selected` when `cat == category`.
  - `date`: `<label for="date">Date</label>`, `<input type="date" id="date" name="date" class="form-input" value="{{ date or '' }}" required>`
  - `description`: `<label for="description">Description (optional)</label>`, `<input type="text" id="description" name="description" class="form-input" maxlength="200" value="{{ description or '' }}" placeholder="e.g., Lunch, Metro top-up">`
- Submit button: `<button type="submit" class="btn-submit">Save Expense</button>`.
- Cancel link below card: `<a href="{{ url_for('profile') }}">Cancel and back to profile</a>`.

#### [MODIFY] `templates/base.html`
- Inside `{% if session.get("user_id") %}` in `.nav-links`, add:
  ```html
  <a href="{{ url_for('add_expense') }}" class="{% if request.endpoint == 'add_expense' %}is-active{% endif %}"{% if request.endpoint == 'add_expense' %} aria-current="page"{% endif %}>Add Expense</a>
  ```

#### [MODIFY] `templates/profile.html`
- `templates/profile.html` already has `<a href="{{ url_for('add_expense') }}" class="btn-primary">Add expense</a>` in `.profile-actions` (line 172). Update its label to `Add Expense` for consistency with the spec, and optionally add a compact `"Add Expense"` link near the transaction table heading if desired (or keep the primary action button in `.profile-actions`).

---

### Component 4: Automated Tests (`tests/test_add_expense.py`)

#### [CREATE] `tests/test_add_expense.py`
Use `pytest` with an isolated temporary SQLite database (`monkeypatch.setattr(db_module, "DB_PATH", ...)` + `init_db()`), matching the project's existing test setup:
- **Unit tests**:
  1. `test_insert_expense_with_description`: calls `insert_expense(user_id, 50.0, "Food", "2026-03-20", "Lunch")`, queries `expenses` table, verifies row values match.
  2. `test_insert_expense_without_description`: calls `insert_expense(user_id, 50.0, "Food", "2026-03-20", None)`, verifies `description` is stored as `NULL` (`None`).
- **Route tests**:
  1. `test_get_add_expense_unauthenticated_redirects`: `GET /expenses/add` → 302 to `/login`.
  2. `test_get_add_expense_authenticated_renders_form`: `GET /expenses/add` → 200, contains `<form` with `method="POST"`, and all 7 categories (`Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`).
  3. `test_post_add_expense_unauthenticated_redirects`: `POST /expenses/add` → 302 to `/login`.
  4. `test_post_add_expense_valid_redirects_and_inserts`: `POST /expenses/add` with `amount=50.0, category=Food, date=2026-03-20, description=Lunch` → 302 to `/profile`, row exists in DB for `user_id`.
  5. `test_post_add_expense_missing_amount_rerenders_error`: → 200, error message in body.
  6. `test_post_add_expense_zero_amount_rerenders_error`: `amount=0` → 200, error message in body.
  7. `test_post_add_expense_non_numeric_amount_rerenders_error`: `amount="abc"` → 200, error message in body.
  8. `test_post_add_expense_invalid_category_rerenders_error`: `category="Crypto"` → 200, error message in body.
  9. `test_post_add_expense_invalid_date_rerenders_error`: `date="not-a-date"` → 200, error message in body.
  10. `test_post_add_expense_blank_description_succeeds_with_null`: `description=""` → 302 to `/profile`, row inserted with `description IS NULL`.
  11. `test_navbar_shows_add_expense_when_logged_in`: `GET /profile` or `GET /expenses/add` when logged in contains `Add Expense` link in navbar.

---

## Verification Plan
1. Run `pytest tests/test_add_expense.py -v` and confirm all unit and route tests pass.
2. Run the full test suite `pytest -v` to confirm no regressions in existing features.
3. Manually verify in the running Flask app (if started) or via Flask test client:
   - Unauthenticated `GET/POST /expenses/add` redirects to `/login`.
   - Authenticated `GET /expenses/add` displays the form with ₹ label, 7 categories, and today's date.
   - Valid `POST /expenses/add` redirects to `/profile` and updates recent transactions, total spent, and category breakdown.
