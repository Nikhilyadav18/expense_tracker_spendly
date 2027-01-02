# Spec: Advanced Analytics

## Overview
Step 10 replaces the "Coming Soon" placeholder on `/analytics` with a full Advanced Analytics dashboard for logged-in users, styled in the exact visual theme of the Coming Soon card (soft paper gradient backdrop, elevated rounded white cards, forest-sage gradient accents, corner SVG flourishes, and pill badges). It gives users deeper visibility into their spending beyond `/profile` through date-range filtering, key spending metrics (total spent, average expense, daily average, highest expense), a monthly spending trend chart, category distribution breakdown, day-of-week spending patterns, and top individual expenses.

## Depends on
- Step 1: Database setup (`expenses` table exists)
- Step 3: Login and Logout (`session["user_id"]` is set and checked)
- Step 5: Backend routes for profile page (`database/queries.py` helpers and `get_category_breakdown`)
- Step 6: Date filter for profile page (`_parse_iso_date`, `_compute_date_presets`, `_resolve_profile_date_filter`)

## Routes
- `GET /analytics` — render the Advanced Analytics dashboard for the logged-in user with optional `date_from` and `date_to` query parameters — logged-in only (redirects to `/login` if unauthenticated)

## Database changes
No database changes. The `expenses` table already has all required columns:
`id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

## Templates
- Create: No new templates required
- Modify: `templates/analytics.html`
  - Keep the `.analytics-page` theme wrapper, corner accent SVGs, forest-sage gradient badge/icon styling, and `base.html` inheritance
  - Add a header card with the "Insights" / "Analytics" pill badge, title, and date-range filter bar (presets: `This Month`, `Last 3 Months`, `Last 6 Months`, `All Time`, plus custom `date_from`/`date_to` inputs)
  - Add a 4-card KPI summary grid: Total Spent, Average Expense, Daily Average, and Highest Expense
  - Add a Monthly Spending Trend card with proportional bar visualization (`YYYY-MM` grouped totals and counts)
  - Add a Category Breakdown card showing per-category totals, transaction counts, percentages, and proportional progress bars
  - Add a Day-of-Week Spending card showing spending across Monday–Sunday with the peak spending day highlighted
  - Add a Top Expenses card listing up to 5 largest expenses in the selected period with category badges, `₹` amounts, and links to edit
  - Add a themed empty state card when no expenses exist in the selected range, with a link to `/expenses/add` (and a reset link if filtered)

## Files to change
- `database/queries.py` — add parameterised analytics query helpers scoped to `user_id` and optional `(date_from, date_to)`:
  - `get_analytics_summary(user_id, date_from=None, date_to=None)` — returns `total_spent`, `transaction_count`, `avg_expense`, `daily_avg`, `active_days`, and `highest_expense` (amount, category, date, description)
  - `get_monthly_spending(user_id, date_from=None, date_to=None)` — returns chronological list of `{month, label, amount, count, pct_of_max}`
  - `get_weekday_spending(user_id, date_from=None, date_to=None)` — returns Monday–Sunday list of `{day_index, day_name, short_name, amount, count, pct_of_max, is_peak}`
  - `get_top_expenses(user_id, limit=5, date_from=None, date_to=None)` — returns top expenses ordered by `amount DESC, date DESC, id DESC`
  - Update or reuse `get_category_breakdown` (or add count support via `get_analytics_category_breakdown`) so category rows include transaction counts
- `app.py` — update `@app.route("/analytics")` to:
  - Require `session.get("user_id")` (redirect to `/login` if missing)
  - Resolve `date_from` / `date_to` and `active_preset` using `_resolve_profile_date_filter` and `_compute_date_presets`
  - Query analytics summary, monthly trend, category breakdown, weekday pattern, and top expenses
  - Render `templates/analytics.html` with all analytics context
- `templates/analytics.html` — replace Coming Soon placeholder content with the themed Advanced Analytics dashboard
- `static/css/analytics.css` — extend the Coming Soon theme using CSS variables (never hardcoded hex values) for the analytics header, filter bar, KPI cards, monthly bar chart, category breakdown, weekday pattern, top expenses list, and responsive layout

## Files to create
- `tests/test_analytics.py` — unit tests for analytics queries and route tests for `GET /analytics`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Passwords hashed with werkzeug (unchanged; applies project-wide)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use relative paths, never `file:///` links or absolute paths
- Currency must always display as `₹` — never `£` or `$`
- All queries must be scoped by `WHERE user_id = ?` so users only see their own expenses

## Definition of done
- [ ] Requesting `GET /analytics` while logged out redirects to `/login`
- [ ] Requesting `GET /analytics` while logged in renders the Advanced Analytics dashboard with the Coming Soon visual theme
- [ ] KPI cards accurately show Total Spent (`₹`), Average Expense (`₹`), Daily Average (`₹`), and Highest Expense for the logged-in user only
- [ ] Monthly Spending Trend displays monthly totals and proportional bars for the user's expenses
- [ ] Category Breakdown displays per-category `₹` totals, counts, and percentages summing to 100%
- [ ] Day-of-Week Spending displays Monday–Sunday totals and highlights the peak day
- [ ] Top Expenses lists up to 5 largest expenses with links to `/expenses/<id>/edit`
- [ ] Date presets (`This Month`, `Last 3 Months`, `Last 6 Months`, `All Time`) and custom `date_from`/`date_to` filters update all analytics sections, and invalid ranges (`date_from > date_to`) flash an error and fall back to All Time
- [ ] Empty state renders cleanly when the user has 0 expenses (or 0 in the filtered range)
- [ ] All tests in `tests/test_analytics.py` and the existing test suite pass
