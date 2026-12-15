import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

# spendly.db lives in the project root (one level above this package).
DB_PATH = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spendly.db")
)


def get_db():
    """Open a connection to spendly.db with dict-style rows and foreign keys on."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the users and expenses tables if they do not exist yet."""
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT    NOT NULL,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL    NOT NULL,
                category    TEXT    NOT NULL,
                date        TEXT    NOT NULL,
                description TEXT,
                created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a new user with a hashed password and return the new user's id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the users row with this email, or None if there is no match."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and 8 sample expenses, but only into an empty users table."""
    conn = get_db()
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return

        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        )
        user_id = cursor.lastrowid

        # Days 1-8 exist in every month, so these dates are always valid.
        today = date.today()
        sample_expenses = [
            (user_id, 12.50, "Food",          date(today.year, today.month, 1).isoformat(), "Lunch at the cafe"),
            (user_id, 35.00, "Transport",     date(today.year, today.month, 2).isoformat(), "Monthly bus pass"),
            (user_id, 149.00, "Bills",        date(today.year, today.month, 3).isoformat(), "Electricity bill"),
            (user_id, 25.00, "Health",        date(today.year, today.month, 4).isoformat(), "Pharmacy visit"),
            (user_id, 15.00, "Entertainment", date(today.year, today.month, 5).isoformat(), "Movie tickets"),
            (user_id, 80.00, "Shopping",      date(today.year, today.month, 6).isoformat(), "New running shoes"),
            (user_id, 19.99, "Other",         date(today.year, today.month, 7).isoformat(), "Stationery"),
            (user_id,  9.75, "Food",          date(today.year, today.month, 8).isoformat(), "Groceries top-up"),
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            sample_expenses,
        )
        conn.commit()
    finally:
        conn.close()
