import datetime
from database.db import get_db

# --- Query Section 1: Transaction History (Subagent 1) --- #


def _build_date_clause(
    date_from: str | None = None,
    date_to: str | None = None,
) -> tuple[str, tuple]:
    """Return SQL AND-clause and bindings when both date bounds are provided."""
    if date_from and date_to:
        return " AND date BETWEEN ? AND ?", (date_from, date_to)
    return "", ()


def get_recent_transactions(
    user_id: int,
    limit: int = 10,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return the most recent expense transactions for a user."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"SELECT id, date, description, category, amount FROM expenses WHERE user_id = ?{date_sql} ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *date_params, limit),
        ).fetchall()
        return [
            {
                "id": row["id"],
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


def get_summary_stats(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    """Return total_spent, transaction_count, and top_category for a user."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        summary_row = conn.execute(
            f"""
            SELECT COUNT(*) AS transaction_count,
                   COALESCE(SUM(amount), 0.0) AS total_spent
            FROM expenses
            WHERE user_id = ?{date_sql}
            """,
            (user_id, *date_params),
        ).fetchone()

        transaction_count = int(summary_row["transaction_count"] or 0)
        if transaction_count == 0:
            return {"total_spent": 0, "transaction_count": 0, "top_category": "—"}

        top_row = conn.execute(
            f"""
            SELECT category
            FROM expenses
            WHERE user_id = ?{date_sql}
            GROUP BY category
            ORDER BY SUM(amount) DESC, COUNT(*) DESC, category ASC
            LIMIT 1
            """,
            (user_id, *date_params),
        ).fetchone()

        return {
            "total_spent": round(float(summary_row["total_spent"]), 2),
            "transaction_count": transaction_count,
            "top_category": top_row["category"] if top_row else "—",
        }
    finally:
        conn.close()


# --- Query Section 3: Category Breakdown (Subagent 3) --- #


def get_category_breakdown(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return per-category spending totals and integer percentages summing to 100."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT category AS name, SUM(amount) AS amount
            FROM expenses
            WHERE user_id = ?{date_sql}
            GROUP BY category
            ORDER BY amount DESC, category ASC
            """,
            (user_id, *date_params),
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


def insert_expense(
    user_id: int,
    amount: float,
    category: str,
    date: str,
    description: str | None = None,
) -> int:
    """Insert a new expense row for user_id and return its primary key ID."""
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, amount, category, date, description),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_expense_by_id(expense_id: int, user_id: int) -> dict | None:
    """Return a single expense dict for expense_id owned by user_id, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT id, user_id, amount, category, date, description
            FROM expenses
            WHERE id = ? AND user_id = ?
            """,
            (expense_id, user_id),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "amount": row["amount"],
            "category": row["category"],
            "date": row["date"],
            "description": row["description"],
        }
    finally:
        conn.close()


def update_expense(
    expense_id: int,
    user_id: int,
    amount: float,
    category: str,
    date: str,
    description: str | None = None,
) -> bool:
    """Update an expense owned by user_id; return True if a row was updated."""
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE expenses
                SET amount = ?, category = ?, date = ?, description = ?
                WHERE id = ? AND user_id = ?
                """,
                (amount, category, date, description, expense_id, user_id),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


def delete_expense(expense_id: int, user_id: int) -> bool:
    """Delete an expense owned by user_id; return True if a row was deleted."""
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                """
                DELETE FROM expenses
                WHERE id = ? AND user_id = ?
                """,
                (expense_id, user_id),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()
