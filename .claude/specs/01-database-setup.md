# Spec 01 — Database Setup

## 1. Overview

This step replaces the stub in `database/db.py` with a working SQLite implementation. It defines the connection helper, creates the schema, and seeds development data.

It is the foundational step of Spendly. Every later feature reads from or writes to this database:

- **Authentication** (register, login, logout) stores and looks up rows in `users`.
- **Profile** shows the logged-in user's details and spending summary.
- **Expense tracking** (add, edit, delete, filter) works on rows in `expenses`.

None of these features can be built until this layer exists.

## 2. Depends on

None. This is the first step and has no prerequisites.

## 3. Routes

- No new routes are added in this step.
- The existing routes in `app.py` (`/`, `/register`, `/login`, `/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`) stay exactly as they are.

## 4. Database Schema

The database file is `spendly.db` in the project root.

### Table A: `users`

| Column          | SQLite Type | Constraints                              |
|-----------------|-------------|------------------------------------------|
| `id`            | INTEGER     | PRIMARY KEY, AUTOINCREMENT               |
| `name`          | TEXT        | NOT NULL                                 |
| `email`         | TEXT        | NOT NULL, UNIQUE                         |
| `password_hash` | TEXT        | NOT NULL                                 |
| `created_at`    | TEXT        | NOT NULL, DEFAULT `CURRENT_TIMESTAMP`    |

### Table B: `expenses`

| Column        | SQLite Type | Constraints                                                        |
|---------------|-------------|--------------------------------------------------------------------|
| `id`          | INTEGER     | PRIMARY KEY, AUTOINCREMENT                                         |
| `user_id`     | INTEGER     | NOT NULL, FOREIGN KEY → `users(id)`                                |
| `amount`      | REAL        | NOT NULL                                                           |
| `category`    | TEXT        | NOT NULL (must be one of the fixed categories in Section 10)       |
| `date`        | TEXT        | NOT NULL, format **YYYY-MM-DD** (e.g. `2026-12-05`)                |
| `description` | TEXT        | Optional (nullable)                                                |
| `created_at`  | TEXT        | NOT NULL, DEFAULT `CURRENT_TIMESTAMP`                              |

## 5. Functions to Implement (database/db.py)

| Function    | Responsibility                                                                                                                                                                                                                                                                                                              |
|-------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `get_db()`  | Opens a connection to `spendly.db` in the project root. Sets `row_factory = sqlite3.Row`. Runs `PRAGMA foreign_keys = ON`. Returns the connection.                                                                                                                                                                        |
| `init_db()` | Creates the `users` and `expenses` tables with `CREATE TABLE IF NOT EXISTS`. Safe to call many times; existing tables and data are left alone.                                                                                                                                                                              |
| `seed_db()` | Checks whether `users` already has any rows; if it does, returns early without changes. Otherwise inserts one demo user (name: `Demo User`, email: `demo@spendly.com`, password: `demo123` hashed with werkzeug) and 8 sample expenses linked to that user. The expenses cover all 7 categories, with dates spread across the current month. |

## 6. Changes to app.py

- Import `get_db`, `init_db` and `seed_db` from `database.db`.
- On startup, call `init_db()` and then `seed_db()` inside `app.app_context()`.
- The database must be created and seeded before any route is served.

## 7. Files to Change

- `database/db.py`
- `app.py`

## 8. Files to Create

None. (`spendly.db` is created at runtime, not committed to the repository.)

## 9. Dependencies

- No new pip packages.
- Use `sqlite3` from the Python standard library.
- Use `werkzeug.security`; werkzeug is already listed in `requirements.txt`.

## 10. Categories (Fixed List)

- Food
- Transport
- Bills
- Health
- Entertainment
- Shopping
- Other

These seven values are the only valid categories.

## 11. Rules for Implementation

- No ORM and no SQLAlchemy; use raw `sqlite3` only.
- Parameterized queries only (`?` placeholders). Never build SQL with string formatting, f-strings or concatenation.
- Run `PRAGMA foreign_keys = ON` on every connection.
- Store `amount` as REAL, not INTEGER.
- Hash passwords with `generate_password_hash` from `werkzeug.security`. Never store plain-text passwords.
- `seed_db()` must be idempotent (safe to call many times).
- Dates must always be stored as `YYYY-MM-DD`.

## 12. Expected Behavior

### Function behavior

| Function    | When called correctly                                                                                                                                                            |
|-------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `get_db()`  | Returns an open `sqlite3.Connection` to `spendly.db`. Rows can be read by column name (`row["email"]`). Foreign keys are enforced on that connection.                               |
| `init_db()` | Creates `spendly.db` if it is missing and makes sure both tables exist with the schema in Section 4. Calling it again does not raise an error and does not change existing data.       |
| `seed_db()` | On an empty database, inserts exactly 1 demo user and 8 expenses. On a database that already has users, it inserts nothing. Running it several times never creates duplicates.       |

### Constraints the database must enforce

| Constraint                    | Effect                                                                 |
|-------------------------------|------------------------------------------------------------------------|
| `users.email` UNIQUE          | Two users cannot share the same email.                                 |
| NOT NULL columns              | Required fields cannot be left empty.                                  |
| `expenses.user_id` FOREIGN KEY| An expense must belong to a user that exists.                          |
| DEFAULT `CURRENT_TIMESTAMP`   | `created_at` is filled in automatically when a row is inserted.        |

## 13. Error Handling Expectations

| Scenario                                         | Expected result                                                                         |
|--------------------------------------------------|-----------------------------------------------------------------------------------------|
| Inserting a user whose email already exists      | `sqlite3.IntegrityError` (UNIQUE constraint failed: `users.email`).                     |
| Inserting an expense with a `user_id` that does not exist | `sqlite3.IntegrityError` (FOREIGN KEY constraint failed).                       |
| Inserting a row with a missing NOT NULL value    | `sqlite3.IntegrityError` (NOT NULL constraint failed).                                  |
| Malformed or invalid SQL                         | The `sqlite3` error is raised, not silently ignored, so the cause is clear while debugging. |

## 14. Definition of Done

- [ ] Database file `spendly.db` is created in the project root on app startup
- [ ] Both `users` and `expenses` tables exist with the correct schema and constraints
- [ ] Demo user (`demo@spendly.com`) exists with a hashed password
- [ ] 8 sample expenses exist covering all 7 categories
- [ ] No duplicate seed data after repeated runs
- [ ] App starts without errors
- [ ] Foreign key enforcement works (an expense with an invalid `user_id` is rejected)
- [ ] All queries use parameterized SQL
