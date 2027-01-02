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


# --- Query Section 4: Advanced Analytics --- #


def get_analytics_summary(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    """Return KPI metrics for the analytics dashboard scoped to user_id."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        agg = conn.execute(
            f"""
            SELECT COUNT(*) AS transaction_count,
                   COALESCE(SUM(amount), 0.0) AS total_spent,
                   COALESCE(AVG(amount), 0.0) AS avg_expense,
                   COUNT(DISTINCT date) AS active_days,
                   MIN(date) AS min_date,
                   MAX(date) AS max_date
            FROM expenses
            WHERE user_id = ?{date_sql}
            """,
            (user_id, *date_params),
        ).fetchone()

        count = int(agg["transaction_count"] or 0)
        if count == 0:
            return {
                "total_spent": 0.0,
                "transaction_count": 0,
                "avg_expense": 0.0,
                "daily_avg": 0.0,
                "active_days": 0,
                "highest_expense": None,
            }

        total_spent = round(float(agg["total_spent"]), 2)
        avg_expense = round(float(agg["avg_expense"]), 2)
        active_days = int(agg["active_days"] or 0)

        span_start_str = date_from or agg["min_date"]
        span_end_str = date_to or agg["max_date"]
        span_days = active_days
        if span_start_str and span_end_str:
            try:
                start_dt = datetime.datetime.strptime(span_start_str, "%Y-%m-%d").date()
                end_dt = datetime.datetime.strptime(span_end_str, "%Y-%m-%d").date()
                span_days = max((end_dt - start_dt).days + 1, 1)
            except ValueError:
                span_days = max(active_days, 1)

        daily_avg = round(total_spent / max(span_days, 1), 2)

        top_row = conn.execute(
            f"""
            SELECT id, amount, category, date, description
            FROM expenses
            WHERE user_id = ?{date_sql}
            ORDER BY amount DESC, date DESC, id DESC
            LIMIT 1
            """,
            (user_id, *date_params),
        ).fetchone()

        highest_expense = (
            {
                "id": top_row["id"],
                "amount": round(float(top_row["amount"]), 2),
                "category": top_row["category"],
                "date": top_row["date"],
                "description": top_row["description"],
            }
            if top_row
            else None
        )

        return {
            "total_spent": total_spent,
            "transaction_count": count,
            "avg_expense": avg_expense,
            "daily_avg": daily_avg,
            "active_days": active_days,
            "highest_expense": highest_expense,
        }
    finally:
        conn.close()


def get_monthly_spending(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return chronological monthly spending totals with percentage of peak month."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT substr(date, 1, 7) AS month,
                   SUM(amount) AS amount,
                   COUNT(*) AS count
            FROM expenses
            WHERE user_id = ?{date_sql}
            GROUP BY substr(date, 1, 7)
            ORDER BY month ASC
            """,
            (user_id, *date_params),
        ).fetchall()

        if not rows:
            return []

        max_amount = max(float(row["amount"]) for row in rows) or 1.0
        result = []
        for row in rows:
            month_str = row["month"]
            try:
                label = datetime.datetime.strptime(month_str, "%Y-%m").strftime("%b %Y")
            except ValueError:
                label = month_str
            amt = round(float(row["amount"]), 2)
            result.append(
                {
                    "month": month_str,
                    "label": label,
                    "amount": amt,
                    "count": int(row["count"]),
                    "pct_of_max": int(round((amt / max_amount) * 100)),
                }
            )
        return result
    finally:
        conn.close()


def get_analytics_category_breakdown(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return per-category spending totals, counts, and integer percentages summing to 100."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT category AS name,
                   SUM(amount) AS amount,
                   COUNT(*) AS count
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
                "count": int(row["count"]),
                "pct": int(round(float(row["amount"]) / total * 100)),
                "badge_class": f"cat-badge--{(row['name'] or 'other').lower()}",
                "bar_class": f"cat-fill--{(row['name'] or 'other').lower()}",
            }
            for row in rows
        ]
        result[0]["pct"] += 100 - sum(item["pct"] for item in result)
        return result
    finally:
        conn.close()


_WEEKDAY_NAMES = [
    ("Monday", "Mon"),
    ("Tuesday", "Tue"),
    ("Wednesday", "Wed"),
    ("Thursday", "Thu"),
    ("Friday", "Fri"),
    ("Saturday", "Sat"),
    ("Sunday", "Sun"),
]


def get_weekday_spending(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return Monday-Sunday spending totals with peak day flagged."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT CAST(strftime('%w', date) AS INTEGER) AS sql_dow,
                   SUM(amount) AS amount,
                   COUNT(*) AS count
            FROM expenses
            WHERE user_id = ?{date_sql}
            GROUP BY sql_dow
            """,
            (user_id, *date_params),
        ).fetchall()

        totals = {i: {"amount": 0.0, "count": 0} for i in range(7)}
        for row in rows:
            sql_dow = row["sql_dow"]
            if sql_dow is None:
                continue
            py_dow = (int(sql_dow) - 1) % 7
            totals[py_dow] = {
                "amount": round(float(row["amount"]), 2),
                "count": int(row["count"]),
            }

        max_amount = max(item["amount"] for item in totals.values())
        result = []
        for idx, (full_name, short_name) in enumerate(_WEEKDAY_NAMES):
            amt = totals[idx]["amount"]
            cnt = totals[idx]["count"]
            pct_of_max = int(round((amt / max_amount) * 100)) if max_amount > 0 else 0
            result.append(
                {
                    "day_index": idx,
                    "day_name": full_name,
                    "short_name": short_name,
                    "amount": amt,
                    "count": cnt,
                    "pct_of_max": pct_of_max,
                    "is_peak": max_amount > 0 and amt == max_amount,
                }
            )
        return result
    finally:
        conn.close()


def get_top_expenses(
    user_id: int,
    limit: int = 5,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Return the largest expenses for user_id ordered by amount descending."""
    date_sql, date_params = _build_date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT id, date, description, category, amount
            FROM expenses
            WHERE user_id = ?{date_sql}
            ORDER BY amount DESC, date DESC, id DESC
            LIMIT ?
            """,
            (user_id, *date_params, limit),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "date": row["date"],
                "description": row["description"],
                "category": row["category"],
                "amount": round(float(row["amount"]), 2),
                "badge_class": f"cat-badge--{(row['category'] or 'other').lower()}",
            }
            for row in rows
        ]
    finally:
        conn.close()
