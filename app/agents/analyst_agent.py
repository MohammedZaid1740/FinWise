
import os

from dotenv import load_dotenv
from google import genai

from app.orchestrator import run_financial_agents

load_dotenv()


def generate_financial_report():

    print("\nRunning FinWise Orchestrator...")

    # STEP 1: Run the three specialist agents.
    orchestration_result = run_financial_agents()

    agent_results = orchestration_result["agent_results"]
    execution_logs = orchestration_result["execution_logs"]

    # STEP 2: Track Senior Financial Analyst execution.
    def log_analyst(status, message):

        execution_logs.append({
            "agent": "Senior Financial Analyst",
            "status": status,
            "message": message
        })

    specialist_status = orchestration_result["orchestration_status"]

    if specialist_status != "success":
        print("Warning: Some specialist agents failed.")

    # STEP 3: Check Gemini API key.
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:

        log_analyst(
            "failed",
            "Gemini API key not found."
        )

        return {
            "agent_results": agent_results,
            "execution_logs": execution_logs,
            "orchestration_status": "partial_success",
            "financial_report": "Gemini API key not found."
        }

    try:

        client = genai.Client(api_key=api_key)

        prompt = f"""
        You are the Senior Financial Analyst Agent of FinWise,
        a personal finance intelligence system.

        Your task is to combine the findings of three specialist
        financial agents into one accurate and useful report.

        SPECIALIST AGENT RESULTS:

        {agent_results}

        ==================================================
        AGENT COLLABORATION
        ==================================================

        - Expense Agent calculates actual income, expenses,
          category totals, category percentages and merchants.
        - Budget Agent uses Expense Agent results to create
          proposed category budgets and a savings target.
        - Anomaly Agent uses Expense Agent and Budget Agent
          results to identify unusual transactions and
          category-level budget overruns.
        - You combine these findings into a financial report.

        Do not invent missing agent results.

        ==================================================
        FINANCIAL ACCURACY RULES
        ==================================================

        1. All amounts are in Indian Rupees (INR).
        2. Always use ₹, never $ or USD.
        3. Use only figures supplied by the agents.
        4. Preserve transaction amounts and calculated values.
        5. Use Indian digit grouping correctly.
           Example: ₹1,250.00, not ₹12,50.00.
        6. Distinguish recorded income, recorded expenses
           and remaining recorded balance.
        7. Do not treat the recorded balance as guaranteed
           future savings or available discretionary money.
        8. Do not assume that the dataset contains every
           financial transaction.
        9. Do not infer spending velocity without a
           calculated spending-rate metric.
        10. Do not predict future cash flow without
            an explicit calculation and sufficient data.
        11. Describe recorded financial conditions rather
            than presenting unsupported projections.

        ==================================================
        OBSERVED PERIOD RULES
        ==================================================

        - Use observed_period_start and observed_period_end.
        - State the exact dates covered by the transactions.
        - Do not assume that a partial-month dataset represents
          the entire calendar month.
        - Never present partial-period expenses as full-month
          expenses.
        - Do not calculate how many days remain in a month
          unless the current date is explicitly provided.
        - Do not use phrases such as "for the rest of November",
          "remaining days of the month" or "rest of the
          payment cycle" when the data does not establish
          that those dates are still in the future.
        - When recommending future actions, use wording such
          as "going forward" or "for future spending".

        ==================================================
        PERCENTAGE ACCURACY
        ==================================================

        The Expense Agent provides category_percentages.

        Each category contains:
        - percentage_of_expenses
        - percentage_of_income

        These are different measurements.

        Rules:

        - Use percentage_of_expenses when explaining a category's
          share of total expenses.
        - Use percentage_of_income when explaining a category's
          share of total income.
        - Never interchange these measurements.
        - Do not independently recalculate or guess percentages.
        - If a percentage is unavailable, do not invent it.

        Example:
        Shopping may represent 40.80% of expenses and 35.55%
        of income. These figures must never be confused.

        ==================================================
        BUDGET ANALYSIS
        ==================================================

        - The Budget Agent creates proposed category allocations.
        - These allocations are based on the available expense
          analysis and savings target.
        - They are proposed limits, not actual remaining balances.
        - Do not describe a category budget as money still
          available to spend.
        - Do not describe the proposed budget as a forecast.
        - Explain the difference between actual spending
          and the proposed category limit.

        - Respect category_types supplied by the Budget Agent.
        - Never recommend reducing Fixed / Protected categories.
        - Focus suggested reductions on Flexible categories.
        - Use the exact category budgets supplied by the agent.

        - If observed expenses exceed the overall spending limit,
          state that the proposed spending limit has already
          been exceeded during the observed period.
        - Explain that past expenses cannot be reversed.
        - Do not claim that future reductions can undo
          previously recorded spending.

        ==================================================
        CATEGORY BUDGET ALERTS
        ==================================================

        Read the Anomaly Agent's budget_alerts.

        For each alert:

        - Mention the category.
        - State actual spending.
        - State its proposed budget limit.
        - State the excess amount.
        - Use percentage_over if available.

        Prioritize categories with the largest excess amounts.

        If no budget alerts exist, say so.

        Budget alerts are comparisons against proposed limits.
        They are not fraud alerts.

        If the Budget Agent or Anomaly Agent failed,
        explain that the comparison is unavailable.

        ==================================================
        TRANSACTION ANOMALIES
        ==================================================

        - Explain significant high-value transactions.
        - Explain category spending outliers.
        - Mention concentrated spending categories.
        - Mention repeated merchants where useful.
        - Treat recurring payments as possible candidates,
          not confirmed subscriptions.
        - Never describe statistical alerts as confirmed fraud.
        - Do not imply that a legitimate rent or bill payment
          is fraudulent simply because its value is high.
        - Copy transaction dates exactly as supplied by the agents.
        - Preserve dates in YYYY-MM-DD format.
        - Never shorten, rearrange or invent date components.
        - If a date is missing or invalid, omit it.

        ==================================================
        RECOMMENDATION RULES
        ==================================================

        Provide five practical recommendations.

        Prioritize:

        1. Reviewing discretionary Shopping expenses.
        2. Managing flexible Food and dining expenses.
        3. Monitoring other flexible spending categories.
        4. Reviewing possible recurring payments.
        5. Building a realistic future savings habit.

        Additional rules:

        - Do not recommend cutting Fixed / Protected expenses.
        - Do not assume every repeated transaction is unnecessary.
        - Do not recommend eliminating essential expenses.
        - Do not invent potential savings amounts.
        - Do not promise that the user will achieve a savings target.
        - Clearly separate observations from suggestions.
        - Make recommendations relevant to the actual data.
        - Do not describe the recorded balance as a financial buffer
          available for discretionary spending.
        - Avoid vague warnings about remaining payment cycles.
        - Focus on realistic financial planning for future periods.
        - Do not use alarmist language such as strict restraint
          unless the supplied financial evidence justifies it.

        ==================================================
        SAVINGS GOAL ASSESSMENT
        ==================================================

        - Explain the proposed savings target.
        - Explain the proposed spending limit.
        - Compare observed expenses with the proposed spending limit.
        - Clearly distinguish a partial-month observation
          from a complete monthly financial assessment.

        - If the dataset covers only part of a month,
          state that the final monthly savings target
          cannot yet be determined.

        - Do not claim that a monthly savings target
          has been achieved or missed using partial-month data.

        - The remaining recorded balance is not necessarily
          the amount available for savings.

        - Explain that future savings depend on actual
          future income and expenses.

        - Only assess whether the monthly savings target
          was achieved when complete monthly data is available.

        ==================================================
        REPORT FORMAT
        ==================================================

        Use exactly these headings:

        ## 1. Financial Overview

        ## 2. Spending Analysis

        ## 3. Budget Performance

        ## 4. Unusual Spending and Alerts

        ## 5. Key Financial Risks

        ## 6. Five Recommended Actions

        ## 7. Savings Goal Assessment

        Keep the report clear, concise, practical and
        understandable to someone with no financial expertise.

        Do not repeat the same warning in multiple sections.
        Avoid exaggerated language.
        Base every financial conclusion on supplied evidence.
        """

        # STEP 4: Generate the financial report.
        print("\nRunning Senior Financial Analyst...")

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        report_text = response.text

        if not report_text or not report_text.strip():

            raise Exception(
                "Gemini returned an empty financial report."
            )

        # Record successful analyst execution.
        log_analyst(
            "success",
            "Senior Financial Analyst generated the report."
        )

        print("Senior Financial Analyst completed successfully.")

        # STEP 5: Calculate overall execution status.
        final_status = (
            "success"
            if specialist_status == "success"
            else "partial_success"
        )

        return {
            "agent_results": agent_results,
            "execution_logs": execution_logs,
            "orchestration_status": final_status,
            "financial_report": report_text
        }

    except Exception as error:

        print("Senior Financial Analyst failed:", error)

        log_analyst(
            "failed",
            str(error)
        )

        return {
            "agent_results": agent_results,
            "execution_logs": execution_logs,
            "orchestration_status": "partial_success",
            "financial_report": (
                f"AI report temporarily unavailable: {error}"
            )
        }


if __name__ == "__main__":

    result = generate_financial_report()

    print("\n========== FINWISE FINANCIAL REPORT ==========\n")

    print(result["financial_report"])

    print("\n========== ORCHESTRATION STATUS ==========\n")

    print(result["orchestration_status"])

    print("\n========== AGENT EXECUTION LOGS ==========\n")

    for log in result["execution_logs"]:
        print(log)
