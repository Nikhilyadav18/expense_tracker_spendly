# Spec: Login and Logout

## Overview
Implement user authentication with login and logout using Flask sessions so registered users (including the seeded demo user) can sign in to Spendly and sign out securely. This feature turns the static `/login` page and placeholder `/logout` route into working session-based authentication, enabling protected routes and user-scoped features in subsequent steps (starting with Step 04: Profile).

## Depends on
- Step 01: Database Setup (`database/db.py` with `get_db()`, `init_db()`, `seed_db()`, and the `users` table)
- Step 02: Registration (`POST /register` creating users with `werkzeug.security.generate_password_hash`)

## Routes
- `GET /login` — render the sign-in form (`templates/login.html`) with status 200; if already logged in (`session.get("user_id")`), redirect to `/` (`landing`) — public
- `POST /login` — clean and validate `email` and `password` on the server, look up the user by email, verify the password against `password_hash` using `check_password_hash`, store `user_id` and `user_name` in `session`, and redirect to `/` (`landing`, or `/dashboard` once implemented in a later step) on success; on failure re-render `login.html` with an error message and status 400 — public
- `GET /logout` — clear `session` and redirect to `/` (`landing`) — logged-in (safe to visit when logged out)

## Database changes
No database changes. The `users` table in `database/db.py` already defines `id`, `name`, `email` (`UNIQUE NOT NULL`), `password_hash` (`NOT NULL`), and `created_at`.

## Templates
- Create: None (`templates/login.html` and `templates/base.html` already exist)
- Modify: `templates/login.html`
  - Form must use `method="post"` and `action="{{ url_for('login') }}"`
  - Input names must be `email` and `password`
  - Show the error message when `error` is set
  - Preserve submitted `email` on error (`value="{{ email or '' }}"`); never refill `password`
- Modify: `templates/base.html`
  - Update `.nav-links` to check `session.get("user_id")`:
    - When logged in: show a link to `/profile` and a `Sign out` link to `{{ url_for('logout') }}`
    - When logged out: show `Sign in` (`{{ url_for('login') }}`) and `Get started` (`{{ url_for('register') }}`)

## Files to change
- `app.py` — configure `app.secret_key` (via `os.environ.get("SECRET_KEY")` with a local dev fallback), update `/login` to handle `GET` and `POST`, implement `/logout`
- `database/db.py` — add `get_user_by_email(email: str)` using parameterised SQL and closing the connection in `finally`
- `templates/login.html` — form `action`, `method`, preserved `email` value, and error display
- `templates/base.html` — session-aware navigation links

## Files to create
- None

## New dependencies
No new dependencies. `flask` (`session`), `os`, and `werkzeug.security` (`check_password_hash`) are already available.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend base.html
- Use relative paths, never file:/// links or absolute paths
- Close database connections in a `finally` block
- Clean `email` with `request.form.get("email", "").strip().lower()` and read `password = request.form.get("password", "")` without stripping
- Return a generic error (`"Invalid email or password."`) when the email is not found or the password does not match, so account existence is not disclosed

## Definition of done
- [ ] `GET /login` renders `templates/login.html` with status 200 when logged out
- [ ] Submitting valid credentials (including `demo@spendly.com` / `demo123`) sets `session["user_id"]` and redirects to `/` (`landing`)
- [ ] Submitting an email with leading/trailing spaces or uppercase letters still matches the lowercase stored email
- [ ] Submitting a missing `email` or `password` returns 400 with an error message and does not crash
- [ ] Submitting an unregistered email or wrong password returns 400 with `"Invalid email or password."`, preserves `email`, and leaves `password` empty
- [ ] Visiting `GET /login` while already logged in redirects to `/` (`landing`)
- [ ] Visiting `GET /logout` clears the session and redirects to `/` (`landing`)
- [ ] Navbar in `base.html` shows `Sign out` and `Profile` when logged in, and `Sign in` and `Get started` when logged out
- [ ] All SQL uses `?` placeholders and no ORM is used
