# Implementation Plan: Backend Connection for Profile Page (Step 05)

## Goal Description
Replace all hardcoded sample data in `GET /profile` (`top_category`, `category_breakdown`, `recent_transactions`) with live, user-scoped SQLite queries in `database/queries.py`, and align `templates/profile.html` and `static/css/profile.css` so every logged-in user sees their own real expenses and graceful empty states.

Per your instruction, implementation will be split across **3 parallel subagents** with non-overlapping sections in `app.py` (and corresponding query helpers in `database/queries.py`), followed by final integration and test verification.

---

## User Review Required

> [!IMPORTANT]
> **Spec File Name & Discrepancies Found**
> - The workspace has `.agents/specs/05-backend-routes-for-profile-page.md` (no `05-backend-routes.md` file exists). This plan targets `05-backend-routes-for-profile-page.md`.
> - **Seed total (`311.14` vs `346.24`)**: The 8 seeded expenses in `database/db.py` sum to `₹311.14`, whereas the spec's test table mentions `346.24`. Unit and route tests will assert against the actual seeded sum (`311.14`) from `database/db.py`.
> - **Routes vs. `profile()` integration**: The spec states *"No new routes. The existing `GET /profile` route is modified."* To honor both the spec and your 3-subagent split (*"Each subagent should only modify its assigned section in `app.py`"*), we will structure `app.py` into three clearly marked sections (one per subagent: Transaction History, Summary Stats, Category Breakdown) with dedicated helper functions (and optional JSON API endpoints `/api/profile/transactions`, `/api/profile/summary`, `/api/profile/categories` if desired — see Open Questions) that `profile()` calls.

## Open Questions

> [!NOTE]
> Please confirm before execution:
> 1. Should the 3 subagents implement **helper functions in `app.py`** called by `profile()` (keeping only `GET /profile` as the route, per the spec), or also expose **3 JSON/sub-routes** (e.g., `/profile/transactions`, `/profile/summary`, `/profile/categories`)?
> 2. In `database/queries.py`, `get_category_breakdown` returns `pct`, while `templates/profile.html` currently reads `cat.percent` and `cat.bar_class`. We plan to keep `pct` in `database/queries.py` (per spec) and map `percent` / `bar_class` / `badge_class` in `app.py` (or update `profile.html` to use `cat.pct`). Any preference?

---

## Proposed Changes

### Parallel Subagent Split Architecture

```mermaid
flowchart LR
    DB["database/queries.py"] --> S1["Subagent 1: Transaction History"]
    DB --> S2["Subagent 2: Summary Stats & User Info"]
    DB --> S3["Subagent 3: Category Breakdown"]
    S1 --> P["app.py: profile() integration"]
    S2 --> P
    S3 --> P
    P --> T["templates/profile.html & static/css/profile.css"]
    T --> V["tests/test_backend_connection.py"]
```

To prevent merge/edit conflicts when running 3 subagents in parallel, each subagent will work in an isolated workspace (`Workspace="share"`) or strictly on its own pre-designated section in `app.py` and its own function in `database/queries.py`.

---

### Data Layer (`database/queries.py`)

#### [NEW] [queries.py](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/database/queries.py)
Pure SQLite query helpers (no Flask imports), calling `get_db()` and closing connections in `finally`:

- **`get_user_by_id(user_id: int) -> dict | None`** (Subagent 2)
  - Queries `SELECT id, name, email, created_at FROM users WHERE id = ?`.
  - Formats `created_at` (`"YYYY-MM-DD HH:MM:SS"`) into `"Month YYYY"` (e.g., `"December 2026"`).
  - Returns `{"id": ..., "name": ..., "email": ..., "member_since": ...}` or `None`.
- **`get_summary_stats(user_id: int) -> dict`** (Subagent 2)
  - Queries `COUNT(*)`, `COALESCE(SUM(amount), 0.0)`, and the top category (`GROUP BY category ORDER BY SUM(amount) DESC, COUNT(*) DESC LIMIT 1`).
  - Returns `{"total_spent": 0.0, "transaction_count": 0, "top_category": "—"}` when the user has no expenses.
- **`get_recent_transactions(user_id: int, limit: int = 10) -> list[dict]`** (Subagent 1)
  - Queries `SELECT date, description, category, amount FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?`.
  - Returns a list of dicts (empty list if no expenses).
