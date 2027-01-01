import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import get_expense_by_id, insert_expense, update_expense


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide an isolated temporary SQLite database with two users and one expense."""
    db_file = tmp_path / "test_spendly.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()
    user1_id = db_module.create_user(
        "Test User",
        "test@spendly.com",
        generate_password_hash("password123"),
    )
    user2_id = db_module.create_user(
        "Other User",
        "other@spendly.com",
        generate_password_hash("password123"),
    )
    expense_id = insert_expense(user1_id, 120.50, "Food", "2026-03-20", "Dinner")
    app_module.app.config["TESTING"] = True
    return user1_id, user2_id, expense_id


@pytest.fixture()
def auth_client(isolated_db):
    """Return a Flask test client logged in as user1."""
    user1_id, user2_id, expense_id = isolated_db
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user1_id
        sess["user_name"] = "Test User"
    return client, user1_id, user2_id, expense_id


# ------------------------------------------------------------------ #
# Unit tests: get_expense_by_id & update_expense                      #
# ------------------------------------------------------------------ #


def test_get_expense_by_id_returns_owned_expense(isolated_db):
    user1_id, _, expense_id = isolated_db
    row = get_expense_by_id(expense_id, user1_id)
    assert row is not None
    assert row["id"] == expense_id
    assert row["user_id"] == user1_id
    assert row["amount"] == pytest.approx(120.50)
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Dinner"


def test_get_expense_by_id_returns_none_for_other_user_or_missing(isolated_db):
    _, user2_id, expense_id = isolated_db
    assert get_expense_by_id(expense_id, user2_id) is None
    assert get_expense_by_id(99999, user2_id) is None


def test_update_expense_updates_owned_row(isolated_db):
    user1_id, _, expense_id = isolated_db
    updated = update_expense(
        expense_id, user1_id, 250.0, "Transport", "2026-03-21", "Cab ride"
    )
    assert updated is True

    row = get_expense_by_id(expense_id, user1_id)
    assert row["amount"] == pytest.approx(250.0)
    assert row["category"] == "Transport"
    assert row["date"] == "2026-03-21"
    assert row["description"] == "Cab ride"


def test_update_expense_clears_description_and_blocks_other_user(isolated_db):
    user1_id, user2_id, expense_id = isolated_db
    assert (
        update_expense(expense_id, user2_id, 10.0, "Bills", "2026-03-21", None) is False
    )
    assert (
        update_expense(expense_id, user1_id, 99.0, "Bills", "2026-03-21", None) is True
    )

    row = get_expense_by_id(expense_id, user1_id)
    assert row["description"] is None


# ------------------------------------------------------------------ #
# Route tests: GET /expenses/<id>/edit                                #
# ------------------------------------------------------------------ #


def test_get_edit_expense_unauthenticated_redirects(isolated_db):
    _, _, expense_id = isolated_db
    client = app_module.app.test_client()
    resp = client.get(f"/expenses/{expense_id}/edit")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_get_edit_expense_missing_or_other_user_returns_404(auth_client):
    client, _, user2_id, _ = auth_client
    other_expense_id = insert_expense(user2_id, 50.0, "Food", "2026-03-20", "Secret")

    assert client.get("/expenses/99999/edit").status_code == 404
    assert client.get(f"/expenses/{other_expense_id}/edit").status_code == 404


def test_get_edit_expense_renders_prefilled_form(auth_client):
    client, _, _, expense_id = auth_client
    resp = client.get(f"/expenses/{expense_id}/edit")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "120.50" in html
    assert "Dinner" in html
    assert "2026-03-20" in html
    for cat in db_module.CATEGORIES:
        assert cat in html


# ------------------------------------------------------------------ #
# Route tests: POST /expenses/<id>/edit                               #
# ------------------------------------------------------------------ #


def test_post_edit_expense_unauthenticated_redirects(isolated_db):
    _, _, expense_id = isolated_db
    client = app_module.app.test_client()
    resp = client.post(
        f"/expenses/{expense_id}/edit",
        data={"amount": "75", "category": "Bills", "date": "2026-03-22"},
    )
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_post_edit_expense_other_user_returns_404(auth_client):
    client, _, user2_id, _ = auth_client
    other_expense_id = insert_expense(user2_id, 50.0, "Food", "2026-03-20", "Secret")
    resp = client.post(
        f"/expenses/{other_expense_id}/edit",
        data={"amount": "75", "category": "Bills", "date": "2026-03-22"},
    )
    assert resp.status_code == 404


def test_post_edit_expense_valid_updates_and_redirects(auth_client):
    client, user1_id, _, expense_id = auth_client
    resp = client.post(
        f"/expenses/{expense_id}/edit",
        data={
            "amount": "345.67",
            "category": "Shopping",
            "date": "2026-03-25",
            "description": "Shoes",
        },
    )
    assert resp.status_code == 302
    assert "/profile" in resp.headers["Location"]

    row = get_expense_by_id(expense_id, user1_id)
    assert row["amount"] == pytest.approx(345.67)
    assert row["category"] == "Shopping"
    assert row["date"] == "2026-03-25"
    assert row["description"] == "Shoes"


def test_post_edit_expense_blank_description_stores_null(auth_client):
    client, user1_id, _, expense_id = auth_client
    resp = client.post(
        f"/expenses/{expense_id}/edit",
        data={
            "amount": "100",
            "category": "Health",
            "date": "2026-03-25",
            "description": "   ",
        },
    )
    assert resp.status_code == 302
    row = get_expense_by_id(expense_id, user1_id)
    assert row["description"] is None


@pytest.mark.parametrize(
    "bad_data",
    [
        {"amount": "", "category": "Food", "date": "2026-03-20", "description": "X"},
        {"amount": "0", "category": "Food", "date": "2026-03-20", "description": "X"},
        {"amount": "abc", "category": "Food", "date": "2026-03-20", "description": "X"},
        {
            "amount": "50",
            "category": "InvalidCat",
            "date": "2026-03-20",
            "description": "X",
        },
        {"amount": "50", "category": "Food", "date": "not-a-date", "description": "X"},
    ],
)
def test_post_edit_expense_invalid_input_rerenders_without_mutating(
    auth_client, bad_data
):
    client, user1_id, _, expense_id = auth_client
    resp = client.post(f"/expenses/{expense_id}/edit", data=bad_data)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "auth-error" in html

    # Original values must remain untouched
    row = get_expense_by_id(expense_id, user1_id)
    assert row["amount"] == pytest.approx(120.50)
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Dinner"


def test_profile_page_contains_edit_link_for_transaction(auth_client):
    client, _, _, expense_id = auth_client
    resp = client.get("/profile")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert f"/expenses/{expense_id}/edit" in html
