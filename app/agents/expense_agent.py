
import os
from collections import defaultdict

from dotenv import load_dotenv
from google import genai

from app.database import get_connection

load_dotenv()


def analyze_expenses():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT date, description, amount, transaction_type, category
        FROM transactions
        ORDER BY date
    """)

    transactions = [dict(row) for row in cursor.fetchall()]
    connection.close()

    if not transactions:
        return {"error": "No transactions found."}

    # Separate income and expenses.
    expenses = [
        t for t in transactions
        if t["transaction_type"] == "expense"
    ]

    income = [
        t for t in transactions
        if t["transaction_type"] == "income"
    ]

    total_expenses = sum(t["amount"] for t in expenses)
    total_income = sum(t["amount"] for t in income)

    # Calculate spending category-wise.
    category_totals = defaultdict(float)

    for transaction in expenses:

        category = transaction["category"] or "Uncategorized"

        category_totals[category] += transaction["amount"]

    # Find frequently used merchants.
    merchant_totals = defaultdict(float)
    merchant_counts = defaultdict(int)

    for transaction in expenses:

        merchant = transaction["description"]

        merchant_totals[merchant] += transaction["amount"]
        merchant_counts[merchant] += 1

    frequent_merchants = []

    for merchant, count in merchant_counts.items():

        if count >= 2:

            frequent_merchants.append({
                "merchant": merchant,
                "transactions": count,
                "total_spent": round(merchant_totals[merchant], 2)
            })

    frequent_merchants.sort(
        key=lambda item: item["total_spent"],
        reverse=True
    )

    # Calculate category percentages using verified figures.
    category_percentages = {}

    if total_expenses > 0:

        for category, amount in category_totals.items():

            category_percentages[category] = {
                "percentage_of_expenses": round(
                    (amount / total_expenses) * 100, 2
                ),
                "percentage_of_income": (
                    round((amount / total_income) * 100, 2)
                    if total_income > 0 else None
                )
            }

    # Prepare calculated financial data.
    analysis = {
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "remaining_balance": round(
            total_income - total_expenses, 2
        ),
        "transaction_count": len(transactions),
        "expense_transaction_count": len(expenses),
        "income_transaction_count": len(income),

        "observed_period_start": min(
            t["date"] for t in transactions
        ),
        "observed_period_end": max(
            t["date"] for t in transactions
        ),

        "category_totals": {
            category: round(amount, 2)
            for category, amount in category_totals.items()
        },

        "category_percentages": category_percentages,

        "frequent_merchants": frequent_merchants
    }

    # Ask Gemini to explain the calculated results.
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:

        analysis["ai_insights"] = "Gemini API key not found."

        return analysis

    try:

        client = genai.Client(api_key=api_key)

        prompt = f"""
        You are the Expense Analysis Agent in FinWise,
        a personal finance intelligence system.

        Analyse the following verified financial data:

        {analysis}

        YOUR RESPONSIBILITIES:

        1. Explain the user's biggest spending categories.
        2. Identify important spending patterns.
        3. Mention frequently used merchants.
        4. Suggest three practical ways to manage expenses.
        5. Clearly distinguish observations from suggestions.
        6. Analyse only the transactions provided.

        FINANCIAL ACCURACY RULES:

        - All amounts are in Indian Rupees (INR).
        - Always use ₹, never $ or USD.
        - Do not invent transactions or financial figures.
        - Do not call a purchase a subscription unless the data
          actually supports that conclusion.
        - Do not assume the data covers a complete month.
        - State the exact observed transaction period.
        - Do not describe a partial-month total as a full-month total.
        - Do not assume future spending or income.

        PERCENTAGE RULES:

        - Use category_percentages for category comparisons.
        - percentage_of_expenses means the category's share
          of total recorded expenses.
        - percentage_of_income means the category's share
          of total recorded income.
        - Never confuse these two percentages.
        - When discussing a category's share of spending,
          explicitly say "percentage of total expenses".
        - When discussing its share of income,
          explicitly say "percentage of total income".
        - Never calculate percentages using an incorrect denominator.
        - If a percentage is unavailable, do not invent it.

        TIME-PERIOD RULES:

        - The observed data period is defined by
          observed_period_start and observed_period_end.
        - If the period is incomplete, explicitly mention that.
        - Do not recommend actions for the "rest of the observed
          period" if that period has already ended.
        - Use phrases such as "going forward" or "in future
          spending" for recommendations.

        REPORT FORMAT:

        ### 1. Observations

        Explain income, expenses, recorded balance,
        biggest categories and merchant patterns.

        ### 2. Spending Patterns

        Explain important concentrations and repeated spending.

        ### 3. Three Practical Suggestions

        Provide three realistic and actionable recommendations.

        Keep the report concise, clear and evidence-based.
        """

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        if not response.text or not response.text.strip():

            raise Exception("Gemini returned an empty response.")

        analysis["ai_insights"] = response.text

    except Exception as error:

        analysis["ai_insights"] = (
            f"AI analysis temporarily unavailable: {error}"
        )

    return analysis


if __name__ == "__main__":

    result = analyze_expenses()

    for key, value in result.items():

        print(f"\n{key}:")
        print(value)
