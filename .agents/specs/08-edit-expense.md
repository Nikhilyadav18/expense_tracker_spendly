# Spec: Edit Expense

## Overview
Step 8 lets a logged-in user edit an existing expense they own through a dedicated form page at `/expenses/<int:id>/edit`. The route already exists as a GET placeholder in `app.py`; this step upgrades it to a full GET + POST handler, loads the existing expense for pre-filling, validates submitted changes using the existing expense validation helper, updates the row in `expenses`, and redirects back to `/profile` on success. Reusable `get_expense_by_id` and `update_expense` query helpers are added to `database/queries.py`, `get_recent_transactions` is updated to include each expense's `id`, and an Edit action link is added to each row in the Recent Transactions table on `profile.html`.

## Depends on
- Step 1: Database setup (`expenses` table exists with all required columns)
- Step 3: Login and Logout (`session["user_id"]` is set and checked)
- Step 5: Backend routes for profile page (`database/queries.py` and `/profile` transaction table exist)
- Step 7: Add Expense (`_validate_expense_form` and expense form styling exist)

## Routes
- `GET /expenses/<int:id>/edit` — render the pre-filled edit-expense form for an expense owned by the logged-in user — logged-in only
- `POST /expenses/<int:id>/edit` — validate and update the expense owned by the logged-in user, then redirect to `/profile` — logged-in only

## Database changes
No database changes. The `expenses` table already has all required columns:
`id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

## Templates
- **Create**: `templates/edit_expense.html`
  - Extends `base.html`
  - Form with `method="POST"` and `action="{{ url_for('edit_expense', id=expense_id) }}"`
  - Fields pre-filled from the existing expense (or re-populated from submitted form values on validation error):
    - `amount` — number input, `step="0.01"`, `min="0.01"`, required
    - `category` — `<select>` with the 7 fixed options: Food, Transport, Bills, Health, Entertainment, Shopping, Other
    - `date` — `<input type="date">`, required
    - `description` — text input, optional, max 200 chars
  - Submit button ("Save Changes") and a cancel link back to `/profile`
  - Display error message when validation fails
- **Modify**: `templates/profile.html`
  - Add an "Actions" column in the Recent Transactions table with an "Edit" link pointing to `/expenses/{{ tx.id }}/edit` for each transaction row

## Files to change
- `app.py` — replace the GET-only placeholder at `/expenses/<int:id>/edit` with a GET+POST handler:
  - Redirect to `/login` if `session.get("user_id")` is not set
  - Fetch the expense via `get_expense_by_id(id, user_id)`; return 404 if not found or not owned by the logged-in user
  - GET: render `edit_expense.html` pre-filled with the expense's `amount`, `category`, `date`, and `description`
  - POST: validate form fields using `_validate_expense_form(...)`; on error re-render `edit_expense.html` with the error and submitted values; on success call `update_expense(...)`, flash a confirmation message, and redirect to `url_for("profile")`
- `database/queries.py` —
  - Update `get_recent_transactions` to include `id` in the `SELECT` and returned dict for each transaction
  - Add `get_expense_by_id(expense_id, user_id)` returning the expense dict if found for that `user_id`, or `None`
  - Add `update_expense(expense_id, user_id, amount, category, date, description)` updating the matching row and returning whether a row was updated
- `templates/profile.html` — add an Edit link per row in the Recent Transactions table

## Files to create
- `templates/edit_expense.html` — the edit-expense form template

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Passwords hashed with werkzeug (unchanged; applies project-wide)
- Ownership check required on both GET and POST: query/update with `WHERE id = ? AND user_id = ?` so users cannot view or edit another user's expenses
- Unauthenticated access to both GET and POST `/expenses/<int:id>/edit` must redirect to `/login`
- Reuse `_validate_expense_form` from `app.py` for amount (> 0), category (in `CATEGORIES`), date (`YYYY-MM-DD`), and description (optional, <= 200 chars, blank stored as `None`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use relative paths, never `file:///` links or absolute paths
- Currency must always display as ₹ — never £ or $

## Definition of done
- [ ] Visiting `/expenses/<id>/edit` while logged out redirects to `/login`
- [ ] Visiting `/expenses/<id>/edit` for a non-existent ID or another user's expense returns 404
- [ ] Visiting `/expenses/<id>/edit` for your own expense renders the form pre-filled with the existing amount, category, date, and description
- [ ] Submitting valid updated values updates the row in `expenses`, flashes a confirmation, and redirects to `/profile` where the updated values appear
- [ ] Submitting invalid values (missing/zero/non-numeric amount, invalid category, invalid date) re-renders the form with an error and preserves the submitted values without modifying the database
- [ ] Submitting with an empty description clears the description (`NULL` in DB)
- [ ] Each row in the Recent Transactions table on `/profile` has an "Edit" link that navigates to `/expenses/<id>/edit`
