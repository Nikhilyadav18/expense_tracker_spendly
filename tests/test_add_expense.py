import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import insert_expense


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide an isolated temporary SQLite database with one test user."""
    db_file = tmp_path / "test_spendly.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()
    user_id = db_module.create_user(
        "Test User",
        "test@spendly.com",
        generate_password_hash("password123"),
    )
    app_module.app.config["TESTING"] = True
    return user_id


@pytest.fixture()
def auth_client(isolated_db):
    """Return a Flask test client logged in as the isolated test user."""
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = isolated_db
        sess["user_name"] = "Test User"
    return client, isolated_db


# ------------------------------------------------------------------ #
# Unit tests: insert_expense                                          #
# ------------------------------------------------------------------ #


def test_insert_expense_with_description(isolated_db):
    user_id = isolated_db
    expense_id = insert_expense(user_id, 50.0, "Food", "2026-03-20", "Lunch")
    assert isinstance(expense_id, int) and expense_id > 0

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT user_id, amount, category, date, description FROM expenses WHERE id = ?",
            (expense_id,),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["user_id"] == user_id
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_insert_expense_without_description(isolated_db):
    user_id = isolated_db
    expense_id = insert_expense(user_id, 50.0, "Food", "2026-03-20", None)

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE id = ?",
            (expense_id,),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["description"] is None


# ------------------------------------------------------------------ #
# Route tests: GET /expenses/add                                      #
# ------------------------------------------------------------------ #


def test_get_add_expense_unauthenticated(isolated_db):
    client = app_module.app.test_client()
    resp = client.get("/expenses/add")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_get_add_expense_authenticated(auth_client):
    client, _ = auth_client
    resp = client.get("/expenses/add")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert "<form" in html
    assert 'method="POST"' in html
    assert "<select" in html
    for cat in db_module.CATEGORIES:
        assert f">{cat}<" in html
    assert "Add Expense" in html


# ------------------------------------------------------------------ #
# Route tests: POST /expenses/add                                     #
# ------------------------------------------------------------------ #


def test_post_add_expense_unauthenticated(isolated_db):
    client = app_module.app.test_client()
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_post_add_expense_valid(auth_client):
    client, user_id = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 302
    assert "/profile" in resp.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT amount, category, date, description FROM expenses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_post_add_expense_missing_amount(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "auth-error" in html
    assert "Lunch" in html


def test_post_add_expense_zero_amount(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 200
    assert "auth-error" in resp.get_data(as_text=True)


def test_post_add_expense_non_numeric_amount(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "abc",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 200
    assert "auth-error" in resp.get_data(as_text=True)


def test_post_add_expense_invalid_category(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "InvalidCategory",
            "date": "2026-03-20",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 200
    assert "auth-error" in resp.get_data(as_text=True)


def test_post_add_expense_invalid_date(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "not-a-date",
            "description": "Lunch",
        },
    )
    assert resp.status_code == 200
    assert "auth-error" in resp.get_data(as_text=True)


def test_post_add_expense_optional_description_blank(auth_client):
    client, user_id = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "50.0",
            "category": "Food",
            "date": "2026-03-20",
            "description": "   ",
        },
    )
    assert resp.status_code == 302
    assert "/profile" in resp.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["description"] is None


def test_post_add_expense_shows_success_toast_on_profile(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/expenses/add",
        data={
            "amount": "125.5",
            "category": "Food",
            "date": "2026-03-20",
            "description": "Dinner",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "toast--success" in html
    assert "Added ₹125.50 (Food) expense." in html
    assert 'data-dismiss-ms="3500"' in html
