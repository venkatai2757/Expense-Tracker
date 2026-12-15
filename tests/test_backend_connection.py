import os
import re
import sqlite3
import tempfile

import pytest

import database.db as db_module

# Point the database at a throwaway file BEFORE importing app: app.py seeds the
# database at import time, and that must never touch the real spendly.db.
_IMPORT_DB = os.path.join(tempfile.mkdtemp(), "import-time.db")
db_module.DB_PATH = _IMPORT_DB

from app import app  # noqa: E402
from database.queries import (  # noqa: E402
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

SEED_USER_ID = 1
SEED_TOTAL = 346.24


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """A fresh, seeded database in tmp_path. The real spendly.db is never used."""
    path = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(path))
    db_module.init_db()
    db_module.seed_db()
    return path


@pytest.fixture
def client(db_path):
    app.config["TESTING"] = True
    return app.test_client()


def login_seed_user(client):
    return client.post(
        "/login", data={"email": "demo@spendly.com", "password": "demo123"}
    )


# ------------------------------------------------------------------ #
# Unit tests: get_user_by_id                                          #
# ------------------------------------------------------------------ #

def test_get_user_by_id_returns_seed_user(db_path):
    user = get_user_by_id(SEED_USER_ID)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert re.fullmatch(r"[A-Z][a-z]+ \d{4}", user["member_since"])


def test_get_user_by_id_missing_returns_none(db_path):
    assert get_user_by_id(9999) is None


# ------------------------------------------------------------------ #
# Unit tests: get_summary_stats                                       #
# ------------------------------------------------------------------ #

def test_summary_stats_seed_user(db_path):
    stats = get_summary_stats(SEED_USER_ID)
    assert stats["total_spent"] == SEED_TOTAL
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Bills"


def test_summary_stats_no_expenses(db_path):
    db_module.create_user("Empty", "empty@example.com", "pw")
    new_id = get_user_by_id_for_email("empty@example.com")
    assert get_summary_stats(new_id) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


# ------------------------------------------------------------------ #
# Unit tests: get_recent_transactions                                 #
# ------------------------------------------------------------------ #

def test_recent_transactions_newest_first(db_path):
    rows = get_recent_transactions(SEED_USER_ID)
    assert len(rows) == 8
    dates = [r["date"] for r in rows]
    assert dates == sorted(dates, reverse=True)
    for r in rows:
        # Step 08 adds "id" for the edit links; the Step 05 keys must still be present.
        assert {"date", "description", "category", "amount"} <= set(r)


def test_recent_transactions_no_expenses(db_path):
    db_module.create_user("Empty", "empty@example.com", "pw")
    assert get_recent_transactions(get_user_by_id_for_email("empty@example.com")) == []


def test_recent_transactions_tie_broken_by_id_desc(db_path):
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (1, 1.0, 'Food', '2026-12-08', 'same-day later row')"
    )
    conn.commit()
    conn.close()
    rows = get_recent_transactions(SEED_USER_ID)
    same_day = [r for r in rows if r["date"] == "2026-12-08"]
    assert same_day[0]["description"] == "same-day later row"


# ------------------------------------------------------------------ #
# Unit tests: get_category_breakdown                                  #
# ------------------------------------------------------------------ #

def test_category_breakdown_seed_user(db_path):
    cats = get_category_breakdown(SEED_USER_ID)
    assert len(cats) == 7
    amounts = [c["amount"] for c in cats]
    assert amounts == sorted(amounts, reverse=True)
    assert all(isinstance(c["pct"], int) for c in cats)
    assert sum(c["pct"] for c in cats) == 100
    assert cats[0]["name"] == "Bills"


def test_category_breakdown_no_expenses(db_path):
    db_module.create_user("Empty", "empty@example.com", "pw")
    assert get_category_breakdown(get_user_by_id_for_email("empty@example.com")) == []


def get_user_by_id_for_email(email):
    conn = sqlite3.connect(str(db_module.DB_PATH))
    try:
        return conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0]
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Route tests                                                         #
# ------------------------------------------------------------------ #

def test_profile_anonymous_redirects_to_login(client):
    r = client.get("/profile")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_profile_seed_user_shows_real_data(client):
    login_seed_user(client)
    r = client.get("/profile")
    assert r.status_code == 200
    html = r.get_data(as_text=True)

    assert "Demo User" in html
    assert "demo@spendly.com" in html
    assert "₹" in html
    assert "346.24" in html
    assert ">8<" in html
    assert ">Bills<" in html

    # Transactions newest first: 12-08 appears before 12-01. Compare only the table,
    # since the filter bar links also contain dates.
    table = html[html.index("<tbody>"):html.index("</tbody>")]
    assert table.index("2026-12-08") < table.index("2026-12-01")

    # All 7 categories appear in the breakdown.
    for name in ["Food", "Transport", "Bills", "Health",
                 "Entertainment", "Shopping", "Other"]:
        assert f'class="category-name">{name}<' in html


def test_profile_new_user_shows_empty_states(client):
    client.post("/register", data={
        "name": "Fresh User",
        "email": "fresh@example.com",
        "password": "pw12345",
        "confirm_password": "pw12345",
    })
    client.post("/login", data={"email": "fresh@example.com", "password": "pw12345"})
    r = client.get("/profile")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "₹0.00" in html
    assert "No expenses yet" in html
    assert 'class="category-bar"' not in html


def test_profile_deleted_user_clears_session_and_redirects(client, db_path):
    login_seed_user(client)
    conn = sqlite3.connect(str(db_path))
    conn.execute("DELETE FROM expenses WHERE user_id = 1")
    conn.execute("DELETE FROM users WHERE id = 1")
    conn.commit()
    conn.close()

    r = client.get("/profile")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    with client.session_transaction() as s:
        assert "user_id" not in s
