import datetime
import os
import tempfile
import unittest
from werkzeug.security import generate_password_hash

import app as app_module
import database.db as db_module
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)


class BackendConnectionTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.orig_db_path = db_module.DB_PATH
        db_module.DB_PATH = self.db_path
        db_module.init_db()
        db_module.seed_db()

        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

        # Create a second user with zero expenses
        self.empty_user_id = db_module.create_user(
            "Empty User",
            "empty@spendly.com",
            generate_password_hash("password123"),
        )

    def tearDown(self):
        db_module.DB_PATH = self.orig_db_path
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    # ------------------------------------------------------------------ #
    # Unit tests: database/queries.py                                     #
    # ------------------------------------------------------------------ #

    def test_get_user_by_id_valid_and_missing(self):
        user = get_user_by_id(1)
        self.assertIsNotNone(user)
        self.assertEqual(user["name"], "Demo User")
        self.assertEqual(user["email"], "demo@spendly.com")
        expected_month_year = datetime.date.today().strftime("%B %Y")
        self.assertEqual(user["member_since"], expected_month_year)

        self.assertIsNone(get_user_by_id(99999))

    def test_get_summary_stats_with_and_without_expenses(self):
        stats = get_summary_stats(1)
        self.assertEqual(stats["total_spent"], 311.14)
        self.assertEqual(stats["transaction_count"], 8)
        self.assertEqual(stats["top_category"], "Bills")

        empty_stats = get_summary_stats(self.empty_user_id)
        self.assertEqual(
            empty_stats,
            {"total_spent": 0, "transaction_count": 0, "top_category": "—"},
        )

    def test_get_recent_transactions_order_and_empty(self):
        txs = get_recent_transactions(1)
        self.assertEqual(len(txs), 8)
        dates = [tx["date"] for tx in txs]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for tx in txs:
            self.assertSetEqual(
                set(tx.keys()), {"id", "date", "description", "category", "amount"}
            )

        self.assertEqual(get_recent_transactions(self.empty_user_id), [])

    def test_get_category_breakdown_sum_and_empty(self):
        breakdown = get_category_breakdown(1)
        self.assertEqual(len(breakdown), 7)
        amounts = [item["amount"] for item in breakdown]
        self.assertEqual(amounts, sorted(amounts, reverse=True))
        self.assertTrue(all(isinstance(item["pct"], int) for item in breakdown))
        self.assertEqual(sum(item["pct"] for item in breakdown), 100)

        self.assertEqual(get_category_breakdown(self.empty_user_id), [])

    # ------------------------------------------------------------------ #
    # Route tests                                                         #
    # ------------------------------------------------------------------ #

    def test_profile_routes_redirect_when_unauthenticated(self):
        for path in (
            "/profile",
            "/profile/transactions",
            "/profile/summary",
            "/profile/categories",
        ):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 302)
            self.assertIn("/login", res.headers["Location"])

    def test_profile_authenticated_seed_user(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = 1
            sess["user_name"] = "Demo User"

        res = self.client.get("/profile")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Demo User", html)
        self.assertIn("demo@spendly.com", html)
        self.assertIn("₹311.14", html)
        self.assertIn(">8<", html)
        self.assertIn("Bills", html)
        self.assertNotIn("Sample data", html)
        self.assertNotIn("Sample preview", html)

        for cat in db_module.CATEGORIES:
            self.assertIn(cat, html)

        # Verify newest-first order in rendered HTML
        pos_newest = html.find("Grocery store essentials")
        pos_oldest = html.find("Morning coffee and bagel")
        self.assertNotEqual(pos_newest, -1)
        self.assertNotEqual(pos_oldest, -1)
        self.assertLess(pos_newest, pos_oldest)

        # Verify JSON sub-routes
        tx_res = self.client.get("/profile/transactions")
        self.assertEqual(tx_res.status_code, 200)
        self.assertEqual(len(tx_res.get_json()["transactions"]), 8)

        sum_res = self.client.get("/profile/summary")
        self.assertEqual(sum_res.status_code, 200)
        self.assertEqual(sum_res.get_json()["total_spent"], 311.14)

        cat_res = self.client.get("/profile/categories")
        self.assertEqual(cat_res.status_code, 200)
        self.assertEqual(len(cat_res.get_json()["categories"]), 7)

    def test_profile_authenticated_empty_user(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.empty_user_id
            sess["user_name"] = "Empty User"

        res = self.client.get("/profile")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Empty User", html)
        self.assertIn("₹0.00", html)
        self.assertIn("No expenses logged yet.", html)
        self.assertIn("No recent transactions yet.", html)


if __name__ == "__main__":
    unittest.main()
