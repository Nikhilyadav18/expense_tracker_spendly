import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import (
    get_analytics_category_breakdown,
    get_analytics_summary,
    get_monthly_spending,
    get_top_expenses,
    get_weekday_spending,
    insert_expense,
)


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide an isolated temporary SQLite database with two users and sample expenses."""
    db_file = tmp_path / "test_spendly.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()

    user1_id = db_module.create_user(
        "Analytics User",
        "analytics@spendly.com",
        generate_password_hash("password123"),
    )
    user2_id = db_module.create_user(
        "Other User",
        "other@spendly.com",
        generate_password_hash("password123"),
    )

    # User 1 expenses across two months (2026-02-02 Mon, 2026-02-09 Mon, 2026-03-04 Wed)
    e1 = insert_expense(user1_id, 200.00, "Food", "2026-02-02", "Team lunch")
    e2 = insert_expense(user1_id, 100.00, "Transport", "2026-02-09", "Cab fare")
    e3 = insert_expense(user1_id, 300.00, "Bills", "2026-03-04", "Electricity bill")

    # User 2 expense (must never appear in user 1 analytics)
    insert_expense(user2_id, 9999.00, "Shopping", "2026-03-05", "Secret purchase")

    app_module.app.config["TESTING"] = True
    return user1_id, user2_id, [e1, e2, e3]


@pytest.fixture()
def auth_client(isolated_db):
    """Return a Flask test client logged in as user1."""
    user1_id, user2_id, expense_ids = isolated_db
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user1_id
        sess["user_name"] = "Analytics User"
    return client, user1_id, user2_id, expense_ids


# ------------------------------------------------------------------ #
# Unit tests: analytics query helpers                                 #
# ------------------------------------------------------------------ #


def test_get_analytics_summary_metrics_and_scoping(isolated_db):
    user1_id, _, expense_ids = isolated_db
    summary = get_analytics_summary(user1_id)

    assert summary["transaction_count"] == 3
    assert summary["total_spent"] == pytest.approx(600.00)
    assert summary["avg_expense"] == pytest.approx(200.00)
    assert summary["active_days"] == 3
    # Span from 2026-02-02 to 2026-03-04 is 31 days -> 600 / 31 = 19.35
    assert summary["daily_avg"] == pytest.approx(19.35)
    assert summary["highest_expense"]["id"] == expense_ids[2]
    assert summary["highest_expense"]["amount"] == pytest.approx(300.00)
    assert summary["highest_expense"]["category"] == "Bills"


def test_get_monthly_spending_order_and_percentages(isolated_db):
    user1_id, _, _ = isolated_db
    monthly = get_monthly_spending(user1_id)

    assert [m["month"] for m in monthly] == ["2026-02", "2026-03"]
    assert monthly[0]["label"] == "Feb 2026"
    assert monthly[0]["amount"] == pytest.approx(300.00)
    assert monthly[0]["count"] == 2
    assert monthly[0]["pct_of_max"] == 100
    assert monthly[1]["label"] == "Mar 2026"
    assert monthly[1]["amount"] == pytest.approx(300.00)
    assert monthly[1]["count"] == 1


def test_get_analytics_category_breakdown_sums_to_100(isolated_db):
    user1_id, _, _ = isolated_db
    categories = get_analytics_category_breakdown(user1_id)

    assert len(categories) == 3
    assert sum(c["pct"] for c in categories) == 100
    assert categories[0]["name"] == "Bills"
    assert categories[0]["amount"] == pytest.approx(300.00)
    assert categories[0]["count"] == 1


def test_get_weekday_spending_identifies_peak(isolated_db):
    user1_id, _, _ = isolated_db
    weekdays = get_weekday_spending(user1_id)

    assert len(weekdays) == 7
    # Both 2026-02-02 and 2026-02-09 are Mondays (300.00), 2026-03-04 is Wednesday (300.00)
    monday = weekdays[0]
    wednesday = weekdays[2]
    assert monday["day_name"] == "Monday"
    assert monday["amount"] == pytest.approx(300.00)
    assert monday["count"] == 2
    assert monday["is_peak"] is True
    assert wednesday["day_name"] == "Wednesday"
    assert wednesday["amount"] == pytest.approx(300.00)
    assert wednesday["is_peak"] is True


def test_get_top_expenses_orders_descending_and_respects_limit(isolated_db):
    user1_id, _, _ = isolated_db
    top = get_top_expenses(user1_id, limit=2)

    assert len(top) == 2
    assert [t["amount"] for t in top] == [300.00, 200.00]
    assert all(t["description"] != "Secret purchase" for t in top)


# ------------------------------------------------------------------ #
# Route tests: GET /analytics                                         #
# ------------------------------------------------------------------ #


def test_analytics_unauthenticated_redirects_to_login(isolated_db):
    client = app_module.app.test_client()
    resp = client.get("/analytics")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_analytics_renders_user_insights_without_other_user_data(auth_client):
    client, _, _, expense_ids = auth_client
    resp = client.get("/analytics")
    assert resp.status_code == 200

    html = resp.get_data(as_text=True)
    assert "Advanced Analytics" in html
    assert "₹600.00" in html
    assert "₹200.00" in html
    assert "₹300.00" in html
    assert "Feb 2026" in html
    assert "Mar 2026" in html
    assert "Electricity bill" in html
    assert f"/expenses/{expense_ids[2]}/edit" in html
    assert "Secret purchase" not in html
    assert "9999.00" not in html


def test_analytics_date_filter_and_invalid_range(auth_client):
    client, _, _, _ = auth_client

    filtered = client.get("/analytics?date_from=2026-02-01&date_to=2026-02-28")
    assert filtered.status_code == 200
    filtered_html = filtered.get_data(as_text=True)
    assert "₹300.00" in filtered_html
    assert "Team lunch" in filtered_html
    assert "Electricity bill" not in filtered_html

    invalid = client.get("/analytics?date_from=2026-03-10&date_to=2026-03-01")
    assert invalid.status_code == 200
    invalid_html = invalid.get_data(as_text=True)
    assert "Start date must be before end date." in invalid_html
    assert "₹600.00" in invalid_html


def test_analytics_empty_state_when_no_expenses_in_range(auth_client):
    client, _, _, _ = auth_client
    resp = client.get("/analytics?date_from=2025-01-01&date_to=2025-01-31")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "No expenses in this period" in html
    assert "View All Time" in html
