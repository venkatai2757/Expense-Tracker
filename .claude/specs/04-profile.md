# Spec 04 — Profile Page (Hardcoded UI)

## Overview

- This step replaces the `/profile` stub with a fully designed profile page that shows static, hardcoded data.
- The goal is to set up the complete UI layout before real DB queries are wired up in Step 05.
- The page has four sections:
  - User info card
  - Summary stats
  - Transaction history table
  - Category breakdown
- Building the UI first lets the team check the design on its own and makes sure the template is ready for the backend step.
- The context variable names chosen here (`user`, `stats`, `expenses`, `categories`) become the contract that Step 05 fills with real data.

## Depends on

- Step 01 — Database setup (schema must exist)
- Step 02 — Registration (user accounts must be creatable)
- Step 03 — Login + Logout (`session["user_id"]` must be set on login; `/profile` must be a protected route)

## Routes

- `GET /profile` — render the profile page — logged-in only
  - Redirect to `/login` if `session.get("user_id")` is missing

## Database changes

- No database changes.
- The existing `users` and `expenses` tables are enough.
- No DB queries in this step; all data is hardcoded.

## Templates

- Create `templates/profile.html`, a full profile page that extends `base.html`.
- It must contain four sections, in this order:
  1. User info card
     - Avatar circle showing the user's initials
     - Name, email and member-since date
     - All values hardcoded
  2. Summary stats row
     - Total spent (shown with the ₹ symbol)
     - Number of transactions
     - Top category
     - All values hardcoded
  3. Transaction history table
     - Columns: date, description, category badge, amount
     - At least 3 hardcoded rows
     - Dates shown in `YYYY-MM-DD` form, as stored by Step 01
     - Each category badge uses a per-category CSS class (for example a `badge` class plus a category modifier such as `badge-food`)
  4. Category breakdown
     - Per-category totals as a simple list or progress-bar rows
     - At least 3 hardcoded categories
     - Bar widths set through CSS classes or the HTML `value` / `max` attributes of a `<progress>` element, never inline `style`
- Modify `templates/base.html` so the navbar shows the logged-in state:
  - When `session.user_id` is set: show the user's name linking to `url_for('profile')` and a "Log out" link to `url_for('logout')`
  - When it is not set: keep the existing "Sign in" and "Get started" links
  - The name comes from the `user` context variable when the page provides it, falling back to a generic "Profile" label on other pages
- Add the profile layout, stat cards, table, badge and breakdown styles to `static/css/style.css`, using only existing or new CSS variables.

## Files to change

- `app.py`
  - Replace the `/profile` stub with a real view function that:
    - redirects unauthenticated users to `/login`
    - passes hardcoded context variables to `profile.html`:
      - `user` — dict with `name`, `email`, `initials`, `member_since`
      - `stats` — dict with `total_spent`, `transaction_count`, `top_category`
      - `expenses` — list of dicts with `date`, `description`, `category`, `amount`
      - `categories` — list of dicts with `name`, `total`, `percent`
- `templates/base.html`
  - Show the logged-in navbar state (username + logout link)
- `static/css/style.css`
  - Add the styles for the profile page and category badges

## Files to create

- `templates/profile.html`

## New dependencies

- None

## Rules for implementation

- No SQLAlchemy or ORMs; use raw `sqlite3` through `get_db()` if a DB call is ever needed.
- Parameterised queries only; never string-format SQL.
- Authentication guard: check `session.get("user_id")`; if it is missing, `redirect(url_for("login"))`.
- All data passed to the template must be hardcoded Python dicts and lists in `app.py`; no DB queries in this step.
- Hardcoded categories must come from the fixed list in Step 01 (Food, Transport, Bills, Health, Entertainment, Shopping, Other).
- Hardcoded stats must agree with the hardcoded expenses (the total matches the row amounts, and the count matches the number of rows).
- Use CSS variables; never hardcode hex values.
- No inline styles anywhere in `profile.html`.
- All templates must extend `base.html`.
- Category badges must use a CSS class, not inline colour styles.
- Use `url_for()` for every internal link; never hardcode paths.

## Definition of done

- [ ] Visiting `/profile` without being logged in redirects to `/login`
- [ ] Visiting `/profile` while logged in returns HTTP 200
- [ ] The page shows a user info card with a name and email
- [ ] The page shows at least three summary stat values (total spent, transaction count, top category)
- [ ] The page shows a transaction history table with at least three hardcoded rows
- [ ] The page shows a category breakdown section with at least three categories
- [ ] The navbar shows the logged-in state (username + logout link)
- [ ] No hex colour values appear in `profile.html`, only CSS variables
