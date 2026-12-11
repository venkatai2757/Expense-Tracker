# Spec 07 — Add Expense

## Overview

- Step 07 lets a logged-in user submit a new expense through a dedicated form page at `/expenses/add`.
- The route already exists as a GET placeholder; this step upgrades it to a full GET + POST handler.
- Validated data is inserted into the `expenses` table, and the user is redirected back to the profile page on success.
- A reusable `insert_expense()` query helper is added to `database/queries.py`.
- To reach the form, users get:
  - An "Add Expense" button on `profile.html`
  - An "Add Expense" link in the `base.html` navbar

## Depends on

- Step 01 — Database setup (`expenses` table exists with all required columns; fixed category list defined)
- Step 03 — Login / Logout (`session["user_id"]` is set and checked)
- Step 04 / 05 — The profile page exists and is the natural redirect target after saving
- Step 06 — The profile page already has a flash message block, used for the success message

## Routes

- `GET /expenses/add` — render the add-expense form — logged-in only
- `POST /expenses/add` — validate and insert the new expense — logged-in only
- Both methods are handled by the existing `add_expense()` view function, so `url_for("add_expense")` keeps working.

## Database changes

- No database changes.
- The `expenses` table already has every column needed: `id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

## Templates

- Create `templates/add_expense.html`:
  - Extends `base.html`
  - Form with `method="POST"` and `action="{{ url_for('add_expense') }}"` (resolves to `/expenses/add`; never a hardcoded path)
  - Fields:
    - `amount` — number input, `step="0.01"`, `min="0.01"`, required, labelled with ₹
    - `category` — `<select>` with exactly 7 fixed options: Food, Transport, Bills, Health, Entertainment, Shopping, Other
      - Options are rendered from the category list passed in by `app.py`, not typed out by hand
    - `date` — `<input type="date">`, required, defaults to today's date (computed in `app.py`)
    - `description` — text input, optional, `maxlength="200"`
  - A submit button labelled "Save Expense" and a cancel link back to `url_for("profile")`
  - A flash / error message block that shows validation errors
  - On failure, previously submitted values are filled back in, including the selected category
  - Styles use the existing auth or form classes and CSS variables only
- Modify `templates/profile.html`:
  - Add an "Add Expense" button or link to `url_for("add_expense")` near the transaction table heading
- Modify `templates/base.html`:
  - Add an "Add Expense" link to `url_for("add_expense")` in the navbar, shown only when `session.user_id` is set

## Files to change

- `app.py`
  - Replace the GET-only placeholder at `/expenses/add` with a GET + POST handler:
    - Both methods: redirect to `/login` if not logged in
    - GET: render `add_expense.html` with the category list and today's date as the default
    - POST: read the form fields, validate them, call `insert_expense()`, flash "Expense added." and redirect to `url_for("profile")`
  - Keep the fixed category list in one place (a single constant) and use it both for the `<select>` options and for validation
- `database/queries.py`
  - Add `insert_expense(user_id, amount, category, date, description)`
    - Inserts one row with a parameterised query
    - Commits and closes the connection before returning
    - Returns the new expense's `id`
- `templates/profile.html` — add the "Add Expense" button
- `templates/base.html` — add the "Add Expense" navbar link for logged-in users

## Files to create

- `templates/add_expense.html`
- `tests/test_add_expense.py`

## New dependencies

- None

## Rules for implementation

- No SQLAlchemy or ORMs; raw `sqlite3` only, through `get_db()`.
- Parameterised queries only; never string-format values into SQL.
- `PRAGMA foreign_keys = ON` must be enabled on every connection (already handled in `get_db()`).
- Unauthenticated access to both `GET` and `POST /expenses/add` must redirect to `/login`.
- `user_id` always comes from `session["user_id"]`, never from the form.
- Validation rules for POST, checked in this order:
  1. `amount`
     - Required
     - Must be a float greater than 0; parse with `float()` and catch `ValueError`
     - Reject `nan` and `inf`
     - Round to 2 decimal places before storing
  2. `category`
     - Required
     - Must be one of the 7 fixed categories; reject anything else
  3. `date`
     - Required
     - Must be a valid `YYYY-MM-DD` date; parse with `datetime.strptime`
  4. `description`
     - Optional
     - Strip whitespace; store `None` if blank
     - Reject values longer than 200 characters
- On any validation error, re-render the form (status 200) with the error message and the previously submitted values filled in.
- After a successful insert, redirect to `url_for("profile")`; do not render the form again.
- Currency must always display as ₹, never £ or $.
- Use CSS variables; never hardcode hex values.
- No inline styles.
- All templates extend `base.html`.
- Use `url_for()` for every internal link; never hardcode paths.

## Tests to write

- File: `tests/test_add_expense.py`
- Tests run against an isolated temporary database (same approach as `tests/test_backend_connection.py`), never the real `spendly.db`.

### Unit tests

| Function | Input | Expected output |
|---|---|---|
| `insert_expense` | Valid `user_id`, `amount=50.0`, `category="Food"`, `date="2026-03-20"`, `description="Lunch"` | Row inserted; querying the DB returns the new row with matching values; a new `id` is returned |
| `insert_expense` | Valid `user_id`, `amount=50.0`, `category="Food"`, `date="2026-03-20"`, `description=None` | Row inserted with `description` stored as NULL |

### Route tests

- `GET /expenses/add` when not logged in → redirects to `/login` (302)
- `GET /expenses/add` when logged in → returns 200
  - Response contains the category `<select>` with all 7 options
  - Response contains a form with method POST
- `POST /expenses/add` when not logged in → redirects to `/login` (302); no row inserted
- `POST /expenses/add` when logged in, valid data (`amount=50.0`, `category=Food`, `date=2026-03-20`, `description=Lunch`) → redirects to `/profile` (302); the new expense row exists in the DB for the test user
- `POST /expenses/add` when logged in, missing amount → returns 200; response contains an error message
- `POST /expenses/add` when logged in, `amount=0` → returns 200; response contains an error message
- `POST /expenses/add` when logged in, non-numeric amount → returns 200; response contains an error message
- `POST /expenses/add` when logged in, invalid category (not in the fixed list) → returns 200; response contains an error message
- `POST /expenses/add` when logged in, invalid date string → returns 200; response contains an error message
- `POST /expenses/add` when logged in, no description → redirects to `/profile` (302); row inserted with `description` = NULL
- For every rejected submission, the number of expense rows for the user is unchanged

## Definition of done

- [ ] Visiting `/expenses/add` while logged out redirects to `/login`
- [ ] Visiting `/expenses/add` while logged in shows a form with amount, category, date and description fields
- [ ] The category dropdown contains exactly: Food, Transport, Bills, Health, Entertainment, Shopping, Other
- [ ] Submitting a valid expense redirects to `/profile`, and the new expense appears in the transaction list
- [ ] Submitting with a missing or zero amount re-renders the form with an error, keeping the previously entered values
- [ ] Submitting with an invalid category re-renders the form with an error
- [ ] Submitting with an invalid date re-renders the form with an error
- [ ] Submitting without a description saves the expense with no error
- [ ] The "Add Expense" button on the profile page goes to `/expenses/add`
- [ ] The navbar shows the "Add Expense" link when logged in
- [ ] All tests in `tests/test_add_expense.py` and `tests/test_backend_connection.py` pass
