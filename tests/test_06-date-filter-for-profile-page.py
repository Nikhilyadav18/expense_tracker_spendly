import datetime
import html as html_lib
import re

import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
)


def _insert_expense(user_id: int, amount: float, category: str, date_str: str, description: str) -> None:
    conn = db_module.get_db()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, amount, category, date_str, description),
            )
    finally:
        conn.close()


def _extract_preset_link(html: str, label: str) -> tuple[str, str]:
    """Return (href, attrs) for the <a> tag whose text matches `label`."""
    pattern = re.compile(
        rf'<a\b([^>]*?)>\s*{re.escape(label)}\s*</a>',
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(html)
    assert match is not None, f"Preset link '{label}' not found in HTML"
    attrs = match.group(1)
    href_match = re.search(r'href=["\']([^"\']+)["\']', attrs)
    assert href_match is not None, f"href missing on preset link '{label}'"
    return html_lib.unescape(href_match.group(1)), attrs


def _is_active_attrs(attrs: str) -> bool:
    class_match = re.search(r'class=["\']([^"\']*)["\']', attrs)
    classes = class_match.group(1).split() if class_match else []
    return any("active" in cls for cls in classes) or 'aria-current="page"' in attrs


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    """Provide a fresh temporary SQLite database per test."""
    db_file = tmp_path / "test_spendly.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()

    user_id = db_module.create_user(
        "Test User",
        "testuser@spendly.com",
        generate_password_hash("password123"),
    )

    today = datetime.date.today()
    d_this_month_1 = today.strftime("%Y-%m-%d")
    d_this_month_2 = today.replace(day=1).strftime("%Y-%m-%d")
    d_within_3m = (today - datetime.timedelta(days=45)).strftime("%Y-%m-%d")
    d_within_6m = (today - datetime.timedelta(days=135)).strftime("%Y-%m-%d")
    d_old = (today - datetime.timedelta(days=300)).strftime("%Y-%m-%d")

    expenses = [
        (100.00, "Food", d_this_month_1, "Today lunch"),
        (50.00, "Transport", d_this_month_2, "Month start cab"),
        (200.00, "Bills", d_within_3m, "Internet bill 45d ago"),
        (80.00, "Health", d_within_6m, "Clinic visit 135d ago"),
        (40.00, "Other", d_old, "Old stationery 300d ago"),
    ]
    for amt, cat, dt, desc in expenses:
        _insert_expense(user_id, amt, cat, dt, desc)

    return {
        "user_id": user_id,
        "dates": {
            "this_month_1": d_this_month_1,
            "this_month_2": d_this_month_2,
            "within_3m": d_within_3m,
            "within_6m": d_within_6m,
            "old": d_old,
        },
    }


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


# --------------------------------------------------------------------------- #
# Unit tests: database/queries.py                                             #
# --------------------------------------------------------------------------- #


def test_get_summary_stats_unfiltered_and_filtered(isolated_db):
    uid = isolated_db["user_id"]
    dates = isolated_db["dates"]

    all_stats = get_summary_stats(uid)
    assert all_stats["total_spent"] == pytest.approx(470.00)
    assert all_stats["transaction_count"] == 5
    assert all_stats["top_category"] == "Bills"

    filtered_stats = get_summary_stats(
        uid,
        date_from=dates["within_3m"],
        date_to=dates["this_month_1"],
    )
    assert filtered_stats["total_spent"] == pytest.approx(350.00)
    assert filtered_stats["transaction_count"] == 3
    assert filtered_stats["top_category"] == "Bills"


def test_get_summary_stats_empty_range(isolated_db):
    uid = isolated_db["user_id"]
    empty_stats = get_summary_stats(uid, date_from="2000-01-01", date_to="2000-01-31")
    assert empty_stats == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


def test_get_recent_transactions_unfiltered_and_filtered(isolated_db):
    uid = isolated_db["user_id"]
    dates = isolated_db["dates"]

    all_txs = get_recent_transactions(uid)
    assert len(all_txs) == 5
    assert [tx["date"] for tx in all_txs] == sorted(
        [tx["date"] for tx in all_txs], reverse=True
    )

    filtered_txs = get_recent_transactions(
        uid,
        date_from=dates["within_6m"],
        date_to=dates["within_3m"],
    )
    descriptions = {tx["description"] for tx in filtered_txs}
    assert descriptions == {"Internet bill 45d ago", "Clinic visit 135d ago"}
    assert [tx["date"] for tx in filtered_txs] == sorted(
        [tx["date"] for tx in filtered_txs], reverse=True
    )

    assert get_recent_transactions(uid, date_from="2000-01-01", date_to="2000-01-31") == []


def test_get_category_breakdown_unfiltered_and_filtered(isolated_db):
    uid = isolated_db["user_id"]
    dates = isolated_db["dates"]

    all_breakdown = get_category_breakdown(uid)
    assert len(all_breakdown) == 5
    assert sum(item["pct"] for item in all_breakdown) == 100

    filtered_breakdown = get_category_breakdown(
        uid,
        date_from=dates["this_month_2"],
        date_to=dates["this_month_1"],
    )
    cats = {item["name"]: item for item in filtered_breakdown}
    assert set(cats.keys()) == {"Food", "Transport"}
    assert cats["Food"]["amount"] == pytest.approx(100.00)
    assert cats["Transport"]["amount"] == pytest.approx(50.00)
    assert sum(item["pct"] for item in filtered_breakdown) == 100

    assert get_category_breakdown(uid, date_from="2000-01-01", date_to="2000-01-31") == []


# --------------------------------------------------------------------------- #
# Route tests: GET /profile                                                   #
# --------------------------------------------------------------------------- #


def test_profile_auth_guard_redirects_with_date_params(client):
    res = client.get("/profile?date_from=2025-01-01&date_to=2025-12-31")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_profile_unfiltered_shows_all_expenses_and_rupee_symbol(auth_client):
    res = auth_client.get("/profile")
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹470.00" in html
    assert ">5<" in html
    assert "Today lunch" in html
    assert "Old stationery 300d ago" in html
    assert "Internet bill 45d ago" in html
    assert "Clinic visit 135d ago" in html


def test_profile_filter_bar_presets_and_all_time_default_active(auth_client):
    res = auth_client.get("/profile")
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    for label in ("This Month", "Last 3 Months", "Last 6 Months", "All Time"):
        _extract_preset_link(html, label)

    all_time_href, all_time_attrs = _extract_preset_link(html, "All Time")
    assert all_time_href == "/profile"
    assert _is_active_attrs(all_time_attrs)

    assert 'name="date_from"' in html
    assert 'name="date_to"' in html
    assert 'type="date"' in html


def test_profile_this_month_preset_filters_all_sections(auth_client):
    initial = auth_client.get("/profile").get_data(as_text=True)
    href, _ = _extract_preset_link(initial, "This Month")

    res = auth_client.get(href)
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹150.00" in html
    assert ">2<" in html
    assert "Today lunch" in html
    assert "Month start cab" in html
    assert "Internet bill 45d ago" not in html
    assert "Clinic visit 135d ago" not in html
    assert "Old stationery 300d ago" not in html

    _, active_attrs = _extract_preset_link(html, "This Month")
    assert _is_active_attrs(active_attrs)
    _, all_time_attrs = _extract_preset_link(html, "All Time")
    assert not _is_active_attrs(all_time_attrs)


def test_profile_last_3_months_preset_filters_all_sections(auth_client):
    initial = auth_client.get("/profile").get_data(as_text=True)
    href, _ = _extract_preset_link(initial, "Last 3 Months")

    res = auth_client.get(href)
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹350.00" in html
    assert ">3<" in html
    assert "Today lunch" in html
    assert "Internet bill 45d ago" in html
    assert "Clinic visit 135d ago" not in html
    assert "Old stationery 300d ago" not in html

    _, active_attrs = _extract_preset_link(html, "Last 3 Months")
    assert _is_active_attrs(active_attrs)


def test_profile_last_6_months_preset_filters_all_sections(auth_client):
    initial = auth_client.get("/profile").get_data(as_text=True)
    href, _ = _extract_preset_link(initial, "Last 6 Months")

    res = auth_client.get(href)
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹430.00" in html
    assert ">4<" in html
    assert "Today lunch" in html
    assert "Internet bill 45d ago" in html
    assert "Clinic visit 135d ago" in html
    assert "Old stationery 300d ago" not in html

    _, active_attrs = _extract_preset_link(html, "Last 6 Months")
    assert _is_active_attrs(active_attrs)


def test_profile_all_time_preset_clears_filter(auth_client, isolated_db):
    dates = isolated_db["dates"]
    filtered = auth_client.get(
        f"/profile?date_from={dates['this_month_2']}&date_to={dates['this_month_1']}"
    ).get_data(as_text=True)
    all_time_href, _ = _extract_preset_link(filtered, "All Time")
    assert all_time_href == "/profile"

    res = auth_client.get(all_time_href)
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "₹470.00" in html
    assert "Old stationery 300d ago" in html


def test_profile_custom_date_range_filters_all_sections(auth_client, isolated_db):
    dates = isolated_db["dates"]
    res = auth_client.get(
        f"/profile?date_from={dates['within_6m']}&date_to={dates['within_3m']}"
    )
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹280.00" in html
    assert ">2<" in html
    assert "Internet bill 45d ago" in html
    assert "Clinic visit 135d ago" in html
    assert "Today lunch" not in html
    assert "Old stationery 300d ago" not in html
    assert f'value="{dates["within_6m"]}"' in html
    assert f'value="{dates["within_3m"]}"' in html


def test_profile_start_after_end_flashes_error_and_falls_back(auth_client):
    res = auth_client.get("/profile?date_from=2026-12-31&date_to=2026-01-01")
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "Start date must be before end date." in html
    assert "₹470.00" in html
    assert "Old stationery 300d ago" in html


def test_profile_malformed_date_silently_falls_back_to_unfiltered(auth_client):
    for query in (
        "date_from=not-a-date&date_to=2026-12-31",
        "date_from=2026-01-01&date_to=invalid-date",
        "date_from=2026-99-99",
    ):
        res = auth_client.get(f"/profile?{query}")
        assert res.status_code == 200
        html = res.get_data(as_text=True)
        assert "₹470.00" in html
        assert "Old stationery 300d ago" in html


def test_profile_empty_range_shows_zero_stats_and_empty_breakdown(auth_client):
    res = auth_client.get("/profile?date_from=2000-01-01&date_to=2000-01-31")
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    assert "₹0.00" in html
    assert ">0<" in html
    assert "Today lunch" not in html
