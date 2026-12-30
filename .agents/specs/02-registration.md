# Spec: Registration

## Overview
Implement user registration so new visitors can create a Spendly account with their full name, email address, and password. This feature turns the existing static `/register` page into a working account-creation flow backed by SQLite, enabling subsequent authentication (Step 3: Login and Logout) and user-scoped expense tracking.

## Depends on
- Step 01: Database Setup (`database/db.py` with `get_db()`, `init_db()`, and the `users` table)

## Routes
- `GET /register` — render the registration form (`templates/register.html`) with status 200 — public
- `POST /register` — clean and validate the form input on the server, hash the password, insert the user, and redirect to `/login` on success; on failure re-render `register.html` with an error message and status 400 — public

## Database changes
No database changes. The `users` table already defines `id`, `name`, `email` (`UNIQUE NOT NULL`), `password_hash` (`NOT NULL`), and `created_at`.

## Templates
- Create: None (`templates/register.html` already exists)
- Modify: `templates/register.html`
  - Form must use `method="post"` and `action="{{ url_for('register') }}"`
  - Input names must be exactly `name`, `email`, `password`, and `confirm_password`
  - Show the error message when `error` is set
  - Keep submitted values after an error (`value="{{ name or '' }}"`, `value="{{ email or '' }}"`); never refill `password` or `confirm_password`

## Files to change
- `app.py` — update `/register` to accept `GET` and `POST`, clean and validate input, hash the password, handle duplicate email, and redirect
- `database/db.py` — add `create_user(name, email, password_hash)`; all SQL lives here
- `templates/register.html` — form attributes, error display, and preserved values

## Files to create
- None

## New dependencies
No new dependencies. `re` and `sqlite3` are in the standard library, and `werkzeug` is already in `requirements.txt`.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries (`?` placeholders) only
- Hash passwords with `werkzeug.security.generate_password_hash`, only after all validation passes
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Close database connections in a `finally` block (`with conn:` alone does not close the connection)
- Never log or display the password or confirm password

## Server-side validation
The server is the only authority. Never rely on `required`, `type="email"`, or `minlength` in HTML.

### Reading and cleaning input
- `name = request.form.get("name", "").strip()`
- `email = request.form.get("email", "").strip().lower()`
- `password = request.form.get("password", "")` — never strip or change it
- `confirm_password = request.form.get("confirm_password", "")` — never strip or change it

### Checks (run in order, stop at the first failure)
| Field | Rule | Error message |
|---|---|---|
| name | not empty | Please enter your name. |
| name | 2 to 100 characters | Name must be 2 to 100 characters. |
| name | `name.isprintable()` | Name contains invalid characters. |
| email | not empty | Please enter your email. |
| email | at most 254 characters | Email is too long. |
| email | `re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)` | Please enter a valid email. |
| password | not empty | Please enter a password. |
| password | 8 to 128 characters | Password must be 8 to 128 characters. |
| password | not only spaces | Password cannot be only spaces. |
| confirm_password | not empty | Please confirm your password. |
| confirm_password | matches `password` | Passwords do not match. |

### Duplicate email
- Catch `sqlite3.IntegrityError` from `create_user()`
- Show: "An account with this email already exists."
- Do not rely only on a check before inserting

## Out of scope
- Login, sessions, and logout (Step 3)
- Email verification
- CSRF protection and rate limiting (add before any public deployment)

## Definition of done
- [ ] `GET /register` renders the form with status 200
- [ ] A valid submission adds exactly one row with a hashed password and redirects to `/login`
- [ ] The stored email is trimmed and lowercase
- [ ] A missing `name`, `email`, `password`, or `confirm_password` field returns 400, not a crash
- [ ] A 1-character or 101-character name is rejected
- [ ] `abc`, `a@b`, and `a b@x.com` are rejected as email
- [ ] A 7-character, 129-character, or all-spaces password is rejected
- [ ] A mismatched `password` and `confirm_password` is rejected with 400 and adds no row
- [ ] An existing email in any letter case adds no row and shows an error
- [ ] After an error, `name` and `email` stay filled and `password` and `confirm_password` are empty
- [ ] No rejected request adds a row to `users`
- [ ] All SQL uses `?` placeholders and no ORM is used