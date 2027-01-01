# Implementation Plan: Step 08 — Edit Expense

## Goal Description
Implement the `GET /expenses/<int:id>/edit` and `POST /expenses/<int:id>/edit` routes, the `get_expense_by_id()` and `update_expense()` database helpers (plus `id` in `get_recent_transactions()`), the `templates/edit_expense.html` form, the Edit action link in `templates/profile.html` (with CSS variable styling in `static/css/profile.css`), and `tests/test_edit_expense.py` in accordance with `.agents/specs/08-edit-expense.md`.

Currently, `/expenses/<int:id>/edit` in `app.py` is a GET-only placeholder returning `"Edit expense — coming in Step 8"`, and `templates/edit_expense.html` does not exist yet. Completing this step enables authenticated users to edit their own existing expenses (amount in ₹, category, date, and optional description) in SQLite and see the updated values on `/profile`, while enforcing strict ownership checks (`WHERE id = ? AND user_id = ?`).

---

## Architecture & Request Flow

```mermaid
sequenceDiagram
    actor User
    participant Browser as Client / Browser
    participant App as Flask (app.py)
    participant DB as SQLite (database/queries.py)

    User->>Browser: Click "Edit" on a row in /profile
    Browser->>App: GET /expenses/<id>/edit
    alt Not authenticated (no session["user_id"])
        App-->>Browser: 302 Redirect -> /login
    else Expense missing or owned by another user
        App->>DB: get_expense_by_id(id, user_id)
        DB-->>App: None
        App-->>Browser: 404 Not Found
    else Authenticated & owner
        App->>DB: get_expense_by_id(id, user_id)
        DB-->>App: expense dict
        App-->>Browser: 200 OK (edit_expense.html pre-filled)
    end

    User->>Browser: Submit updated form (amount, category, date, description)
    Browser->>App: POST /expenses/<id>/edit
    alt Not authenticated
        App-->>Browser: 302 Redirect -> /login
    else Expense missing or owned by another user
        App->>DB: get_expense_by_id(id, user_id)
        DB-->>App: None
        App-->>Browser: 404 Not Found
    else Validation fails (amount <= 0 / non-numeric, bad category, bad date, desc > 200)
        App-->>Browser: 200 OK (re-render edit_expense.html with error & submitted values)
    else Valid input
        App->>DB: update_expense(id, user_id, amount, category, date, description)
        DB-->>App: True
        App-->>Browser: 302 Redirect -> /profile (with success flash)
    end
```

---

## Proposed Changes

### Component 1: Database Layer (`database/queries.py`)

#### [MODIFY] `database/queries.py`
1. Update `get_recent_transactions(user_id, limit=10, date_from=None, date_to=None)` to also select and return `id` in each transaction dictionary so `profile.html` can build `/expenses/<id>/edit` links.
2. Add `get_expense_by_id(expense_id: int, user_id: int) -> dict | None`:
   - Queries `SELECT id, user_id, amount, category, date, description FROM expenses WHERE id = ? AND user_id = ?`.
   - Returns a dict (`id`, `user_id`, `amount`, `category`, `date`, `description`) or `None` if not found / not owned by `user_id`.
3. Add `update_expense(expense_id: int, user_id: int, amount: float, category: str, date: str, description: str | None = None) -> bool`:
   - Executes `UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? WHERE id = ? AND user_id = ?`.
   - Returns `cursor.rowcount > 0`.
   - Uses raw `sqlite3` via `get_db()` and parameterised `?` placeholders only.

---

### Component 2: Route Handler (`app.py`)

#### [MODIFY] `app.py`
1. Import `get_expense_by_id` and `update_expense` from `database.queries` (and `abort` from `flask`).
2. Replace the placeholder `@app.route("/expenses/<int:id>/edit")` with `@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])`:
   - Check `user_id = session.get("user_id")`; if missing, redirect to `url_for("login")`.
   - Fetch `expense = get_expense_by_id(id, user_id)`; if `None`, `abort(404)`.
   - On `GET`: render `edit_expense.html` with `expense_id=id`, `categories=CATEGORIES`, `amount=f"{expense['amount']:.2f}"`, `category=expense["category"]`, `date=expense["date"]`, `description=expense["description"] or ""`, `error=None`.
   - On `POST`: read `amount`, `category`, `date`, `description` from `request.form`, validate with `_validate_expense_form(...)`.
     - If `error`: re-render `edit_expense.html` with `error=error` and the submitted values (`amount_raw`, `category`, `date_raw`, `description_raw`).
     - If valid: call `update_expense(id, user_id, cleaned["amount"], cleaned["category"], cleaned["date"], cleaned["description"])`, flash success message `"Updated ₹<amount> (<category>) expense."`, and `redirect(url_for("profile"))`.

---

### Component 3: Templates & Styling (`templates/edit_expense.html`, `templates/profile.html`, `static/css/profile.css`)

#### [CREATE] `templates/edit_expense.html`
- Extends `base.html`, reuses the `.auth-section` / `.auth-card` / `.form-group` / `.form-input` / `.btn-submit` structure from `add_expense.html` so form styling is 100% consistent.
- Form `method="POST"` with `action="{{ url_for('edit_expense', id=expense_id) }}"`.
- Pre-filled fields: `amount` (`step="0.01"`, `min="0.01"`, `required`), `category` (`<select>` with all 7 `CATEGORIES`), `date` (`type="date"`, `required`), `description` (`maxlength="200"`, optional).
- Submit button: `"Save Changes"`.
- Cancel link: `<a href="{{ url_for('profile') }}">Cancel and back to profile</a>`.
- Error banner when `error` is set.

#### [MODIFY] `templates/profile.html` & `static/css/profile.css`
- In `templates/profile.html`, add `<th class="tx-actions-col">Actions</th>` to the Recent Transactions `<thead>` and `<td class="tx-actions"><a href="{{ url_for('edit_expense', id=tx.id) }}" class="tx-edit-link">Edit</a></td>` to each `<tbody>` row.
- In `static/css/profile.css`, style `.tx-actions-col`, `.tx-actions`, and `.tx-edit-link` using existing CSS variables (`--accent`, `--accent-dark`, etc.) with no hardcoded hex values.

---

### Component 4: Verification & Tests (`tests/test_edit_expense.py`)

#### [CREATE] `tests/test_edit_expense.py`
Write unit and route tests covering:
- Unit tests for `get_expense_by_id` (own expense vs missing vs another user's expense) and `update_expense` (valid update, clearing description to `None`, another user's expense returns `False`).
- Route tests for `GET /expenses/<id>/edit` and `POST /expenses/<id>/edit`:
  - Unauthenticated GET & POST redirect to `/login` (302).
  - Missing ID or another user's expense returns 404 on GET & POST.
  - Authenticated GET returns 200 with pre-filled values and all 7 categories.
  - Authenticated POST with valid data updates the DB and redirects to `/profile` (302).
  - Authenticated POST with empty description stores `NULL` in DB.
  - Authenticated POST with invalid amount (missing, `0`, non-numeric), invalid category, or invalid date re-renders the form (200) with an error and does not mutate the DB.
  - Authenticated `GET /profile` includes `/expenses/<id>/edit` link for the user's transaction.

## Verification Plan
- Run `venvv/bin/pytest tests/test_edit_expense.py` and the full test suite `venvv/bin/pytest` to verify all new and existing tests pass.
