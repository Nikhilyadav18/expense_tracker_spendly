# Spendly — Personal Expense Tracker

**Spendly** is a full-stack personal expense tracking web application built with **Flask**, **SQLite**, **Jinja2**, and **vanilla CSS**. It lets users register, sign in, log and manage daily expenses in Indian Rupees (`₹`), filter spending by date ranges, and explore spending patterns through an Advanced Analytics dashboard.

---

## Features

- **User Authentication**: Registration, login, and logout with `werkzeug.security` password hashing and Flask session management.
- **Profile Dashboard (`/profile`)**:
  - Account identity card with initials avatar and member-since date.
  - Summary KPIs: total expenses logged, total spent (`₹`), and top spending category.
  - Category breakdown with proportional progress bars across 7 categories (`Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`).
  - Recent transactions table with inline **Edit** and **Delete** (with confirmation prompt) actions.
- **Date Range Filtering**: Preset filters (**This Month**, **Last 3 Months**, **Last 6 Months**, **All Time**) and custom `From` / `To` date inputs on both `/profile` and `/analytics`.
- **Expense Management**:
  - Add new expenses (`/expenses/add`) with server-side validation for amount (`> ₹0`), category, ISO date (`YYYY-MM-DD`), and optional description (up to 200 characters).
  - Edit existing expenses (`/expenses/<id>/edit`) with strict ownership checks.
  - Delete expenses (`POST /expenses/<id>/delete`) with strict ownership checks and flash toast feedback.
- **Advanced Analytics (`/analytics`)**:
  - Key metrics: Total Spent, Average Expense, Daily Average, and Highest Expense.
  - Monthly Spending Trend bar chart.
  - Category Breakdown with transaction counts and percentage shares.
  - Day-of-Week Spending Pattern highlighting peak spending days.
  - Top 5 largest expenses with quick edit links.
- **Automatic Demo Seeding**: On first run, `init_db()` and `seed_db()` create `expense_tracker.db` with a demo account and 8 sample expenses.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, Flask 3.1.3, Werkzeug 3.1.6 |
| Database | SQLite (`sqlite3`, raw parameterised SQL — no ORM) |
| Frontend | Jinja2 templates, Vanilla CSS (CSS custom properties), Vanilla JS |
| Testing | `pytest 8.3.5`, `pytest-flask 1.3.0` |
| Production WSGI | `gunicorn` |

---

## Project Structure

```text
expense-tracker/
├── app.py                     # Flask application, routes, validation, and session guards
├── requirements.txt           # Python dependencies
├── database/
│   ├── db.py                  # SQLite connection, schema init_db(), seed_db(), user helpers
│   └── queries.py             # Parameterised SQL queries for transactions, stats, and analytics
├── static/
│   ├── css/
│   │   ├── style.css          # Global variables, navbar, footer, toasts, shared components
│   │   ├── landing.css        # Landing page styles
│   │   ├── profile.css        # Profile dashboard styles
│   │   └── analytics.css      # Advanced Analytics dashboard styles
│   ├── images/                # SVG accents and icons
│   └── js/
│       └── main.js            # Client-side UI interactions (e.g. toast dismissal)
├── templates/
│   ├── base.html              # Shared layout with navbar, flash toasts, and footer
│   ├── landing.html           # Public landing page
│   ├── register.html          # User registration form
│   ├── login.html             # User login form
│   ├── profile.html           # User profile, filters, summary, breakdown, transactions
│   ├── analytics.html         # Advanced Analytics dashboard
│   ├── add_expense.html       # Add expense form
│   ├── edit_expense.html      # Edit expense form
│   ├── terms.html             # Terms and Conditions
│   └── privacy.html           # Privacy Policy
├── tests/                     # Automated pytest unit and route tests
└── .agents/specs/             # Feature specifications (01 through 10)
```

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Nikhilyadav18/expense_tracker_spendly.git
cd expense_tracker_spendly
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venvv
source venvv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
python3 app.py
```

The app starts on `http://127.0.0.1:5001` (with `debug=True`).

### Demo Account

When `expense_tracker.db` is initialized for the first time, a demo user is seeded automatically:

- **Email:** `demo@spendly.com`
- **Password:** `demo123`

---

## Routes Reference

| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/` | Public | Landing page |
| `GET`, `POST` | `/register` | Public | Create a new user account |
| `GET`, `POST` | `/login` | Public | Authenticate and start session |
| `GET` | `/logout` | Logged-in | Clear session and redirect to `/` |
| `GET` | `/terms` | Public | Terms and Conditions page |
| `GET` | `/privacy` | Public | Privacy Policy page |
| `GET` | `/profile` | Logged-in | Main dashboard with summary, categories, transactions, and date filter |
| `GET` | `/profile/transactions` | Logged-in | JSON list of recent transactions |
| `GET` | `/profile/summary` | Logged-in | JSON summary stats |
| `GET` | `/profile/categories` | Logged-in | JSON category breakdown |
| `GET` | `/analytics` | Logged-in | Advanced Analytics dashboard with date filtering |
| `GET`, `POST` | `/expenses/add` | Logged-in | Add a new expense |
| `GET`, `POST` | `/expenses/<id>/edit` | Logged-in | Edit an owned expense (`404` if missing or not owned) |
| `POST` | `/expenses/<id>/delete` | Logged-in | Delete an owned expense (`404` if missing or not owned) |

---

## Database Schema

Defined in `database/db.py` using SQLite with foreign keys enabled (`PRAGMA foreign_keys = ON`):

- **`users`**: `id` (PK), `name`, `email` (UNIQUE), `password_hash`, `created_at`
- **`expenses`**: `id` (PK), `user_id` (FK → `users.id`), `amount`, `category`, `date` (`YYYY-MM-DD`), `description`, `created_at`

Supported categories: `Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`.

---

## Running Tests

Run the full test suite (uses isolated temporary SQLite databases via `pytest` fixtures):

```bash
./venvv/bin/python -m pytest -v
```

---

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `SECRET_KEY` | `dev-secret-key-change-in-production` | Flask session signing key (set a strong random value in production) |

---

## Feature Specs

Feature specifications are tracked in `.agents/specs/`:

1. `01-database-setup.md`
2. `02-registration.md`
3. `03-login-and-logout.md`
4. `04-profile-design.md`
5. `05-backend-routes-for-profile-page.md`
6. `06-date-filter-for-profile-page.md`
7. `07-add-expense.md`
8. `08-edit-expense.md`
9. `09-delete-expense.md`
10. `10-advanced-analytics.md`
