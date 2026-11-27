
from collections import defaultdict

from app.database import get_connection


SAVINGS_TARGET_PERCENT = 20

FIXED_CATEGORIES = {"housing", "bills"}


def get_expense_data_from_database():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT date, amount, transaction_type, category
            FROM transactions
            ORDER BY date
        """)

        transactions = [dict(row) for row in cursor.fetchall()]

        if not transactions:
            return None

        month = max(t["date"][:7] for t in transactions)

        monthly_income = sum(
            t["amount"] for t in transactions
            if t["transaction_type"] == "income"
            and t["date"].startswith(month)
        )

        category_spending = defaultdict(float)

        for transaction in transactions:
            if (
                transaction["transaction_type"] == "expense"
                and transaction["date"].startswith(month)
            ):
                category = transaction["category"] or "Uncategorized"
                category_spending[category] += transaction["amount"]

        return {
            "total_income": monthly_income,
            "total_expenses": sum(category_spending.values()),
            "category_totals": dict(category_spending),
            "observed_period_start": min(t["date"] for t in transactions),
            "observed_period_end": max(t["date"] for t in transactions)
        }

    finally:
        connection.close()


def create_budget(expense_analysis=None):

    # Use the Expense Agent's results when provided.
    # Otherwise, load data directly from the database.
    if expense_analysis is None:
        expense_analysis = get_expense_data_from_database()

    if not expense_analysis:
        return {"error": "No expense analysis data found."}

    monthly_income = float(
        expense_analysis.get("total_income", 0)
    )

    category_spending = defaultdict(
        float,
        {
            category: float(amount)
            for category, amount in
            expense_analysis.get("category_totals", {}).items()
        }
    )

    total_expenses = sum(category_spending.values())

    period_start = expense_analysis.get("observed_period_start")
    period_end = expense_analysis.get("observed_period_end")

    if not period_end:
        return {"error": "Expense analysis is missing its observed period."}

    month = period_end[:7]

    if monthly_income <= 0 or total_expenses <= 0:
        return {"error": "Insufficient income or expense data."}

    # Calculate savings target and spending limit.
    savings_target = monthly_income * SAVINGS_TARGET_PERCENT / 100
    spending_limit = monthly_income - savings_target

    fixed_spending = {}
    flexible_spending = {}

    for category, amount in category_spending.items():

        if category.strip().lower() in FIXED_CATEGORIES:
            fixed_spending[category] = amount
        else:
            flexible_spending[category] = amount

    fixed_total = sum(fixed_spending.values())
    flexible_total = sum(flexible_spending.values())

    flexible_allowance = spending_limit - fixed_total

    category_budgets = {}
    category_types = {}

    # Fixed expenses are protected.
    for category, amount in fixed_spending.items():

        category_budgets[category] = round(amount, 2)
        category_types[category] = "Fixed / Protected"

    # Check whether the savings target is feasible.
    if flexible_allowance < 0:

        status = "target_not_feasible"
        flexible_allowance = 0

        for category, amount in flexible_spending.items():

            category_budgets[category] = round(amount, 2)
            category_types[category] = "Flexible"

        flexible_reduction = 0
        shortfall = round(fixed_total - spending_limit, 2)

    else:

        if flexible_total > 0:

            flexible_budget_total = min(
                flexible_total,
                flexible_allowance
            )

            scale = flexible_budget_total / flexible_total

            for category, amount in flexible_spending.items():

                category_budgets[category] = round(
                    amount * scale, 2
                )

                category_types[category] = "Flexible"

            # Correct small rounding differences.
            difference = round(
                flexible_budget_total - sum(
                    category_budgets[c]
                    for c in flexible_spending
                ),
                2
            )

            if flexible_spending:

                largest_category = max(
                    flexible_spending,
                    key=flexible_spending.get
                )

                category_budgets[largest_category] = round(
                    category_budgets[largest_category] + difference,
                    2
                )

        else:

            for category in flexible_spending:

                category_budgets[category] = 0
                category_types[category] = "Flexible"

        flexible_reduction = round(
            max(0, flexible_total - flexible_allowance), 2
        )

        shortfall = 0

        status = (
            "reduction_required"
            if flexible_reduction > 0
            else "on_track"
        )

    required_reduction = round(
        max(0, total_expenses - spending_limit), 2
    )

    # Compare actual expenses with proposed category limits.
    category_budget_details = {}

    for category, limit in category_budgets.items():

        spent = category_spending.get(category, 0)

        category_budget_details[category] = {
            "actual_spending": round(spent, 2),
            "proposed_limit": round(limit, 2),
            "remaining_budget": round(limit - spent, 2),

            "budget_used_percentage": round(
                (spent / limit * 100) if limit > 0 else 0,
                2
            ),

            "status": (
                "over_budget" if spent > limit
                else "within_budget"
            )
        }

    # Save proposed budgets in SQLite.
    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM budgets WHERE month = ?",
            (month,)
        )

        for category, limit in category_budgets.items():

            cursor.execute("""
                INSERT INTO budgets (category, monthly_limit, month)
                VALUES (?, ?, ?)
            """, (category, limit, month))

        connection.commit()

    finally:
        connection.close()

    return {
        "month": month,
        "observed_period_start": period_start,
        "observed_period_end": period_end,

        "monthly_income": round(monthly_income, 2),
        "observed_expenses": round(total_expenses, 2),

        "savings_target": round(savings_target, 2),
        "spending_limit": round(spending_limit, 2),
        "required_reduction": required_reduction,

        "fixed_spending": round(fixed_total, 2),
        "flexible_spending": round(flexible_total, 2),
        "flexible_allowance": round(flexible_allowance, 2),

        "flexible_reduction_required": flexible_reduction,
        "fixed_cost_shortfall": shortfall,

        "status": status,

        "category_types": category_types,
        "category_budgets": category_budgets,
        "category_budget_details": category_budget_details,

        "data_source": "Expense Agent analysis",

        "budget_note": (
            "Limits are proposed monthly budgets based on "
            "observed spending. Review before adopting them."
        )
    }


if __name__ == "__main__":

    result = create_budget()

    print("\nFINWISE SMART BUDGET PLAN")

    for key, value in result.items():
        print(f"\n{key}:")
        print(value)
