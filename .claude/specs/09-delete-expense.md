# Spec 09 — Delete Expense

## Overview

- Step 09 lets a logged-in user permanently delete one of their own expenses directly from the profile transaction table.
- A "Delete" button on each row submits a POST request to `/expenses/<id>/delete`.
- The handler checks ownership, removes the row from the database and redirects back to `/profile`.
- There is no separate confirmation page. A browser `confirm()` dialog on the form's submit handler prevents accidental deletions.
- The existing `get_expense_by_id` helper from Step 08 is reused for the ownership check; no new lookup functions are needed.
- Only one new helper is added: `delete_expense` in `database/queries.py`.

## Depends on

- Step 01 — Database setup (`expenses` table exists)
- Step 03 — Login / Logout (`session["user_id"]` is set and enforced)
- Step 05 — Profile page renders transactions (the delete button lives there)
- Step 06 — Profile page has a flash message block (used for the success message)
- Step 08 — Edit Expense
  - `get_expense_by_id` is available
  - The "Actions" column already exists in the profile transactions table
  - `get_recent_transactions` already returns each expense's `id`

## Routes

- `POST /expenses/<int:id>/delete` — check ownership, delete the expense row, redirect to `/profile` — logged-in only
- No GET handler; a plain GET to this URL must return 405 (Method Not Allowed)
- Handled by the existing `delete_expense(id)` view function in `app.py`, renamed if needed so it does not clash with the imported query helper of the same name (see Files to change)

## Database changes

- No new tables or columns.
- The `expenses` table already has every column needed.

## Templates

- Modify `templates/profile.html`:
  - Inside the existing "Actions" `<td>` on each transaction row, add a delete form:
    - A `<form>` with `method="POST"` and `action="{{ url_for(<delete endpoint>, id=tx.id) }}"`, which resolves to `/expenses/<id>/delete`; never a hardcoded path
    - `style="display:inline"` on the `<form>` tag is the one permitted exception to the no-inline-styles rule; it is a layout utility, not a design value
    - `onsubmit="return confirm('Delete this expense?')"` on the `<form>` tag, so the browser asks for confirmation before submitting
    - A `<button type="submit">` with `class="btn-delete"` and the label "Delete"
  - The "Edit" link from Step 08 stays next to the new "Delete" button
  - When the last expense in view is deleted, the existing "No expenses yet" empty state appears

## Files to change

- `database/queries.py`
  - Add `delete_expense(expense_id, user_id)`
    - Runs a parameterised `DELETE FROM expenses WHERE id = ? AND user_id = ?`
    - The two-column `WHERE` clause is the ownership guard
    - Commits and closes the connection before returning
    - Returns the number of rows deleted (1 on success, 0 if nothing matched); never raises for a non-matching row
- `app.py`
  - Import `delete_expense` from `database.queries`
    - The view function is also named `delete_expense`, so either import the helper under an alias or rename the view function
    - If the view is renamed, update the endpoint name used in `url_for()` to match
  - Replace the GET-only placeholder at `/expenses/<int:id>/delete` with a POST-only handler:
    - The route decorator is `@app.route("/expenses/<int:id>/delete", methods=["POST"])`
    - Guard: redirect to `/login` if not logged in
    - Call `get_expense_by_id(id, session["user_id"])`; if it returns `None`, `abort(404)`
    - Call `delete_expense(id, session["user_id"])`
    - Flash "Expense deleted."
    - Redirect to `url_for("profile")`
- `templates/profile.html` — add the delete form inside the existing Actions `<td>`
- `static/css/style.css`
  - Add a `.btn-delete` style that uses a danger-colour CSS variable (for example a red-toned `--color-danger`)
  - Define the variable in `:root` if it does not exist yet; never hardcode hex values in the rule itself
  - Include hover and focus states, so the button looks consistent next to the "Edit" link

## Files to create

- `tests/test_delete_expense.py`

## New dependencies

- None

## Rules for implementation

- No SQLAlchemy or ORMs; raw `sqlite3` only, through `get_db()`.
- Parameterised queries only; never string-format values into SQL.
- `PRAGMA foreign_keys = ON` must be enabled on every connection (already handled in `get_db()`).
- `delete_expense` must scope its `DELETE` to `id = ? AND user_id = ?`. This is the ownership guard that stops one user deleting another user's expense.
- `user_id` always comes from `session["user_id"]`, never from the form or URL.
- The route must only accept POST; a plain GET to the URL must return 405.
- Unauthenticated access must redirect to `/login` (302).
- If the expense does not exist or belongs to another user, return 404, with the same response for both cases.
- After a successful deletion, redirect to `url_for("profile")`; do not render a template.
- The only permitted inline style is `style="display:inline"` on the delete `<form>` tag. No hex colours or design values may be inlined anywhere.
- Use CSS variables; never hardcode hex values.
- All templates extend `base.html`.
- Currency must always display as ₹, never £ or $.
- Use `url_for()` for every internal link and form action; never hardcode paths.

## Tests to write

- File: `tests/test_delete_expense.py`
- Tests run against an isolated temporary database (same approach as the earlier test files), never the real `spendly.db`.
- Fixtures create a second user with their own expense for the ownership tests.

### Unit tests

| Function | Input | Expected output |
|---|---|---|
| `delete_expense` | Valid `expense_id`, correct `user_id` | Returns 1; the row is removed from the DB |
| `delete_expense` | Valid `expense_id`, wrong `user_id` | Returns 0; the row stays in the DB; no error raised |
| `delete_expense` | Non-existent `expense_id` | Returns 0; no error raised; DB unchanged |

### Route tests

- `POST /expenses/<id>/delete` when not logged in → redirects to `/login` (302); row still exists
- `POST /expenses/<id>/delete` when logged in, own expense → redirects to `/profile` (302); the row no longer exists in the database
- `POST /expenses/<id>/delete` when logged in, another user's expense → returns 404; the row still exists in the database
- `POST /expenses/<id>/delete` when logged in, non-existent id → returns 404
- `GET /expenses/<id>/delete`, logged in or not → returns 405 (Method Not Allowed); row still exists
- `GET /profile` when logged in → each transaction row contains a delete form whose action is `/expenses/<id>/delete` for that row's id

## Definition of done

- [ ] `POST /expenses/<id>/delete` while logged out redirects to `/login`
- [ ] POSTing to `/expenses/<id>/delete` for a non-existent or another user's expense returns 404
- [ ] `GET /expenses/<id>/delete` returns 405
- [ ] Clicking "Delete" on a transaction row and confirming in the browser dialog removes that expense from the database
- [ ] After deletion, the user is redirected to `/profile` and the deleted expense no longer appears in the transaction list
- [ ] Cancelling the browser `confirm()` dialog does not submit the form and leaves the expense intact
- [ ] Each transaction row in the profile table shows both "Edit" and "Delete" actions
- [ ] All tests in `tests/` pass, including the existing backend, add-expense and edit-expense tests
