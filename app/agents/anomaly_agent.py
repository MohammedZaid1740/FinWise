
from collections import defaultdict
from statistics import median

from app.database import get_connection


# Anomaly detection thresholds.
HIGH_VALUE_MULTIPLIER = 3
CATEGORY_OUTLIER_MULTIPLIER = 1.5
CONCENTRATION_THRESHOLD = 30
RECURRING_AMOUNT_TOLERANCE = 0.10

# Descriptions that commonly indicate expected large expenses.
EXPECTED_EXPENSE_KEYWORDS = (
    "rent",
    "mortgage"
)


def classify_high_value_transaction(transaction):

    description = str(
        transaction["description"] or ""
    ).lower()

    if any(
        keyword in description
        for keyword in EXPECTED_EXPENSE_KEYWORDS
    ):

        return {
            "classification": "Expected high-value",
            "severity": "Informational"
        }

    return {
        "classification": "Needs review",
        "severity": "High"
    }


def detect_anomalies(expense_analysis=None, budget_plan=None):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT date, description, amount, category
            FROM transactions
            WHERE transaction_type = 'expense'
            ORDER BY date
        """)

        transactions = [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()

    if not transactions:
        return {"error": "No expense transactions found."}

    # STEP 1: Get verified expense data.
    if expense_analysis:

        total_expenses = expense_analysis.get(
            "total_expenses",
            sum(t["amount"] for t in transactions)
        )

        category_totals = expense_analysis.get("category_totals", {})

    else:

        total_expenses = sum(t["amount"] for t in transactions)

        category_totals = defaultdict(float)

        for transaction in transactions:

            category = transaction["category"] or "Uncategorized"

            category_totals[category] += transaction["amount"]

        category_totals = dict(category_totals)

    # STEP 2: Calculate overall spending baseline.
    amounts = [t["amount"] for t in transactions]

    typical_expense = median(amounts)

    category_groups = defaultdict(list)
    merchant_groups = defaultdict(list)

    for transaction in transactions:

        category = transaction["category"] or "Uncategorized"

        category_groups[category].append(transaction)

        merchant = str(
            transaction["description"] or "Unknown"
        ).strip().lower()

        merchant_groups[merchant].append(transaction)

    anomalies = []

    flagged_transactions = set()

    # STEP 3: Detect unusually high-value transactions.
    for transaction in transactions:

        amount = transaction["amount"]

        threshold = typical_expense * HIGH_VALUE_MULTIPLIER

        if typical_expense > 0 and amount >= threshold:

            category = transaction["category"] or "Uncategorized"

            classification = classify_high_value_transaction(
                transaction
            )

            flagged_transactions.add((
                transaction["date"],
                transaction["description"],
                amount,
                category
            ))

            anomalies.append({

                "type": "High-value transaction",

                "severity": classification["severity"],

                "classification": classification["classification"],

                "description": transaction["description"],

                "amount": round(amount, 2),

                "category": category,

                "date": transaction["date"],

                "comparison_baseline": round(
                    typical_expense, 2
                ),

                "threshold_amount": round(
                    threshold, 2
                ),

                "baseline_multiplier": HIGH_VALUE_MULTIPLIER,

                "amount_above_threshold": round(
                    amount - threshold, 2
                ),

                "rule": (
                    f"Transaction amount >= "
                    f"{HIGH_VALUE_MULTIPLIER}x overall median"
                ),

                "reason": (
                    f"This transaction of ₹{amount:.2f} is "
                    f"{amount / typical_expense:.2f}x the typical "
                    f"expense of ₹{typical_expense:.2f}. "
                    f"The alert threshold is ₹{threshold:.2f}. "
                    + (
                        "Its description suggests an expected "
                        "large expense. It is retained for "
                        "visibility but does not automatically "
                        "indicate suspicious activity."
                        if classification["classification"] == "Expected high-value"
                        else "This unusually large transaction may need review."
                    )
                )
            })

    # STEP 4: Detect category-level spending outliers.
    for transaction in transactions:

        category = transaction["category"] or "Uncategorized"

        category_transactions = category_groups[category]

        if len(category_transactions) < 3:
            continue

        category_amounts = [
            item["amount"] for item in category_transactions
        ]

        category_median = median(category_amounts)

        if category_median <= 0:
            continue

        amount = transaction["amount"]

        threshold = category_median * CATEGORY_OUTLIER_MULTIPLIER

        transaction_key = (
            transaction["date"],
            transaction["description"],
            amount,
            category
        )

        if amount >= threshold and transaction_key not in flagged_transactions:

            flagged_transactions.add(transaction_key)

            anomalies.append({

                "type": "Category spending outlier",

                "severity": "Medium",

                "classification": "Category outlier",

                "description": transaction["description"],

                "amount": round(amount, 2),

                "category": category,

                "date": transaction["date"],

                "comparison_baseline": round(
                    category_median, 2
                ),

                "threshold_amount": round(
                    threshold, 2
                ),

                "baseline_multiplier": CATEGORY_OUTLIER_MULTIPLIER,

                "amount_above_threshold": round(
                    amount - threshold, 2
                ),

                "category_transaction_count": len(
                    category_transactions
                ),

                "rule": (
                    f"Transaction amount >= "
                    f"{CATEGORY_OUTLIER_MULTIPLIER}x "
                    f"category median"
                ),

                "reason": (
                    f"This ₹{amount:.2f} purchase is "
                    f"{amount / category_median:.2f}x the "
                    f"typical {category} purchase of "
                    f"₹{category_median:.2f}. "
                    f"The alert threshold is ₹{threshold:.2f}."
                )
            })

    # STEP 5: Detect repeated merchant activity.
    repeated_merchants = []

    for merchant, merchant_transactions in merchant_groups.items():

        if len(merchant_transactions) >= 2:

            repeated_merchants.append({

                "merchant": merchant_transactions[0]["description"],

                "transaction_count": len(merchant_transactions),

                "total_spent": round(
                    sum(t["amount"] for t in merchant_transactions), 2
                ),

                "dates": [
                    t["date"] for t in merchant_transactions
                ],

                "amounts": [
                    round(t["amount"], 2)
                    for t in merchant_transactions
                ],

                "note": (
                    "This merchant appears multiple times. "
                    "Repeated activity does not necessarily mean "
                    "a subscription."
                )
            })

    repeated_merchants.sort(
        key=lambda item: item["total_spent"],
        reverse=True
    )

    # STEP 6: Identify possible recurring payments.
    recurring_candidates = []

    for merchant, merchant_transactions in merchant_groups.items():

        if len(merchant_transactions) < 2:
            continue

        merchant_amounts = [
            t["amount"] for t in merchant_transactions
        ]

        average_amount = sum(merchant_amounts) / len(merchant_amounts)

        difference = max(merchant_amounts) - min(merchant_amounts)

        if (
            average_amount > 0
            and difference <= average_amount * RECURRING_AMOUNT_TOLERANCE
        ):

            recurring_candidates.append({

                "merchant": merchant_transactions[0]["description"],

                "transaction_count": len(merchant_transactions),

                "average_amount": round(average_amount, 2),

                "dates": [
                    t["date"] for t in merchant_transactions
                ],

                "confidence": "Possible",

                "note": (
                    "Repeated payments with similar amounts. "
                    "Similar amounts alone do not establish a "
                    "recurring payment schedule. Check dates "
                    "and merchant details for confirmation."
                )
            })

    # STEP 7: Detect categories with concentrated spending.
    concentrated_categories = []

    for category, amount in category_totals.items():

        if total_expenses <= 0:
            continue

        percentage = (amount / total_expenses) * 100

        if percentage >= CONCENTRATION_THRESHOLD:

            concentrated_categories.append({

                "category": category,

                "total_spent": round(amount, 2),

                "percentage": round(percentage, 2),

                "severity": "Informational",

                "threshold_percentage": CONCENTRATION_THRESHOLD,

                "rule": (
                    f"Category share >= "
                    f"{CONCENTRATION_THRESHOLD}% of expenses"
                ),

                "reason": (
                    f"{category} accounts for "
                    f"{percentage:.2f}% of total expenses, "
                    f"which meets or exceeds the "
                    f"{CONCENTRATION_THRESHOLD}% concentration threshold."
                )
            })

    concentrated_categories.sort(
        key=lambda item: item["percentage"],
        reverse=True
    )

    # STEP 8: Compare spending against proposed category budgets.
    budget_alerts = []

    if budget_plan and not budget_plan.get("error"):

        proposed_budgets = budget_plan.get(
            "category_budgets", {}
        )

        actual_by_category = {
            category.strip().lower(): (category, amount)
            for category, amount in category_totals.items()
        }

        for budget_category, proposed_limit in proposed_budgets.items():

            actual_entry = actual_by_category.get(
                budget_category.strip().lower()
            )

            if actual_entry is None:
                continue

            actual_category, actual_spending = actual_entry

            if proposed_limit <= 0:
                continue

            if actual_spending > proposed_limit:

                excess = actual_spending - proposed_limit

                percentage_over = (excess / proposed_limit) * 100

                severity = (
                    "High" if percentage_over >= 25 else "Medium"
                )

                budget_alerts.append({

                    "category": actual_category,

                    "actual_spending": round(
                        actual_spending, 2
                    ),

                    "proposed_limit": round(
                        proposed_limit, 2
                    ),

                    "excess": round(excess, 2),

                    "percentage_over": round(
                        percentage_over, 2
                    ),

                    "severity": severity,

                    "rule": "Actual spending > proposed category budget",

                    "reason": (
                        f"Observed spending in {actual_category} "
                        f"is ₹{excess:.2f} above its proposed "
                        f"budget limit of ₹{proposed_limit:.2f}."
                    )
                })

    budget_alerts.sort(
        key=lambda item: item["excess"],
        reverse=True
    )

    # STEP 9: Return all findings and detection rules.
    return {

        "total_expenses": round(total_expenses, 2),

        "typical_expense": round(typical_expense, 2),

        "transaction_count": len(transactions),

        "anomaly_count": len(anomalies),

        "flagged_transactions": anomalies,

        "repeated_merchants": repeated_merchants,

        "recurring_candidates": recurring_candidates,

        "concentrated_categories": concentrated_categories,

        "budget_alerts": budget_alerts,

        "budget_alert_count": len(budget_alerts),

        "analysis_rules": {

            "high_value_multiplier": HIGH_VALUE_MULTIPLIER,

            "category_outlier_multiplier": CATEGORY_OUTLIER_MULTIPLIER,

            "concentration_threshold_percentage": CONCENTRATION_THRESHOLD,

            "recurring_amount_tolerance_percentage": (
                RECURRING_AMOUNT_TOLERANCE * 100
            )
        },

        "budget_comparison_note": (
            "Budget alerts compare observed spending with proposed "
            "category limits. They are not fraud alerts. If the "
            "transaction period is incomplete, these comparisons "
            "reflect only the observed period."
        ),

        "data_source": (
            "Expense Agent analysis and Budget Agent plan"
            if expense_analysis and budget_plan
            else "Database fallback"
        ),

        "disclaimer": (
            "These are statistical alerts for review, "
            "not confirmed fraud or financial misconduct. "
            "Potential recurring payments are not confirmed subscriptions."
        )
    }


if __name__ == "__main__":

    result = detect_anomalies()

    for key, value in result.items():

        print(f"\n{key}:")
        print(value)
