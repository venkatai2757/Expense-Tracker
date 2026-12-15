import calendar
import math
import sqlite3
from datetime import date, datetime

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db
from database.queries import (
    delete_expense as remove_expense,
    get_category_breakdown,
    get_expense_by_id,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
    insert_expense,
    update_expense,
)

app = Flask(__name__)
# Dev-only key so flash() works. Replace with a real secret before deploying.
app.secret_key = "spendly-dev-secret-change-me"

# The fixed expense categories: used for the form options and for validation.
CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]

MAX_DESCRIPTION_LENGTH = 200

# Create the schema and demo data before any route is served.
with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Date filter helpers                                                  #
# ------------------------------------------------------------------ #

def shift_months(d, months):
    """Return the date `months` calendar months before `d`, clamping the day to the month's length."""
    total = d.year * 12 + (d.month - 1) - months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def build_presets(today):
    """Return the preset filter ranges as {key: (date_from, date_to)}. `all_time` has no bounds."""
    return {
        "this_month": (today.replace(day=1), today),
        "last_3_months": (shift_months(today, 3), today),
        "last_6_months": (shift_months(today, 6), today),
        "all_time": (None, None),
    }


def _parse_iso_date(value):
    """Parse a YYYY-MM-DD string into a date, or return None if it is missing or malformed."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    if request.method != "POST":
        abort(405)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Validation runs in order and stops at the first failure.
    if not name or not email or not password or not confirm_password:
        flash("All fields are required", "error")
        return render_template("register.html", name=name, email=email)

    if password != confirm_password:
        flash("Passwords do not match", "error")
        return render_template("register.html", name=name, email=email)

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        flash("Email already registered", "error")
        return render_template("register.html", name=name, email=email)

    flash("Account created. Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    if request.method != "POST":
        abort(405)

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    # One generic message for every failure, so it never reveals which field was wrong.
    if not email or not password:
        flash("Invalid email or password.", "error")
        return render_template("login.html", email=email)

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        flash("Invalid email or password.", "error")
        return render_template("login.html", email=email)

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("landing"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    user = get_user_by_id(user_id)
    if user is None:
        # Session points at a deleted user: drop it and send them to log in again.
        session.clear()
        return redirect(url_for("login"))

    words = user["name"].split()
    user["initials"] = "".join(w[0] for w in words[:2]).upper()

    # One "today" per request so every preset uses the same value.
    today = date.today()
    presets = build_presets(today)

    date_from = _parse_iso_date(request.args.get("date_from"))
    date_to = _parse_iso_date(request.args.get("date_to"))

    # A malformed or half-given range is ignored silently.
    if date_from is None or date_to is None:
        date_from = date_to = None
    elif date_from > date_to:
        flash("Start date must be before end date.", "error")
        date_from = date_to = None

    if date_from is None:
        active_filter = "all_time"
    else:
        active_filter = "custom"
        for key in ("this_month", "last_3_months", "last_6_months"):
            if presets[key] == (date_from, date_to):
                active_filter = key
                break

    preset_urls = {}
    for key, (start, end) in presets.items():
        if start is None:
            preset_urls[key] = url_for("profile")
        else:
            preset_urls[key] = url_for(
                "profile", date_from=start.isoformat(), date_to=end.isoformat()
            )

    # The helpers take ISO strings, which compare correctly as TEXT in SQLite.
    from_str = date_from.isoformat() if date_from else None
    to_str = date_to.isoformat() if date_to else None
    stats = get_summary_stats(user_id, from_str, to_str)
    expenses = get_recent_transactions(user_id, date_from=from_str, date_to=to_str)
    categories = get_category_breakdown(user_id, from_str, to_str)

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        expenses=expenses,
        categories=categories,
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        active_filter=active_filter,
        preset_urls=preset_urls,
    )


def _validate_expense_form(form):
    """Validate an add/edit expense form. Shared by both routes so the rules cannot drift.

    Returns (cleaned, None) on success, or (None, error_message) on the first failure.
    `cleaned` also carries the raw submitted strings so the form can be refilled.
    """
    raw = {
        "form_amount": form.get("amount", "").strip(),
        "form_category": form.get("category", "").strip(),
        "form_date": form.get("date", "").strip(),
        "form_description": form.get("description", "").strip(),
    }

    if not raw["form_amount"]:
        return None, "Amount is required."
    try:
        amount = float(raw["form_amount"])
    except ValueError:
        return None, "Amount must be a number."
    if not math.isfinite(amount) or amount <= 0:
        return None, "Amount must be greater than 0."

    if not raw["form_category"]:
        return None, "Category is required."
    if raw["form_category"] not in CATEGORIES:
        return None, "Please choose a valid category."

    if not raw["form_date"]:
        return None, "Date is required."
    try:
        expense_date = datetime.strptime(raw["form_date"], "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None, "Date must be a valid date."

    description = raw["form_description"] or None
    if description is not None and len(description) > MAX_DESCRIPTION_LENGTH:
        return None, f"Description must be {MAX_DESCRIPTION_LENGTH} characters or fewer."

    cleaned = {
        **raw,
        "amount": round(amount, 2),
        "category": raw["form_category"],
        "date": expense_date,
        "description": description,
    }
    return cleaned, None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            form_amount="",
            form_category="",
            form_date=date.today().isoformat(),
            form_description="",
        )

    if request.method != "POST":
        abort(405)

    cleaned, error = _validate_expense_form(request.form)
    if error:
        flash(error, "error")
        return render_template("add_expense.html", categories=CATEGORIES, **_raw_form(request.form))

    # user_id always comes from the session, never from the form.
    insert_expense(
        session["user_id"], cleaned["amount"], cleaned["category"],
        cleaned["date"], cleaned["description"],
    )
    flash("Expense added.", "success")
    return redirect(url_for("profile"))


def _raw_form(form):
    """The submitted strings, keyed for the form template, used when re-rendering after an error."""
    return {
        "form_amount": form.get("amount", "").strip(),
        "form_category": form.get("category", "").strip(),
        "form_date": form.get("date", "").strip(),
        "form_description": form.get("description", "").strip(),
    }


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    # Missing and foreign expenses get the same 404, so IDs are not revealed.
    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            form_amount=expense["amount"],
            form_category=expense["category"],
            form_date=expense["date"],
            form_description=expense["description"] or "",
        )

    if request.method != "POST":
        abort(405)

    cleaned, error = _validate_expense_form(request.form)
    if error:
        flash(error, "error")
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            **_raw_form(request.form),
        )

    if update_expense(
        id, user_id, cleaned["amount"], cleaned["category"],
        cleaned["date"], cleaned["description"],
    ) == 0:
        # Second ownership guard: the row vanished or changed owner after the check above.
        abort(404)

    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    # Missing and foreign expenses get the same 404, so IDs are not revealed.
    if get_expense_by_id(id, user_id) is None:
        abort(404)
    if remove_expense(id, user_id) == 0:
        # The row changed owner or vanished between the two queries.
        abort(404)

    flash("Expense deleted.", "success")
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
