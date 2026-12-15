import os
import re
import sqlite3
import tempfile

import pytest

import database.db as db_module

# Same as the other test modules: keep the import-time seed off the real spendly.db.
db_module.DB_PATH = os.path.join(tempfile.mkdtemp(), "import-time.db")

from app import app  # noqa: E402
from database.queries import delete_expense, insert_expense  # noqa: E402

SEED_USER_ID = 1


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


def exists(db_path, expense_id):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute("SELECT 1 FROM expenses WHERE id = ?", (expense_id,)).fetchone() is not None
    finally:
        conn.close()


def count_for(db_path, user_id):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)).fetchone()[0]
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Unit tests: delete_expense                                          #
# ------------------------------------------------------------------ #

def test_delete_expense_own_row(db_path):
    assert delete_expense(1, SEED_USER_ID) == 1
    assert not exists(db_path, 1)


def test_delete_expense_wrong_user_keeps_row(db_path, other_user):
    assert delete_expense(other_user["expense_id"], SEED_USER_ID) == 0
    assert exists(db_path, other_user["expense_id"])


def test_delete_expense_missing_id_changes_nothing(db_path):
    before = count_for(db_path, SEED_USER_ID)
    assert delete_expense(9999, SEED_USER_ID) == 0
    assert count_for(db_path, SEED_USER_ID) == before


# ------------------------------------------------------------------ #
# Route tests                                                         #
# ------------------------------------------------------------------ #

def test_post_delete_anonymous_redirects_and_keeps_row(client, db_path):
    r = client.post("/expenses/1/delete")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert exists(db_path, 1)


def test_post_delete_own_expense_redirects_and_removes(client, db_path):
    login(client)
    r = client.post("/expenses/1/delete")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/profile")
    assert not exists(db_path, 1)


def test_post_delete_shows_success_message(client):
    login(client)
    client.post("/expenses/1/delete")
    assert "Expense deleted." in client.get("/profile").get_data(as_text=True)


def test_post_delete_other_users_expense_is_404(client, db_path, other_user):
    login(client)
    r = client.post(f"/expenses/{other_user['expense_id']}/delete")
    assert r.status_code == 404
    assert exists(db_path, other_user["expense_id"])


def test_post_delete_missing_id_is_404(client):
    login(client)
    assert client.post("/expenses/9999/delete").status_code == 404


@pytest.mark.parametrize("logged_in", [False, True])
def test_get_delete_is_405_and_keeps_row(client, db_path, logged_in):
    if logged_in:
        login(client)
    r = client.get("/expenses/1/delete")
    assert r.status_code == 405
    assert exists(db_path, 1)


def test_profile_rows_have_delete_form_for_each_id(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    for expense_id in range(1, 9):
        assert f'action="/expenses/{expense_id}/delete"' in html
    assert html.count("onsubmit=\"return confirm('Delete this expense?')\"") == 8
    assert 'class="btn-delete"' in html


def test_profile_only_inline_style_is_display_inline(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    inline = re.findall(r'style="[^"]*"', html)
    assert inline and all(s == 'style="display:inline"' for s in inline)


def test_deleting_every_expense_shows_empty_state(client, db_path):
    login(client)
    for expense_id in range(1, 9):
        client.post(f"/expenses/{expense_id}/delete")
    html = client.get("/profile").get_data(as_text=True)
    assert "No expenses yet" in html
    assert count_for(db_path, SEED_USER_ID) == 0
