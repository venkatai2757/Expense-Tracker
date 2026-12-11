# Spec 08 — Edit Expense

## Overview

- Step 08 lets a logged-in user edit any of their own expenses through a pre-filled form at `/expenses/<id>/edit`.
- The GET handler loads the existing expense from the database and renders the form with its current values.
- The POST handler validates the submission and updates the row in place.
- Ownership is enforced: a user can only edit expenses that belong to them.
- Two new query helpers are added to `database/queries.py`:
  - `get_expense_by_id`
  - `update_expense`
- The transactions table in `profile.html` gains an "Edit" link per row, so `get_recent_transactions` must also return each expense's `id`.

## Depends on

- Step 01 — Database setup (`expenses` table exists with all required columns)
- Step 03 — Login / Logout (`session["user_id"]` is set and enforced)
- Step 05 — Profile page renders transactions (the edit link lives there)
- Step 06 — Profile page has a flash message block (used for the success message)
- Step 07 — Add Expense
  - Sets the form pattern this step follows
  - Provides the fixed category constant and validation rules this step reuses

## Routes

- `GET /expenses/<int:id>/edit` — render the edit form pre-filled with the existing expense values — logged-in only
- `POST /expenses/<int:id>/edit` — validate and save the updated expense — logged-in only
- Both methods are handled by the existing `edit_expense(id)` view function, so `url_for("edit_expense", id=...)` keeps working.

## Database changes

- No new tables or columns.
- All required columns already exist in `expenses`: `id`, `user_id`, `amount`, `category`, `date`, `description`.

## Templates

- Create `templates/edit_expense.html`:
  - Extends `base.html`
  - Form with `method="POST"` and `action="{{ url_for('edit_expense', id=expense.id) }}"` (resolves to `/expenses/<id>/edit`; never a hardcoded path)
  - Fields (the same as `add_expense.html`, all pre-filled with current values):
    - `amount` — number input, `step="0.01"`, `min="0.01"`, required, pre-filled, labelled with ₹
    - `category` — `<select>` with exactly 7 fixed options rendered from the shared category list, with the current value pre-selected
    - `date` — `<input type="date">`, required, pre-filled with the current value
    - `description` — text input, optional, `maxlength="200"`, pre-filled (empty when stored as NULL)
  - A submit button labelled "Save Changes" and a cancel link back to `url_for("profile")`
  - An error message block; on a validation failure, the form shows the submitted values, not the original ones
  - Styles reuse the form classes from `add_expense.html` and CSS variables only
- Modify `templates/profile.html`:
  - Add an "Actions" column header to the transactions table `<thead>`
  - Add an "Edit" link cell to each row, pointing to `url_for("edit_expense", id=tx.id)`
  - Widen the "No expenses yet" empty-state row to cover the new column

## Files to change

- `database/queries.py`
  - Add `get_expense_by_id(expense_id, user_id)`
    - Fetches a single expense row only if it belongs to the given user
    - Scopes the query to `id = ? AND user_id = ?`
    - Returns a dict with `id`, `amount`, `category`, `date`, `description`
    - Returns `None` if the expense is not found or `user_id` does not match
  - Add `update_expense(expense_id, user_id, amount, category, date, description)`
    - Runs a parameterised `UPDATE` scoped to `id = ? AND user_id = ?` for ownership safety
    - Commits and closes the connection before returning
    - Returns the number of rows affected (1 on success, 0 if nothing matched); never raises for a non-matching row
  - Change `get_recent_transactions`
    - Add `id` to the `SELECT` column list and to each returned dict, so templates can build edit links
    - Ordering, `limit` and date-filter behaviour stay unchanged
- `app.py`
  - Import `get_expense_by_id` and `update_expense` from `database.queries`
  - Replace the GET-only placeholder at `/expenses/<int:id>/edit` with a full GET + POST handler:
    - The route decorator accepts both methods: `methods=["GET", "POST"]`
    - Both methods: redirect to `/login` if not logged in
    - Both methods: call `get_expense_by_id(id, session["user_id"])` first; `abort(404)` if it returns `None`, before any validation
    - GET: render `edit_expense.html` with `expense` and the category list
    - POST: read the form fields and validate them (same rules as Step 07)
      - On success: call `update_expense`, flash "Expense updated." and redirect to `url_for("profile")`
      - On failure: re-render the form with errors and the submitted values
  - Move the Step 07 validation into one shared helper used by both the add and edit routes, so the rules cannot drift apart
- `templates/profile.html`
  - Add `<th>Actions</th>` to the table header
  - Add an "Edit" link cell to each transaction row

## Files to create

- `templates/edit_expense.html`
- `tests/test_edit_expense.py`

## New dependencies

- None

## Rules for implementation

