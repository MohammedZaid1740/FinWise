
from app.agents.expense_agent import analyze_expenses
from app.agents.budget_agent import create_budget
from app.agents.anomaly_agent import detect_anomalies


def run_financial_agents():

    print("\n========== FINWISE ORCHESTRATOR ==========")

    agent_results = {}
    execution_logs = []

    def execute_agent(agent_name, result_key, agent_function, *args):

        print(f"\nRunning {agent_name}...")

        try:

            result = agent_function(*args)

            if isinstance(result, dict) and "error" in result:
                raise Exception(result["error"])

            agent_results[result_key] = result

            execution_logs.append({
                "agent": agent_name,
                "status": "success",
                "message": f"{agent_name} completed successfully."
            })

            print(f"{agent_name} completed successfully.")

            return result

        except Exception as error:

            agent_results[result_key] = {
                "error": str(error)
            }

            execution_logs.append({
                "agent": agent_name,
                "status": "failed",
                "message": str(error)
            })

            print(f"{agent_name} failed:", error)

            return None

    # STEP 1: Expense Agent analyzes transactions.
    expense_analysis = execute_agent(
        "Expense Agent",
        "expense_analysis",
        analyze_expenses
    )

    # STEP 2: Budget Agent receives Expense Agent's analysis.
    if expense_analysis:

        budget_plan = execute_agent(
            "Budget Agent",
            "budget_plan",
            create_budget,
            expense_analysis
        )

    else:

        budget_plan = None

        agent_results["budget_plan"] = {
            "error": "Budget Agent could not run because Expense Agent failed."
        }

        execution_logs.append({
            "agent": "Budget Agent",
            "status": "failed",
            "message": "Expense Agent results were unavailable."
        })

   # STEP 3: Anomaly Agent receives expense analysis
    # and the proposed budget from the previous agents.

    anomaly_analysis = execute_agent(
        "Anomaly Agent",
        "anomaly_analysis",
        detect_anomalies,
        expense_analysis,
        budget_plan
    )

    successful_agents = [
        log for log in execution_logs
        if log["status"] == "success"
    ]

    failed_agents = [
        log["agent"] for log in execution_logs
        if log["status"] == "failed"
    ]

    return {
        "agent_results": agent_results,
        "execution_logs": execution_logs,

        "orchestration_status": (
            "partial_success" if failed_agents
            else "success"
        ),

        "failed_agents": failed_agents,
        "agents_executed": len(successful_agents)
    }


if __name__ == "__main__":

    result = run_financial_agents()

    print("\n========== ORCHESTRATION RESULT ==========")

    print("Status:", result["orchestration_status"])
    print("Agents executed:", result["agents_executed"])
    print("Failed agents:", result["failed_agents"])

    print("\nAgent Execution Logs:")

    for log in result["execution_logs"]:
        print(log)

    print("\nBudget Data Source:")

    budget = result["agent_results"].get("budget_plan", {})

    print(budget.get("data_source", "Unavailable"))
