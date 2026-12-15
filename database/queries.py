from datetime import datetime

from database.db import get_db


def _date_clause(date_from, date_to):
    """Return an optional SQL filter and its parameters.

    Only the constant SQL text is chosen here; the bounds are always passed as
    `?` parameters, never formatted into the query.
    """
    if date_from is not None and date_to is not None:
        return " AND date BETWEEN ? AND ?", [date_from, date_to]
    return "", []


def get_user_by_id(user_id):
    """Return name, email and member_since for a user, or None if no such user."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    created = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S")
    return {
        "name": row["name"],
        "email": row["email"],
        "member_since": created.strftime("%B %Y"),
    }


def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return total spent, number of transactions and the top category by total.

    When both date bounds are given (inclusive, YYYY-MM-DD), only expenses in
    that range are counted.
    """
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT ROUND(COALESCE(SUM(amount), 0), 2) AS total, COUNT(*) AS count "
            "FROM expenses WHERE user_id = ?" + clause,
            [user_id, *params],
        ).fetchone()

        if totals["count"] == 0:
            return {"total_spent": 0, "transaction_count": 0, "top_category": "—"}

        top = conn.execute(
            "SELECT category FROM expenses WHERE user_id = ?" + clause +
            " GROUP BY category ORDER BY SUM(amount) DESC, category LIMIT 1",
            [user_id, *params],
        ).fetchone()
    finally:
        conn.close()

    return {
        "total_spent": totals["total"],
        "transaction_count": totals["count"],
        "top_category": top["category"],
    }


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return up to `limit` expenses, newest first (id breaks ties on the same date)."""
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ?" + clause +
            " ORDER BY date DESC, id DESC LIMIT ?",
            [user_id, *params, limit],
        ).fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]


def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return per-category totals, largest first, with integer percentages summing to 100.

    Percentages are calculated against the total of the (optionally filtered) rows.
    """
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category AS name, ROUND(SUM(amount), 2) AS amount "
            "FROM expenses WHERE user_id = ?" + clause +
            " GROUP BY category ORDER BY amount DESC, category",
            [user_id, *params],
        ).fetchall()
    finally:
        conn.close()

    categories = [{"name": r["name"], "amount": r["amount"], "pct": 0} for r in rows]
    if not categories:
        return []

    grand_total = sum(c["amount"] for c in categories)
    if grand_total == 0:
        return categories

    for c in categories:
        c["pct"] = round(c["amount"] / grand_total * 100)

    # Rounding can leave the sum off 100; the largest category (first row) absorbs it.
    remainder = 100 - sum(c["pct"] for c in categories)
    categories[0]["pct"] += remainder
    return categories


def get_expense_by_id(expense_id, user_id):
    """Return one expense if it belongs to user_id, otherwise None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()

    return dict(row) if row is not None else None


def update_expense(expense_id, user_id, amount, category, date, description):
    """Update one expense owned by user_id. Returns the number of rows changed (0 or 1)."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete one expense owned by user_id. Returns the number of rows deleted (0 or 1)."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def insert_expense(user_id, amount, category, date, description):
    """Insert one expense for a user and return its new id. Inputs must already be validated."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()
