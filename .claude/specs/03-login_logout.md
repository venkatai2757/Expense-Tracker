# Spec 03 — Login and Logout

## Overview

- This step turns the `/login` stub into a working GET + POST handler that:
  - checks the submitted email and password against the `users` table
  - stores the logged-in user's id in `session["user_id"]`
  - redirects to the landing page (until a dashboard route exists)
- It also implements `/logout`, which clears the session and redirects to `/`.
- After this step the app can tell logged-in users apart from guests.
- This is a prerequisite for every expense feature (profile, add, edit, delete).

## Depends on

- Step 01 — Database Setup
  - `users` table with `email` and `password_hash` columns
  - `get_db()` helper
  - Seeded demo user `demo@spendly.com` / `demo123`
- Step 02 — Registration
  - `create_user()` and werkzeug password hashing in place
  - `app.secret_key` set in `app.py` (required by `flask.session` and `flash()`)
  - At least one registered user to log in with

## Routes

- `GET /login` — render the login form — public
- `POST /login` — validate credentials, set the session, redirect — public
  - Handled by the same `login()` view function as GET
- `GET /logout` — clear the session, redirect to `/` — public (no login required)

## Database changes

- No schema changes.
- The `users` table from Step 01 already stores `email` and `password_hash`.
- Add one new helper to `database/db.py`:
  - `get_user_by_email(email)`
    - Queries `users` by `email` with a parameterised query
    - Returns the matching row (`sqlite3.Row`), or `None` if there is no match
    - Closes its connection before returning
    - Must live in `database/db.py`, not inline in the route

## Templates

- Modify `templates/login.html`:
  - Keep the POST form with `email` and `password` fields, each with a matching `name` attribute
  - Set the form action to `url_for('login')` with `method="post"`, replacing the hardcoded `/login`
  - Replace the `error` variable block with a block that shows flashed messages
    - Shows the "Invalid email or password." error
    - Also shows the success message flashed by registration after its redirect to `/login`
    - Uses the existing `auth-error` styling for errors
  - Keep the link to the registration page, built with `url_for('register')`
  - On re-render after a failed login, keep the entered email; never pre-fill the password
  - Keep the existing visual design unchanged
  - Keep extending `base.html`

## Files to change

- `app.py`
  - Implement `login()` as a GET + POST handler
  - Implement `logout()`
  - Import `session` from Flask and `check_password_hash` from `werkzeug.security`
- `database/db.py`
  - Add the `get_user_by_email()` helper
- `templates/login.html`
  - Wire up the form action and method, and show flashed messages

## Files to create

- None

## New dependencies

- None
- `werkzeug.security.check_password_hash` is already available
- `flask.session` is part of Flask

## Rules for implementation

- No SQLAlchemy or ORMs; use raw `sqlite3` through `get_db()`.
- Parameterised queries only; never use f-strings or string formatting in SQL.
- Verify passwords with `werkzeug.security.check_password_hash`.
- Strip leading and trailing whitespace from `email` before looking it up.
- The session key for the logged-in user must be `session["user_id"]`, stored as an integer.
- Use `flask.session`; do not build a custom session mechanism.
- On a failed login, flash one generic error: "Invalid email or password."
  - Use the same message whether the email is unknown, the password is wrong or a field is empty
  - Never reveal which field was wrong
  - Re-render the login form; do not redirect
- Clear any existing session before setting `session["user_id"]` on a successful login.
- After a successful login, redirect to `url_for("landing")` until a dashboard exists.
- `logout()` must call `session.clear()` and then redirect to `url_for("landing")`.
- All templates must extend `base.html`.
- Use CSS variables; never hardcode hex values.
- Use `url_for()` for every internal link; never hardcode paths.

## Definition of done

- [ ] `GET /login` renders the login form with email and password fields
- [ ] Submitting valid credentials (`demo@spendly.com` / `demo123`) sets `session["user_id"]` and redirects to `/`
- [ ] Submitting a wrong password shows the "Invalid email or password." flash and stays on the login page
- [ ] Submitting an unregistered email shows the same generic error flash
- [ ] `GET /logout` clears the session and redirects to `/`
- [ ] After logout, `session["user_id"]` is no longer present
- [ ] The `/logout` route no longer returns the raw stub string
