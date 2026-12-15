import os
import re
import sqlite3
import tempfile

import pytest

import database.db as db_module

# Same as the other test modules: keep the import-time seed off the real spendly.db.
db_module.DB_PATH = os.path.join(tempfile.mkdtemp(), "import-time.db")

from app import app  # noqa: E402
from database.queries import (  # noqa: E402
    get_expense_by_id,
    get_recent_transactions,
    insert_expense,
    update_expense,
)

SEED_USER_ID = 1
ORIGINAL = {"amount": 12.5, "category": "Food", "date": "2026-12-01", "description": "Lunch at the cafe"}


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(path))
    db_module.init_db()
    db_module.seed_db()
    return path


@pytest.fixture
def other_user(db_path):
    """A second user with one expense, for ownership tests."""
    db_module.create_user("Other User", "other@example.com", "otherpw")
    conn = sqlite3.connect(str(db_path))
    other_id = conn.execute("SELECT id FROM users WHERE email = 'other@example.com'").fetchone()[0]
    conn.close()
    expense_id = insert_expense(other_id, 40.0, "Shopping", "2026-12-02", "Other's shirt")
    return {"user_id": other_id, "expense_id": expense_id}


@pytest.fixture
def client(db_path):
    app.config["TESTING"] = True
    return app.test_client()


def login(client):
    client.post("/login", data={"email": "demo@spendly.com", "password": "demo123"})


def row(db_path, expense_id):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(
            "SELECT user_id, amount, category, date, description FROM expenses WHERE id = ?",
            (expense_id,),
        ).fetchone()
    finally:
        conn.close()


VALID = {"amount": "20", "category": "Transport", "date": "2026-12-10", "description": "Taxi"}


# ------------------------------------------------------------------ #
# Unit tests                                                          #
# ------------------------------------------------------------------ #

def test_get_expense_by_id_own_expense(db_path):
    expense = get_expense_by_id(1, SEED_USER_ID)
    assert set(expense) == {"id", "amount", "category", "date", "description"}
    assert expense["amount"] == 12.5 and expense["category"] == "Food"


def test_get_expense_by_id_wrong_user_is_none(db_path, other_user):
    assert get_expense_by_id(other_user["expense_id"], SEED_USER_ID) is None


def test_get_expense_by_id_missing_is_none(db_path):
    assert get_expense_by_id(9999, SEED_USER_ID) is None


def test_update_expense_own_row(db_path):
    changed = update_expense(1, SEED_USER_ID, 99.0, "Food", "2026-12-01", "Lunch at the cafe")
    assert changed == 1
    assert row(db_path, 1)[1] == 99.0


def test_update_expense_wrong_user_changes_nothing(db_path, other_user):
    before = row(db_path, other_user["expense_id"])
    changed = update_expense(other_user["expense_id"], SEED_USER_ID, 1.0, "Food", "2026-12-01", None)
    assert changed == 0
    assert row(db_path, other_user["expense_id"]) == before


def test_recent_transactions_include_ids(db_path):
    conn = sqlite3.connect(str(db_path))
    expected = {r[0]: r[1] for r in conn.execute("SELECT id, date FROM expenses WHERE user_id = 1")}
    conn.close()
    rows = get_recent_transactions(SEED_USER_ID)
    assert all("id" in r for r in rows)
    assert {r["id"]: r["date"] for r in rows} == expected


# ------------------------------------------------------------------ #
# Route tests: GET                                                    #
# ------------------------------------------------------------------ #

def test_get_edit_anonymous_redirects(client):
    r = client.get("/expenses/1/edit")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_get_edit_own_expense_prefilled(client):
    login(client)
    html = client.get("/expenses/1/edit").get_data(as_text=True)
    assert 'value="12.5"' in html
    assert 'value="2026-12-01"' in html
    assert 'value="Lunch at the cafe"' in html
    assert '<option value="Food" selected>' in html


def test_get_edit_other_users_expense_is_404(client, other_user):
    login(client)
    assert client.get(f"/expenses/{other_user['expense_id']}/edit").status_code == 404


def test_get_edit_missing_is_404(client):
    login(client)
    assert client.get("/expenses/9999/edit").status_code == 404


# ------------------------------------------------------------------ #
# Route tests: POST                                                   #
# ------------------------------------------------------------------ #

def test_post_edit_anonymous_redirects_and_changes_nothing(client, db_path):
    before = row(db_path, 1)
    r = client.post("/expenses/1/edit", data=VALID)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert row(db_path, 1) == before


def test_post_edit_valid_updates_and_redirects(client, db_path):
    login(client)
    r = client.post("/expenses/1/edit", data=VALID)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/profile")
    assert row(db_path, 1) == (SEED_USER_ID, 20.0, "Transport", "2026-12-10", "Taxi")


def test_post_edit_success_message_on_profile(client):
    login(client)
    client.post("/expenses/1/edit", data=VALID)
    assert "Expense updated." in client.get("/profile").get_data(as_text=True)


def test_post_edit_other_users_expense_is_404_and_unchanged(client, db_path, other_user):
    login(client)
    before = row(db_path, other_user["expense_id"])
    r = client.post(f"/expenses/{other_user['expense_id']}/edit", data=VALID)
    assert r.status_code == 404
    assert row(db_path, other_user["expense_id"]) == before


def test_post_edit_no_description_stores_null(client, db_path):
    login(client)
    data = {**VALID}
    data.pop("description")
    r = client.post("/expenses/1/edit", data=data)
    assert r.status_code == 302
    assert row(db_path, 1)[4] is None


@pytest.mark.parametrize("override, expected_message", [
    ({"amount": ""}, "Amount is required."),
    ({"amount": "0"}, "Amount must be greater than 0."),
    ({"amount": "abc"}, "Amount must be a number."),
    ({"category": "Travel"}, "Please choose a valid category."),
    ({"date": "not-a-date"}, "Date must be a valid date."),
])
def test_post_edit_validation_errors_keep_row_and_show_submitted(client, db_path, override, expected_message):
    login(client)
    before = row(db_path, 1)
    r = client.post("/expenses/1/edit", data={**VALID, **override})
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert expected_message in html
    assert row(db_path, 1) == before


def test_post_edit_error_shows_submitted_values_not_original(client):
    login(client)
    html = client.post("/expenses/1/edit", data={**VALID, "amount": "0"}).get_data(as_text=True)
    assert 'value="Taxi"' in html
    assert 'value="Lunch at the cafe"' not in html
    assert '<option value="Transport" selected>' in html


def test_profile_rows_link_to_edit_pages(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    for expense_id in range(1, 9):
        assert f'href="/expenses/{expense_id}/edit"' in html
    assert "<th>Actions</th>" in html
