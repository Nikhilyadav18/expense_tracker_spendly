import datetime
import re
import sqlite3

import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import insert_expense

VALID_CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide a fresh temporary SQLite database per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()

    user_id = db_module.create_user(
        "Test User",
        "testuser@spendly.com",
        generate_password_hash("password123"),
    )
    other_user_id = db_module.create_user(
        "Other User",
        "otheruser@spendly.com",
        generate_password_hash("password123"),
    )
    return {"user_id": user_id, "other_user_id": other_user_id}


@pytest.fixture()
def client(isolated_db):
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture()
def auth_client(client, isolated_db):
    with client.session_transaction() as sess:
        sess["user_id"] = isolated_db["user_id"]
        sess["user_name"] = "Test User"
    return client


def _fetch_expenses(user_id: int) -> list[sqlite3.Row]:
    conn = db_module.get_db()
    try:
        return conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Unit tests: database.queries.insert_expense
# ---------------------------------------------------------------------------


def test_insert_expense_valid_row(isolated_db):
    user_id = isolated_db["user_id"]
    new_id = insert_expense(
        user_id=user_id,
        amount=50.0,
        category="Food",
        date="2026-03-20",
        description="Lunch",
    )
    assert isinstance(new_id, int)
    assert new_id > 0

    rows = _fetch_expenses(user_id)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == new_id
    assert row["user_id"] == user_id
    assert row["amount"] == pytest.approx(50.0)
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"
    assert row["created_at"] is not None


def test_insert_expense_none_description_stored_as_null(isolated_db):
    user_id = isolated_db["user_id"]
    insert_expense(
        user_id=user_id,
        amount=120.5,
        category="Transport",
        date="2026-03-21",
        description=None,
    )

    rows = _fetch_expenses(user_id)
    assert len(rows) == 1
    assert rows[0]["description"] is None


