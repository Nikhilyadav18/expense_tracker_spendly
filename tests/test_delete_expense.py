import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import (
    delete_expense,
    get_expense_by_id,
    get_recent_transactions,
    get_summary_stats,
    insert_expense,
)


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide an isolated temporary SQLite database with two users and two expenses."""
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
    expense1_id = insert_expense(user1_id, 120.50, "Food", "2026-03-20", "Dinner")
    expense2_id = insert_expense(user1_id, 50.00, "Transport", "2026-03-21", "Metro")
    app_module.app.config["TESTING"] = True
    return user1_id, user2_id, expense1_id, expense2_id


@pytest.fixture()
def auth_client(isolated_db):
    """Return a Flask test client logged in as user1."""
    user1_id, user2_id, expense1_id, expense2_id = isolated_db
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user1_id
        sess["user_name"] = "Test User"
    return client, user1_id, user2_id, expense1_id, expense2_id


# ------------------------------------------------------------------ #
# Unit tests: delete_expense                                          #
# ------------------------------------------------------------------ #


def test_delete_expense_removes_owned_row(isolated_db):
    user1_id, _, expense1_id, expense2_id = isolated_db
    assert delete_expense(expense1_id, user1_id) is True
    assert get_expense_by_id(expense1_id, user1_id) is None
    assert get_expense_by_id(expense2_id, user1_id) is not None


def test_delete_expense_blocks_other_user_and_missing(isolated_db):
    user1_id, user2_id, expense1_id, _ = isolated_db
    assert delete_expense(expense1_id, user2_id) is False
    assert delete_expense(99999, user1_id) is False
    assert get_expense_by_id(expense1_id, user1_id) is not None


# ------------------------------------------------------------------ #
# Route tests: POST /expenses/<id>/delete                             #
# ------------------------------------------------------------------ #


def test_post_delete_expense_unauthenticated_redirects(isolated_db):
    user1_id, _, expense1_id, _ = isolated_db
    client = app_module.app.test_client()
    resp = client.post(f"/expenses/{expense1_id}/delete")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
    assert get_expense_by_id(expense1_id, user1_id) is not None


def test_get_delete_expense_method_not_allowed(auth_client):
    client, _, _, expense1_id, _ = auth_client
    resp = client.get(f"/expenses/{expense1_id}/delete")
    assert resp.status_code == 405


def test_post_delete_expense_missing_or_other_user_returns_404(auth_client):
    client, user1_id, user2_id, expense1_id, _ = auth_client
    other_expense_id = insert_expense(user2_id, 75.00, "Bills", "2026-03-22", "Water")

    resp_missing = client.post("/expenses/99999/delete")
    assert resp_missing.status_code == 404

    resp_other = client.post(f"/expenses/{other_expense_id}/delete")
    assert resp_other.status_code == 404
    assert get_expense_by_id(other_expense_id, user2_id) is not None
    assert get_expense_by_id(expense1_id, user1_id) is not None


def test_post_delete_expense_succeeds_and_updates_profile(auth_client):
    client, user1_id, _, expense1_id, expense2_id = auth_client
    resp = client.post(f"/expenses/{expense1_id}/delete", follow_redirects=False)
    assert resp.status_code == 302
    assert "/profile" in resp.headers["Location"]

    assert get_expense_by_id(expense1_id, user1_id) is None
    assert get_expense_by_id(expense2_id, user1_id) is not None

    stats = get_summary_stats(user1_id)
    assert stats["transaction_count"] == 1
    assert stats["total_spent"] == pytest.approx(50.00)

    tx_ids = [tx["id"] for tx in get_recent_transactions(user1_id)]
    assert expense1_id not in tx_ids
    assert expense2_id in tx_ids

    profile_resp = client.get("/profile")
    html = profile_resp.get_data(as_text=True)
    assert "Deleted ₹120.50 (Food) expense." in html
    assert "Dinner" not in html
    assert "Metro" in html


def test_profile_renders_delete_form_for_transactions(auth_client):
    client, _, _, expense1_id, expense2_id = auth_client
    resp = client.get("/profile")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert f'action="/expenses/{expense1_id}/delete"' in html
    assert f'action="/expenses/{expense2_id}/delete"' in html
    assert "Delete" in html
