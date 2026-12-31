import datetime
from database.db import get_db


# --- Query Section 1: Transaction History (Subagent 1) --- #


def get_recent_transactions(user_id: int, limit: int = 10) -> list[dict]:
    """Return the most recent expense transactions for a user."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT date, description, category, amount FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [
            {
                "date": row["date"],
                "description": row["description"],
                "category": row["category"],
                "amount": row["amount"],
            }
            for row in rows
        ]
    finally:
        conn.close()


# --- Query Section 2: Summary Stats (Subagent 2) --- #


def get_user_by_id(user_id: int) -> dict | None:
    """Return user profile details with formatted member_since, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None

        created_at = row["created_at"] or ""
        member_since = "—"
        if len(created_at) >= 10:
            try:
                member_since = datetime.datetime.strptime(
                    created_at[:10], "%Y-%m-%d"
                ).strftime("%B %Y")
            except ValueError:
                member_since = "—"

        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "member_since": member_since,
        }
    finally:
        conn.close()


def get_summary_stats(user_id: int) -> dict:
    """Return total_spent, transaction_count, and top_category for a user."""
    conn = get_db()
    try:
        summary_row = conn.execute(
            """
            SELECT COUNT(*) AS transaction_count,
                   COALESCE(SUM(amount), 0.0) AS total_spent
            FROM expenses
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        transaction_count = int(summary_row["transaction_count"] or 0)
        if transaction_count == 0:
            return {"total_spent": 0, "transaction_count": 0, "top_category": "—"}

        top_row = conn.execute(
            """
            SELECT category
            FROM expenses
            WHERE user_id = ?
            GROUP BY category
            ORDER BY SUM(amount) DESC, COUNT(*) DESC, category ASC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()

        return {
            "total_spent": round(float(summary_row["total_spent"]), 2),
            "transaction_count": transaction_count,
            "top_category": top_row["category"] if top_row else "—",
        }
    finally:
        conn.close()


# --- Query Section 3: Category Breakdown (Subagent 3) --- #


def get_category_breakdown(user_id: int) -> list[dict]:
    """Return per-category spending totals and integer percentages summing to 100."""
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT category AS name, SUM(amount) AS amount
            FROM expenses
            WHERE user_id = ?
            GROUP BY category
            ORDER BY amount DESC, category ASC
            """,
            (user_id,),
        ).fetchall()

        if not rows:
            return []

        total = sum(float(row["amount"]) for row in rows)
        if total <= 0:
            return []

        result = [
            {
                "name": row["name"],
                "amount": round(float(row["amount"]), 2),
                "pct": int(round(float(row["amount"]) / total * 100)),
            }
            for row in rows
        ]
        result[0]["pct"] += 100 - sum(item["pct"] for item in result)
        return result
    finally:
        conn.close()
