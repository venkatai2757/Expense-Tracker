import os
import re
import sqlite3
import tempfile
from datetime import date

import pytest

import database.db as db_module

# Same as test_backend_connection.py: keep the import-time seed off the real spendly.db.
db_module.DB_PATH = os.path.join(tempfile.mkdtemp(), "import-time.db")

from app import app, build_presets, shift_months  # noqa: E402
from database.queries import (  # noqa: E402
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
)

SEED_USER_ID = 1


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


# ------------------------------------------------------------------ #
# shift_months and build_presets                                      #
# ------------------------------------------------------------------ #

def test_shift_months_simple():
    assert shift_months(date(2026, 12, 15), 3) == date(2026, 9, 15)


def test_shift_months_clamps_to_short_month():
    assert shift_months(date(2026, 5, 31), 3) == date(2026, 2, 28)


def test_shift_months_clamps_to_leap_day():
    assert shift_months(date(2028, 5, 31), 3) == date(2028, 2, 29)


def test_shift_months_wraps_year():
    assert shift_months(date(2026, 2, 10), 6) == date(2025, 8, 10)


def test_build_presets_values():
    presets = build_presets(date(2026, 12, 15))
    assert presets["this_month"] == (date(2026, 12, 1), date(2026, 12, 15))
    assert presets["last_3_months"] == (date(2026, 9, 15), date(2026, 12, 15))
    assert presets["last_6_months"] == (date(2026, 6, 15), date(2026, 12, 15))
    assert presets["all_time"] == (None, None)


# ------------------------------------------------------------------ #
# Query helpers with a date range                                     #
# ------------------------------------------------------------------ #

def test_summary_stats_range(db_path):
    stats = get_summary_stats(SEED_USER_ID, "2026-12-03", "2026-12-05")
    assert stats["total_spent"] == 189.00  # Bills 149 + Health 25 + Entertainment 15
    assert stats["transaction_count"] == 3
    assert stats["top_category"] == "Bills"


def test_summary_stats_empty_range(db_path):
    assert get_summary_stats(SEED_USER_ID, "2020-01-01", "2020-01-31") == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


def test_recent_transactions_range_newest_first(db_path):
    rows = get_recent_transactions(SEED_USER_ID, date_from="2026-12-03", date_to="2026-12-05")
    assert [r["date"] for r in rows] == ["2026-12-05", "2026-12-04", "2026-12-03"]


def test_category_breakdown_range_sums_to_100(db_path):
    cats = get_category_breakdown(SEED_USER_ID, "2026-12-03", "2026-12-05")
    assert {c["name"] for c in cats} == {"Bills", "Health", "Entertainment"}
    assert sum(c["pct"] for c in cats) == 100
    bills = next(c for c in cats if c["name"] == "Bills")
    assert bills["pct"] == 79  # 149 / 189 = 78.8 -> 79 (remainder absorbed by the largest)


def test_unfiltered_calls_match_step_05(db_path):
    assert get_summary_stats(SEED_USER_ID)["total_spent"] == 346.24
    assert len(get_recent_transactions(SEED_USER_ID)) == 8
    assert sum(c["pct"] for c in get_category_breakdown(SEED_USER_ID)) == 100


# ------------------------------------------------------------------ #
# Route tests                                                         #
# ------------------------------------------------------------------ #

def test_profile_no_params_is_all_time(client):
    login(client)
    r = client.get("/profile")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "346.24" in html
    assert re.search(r'class="filter-preset active"\s+href="/profile"', html)


def test_profile_custom_range(client):
    login(client)
    html = client.get("/profile?date_from=2026-12-03&date_to=2026-12-05").get_data(as_text=True)
    assert "189.00" in html
    assert 'value="2026-12-03"' in html and 'value="2026-12-05"' in html
    assert 'filter-custom active' in html


def test_profile_inverted_range_flashes_and_falls_back(client):
    login(client)
    html = client.get("/profile?date_from=2026-12-05&date_to=2026-12-03").get_data(as_text=True)
    assert "Start date must be before end date." in html
    assert "346.24" in html


def test_profile_malformed_date_falls_back_silently(client):
    login(client)
    r = client.get("/profile?date_from=not-a-date&date_to=2026-12-05")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "346.24" in html
    assert "Start date must be before end date." not in html


def test_profile_only_one_bound_is_ignored(client):
    login(client)
    html = client.get("/profile?date_from=2026-12-03").get_data(as_text=True)
    assert "346.24" in html


def test_profile_empty_range_shows_zero_and_empty_states(client):
    login(client)
    html = client.get("/profile?date_from=2020-01-01&date_to=2020-01-31").get_data(as_text=True)
    assert "₹0.00" in html
    assert "No expenses yet" in html
    assert 'class="category-bar"' not in html


def test_profile_preset_links_present(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    today = date.today()
    first = today.replace(day=1).isoformat()
    assert f'href="/profile?date_from={first}&amp;date_to={today.isoformat()}"' in html


def test_profile_filter_requires_login(client):
    r = client.get("/profile?date_from=2026-12-03&date_to=2026-12-05")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
