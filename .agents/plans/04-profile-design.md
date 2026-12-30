# Implementation Plan: Profile Design (Step 04)

## Goal Description
Implement the authenticated `GET /profile` page for Spendly in `feature/profile-design`, replacing the placeholder route in `app.py`. Signed-in users will see their identity details (`name`, `email`, `Member since`), real-time expense summary metrics (`Expenses logged`, `Total spent` in `₹` with `tabular-nums`), and Spendly-consistent fintech UI styling (`spendly-ui-designer`).

## User Review Required
> [!IMPORTANT]
> No application code will be modified until you review and approve this plan.

## Open Questions
> [!NOTE]
> Please confirm these details before I begin implementation:
> 1. **Login redirect**: Should `POST /login` (and `GET /login` when already signed in) redirect to `/profile` instead of `/` (`landing`)?
> 2. **Optional hardcoded UI sections**: Would you like hardcoded placeholder panels (e.g., *Spending Highlights* / *Account Preferences*) included on `profile.html` alongside the real database summary, or keep `profile.html` strictly to the spec's identity + summary cards?
> 3. **Lucide icons**: `templates/base.html` does not currently include Lucide. Should I add the Lucide script (`lucide@0.468.0`) to `base.html` for subtle icons on the profile cards/actions, or keep `profile.html` icon-free?

---

## Proposed Changes

### Database Layer
Add parameterised, read-only query helpers in `database/db.py` with `finally: conn.close()` and without selecting `password_hash`.

#### [MODIFY] database/db.py
```python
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
```

---

### Application Routes
Replace the placeholder `/profile` route in `app.py`.

#### [MODIFY] app.py
- Import `get_user_by_id` and `get_user_expense_summary` from `database.db`.
- Implement `GET /profile`:
  - Redirect to `url_for("login")` if `session.get("user_id")` is missing.
  - Fetch `user = get_user_by_id(user_id)`; if `None`, clear `session` and redirect to `url_for("login")`.
  - Fetch `summary = get_user_expense_summary(user_id)`.
  - Compute `initials` (up to 2 uppercase characters) and `member_since` (`YYYY-MM-DD`).
  - Render `templates/profile.html`.

---

### Templates & Styling
Follow `spendly-ui-designer` rules: `--font-display` for page titles, `--font-body` for body text, `--radius-md` for cards, `--radius-sm` for buttons, 8px spacing grid, `₹` with `font-variant-numeric: tabular-nums`, `:root` tokens only (zero hardcoded hex values), and responsive layout at `360px`+.

#### [NEW] templates/profile.html
- Extends `base.html`, loads `static/css/profile.css` in `{% block head %}`.
- Displays profile header, identity card (`.profile-avatar`, `user["name"]`, `user["email"]`, `Member since {{ member_since }}`), 2-column summary grid (`Expenses logged`, `Total spent`), and `.btn-ghost` / `.btn-primary` action links.

#### [NEW] static/css/profile.css
- Uses only CSS variables from `static/css/style.css` (and `--cat-*` tokens if category badges are shown).
- Stacks grids to 1 column at `<= 600px` and fits cleanly at `360px`.

---

## Verification Plan

### Automated Tests
Run `venvv/bin/python` with `app.test_client()`:
1. `GET /profile` while logged out -> `302` redirect to `/login`.
2. `POST /login` (`demo@spendly.com` / `demo123`) -> `GET /profile` returns `200` with `Demo User`, `demo@spendly.com`, `8`, `311.14`, and no `password_hash`.
3. Stale `session["user_id"] = 999999` -> clears session and redirects to `/login`.
4. New user with 0 expenses -> `GET /profile` returns `200` with `0` and `₹0.00` (temporary user cleaned up afterward).
5. Regex check on `static/css/profile.css` confirming zero `#` hex literals.

### Manual Verification
1. Run `python3 app.py` and open `http://127.0.0.1:5001/profile` while logged out -> confirm redirect to `/login`.
2. Sign in as `demo@spendly.com` / `demo123`, visit `/profile`, and verify desktop + `360px` mobile layout.
