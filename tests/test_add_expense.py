import os
import re
import sqlite3
import tempfile

import pytest

import database.db as db_module

# Same as the other test modules: keep the import-time seed off the real spendly.db.
db_module.DB_PATH = os.path.join(tempfile.mkdtemp(), "import-time.db")

from app import CATEGORIES, app  # noqa: E402
from database.queries import insert_expense  # noqa: E402

SEED_USER_ID = 1
VALID = {
    "amount": "50.0",
    "category": "Food",
    "date": "2026-03-20",
    "description": "Lunch",
}


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(path))
    db_module.init_db()
    db_module.seed_db()
    return path


@pytest.fixture
def client(db_path):
    app.config["TESTING"] = True
    return app.test_client()


def login(client):
    client.post("/login", data={"email": "demo@spendly.com", "password": "demo123"})


def count_expenses(db_path, user_id=SEED_USER_ID):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Unit tests: insert_expense                                          #
# ------------------------------------------------------------------ #

def test_insert_expense_stores_row_and_returns_id(db_path):
    new_id = insert_expense(SEED_USER_ID, 50.0, "Food", "2026-03-20", "Lunch")
    assert isinstance(new_id, int)

    conn = sqlite3.connect(str(db_path))
    row = conn.execute(
        "SELECT user_id, amount, category, date, description FROM expenses WHERE id = ?",
        (new_id,),
    ).fetchone()
    conn.close()
    assert row == (SEED_USER_ID, 50.0, "Food", "2026-03-20", "Lunch")


def test_insert_expense_null_description(db_path):
    new_id = insert_expense(SEED_USER_ID, 50.0, "Food", "2026-03-20", None)
    conn = sqlite3.connect(str(db_path))
    desc = conn.execute("SELECT description FROM expenses WHERE id = ?", (new_id,)).fetchone()[0]
    conn.close()
    assert desc is None


# ------------------------------------------------------------------ #
# Route tests: GET                                                    #
# ------------------------------------------------------------------ #

def test_get_add_expense_anonymous_redirects(client):
    r = client.get("/expenses/add")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_get_add_expense_shows_form_with_all_categories(client):
    login(client)
    r = client.get("/expenses/add")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert 'method="POST"' in html
    options = re.findall(r'<option value="([^"]+)"', html)
    assert options == CATEGORIES
    assert len(options) == 7


# ------------------------------------------------------------------ #
# Route tests: POST success                                           #
# ------------------------------------------------------------------ #

def test_post_anonymous_redirects_and_inserts_nothing(client, db_path):
    before = count_expenses(db_path)
    r = client.post("/expenses/add", data=VALID)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert count_expenses(db_path) == before


def test_post_valid_inserts_and_redirects_to_profile(client, db_path):
    login(client)
    before = count_expenses(db_path)
    r = client.post("/expenses/add", data=VALID)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/profile")
    assert count_expenses(db_path) == before + 1

    conn = sqlite3.connect(str(db_path))
    row = conn.execute(
        "SELECT amount, category, date, description FROM expenses "
        "WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (SEED_USER_ID,),
    ).fetchone()
    conn.close()
    assert row == (50.0, "Food", "2026-03-20", "Lunch")


def test_post_success_message_shown_on_profile(client):
    login(client)
    client.post("/expenses/add", data=VALID)
    html = client.get("/profile").get_data(as_text=True)
    assert "Expense added." in html


def test_post_no_description_stores_null(client, db_path):
    login(client)
    data = {**VALID}
    data.pop("description")
    r = client.post("/expenses/add", data=data)
    assert r.status_code == 302
    conn = sqlite3.connect(str(db_path))
    desc = conn.execute(
        "SELECT description FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (SEED_USER_ID,),
    ).fetchone()[0]
    conn.close()
    assert desc is None


def test_post_ignores_user_id_from_form(client, db_path):
    login(client)
    client.post("/expenses/add", data={**VALID, "user_id": "999"})
    conn = sqlite3.connect(str(db_path))
    other = conn.execute("SELECT COUNT(*) FROM expenses WHERE user_id = 999").fetchone()[0]
    conn.close()
    assert other == 0
    assert count_expenses(db_path) == 9


# ------------------------------------------------------------------ #
# Route tests: POST validation errors                                 #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("override, expected_message", [
    ({"amount": ""}, "Amount is required."),
    ({"amount": "0"}, "Amount must be greater than 0."),
    ({"amount": "-5"}, "Amount must be greater than 0."),
    ({"amount": "abc"}, "Amount must be a number."),
    ({"amount": "nan"}, "Amount must be greater than 0."),
    ({"amount": "inf"}, "Amount must be greater than 0."),
    ({"category": "Travel"}, "Please choose a valid category."),
    ({"category": ""}, "Category is required."),
    ({"date": "not-a-date"}, "Date must be a valid date."),
    ({"date": "2026-02-30"}, "Date must be a valid date."),
    ({"date": ""}, "Date is required."),
    ({"description": "x" * 201}, "Description must be 200 characters or fewer."),
])
def test_post_validation_errors_insert_nothing(client, db_path, override, expected_message):
    login(client)
    before = count_expenses(db_path)
    r = client.post("/expenses/add", data={**VALID, **override})
    assert r.status_code == 200
    assert expected_message in r.get_data(as_text=True)
    assert count_expenses(db_path) == before


def test_post_error_refills_submitted_values(client):
    login(client)
    # A bad category forces the error; the other values must come back filled in.
    r = client.post("/expenses/add", data={
        "amount": "12.5",
        "category": "Nope",
        "date": "2026-03-21",
        "description": "Bus fare",
    })
    html = r.get_data(as_text=True)
    assert 'value="12.5"' in html
    assert 'value="2026-03-21"' in html
    assert 'value="Bus fare"' in html


def test_post_error_keeps_selected_category(client):
    login(client)
    r = client.post("/expenses/add", data={**VALID, "category": "Food", "amount": "0"})
    html = r.get_data(as_text=True)
    assert '<option value="Food" selected>' in html