- **`get_category_breakdown(user_id: int) -> list[dict]`** (Subagent 3)
  - Queries `SELECT category AS name, SUM(amount) AS amount FROM expenses WHERE user_id = ? GROUP BY category ORDER BY amount DESC`.
  - Computes integer `pct` values that sum to `100` by rounding each category and adjusting the largest category (`index 0`) to absorb any rounding remainder.
  - Returns `[]` if the user has no expenses.

---

### Application Routes & Sections (`app.py`)

#### [MODIFY] [app.py](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/app.py)
Divide the profile data-loading logic into three isolated sections so each subagent edits only its assigned block:

1. **Subagent 1 — Transaction History Section**
   - Imports `get_recent_transactions` from `database.queries`.
   - Implements `_get_profile_transactions(user_id: int)` (attaching `badge_class = f"cat-badge--{tx['category'].lower()}"` for `profile.html`).
2. **Subagent 2 — Summary Stats Section**
   - Imports `get_user_by_id` and `get_summary_stats` from `database.queries`.
   - Implements `_get_profile_summary(user_id: int)` returning user identity (`name`, `email`, `initials`, `member_since`) and summary stats (`total_spent`, `transaction_count`, `top_category`).
3. **Subagent 3 — Category Breakdown Section**
   - Imports `get_category_breakdown` from `database.queries`.
   - Implements `_get_profile_categories(user_id: int)` (attaching `percent = cat["pct"]` and `bar_class = f"cat-fill--{cat['name'].lower()}"` for `profile.html`).
4. **Integration in `profile()`**
   - `GET /profile` checks `session.get("user_id")`, calls the three section helpers, handles missing user (`session.clear()` + redirect to `/login`), and passes all real context variables to `render_template("profile.html", ...)`.

---

### Templates & Styles

#### [MODIFY] [profile.html](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/templates/profile.html)
- Remove `"Sample preview"` hint under Top category and `"Sample data"` tags from Category Breakdown and Recent Transactions.
- Keep ₹ currency formatting (`₹{{ "%.2f"|format(...) }}`).
- Add empty-state blocks when `category_breakdown` is empty or `recent_transactions` is empty.

#### [MODIFY] [profile.css](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/static/css/profile.css)
- Add `.cat-fill--entertainment` and `.cat-fill--other` using existing CSS variables (no hardcoded hex values).
- Add `.profile-empty-state` styling using `var(--ink-muted)` / `var(--font-sans)`.

---

### Tests

#### [NEW] [test_backend_connection.py](file:///Users/apple/Downloads/SVNIT/claude%20start/expense-tracker/tests/test_backend_connection.py)
- **Unit tests** for `get_user_by_id`, `get_summary_stats`, `get_recent_transactions`, and `get_category_breakdown` (with seeded/test user expenses and with a brand-new user with 0 expenses, using a temporary SQLite DB).
- **Route tests** via Flask `app.test_client()`:
  - `GET /profile` unauthenticated → `302` redirect to `/login`.
  - `GET /profile` authenticated as `demo@spendly.com` → `200`, contains `"Demo User"`, `"demo@spendly.com"`, `"₹"`, `311.14`, `8`, `"Bills"`, all 7 categories, newest-first transaction order.
  - `GET /profile` authenticated as a new user with 0 expenses → `200`, shows `₹0.00`, `0`, `"—"`, and empty states.

---

## Verification Plan

### Automated Tests
Run unit and route tests using `pytest` (or `python3 -m unittest` if `pytest` is not installed in `venvv`):
```bash
./venvv/bin/python -m pytest tests/test_backend_connection.py -v
```

### Manual Verification
1. Start/reload the Flask app (`python3 app.py` on port `5001`).
2. Visit `/profile` while logged out → confirm redirect to `/login`.
3. Log in as `demo@spendly.com` / `demo123` → confirm `/profile` shows `"Demo User"`, `₹311.14`, `8` expenses, `"Bills"` top category, 7-category breakdown summing to 100%, and newest-first transactions.
4. Register a new user at `/register`, log in, and visit `/profile` → confirm `0` expenses, `₹0.00`, `"—"`, and clean empty states.
