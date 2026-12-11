# Spec 05 — Backend Routes for Profile Page

## Overview

- Step 05 replaces all hardcoded data in the `/profile` route with live queries against the SQLite database.
- The profile page currently renders a static demo user, fixed summary stats, a hand-typed transaction list and a hardcoded category breakdown.
- This step connects those four sections to real data, so every logged-in user sees their own expenses.
- Three parallel subagents handle the three independent data concerns before they are combined into the single `/profile` route:
  - Transaction history (`get_recent_transactions`)
  - Summary stats (`get_summary_stats`)
  - Category breakdown (`get_category_breakdown`)
- `get_user_by_id` (the user info card) is small and is written during integration.

## Depends on

- Step 01 — Database setup (tables and `get_db()` exist)
  - The seed data must total ₹346.24 across 8 expenses covering all 7 categories, with Bills as the highest category total; the route tests and Definition of Done rely on these values
- Step 02 — Registration (users are stored in the database)
- Step 03 — Login / Logout (`session["user_id"]` is set on login)
- Step 04 — Profile page static UI (the template already renders all four sections)

## Routes

- No new routes.
- The existing `GET /profile` route is changed in place:
  - The authentication guard stays as it is (redirect to `/login` when `session.get("user_id")` is missing)
  - The hardcoded dicts and lists are replaced with calls to the helpers in `database/queries.py`
  - If `get_user_by_id` returns `None` (the session points to a deleted user), clear the session and redirect to `/login`

## Database changes

- No database changes.
- The `users` and `expenses` tables already have every column needed: `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

## Templates

- Modify `templates/profile.html`:
  - Show amounts with the ₹ symbol (Indian Rupee), never £ or $
  - Show all amounts with two decimal places (for example ₹346.24, ₹0.00)
  - All four dynamic sections are already in the template; there are no structural changes, only the Jinja variables they use now hold real data
  - Update variable keys to match the helper output where they differ from Step 04:
    - Category breakdown uses `name`, `amount`, `pct` (Step 04 used `total`, `percent`)
    - Avatar initials are derived from `user.name` in the template or view, since `get_user_by_id` does not return them
  - When the user has no expenses:
    - The transaction table shows a short "No expenses yet" message instead of rows
    - The category breakdown shows an empty state instead of bars
- Category badges keep using CSS classes, not inline colours.

## Files to change

- `app.py`
  - Replace the hardcoded data in `profile()` with calls to the new query helpers in `database/queries.py`
  - Pass the results to `profile.html` as `user`, `stats`, `expenses` and `categories`
- `templates/profile.html`
  - Make sure the ₹ symbol is used for all currency display
  - Align variable keys with the helper output and add the empty states

## Files to create

- `database/queries.py` — pure query helpers with no Flask imports, one function per data concern:
  - `get_user_by_id(user_id)`
    - Returns a dict with `name`, `email`, `member_since`
    - Returns `None` if no user has that id
  - `get_summary_stats(user_id)`
    - Returns a dict with `total_spent`, `transaction_count`, `top_category`
  - `get_recent_transactions(user_id, limit=10)`
    - Returns a list of dicts, each with `date`, `description`, `category`, `amount`
    - Ordered newest first by `date`, with `id` descending as a tie-breaker for equal dates
  - `get_category_breakdown(user_id)`
    - Returns a list of dicts, each with `name`, `amount`, `pct`
    - `pct` is the percentage of the total, rounded to the nearest integer
    - Ordered by `amount` descending
- `tests/test_backend_connection.py` — unit and route tests listed below

## New dependencies

- None
- `pytest` and `pytest-flask` are already in `requirements.txt`

## Rules for implementation

- No SQLAlchemy or ORMs; raw `sqlite3` only, through `get_db()`.
- Parameterised queries only; never string-format values into SQL.
- `PRAGMA foreign_keys = ON` must be enabled on every connection (already handled in `get_db()`).
- Do the aggregation in SQL (`SUM`, `COUNT`, `GROUP BY`) rather than in Python loops.
- Currency must always display as ₹, never £ or $.
- `member_since` must come from `users.created_at`, formatted as "Month YYYY" (for example "January 2026").
- `pct` values in the category breakdown must sum to 100:
  - Use integer rounding
  - Adjust the largest category so it absorbs any rounding remainder
- If a user has no expenses, every helper must return zeros and empty lists and never raise:
  - `get_summary_stats` returns `{"total_spent": 0, "transaction_count": 0, "top_category": "—"}`
  - `get_recent_transactions` and `get_category_breakdown` return `[]`
- `total_spent` and category `amount` values are rounded to 2 decimal places to avoid floating-point noise.
- Every helper in `database/queries.py` must call `get_db()` itself and close the connection before returning.
- Helpers return plain dicts and lists, not `sqlite3.Row` objects.
- Use CSS variables; never hardcode hex values.
- No inline styles.
- All templates extend `base.html`.

## Tests to write

- File: `tests/test_backend_connection.py`
- Tests must run against an isolated temporary database (for example by pointing the database path at a pytest `tmp_path` and calling `init_db()` and `seed_db()`), never the real `spendly.db`.

### Unit tests

| Function | Input | Expected output |
|---|---|---|
| `get_user_by_id` | Valid seed user id | Dict with `name` "Demo User", `email` "demo@spendly.com", `member_since` in "Month YYYY" format |
| `get_user_by_id` | Non-existent id (e.g. 9999) | `None` |
| `get_summary_stats` | User id with expenses (seed user) | `total_spent` 346.24, `transaction_count` 8, `top_category` "Bills" |
| `get_summary_stats` | User id with no expenses | `{"total_spent": 0, "transaction_count": 0, "top_category": "—"}` |
| `get_recent_transactions` | User id with expenses (seed user) | List ordered newest first; every item has `date`, `description`, `category`, `amount` |
| `get_recent_transactions` | User id with no expenses | `[]` |
| `get_category_breakdown` | User id with expenses (seed user) | List ordered by `amount` descending; every `pct` is an integer; `pct` values sum to 100 |
| `get_category_breakdown` | User id with no expenses | `[]` |

### Route tests

- `GET /profile` when not logged in
  - Redirects to `/login` with status 302
- `GET /profile` logged in as the seed user
  - Returns 200
  - Response contains "Demo User"
  - Response contains "demo@spendly.com"
  - Response contains the ₹ symbol
  - Total spent matches the sum of all seed expenses (₹346.24)
  - Transaction count is 8
  - Top category is "Bills" (highest single-category total)
  - Transaction list appears newest first
  - Category breakdown contains all 7 categories

## Definition of done

- [ ] Logging in as `demo@spendly.com` / `demo123` shows "Demo User" and "demo@spendly.com" on the profile page from the database, not from hardcoded strings
- [ ] Total spent on the profile page equals ₹346.24
- [ ] Transaction count shown is 8
- [ ] Top category shown is "Bills"
- [ ] Transaction list shows 8 rows, newest date first
- [ ] Category breakdown shows 7 categories with percentages that add up to 100%
- [ ] All amounts on the page show the ₹ symbol
- [ ] Registering a brand-new user and visiting `/profile` shows ₹0.00 total spent, 0 transactions and an empty category breakdown, with no errors
- [ ] All tests in `tests/test_backend_connection.py` pass