def test_insert_expense_enforces_foreign_key(isolated_db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_expense(
            user_id=999999,
            amount=25.0,
            category="Other",
            date="2026-03-20",
            description="Orphan expense",
        )


# ---------------------------------------------------------------------------
# Auth guard tests
# ---------------------------------------------------------------------------


def test_get_add_expense_unauthenticated_redirects_to_login(client):
    resp = client.get("/expenses/add", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_post_add_expense_unauthenticated_redirects_to_login_and_no_db_write(client, isolated_db):
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    assert _fetch_expenses(isolated_db["user_id"]) == []


# ---------------------------------------------------------------------------
# GET /expenses/add & Template rendering tests
# ---------------------------------------------------------------------------


def test_get_add_expense_authenticated_renders_form_and_fields(auth_client):
    resp = auth_client.get("/expenses/add")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    # Form tag with POST method and /expenses/add action
    assert re.search(r'<form[^>]*method=["\']post["\']', html, re.IGNORECASE)
    assert re.search(r'<form[^>]*action=["\']/expenses/add["\']', html, re.IGNORECASE)

    # Amount, date, description inputs and Save Expense submit + /profile cancel link
    assert re.search(r'<input[^>]*name=["\']amount["\']', html, re.IGNORECASE)
    assert re.search(r'<input[^>]*name=["\']date["\']', html, re.IGNORECASE)
    assert re.search(r'<input[^>]*name=["\']description["\']', html, re.IGNORECASE)
    assert "Save Expense" in html
    assert 'href="/profile"' in html

    # Default date value is today's date
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    assert f'value="{today_str}"' in html


def test_get_add_expense_contains_exact_seven_categories(auth_client):
    resp = auth_client.get("/expenses/add")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    select_match = re.search(
        r'<select[^>]*name=["\']category["\'][^>]*>(.*?)</select>',
        html,
        re.IGNORECASE | re.DOTALL,
    )
    assert select_match is not None, "Category <select> not found"
    select_body = select_match.group(1)

    options = re.findall(
        r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>',
        select_body,
        re.IGNORECASE,
    )
    non_empty_options = [opt for opt in options if opt.strip()]
    assert non_empty_options == VALID_CATEGORIES


def test_navbar_hides_add_expense_link_when_logged_out(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert 'href="/expenses/add"' not in resp.get_data(as_text=True)


def test_navbar_does_not_show_add_expense_link_when_logged_in(auth_client):
    resp = auth_client.get("/profile")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    nav_match = re.search(r"<nav[^>]*>.*?</nav>", html, re.IGNORECASE | re.DOTALL)
    assert nav_match is not None
    assert not re.search(
        r'<a[^>]*href=["\']/expenses/add["\'][^>]*>.*?Add Expense.*?</a>',
        nav_match.group(0),
        re.IGNORECASE | re.DOTALL,
    )


def test_profile_page_has_add_expense_button(auth_client):
    resp = auth_client.get("/profile")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    links = re.findall(
        r'<a[^>]*href=["\']/expenses/add["\'][^>]*>.*?Add Expense.*?</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    )
    assert len(links) == 1
    filter_pos = html.find('profile-filter-bar')
    add_pos = html.find('href="/expenses/add"')
    summary_pos = html.find('profile-summary-grid')
    assert filter_pos != -1 and add_pos != -1 and summary_pos != -1
    assert filter_pos < add_pos < summary_pos


# ---------------------------------------------------------------------------
# POST /expenses/add — Happy paths
# ---------------------------------------------------------------------------


def test_post_add_expense_valid_data_inserts_and_redirects_to_profile(auth_client, isolated_db):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")

    rows = _fetch_expenses(isolated_db["user_id"])
    assert len(rows) == 1
    assert rows[0]["amount"] == pytest.approx(50.0)
    assert rows[0]["category"] == "Food"
    assert rows[0]["date"] == "2026-03-20"
    assert rows[0]["description"] == "Lunch"
    assert _fetch_expenses(isolated_db["other_user_id"]) == []


def test_post_add_expense_appears_on_profile_with_rupee_currency(auth_client):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "250.00",
            "category": "Shopping",
            "date": datetime.date.today().strftime("%Y-%m-%d"),
            "description": "Shoes",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Shoes" in html
    assert "Shopping" in html
    assert "₹" in html
    assert "£" not in html
    assert "$" not in html


def test_post_add_expense_without_description_stores_null(auth_client, isolated_db):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "75.25",
            "category": "Bills",
            "date": "2026-03-20",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")

    rows = _fetch_expenses(isolated_db["user_id"])
    assert len(rows) == 1
    assert rows[0]["description"] is None


def test_post_add_expense_whitespace_description_stripped_or_null(auth_client, isolated_db):
    # Blank whitespace becomes NULL
    resp_blank = auth_client.post(
        "/expenses/add",
        data={
            "amount": "15.0",
            "category": "Other",
            "date": "2026-03-20",
            "description": "   ",
        },
        follow_redirects=False,
    )
    assert resp_blank.status_code == 302

    # Leading/trailing whitespace is stripped
    resp_padded = auth_client.post(
        "/expenses/add",
        data={
            "amount": "30.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "  Morning coffee  ",
        },
        follow_redirects=False,
    )
    assert resp_padded.status_code == 302

    rows = _fetch_expenses(isolated_db["user_id"])
    assert len(rows) == 2
    assert rows[0]["description"] is None
    assert rows[1]["description"] == "Morning coffee"


@pytest.mark.parametrize("category", VALID_CATEGORIES)
def test_post_add_expense_accepts_all_seven_categories(auth_client, isolated_db, category):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "10.00",
            "category": category,
            "date": "2026-03-20",
            "description": f"Test {category}",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    rows = _fetch_expenses(isolated_db["user_id"])
    assert len(rows) == 1
    assert rows[0]["category"] == category


# ---------------------------------------------------------------------------
# POST /expenses/add — Validation errors & value retention
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_amount", ["", "0", "-5.00", "abc"])
def test_post_add_expense_invalid_amount_rerenders_with_error_and_retains_values(
    auth_client, isolated_db, bad_amount
):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": bad_amount,
            "category": "Health",
            "date": "2026-03-20",
            "description": "Pharmacy",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert "amount" in html.lower() or "positive" in html.lower() or "error" in html.lower()
    assert 'value="2026-03-20"' in html
    assert 'value="Pharmacy"' in html
    assert re.search(r'<option[^>]*value=["\']Health["\'][^>]*selected', html, re.IGNORECASE)
    assert _fetch_expenses(isolated_db["user_id"]) == []


@pytest.mark.parametrize("bad_category", ["", "Crypto", "Groceries"])
def test_post_add_expense_invalid_category_rerenders_with_error(
    auth_client, isolated_db, bad_category
):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "45.00",
            "category": bad_category,
            "date": "2026-03-20",
            "description": "Test item",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert "category" in html.lower() or "invalid" in html.lower() or "error" in html.lower()
    assert 'value="45.00"' in html
    assert 'value="2026-03-20"' in html
    assert 'value="Test item"' in html
    assert _fetch_expenses(isolated_db["user_id"]) == []


@pytest.mark.parametrize("bad_date", ["", "not-a-date", "2026-13-45", "20-03-2026"])
def test_post_add_expense_invalid_date_rerenders_with_error(
    auth_client, isolated_db, bad_date
):
    resp = auth_client.post(
        "/expenses/add",
        data={
            "amount": "60.00",
            "category": "Entertainment",
            "date": bad_date,
            "description": "Movie",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert "date" in html.lower() or "invalid" in html.lower() or "error" in html.lower()
    assert 'value="60.00"' in html
    assert 'value="Movie"' in html
    assert _fetch_expenses(isolated_db["user_id"]) == []
