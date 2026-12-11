# Spec 06 — Date Filter on Profile Page

## Overview

- Step 06 adds a date-range filter to the existing `/profile` route, so users can narrow the transaction list, summary stats and category breakdown to a specific period.
- The filter runs entirely on two query-string parameters on `GET /profile`: `date_from` and `date_to`. No new routes are needed.
- A compact filter bar lets users pick a range:
  - Four quick-select preset buttons: "This Month", "Last 3 Months", "Last 6 Months", "All Time"
  - Two `<input type="date">` fields for any custom range
- All three data sections must respect the active date filter:
  - Summary stats
  - Recent transactions
  - Category breakdown
- The user info card is not affected by the filter.

## Depends on

- Step 01 — Database setup (`expenses` table with a `date` column stored as `YYYY-MM-DD`)
- Step 04 — Profile page UI (template with all four sections)
- Step 05 — Backend connection
  - `get_summary_stats`, `get_recent_transactions` and `get_category_breakdown` exist in `database/queries.py`
  - They are already wired to the `/profile` route

## Routes

- No new routes.
- The existing `GET /profile` route is changed to read two optional query parameters:
  - `date_from` — ISO date string `YYYY-MM-DD`, inclusive lower bound
  - `date_to` — ISO date string `YYYY-MM-DD`, inclusive upper bound
- The filter only applies when both parameters are present and valid.
- If either parameter is missing, empty or malformed, the route falls back to the unfiltered "All Time" view and never errors.
- The authentication guard from Step 04 stays unchanged.

## Database changes

- No database changes.
- The `expenses.date` column (TEXT, `YYYY-MM-DD`) already supports `BETWEEN` comparison in SQLite, because ISO dates sort correctly as text.

## Templates

- Modify `templates/profile.html`:
  - Add a filter bar section above the summary stats row, containing:
    - Four quick-select preset buttons: "This Month", "Last 3 Months", "Last 6 Months", "All Time"
      - Each is a link to `/profile` built with `url_for("profile", ...)`, using the `date_from` / `date_to` values computed in `app.py`
      - "All Time" passes no query parameters (clean `/profile` URL)
    - A custom range sub-form:
      - `method="get"` with action `url_for("profile")`
      - Two `<input type="date">` fields named `date_from` and `date_to`
      - Pre-filled with the active `date_from` and `date_to` when a filter is applied
      - An "Apply" submit button
    - An active state on the currently applied filter:
      - The matching preset button is highlighted when the active range equals a preset
      - The custom range fields are highlighted when the active range matches no preset
      - "All Time" is highlighted when no filter is applied
  - Add a flash message block (if the page does not already have one) so "Start date must be before end date." is visible
  - No structural changes to any existing section; only the Jinja variables fed into them change when a filter is active
  - Existing empty states from Step 05 ("No expenses yet") also cover an empty filtered range

## Files to change

- `app.py`
  - In the `profile()` view, read `date_from` and `date_to` from `request.args`
  - Check both values are well-formed ISO dates with `datetime.strptime(value, "%Y-%m-%d")`; on `ValueError`, treat the value as absent
  - If only one of the two values is valid, treat both as absent
  - If `date_from` is later than `date_to` after validation, treat both as absent and flash "Start date must be before end date."
  - Compute the preset date ranges in `app.py`, never in the template:
    - "This Month": first day of the current month → today
    - "Last 3 Months": the same day three calendar months ago → today
    - "Last 6 Months": the same day six calendar months ago → today
    - When the earlier month is shorter (for example 31 May → 28/29 February), use the last day of that month
    - "All Time": no dates
  - Work out which filter is active (`this_month`, `last_3_months`, `last_6_months`, `custom` or `all_time`) by comparing the validated range with the presets
  - Pass to the template:
    - The validated `date_from` and `date_to` (or `None`)
    - The preset URL parameters
    - The active filter key
  - Pass `date_from` and `date_to` to each of the three query helpers
- `database/queries.py`
  - `get_summary_stats(user_id, date_from=None, date_to=None)`
    - When both bounds are given, add `AND date BETWEEN ? AND ?` to every expenses query in the function, including the top-category query
    - When they are absent, behave exactly as in Step 05 (unfiltered)
  - `get_recent_transactions(user_id, limit=10, date_from=None, date_to=None)`
    - Same pattern; newest-first ordering and `limit` stay unchanged
  - `get_category_breakdown(user_id, date_from=None, date_to=None)`
    - Same pattern; percentages are calculated against the filtered total, and the logic that makes them sum to 100 stays unchanged
  - `get_user_by_id` is unchanged
- `templates/profile.html` — add the filter bar and flash block (see Templates)
- `static/css/profile.css` — add styles for the filter bar, the custom range form and the active preset state, using CSS variables only

## Files to create

- None

## New dependencies

- None
- `datetime` and `calendar` are in the Python standard library; no `python-dateutil`

## Rules for implementation

- No SQLAlchemy or ORMs; raw `sqlite3` only, through `get_db()`.
- Parameterised queries only; never string-format dates into SQL. Use `?` placeholders for the date-range bounds as well.
- Date validation in `app.py`: use `datetime.strptime(value, "%Y-%m-%d")`; on `ValueError`, treat the value as absent (no filter).
- Build preset links with `url_for("profile", date_from=..., date_to=...)`, never as hardcoded URL strings in the template.
- When `date_from` and `date_to` are both absent, all three query helpers must behave exactly as in Step 05 (unfiltered).
- If `date_from` is later than `date_to` after validation, treat both as absent and flash "Start date must be before end date."
- A malformed date falls back silently: no flash, no error page.
- The "All Time" preset must pass no query parameters (clean `/profile` URL).
- Preset dates must be calculated in `app.py`, not in the template.
- Base "today" on the server's local date, computed once per request so every preset uses the same value.
- Use CSS variables; never hardcode hex values.
- No inline styles.
- All templates extend `base.html`.
- Use `url_for()` for every internal link; never hardcode paths.

## Definition of done

- [ ] Visiting `/profile` with no query params returns the same data as Step 05 (unfiltered, all expenses)
- [ ] Clicking "This Month" filters all three sections to the current calendar month only
- [ ] Clicking "Last 3 Months" filters to expenses in the 3-month window ending today
- [ ] Clicking "Last 6 Months" filters to expenses in the 6-month window ending today
- [ ] Clicking "All Time" removes any active filter and shows all expenses
- [ ] Submitting a custom range with a valid `date_from` and `date_to` shows only expenses in that range in all three sections
- [ ] Submitting a range where `date_from` is later than `date_to` shows a flash error and falls back to the unfiltered view
- [ ] Submitting a malformed date (e.g. `date_from=not-a-date`) does not crash the app and silently falls back to the unfiltered view
- [ ] The active preset button or custom range fields show which filter is applied
- [ ] All amounts still show the ₹ symbol whatever the active filter
- [ ] A user with no expenses in the selected range sees ₹0.00 total spent, 0 transactions and an empty category breakdown, with no errors
- [ ] Existing tests in `tests/test_backend_connection.py` still pass
