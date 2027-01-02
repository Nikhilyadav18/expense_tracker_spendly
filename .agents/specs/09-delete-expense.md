# Spec: Delete Expense

## Overview
Step 9 lets a logged-in user delete an existing expense they own from their Recent Transactions table on `/profile`. The placeholder route at `/expenses/<int:id>/delete` in `app.py` is replaced with a `POST`-only handler that verifies session authentication, checks expense ownership (`WHERE id = ? AND user_id = ?`), deletes the matching row from `expenses` via a new `delete_expense` helper in `database/queries.py`, flashes a confirmation message, and redirects back to `/profile`. On `templates/profile.html`, each row in the Recent Transactions table gets a Delete form button alongside the existing Edit link, with a confirmation prompt before submission.

## Depends on
- Step 1: Database setup (`expenses` table exists)
- Step 3: Login and Logout (`session["user_id"]` is set and checked)
- Step 5: Backend routes for profile page (`database/queries.py` and `/profile` transaction table exist)
- Step 8: Edit Expense (`get_recent_transactions` returns `id` and `profile.html` has the `Actions` column)

## Routes
- `POST /expenses/<int:id>/delete` — delete an expense owned by the logged-in user, flash confirmation, and redirect to `/profile` — logged-in only

## Database changes
No database changes. The `expenses` table already has all required columns:
`id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

## Templates
- Create: No new templates required
- Modify: `templates/profile.html`
  - In the Recent Transactions table `Actions` cell (`td.tx-actions`), add an inline `<form method="POST" action="{{ url_for('delete_expense', id=tx.id) }}">` containing a Delete submit button alongside the existing Edit link
  - Include a confirmation prompt (`onsubmit="return confirm('Delete this expense?')"`) on the delete form to prevent accidental deletions
- Modify: `static/css/style.css` (if needed)
  - Style the inline delete form/button cleanly using CSS variables so it aligns with `.tx-edit-link` in `.tx-actions`

## Files to change
- `app.py` — replace the placeholder `@app.route("/expenses/<int:id>/delete")` with a `POST`-only handler:
  - Redirect to `/login` if `session.get("user_id")` is not set
  - Fetch the expense via `get_expense_by_id(id, user_id)` (or check the return value of `delete_expense(id, user_id)`); return `404` if the expense does not exist or is not owned by the logged-in user
  - Delete the row using `delete_expense(id, user_id)`
  - Flash a confirmation message (e.g. `Deleted ₹{amount:.2f} ({category}) expense.`) and redirect to `url_for("profile")`
- `database/queries.py` — add `delete_expense(expense_id: int, user_id: int) -> bool` executing `DELETE FROM expenses WHERE id = ? AND user_id = ?` and returning whether a row was deleted (`cursor.rowcount > 0`)
- `templates/profile.html` — add the Delete POST form button in `.tx-actions` for each transaction row
- `static/css/style.css` — add styles for the delete button in `.tx-actions` using CSS variables

## Files to create
No new files.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Passwords hashed with werkzeug (unchanged; applies project-wide)
- Deletion must be `POST`-only (never `GET`) so links/crawlers cannot trigger destructive actions
- Ownership check required: query and delete with `WHERE id = ? AND user_id = ?` so users cannot delete another user's expenses (return 404 if missing or not owned)
- Unauthenticated access to `POST /expenses/<int:id>/delete` must redirect to `/login`
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use relative paths, never `file:///` links or absolute paths
- Currency must always display as ₹ — never £ or $

## Definition of done
- [ ] Submitting `POST /expenses/<id>/delete` while logged out redirects to `/login`
- [ ] Requesting `GET /expenses/<id>/delete` returns 405 Method Not Allowed
- [ ] Submitting `POST /expenses/<id>/delete` for a non-existent ID or another user's expense returns 404 without modifying any rows
- [ ] Submitting `POST /expenses/<id>/delete` for your own expense deletes the row from `expenses`, flashes a confirmation message, and redirects to `/profile`
- [ ] After deletion, the expense no longer appears in Recent Transactions and the summary stats and category breakdown on `/profile` reflect the removal
- [ ] Each row in the Recent Transactions table on `/profile` has a "Delete" button next to "Edit" that submits a POST request to `/expenses/<id>/delete`
