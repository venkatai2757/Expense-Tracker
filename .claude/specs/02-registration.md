# Spec 02 — User Registration

## Overview

- This step turns the existing stub `GET /register` route into a working registration form that handles both GET and POST.
- The form accepts four fields: `name`, `email`, `password` and `confirm_password`.
- On a valid submission, a new row is inserted into `users`, a success message is flashed, and the user is redirected to `/login`.
- On an invalid submission, the form is shown again with a flashed error message.
- Registration is the entry point for every authenticated feature: login, profile and expense tracking all need a registered user.

## Depends on

- Step 01 — Database setup
  - `users` table (`id`, `name`, `email`, `password_hash`, `created_at`) with a UNIQUE constraint on `email`
  - `get_db()` helper in `database/db.py`

## Routes

- `GET /register` — render the registration form — public
  - Already exists as a stub; upgrade it rather than adding a new route
- `POST /register` — process the form, validate input, insert the user, redirect to `/login` — public
  - Handled by the same `register()` view function as GET

## Database changes

- No new tables or columns.
- The existing `users` table covers all requirements.
- Add one new helper to `database/db.py`:
  - `create_user(name, email, password)`
    - Hashes `password` with `werkzeug.security.generate_password_hash`
    - Inserts one row into `users` with a parameterised query
    - Commits the transaction and closes the connection
    - Returns the new user's `id`
    - Raises `sqlite3.IntegrityError` if the email is already taken (UNIQUE constraint); the error is not caught inside the helper

## Templates

- Modify `templates/register.html`:
  - Set the form action to `url_for('register')` with `method="post"`, replacing the hardcoded `/register`
  - Make sure every input has a `name` attribute: `name`, `email`, `password`, `confirm_password`
  - Add a new "Confirm password" input (`id` and `name` = `confirm_password`), styled like the existing password field
  - Add a block that shows flashed error messages, for example:
    - "All fields are required"
    - "Passwords do not match"
    - "Email already registered"
  - Use the existing `auth-error` styling for the flash block
  - On re-render after an error, keep the entered `name` and `email` values; never pre-fill the password fields
  - Keep the existing visual design unchanged
  - Keep extending `base.html`

## Files to change

- `app.py`
  - Upgrade `register()` to accept GET and POST
  - Add validation, flash and redirect logic
  - Set `app.secret_key`
- `database/db.py`
  - Add the `create_user()` helper
- `templates/register.html`
  - Wire up the form action and method, add the confirm-password field, and show flashed messages

## Files to create

- None

## New dependencies

- None
- Uses `werkzeug.security` (already installed)
- Uses Flask's built-in `flash`, `redirect`, `url_for`, `request` and `abort`

## Rules for implementation

- No SQLAlchemy or ORMs.
- Parameterised queries only; never use f-strings or string formatting in SQL.
- Hash passwords with `werkzeug.security.generate_password_hash`; never store plaintext.
- `app.secret_key` must be set in `app.py` for `flash()` to work (a hardcoded dev string is fine for now).
- Strip leading and trailing whitespace from `name` and `email` before validating.
- Server-side validation must run in this order and stop at the first failure:
  1. All fields are non-empty
  2. `password` equals `confirm_password`
  3. Email is not already registered (catch `sqlite3.IntegrityError` from `create_user()`)
- On any validation failure: re-render the form with a flashed error; do not redirect.
- On success: flash a success message and redirect to `url_for('login')`.
- Use `abort(405)` if an unsupported HTTP method reaches the route.
- All templates must extend `base.html`.
- Use CSS variables; never hardcode hex values.
- Use `url_for()` for every internal link; never hardcode URLs.

## Definition of done

- [ ] `GET /register` renders the registration form without errors
- [ ] Submitting with all valid fields creates a new user in `users` and redirects to `/login`
- [ ] Submitting with mismatched passwords re-renders the form with an error, and nothing is inserted
- [ ] Submitting with an already-registered email re-renders the form with "Email already registered"
- [ ] Submitting with any empty field re-renders the form with a validation error
- [ ] Password is stored as a hash, never plaintext, which can be checked by inspecting `spendly.db`
- [ ] No duplicate user is created on repeated valid submissions with the same email