- No SQLAlchemy or ORMs; raw `sqlite3` only, through `get_db()`.
- Parameterised queries only; never string-format values into SQL.
- `PRAGMA foreign_keys = ON` must be enabled on every connection (already handled in `get_db()`).
- `get_expense_by_id` must scope its query to `id = ? AND user_id = ?`, and return `None` if the expense is not found or the ownership check fails.
- `update_expense` must also include `user_id = ?` in its `WHERE` clause as a second ownership guard.
- `user_id` always comes from `session["user_id"]`, never from the form or URL.
- The edit form never changes `user_id`, `id` or `created_at`.
- Unauthenticated access to both GET and POST must redirect to `/login`.
- If the expense does not exist or belongs to another user, return 404. Use the same response for both cases, so another user's expense IDs are not revealed.
- Validation rules for POST (the same as Step 07, Add Expense):
  1. `amount`
     - Required
     - Must be a float greater than 0; parse with `float()` and catch `ValueError`
     - Reject `nan` and `inf`
     - Round to 2 decimal places
  2. `category`
     - Required
     - Must be one of the 7 fixed categories; reject anything else
  3. `date`
     - Required
     - Must be a valid `YYYY-MM-DD` string; parse with `datetime.strptime`
  4. `description`
     - Optional
     - Strip whitespace; store `None` if blank
     - Reject values longer than 200 characters
- On any validation error, re-render the form (status 200) with the error message and the submitted (not original) values filled in; the database row stays unchanged.
- After a successful update, redirect to `url_for("profile")`; do not render the form again.
- Currency must always display as ₹, never £ or $.
- Use CSS variables; never hardcode hex values.
- No inline styles.
- All templates extend `base.html`.
- Use `url_for()` for every internal link; never hardcode paths.

## Tests to write

- File: `tests/test_edit_expense.py`
- Tests run against an isolated temporary database (same approach as the earlier test files), never the real `spendly.db`.
- Fixtures create a second user with their own expense for the ownership tests.

### Unit tests

| Function | Input | Expected output |
|---|---|---|
| `get_expense_by_id` | Valid `expense_id`, correct `user_id` | Returns the matching row as a dict-like object with `id`, `amount`, `category`, `date`, `description` |
| `get_expense_by_id` | Valid `expense_id`, wrong `user_id` | `None` |
| `get_expense_by_id` | Non-existent `expense_id` | `None` |
| `update_expense` | Valid `expense_id`, correct `user_id`, new `amount=99.0` | Returns 1; the DB row shows `amount` 99.0 |
| `update_expense` | Valid `expense_id`, wrong `user_id` | Returns 0; DB row unchanged; no error raised |
| `get_recent_transactions` | User id with expenses | Every item includes an `id` key matching its DB row |

### Route tests

- `GET /expenses/<id>/edit` when not logged in → redirects to `/login` (302)
- `GET /expenses/<id>/edit` when logged in, own expense → returns 200
  - Response contains the form pre-filled with the current values
  - The `<select>` has the correct category pre-selected
- `GET /expenses/<id>/edit` when logged in, another user's expense → returns 404
- `GET /expenses/<id>/edit` when logged in, non-existent id → returns 404
- `POST /expenses/<id>/edit` when not logged in → redirects to `/login` (302); row unchanged
- `POST /expenses/<id>/edit` when logged in, valid data → redirects to `/profile` (302); the updated values are in the database
- `POST /expenses/<id>/edit` when logged in, another user's expense → returns 404; that user's row unchanged
- `POST /expenses/<id>/edit` when logged in, missing amount → returns 200; response contains an error message
- `POST /expenses/<id>/edit` when logged in, `amount=0` → returns 200; response contains an error message
- `POST /expenses/<id>/edit` when logged in, non-numeric amount → returns 200; response contains an error message
- `POST /expenses/<id>/edit` when logged in, invalid category → returns 200; response contains an error message
- `POST /expenses/<id>/edit` when logged in, invalid date string → returns 200; response contains an error message
- `POST /expenses/<id>/edit` when logged in, no description → redirects to `/profile` (302); row updated with `description` = NULL
- For every rejected submission, the DB row keeps its original values
- `GET /profile` when logged in → each transaction row contains a link to `/expenses/<id>/edit` for that row's id

## Definition of done

- [ ] Visiting `/expenses/<id>/edit` while logged out redirects to `/login`
- [ ] Visiting `/expenses/<id>/edit` for a non-existent or another user's expense returns 404
- [ ] Visiting `/expenses/<id>/edit` while logged in shows a form pre-filled with the expense's current values
- [ ] The category dropdown has the correct category pre-selected
- [ ] Submitting valid changes redirects to `/profile`, and the updated values appear in the transaction list
- [ ] Submitting with a missing or zero amount re-renders the form with an error, keeping the submitted values
- [ ] Submitting with an invalid category re-renders the form with an error
- [ ] Submitting with an invalid date re-renders the form with an error
- [ ] Submitting without a description saves the expense with no error
- [ ] Each row in the profile transaction table has an "Edit" link pointing to the correct URL
- [ ] All tests in `tests/` pass, including the existing add-expense and backend-connection tests
