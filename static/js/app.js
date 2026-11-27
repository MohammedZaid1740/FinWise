
let spendingChart = null;

// Format numbers as Indian Rupees
function formatCurrency(amount) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0
    }).format(amount || 0);
}


// Safely display text
function safeText(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}


// Load dashboard data from FastAPI
async function loadDashboard() {

    const button = document.querySelector(".primary-button");
    button.disabled = true;
    button.textContent = "Analysing...";

    try {

        const response = await fetch("/api/analyze");

        if (!response.ok) {
            throw new Error("Unable to fetch financial analysis.");
        }

        const data = await response.json();

        if (!data.agent_results) {
            throw new Error("Agent results are missing.");
        }

        const expense = data.agent_results.expense_analysis;
        const budget = data.agent_results.budget_plan;
        const anomaly = data.agent_results.anomaly_analysis;

        displayOverview(expense, anomaly);
        displayCategories(expense.category_totals);
        displayChart(expense.category_totals);
        displayBudget(budget, expense);
        displayAnomalies(anomaly);
        displayMerchants(expense.frequent_merchants);
        displayAIInsights(expense.ai_insights);
        displayFinancialReport(data.financial_report);
        displayAgentActivity(data);

    } catch (error) {

        alert("Dashboard error: " + error.message);
        console.error(error);

    } finally {

        button.disabled = false;
        button.textContent = "↻ Refresh Analysis";
    }
}


// Financial overview cards
function displayOverview(expense, anomaly) {

    document.getElementById("income").textContent =
        formatCurrency(expense.total_income);

    document.getElementById("expenses").textContent =
        formatCurrency(expense.total_expenses);

    document.getElementById("balance").textContent =
        formatCurrency(expense.remaining_balance);

    document.getElementById("anomaly-count").textContent =
        anomaly.anomaly_count;

    document.getElementById("alert-tag").textContent =
        `${anomaly.anomaly_count || 0} Transaction Alerts · ${anomaly.budget_alert_count || 0} Budget Alerts`;
}


// Spending categories
function displayCategories(categories) {

    const container = document.getElementById("category-list");

    const sortedCategories = Object.entries(categories)
        .sort((a, b) => b[1] - a[1]);

    container.innerHTML = sortedCategories.map(([name, amount]) => `
        <div class="category-row">
            <span class="category-name">${safeText(name)}</span>
            <span class="category-amount">${formatCurrency(amount)}</span>
        </div>
    `).join("");
}


// Spending chart
function displayChart(categories) {

    const context = document
        .getElementById("spendingChart")
        .getContext("2d");

    const labels = Object.keys(categories);
    const values = Object.values(categories);

    if (spendingChart) {
        spendingChart.destroy();
    }

    spendingChart = new Chart(context, {
        type: "doughnut",

        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: [
                    "#3478ed",
                    "#35b89a",
                    "#f3ad4e",
                    "#9a7be8",
                    "#e87979",
                    "#55b6d5",
                    "#8b9bad"
                ],
                borderWidth: 2,
                borderColor: "#ffffff"
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    position: "bottom"
                }
            }
        }
    });
}


// Budget section


function displayBudget(budget, expense) {
    document.getElementById("savings-target").textContent =
        formatCurrency(budget.savings_target);

    document.getElementById("spending-limit").textContent =
        formatCurrency(budget.spending_limit);

    document.getElementById("required-reduction").textContent =
        formatCurrency(budget.required_reduction);

    const container = document.getElementById("budget-list");

    const details = budget.category_budget_details || {};
    const types = budget.category_types || {};

    let html = "";

    for (const [category, item] of Object.entries(details)) {
        const spent = item.actual_spending;
        const limit = item.proposed_limit;
        const remaining = item.remaining_budget;
        const percentage = item.budget_used_percentage;

        const isFixed = types[category] === "Fixed / Protected";

        const statusText = isFixed
            ? "Fixed / Protected"
            : item.status === "over_budget"
                ? "Over budget"
                : "Within budget";

        const statusClass = item.status === "over_budget"
            ? "over-budget-label"
            : isFixed
                ? "fixed-label"
                : "flexible-label";

        const barWidth = Math.min(percentage, 100);

        html += `
            <div class="budget-row">
                <div class="budget-info">
                    <div>
                        <strong>${safeText(category)}</strong>
                        <span class="${statusClass}">
                            ${statusText}
                        </span>
                    </div>

                    <span>
                        ${formatCurrency(spent)} /
                        ${formatCurrency(limit)}
                    </span>
                </div>

                <div class="progress-track">
                    <div
                        class="progress-fill"
                        style="width: ${barWidth}%">
                    </div>
                </div>

                <small>
                    ${
                        isFixed
                            ? "Protected expense"
                            : item.status === "over_budget"
                                ? "Exceeded by " + formatCurrency(Math.abs(remaining))
                                : "Remaining: " + formatCurrency(remaining)
                    }
                    (${percentage}% used)
                </small>
            </div>
        `;
    }

    container.innerHTML = html;

    if (budget.status === "target_not_feasible") {
        container.innerHTML += `
            <p class="budget-warning">
                Your savings target cannot be reached without
                changing protected expenses or increasing income.
                Shortfall: ${formatCurrency(budget.fixed_cost_shortfall)}
            </p>
        `;
    }
}



// Anomaly alerts
function displayAnomalies(anomaly) {

    const container = document.getElementById("anomaly-list");

    let html = "";


    // 1. Category-level budget alerts
    html += `<h3>Category Budget Alerts</h3>`;

    if (!anomaly.budget_alerts ||
        anomaly.budget_alerts.length === 0) {

        html += `
            <p class="muted">
                No category-level budget overruns detected.
            </p>
        `;

    } else {

        html += `
            <p class="muted">
                ${anomaly.budget_alert_count || anomaly.budget_alerts.length}
                categories exceed their proposed budget limits.
            </p>
        `;

        html += anomaly.budget_alerts.map(item => {

            const severityClass =
                item.severity === "High" ? "severity-high" :
                item.severity === "Medium" ? "severity-medium" :
                "severity-info";

            return `
                <div class="alert-row">

                    <div class="alert-heading">
                        <h4>${safeText(item.category)}</h4>

                        <span class="${severityClass}">
                            ${safeText(item.severity)}
                        </span>
                    </div>

                    <p>
                        Actual spending:
                        <strong>${formatCurrency(item.actual_spending)}</strong><br>

                        Proposed limit:
                        <strong>${formatCurrency(item.proposed_limit)}</strong><br>

                        Amount over budget:
                        <strong>${formatCurrency(item.excess)}</strong><br>

                        Percentage over:
                        <strong>${safeText(item.percentage_over)}%</strong>
                    </p>

                    <small>${safeText(item.reason)}</small>

                    ${item.rule ? `
                        <p class="muted">
                            Detection rule: ${safeText(item.rule)}
                        </p>
                    ` : ""}

                </div>
            `;

        }).join("");
    }

    html += `
        <p class="muted">
            ${safeText(anomaly.budget_comparison_note || "")}
        </p>
    `;


    // 2. Transaction alerts with statistical evidence
    html += `<h3>Transaction Alerts</h3>`;

    if (!anomaly.flagged_transactions ||
        anomaly.flagged_transactions.length === 0) {

        html += `
            <p class="muted">
                No unusual transactions detected.
            </p>
        `;

    } else {

        html += anomaly.flagged_transactions.map(item => {

            const severityClass =
                item.severity === "High" ? "severity-high" :
                item.severity === "Medium" ? "severity-medium" :
                "severity-info";

            return `
                <div class="alert-row">

                    <div class="alert-heading">
                        <h4>
                            ${safeText(item.type)} —
                            ${safeText(item.description)}
                        </h4>

                        <span class="${severityClass}">
                            ${safeText(item.severity || "Informational")}
                        </span>
                        
                        ${item.classification ? `
                            <span class="classification-label">
                                ${safeText(item.classification)}
                            </span>
                        ` : ""}
                    </div>

                    <p>
                        Amount:
                        <strong>${formatCurrency(item.amount)}</strong><br>

                        Category: ${safeText(item.category)}<br>

                        Date: ${safeText(item.date)}
                    </p>

                    <p>
                        <strong>Detection Evidence</strong><br>

                        Comparison baseline:
                        <strong>${formatCurrency(item.comparison_baseline)}</strong><br>

                        Detection threshold:
                        <strong>${formatCurrency(item.threshold_amount)}</strong><br>

                        Amount above threshold:
                        <strong>${formatCurrency(item.amount_above_threshold)}</strong><br>

                        Baseline multiplier:
                        <strong>${safeText(item.baseline_multiplier)}x</strong>
                    </p>

                    ${item.category_transaction_count ? `
                        <p>
                            Transactions in category:
                            ${safeText(item.category_transaction_count)}
                        </p>
                    ` : ""}

                    <small>
                        Reason: ${safeText(item.reason)}
                    </small>

                    ${item.rule ? `
                        <p class="muted">
                            Detection rule: ${safeText(item.rule)}
                        </p>
                    ` : ""}

                </div>
            `;

        }).join("");
    }


    // 3. Repeated merchant activity
    html += `<h3>Repeated Merchant Activity</h3>`;

    if (!anomaly.repeated_merchants ||
        anomaly.repeated_merchants.length === 0) {

        html += `
            <p class="muted">
                No repeated merchants found.
            </p>
        `;

    } else {

        html += anomaly.repeated_merchants.map(item => `
            <div class="alert-row">

                <h4>${safeText(item.merchant)}</h4>

                <p>
                    Transactions:
                    <strong>${safeText(item.transaction_count)}</strong><br>

                    Total spent:
                    <strong>${formatCurrency(item.total_spent)}</strong>
                </p>

                <small>${safeText(item.note)}</small>

            </div>
        `).join("");
    }


    // 4. Potential recurring payments
    html += `<h3>Potential Recurring Payments</h3>`;

    if (!anomaly.recurring_candidates ||
        anomaly.recurring_candidates.length === 0) {

        html += `
            <p class="muted">
                No potential recurring payments detected.
            </p>
        `;

    } else {

        html += anomaly.recurring_candidates.map(item => `
            <div class="alert-row">

                <h4>${safeText(item.merchant)}</h4>

                <p>
                    Average payment:
                    <strong>${formatCurrency(item.average_amount)}</strong><br>

                    Transactions:
                    ${safeText(item.transaction_count)}<br>

                    Confidence:
                    ${safeText(item.confidence)}
                </p>

                <small>${safeText(item.note)}</small>

            </div>
        `).join("");
    }


    // 5. Concentrated spending categories
    html += `<h3>Concentrated Spending</h3>`;

    if (!anomaly.concentrated_categories ||
        anomaly.concentrated_categories.length === 0) {

        html += `
            <p class="muted">
                No concentrated spending categories found.
            </p>
        `;

    } else {

        html += anomaly.concentrated_categories.map(item => `
            <div class="alert-row">

                <h4>${safeText(item.category)}</h4>

                <p>
                    Total spent:
                    <strong>${formatCurrency(item.total_spent)}</strong><br>

                    Share of expenses:
                    <strong>${safeText(item.percentage)}%</strong>
                </p>

                <small>${safeText(item.reason)}</small>

                ${item.rule ? `
                    <p class="muted">
                        Detection rule: ${safeText(item.rule)}
                    </p>
                ` : ""}

            </div>
        `).join("");
    }


    // 6. Statistical alert disclaimer
    html += `
        <p class="muted">
            ${safeText(anomaly.disclaimer || "")}
        </p>
    `;

    container.innerHTML = html;
}






// Frequent merchants
function displayMerchants(merchants) {

    const container = document.getElementById("merchant-list");

    if (!merchants || merchants.length === 0) {
        container.innerHTML =
            '<p class="muted">No repeated merchants found.</p>';
        return;
    }

    container.innerHTML = merchants.map(merchant => `

        <div class="merchant-row">

            <div>
                <strong>${safeText(merchant.merchant)}</strong>
                <p class="muted">
                    ${merchant.transactions} transactions
                </p>
            </div>

            <strong>${formatCurrency(merchant.total_spent)}</strong>

        </div>

    `).join("");
}


// Expense Agent AI insights
function displayAIInsights(insights) {
    const container = document.getElementById("ai-insights");

    if (!insights) {
        container.textContent = "No AI insights available.";
        return;
    }

    const html = marked.parse(insights);
    container.innerHTML = DOMPurify.sanitize(html);
}



// Senior Financial Analyst report
function displayFinancialReport(report) {
    const container = document.getElementById("financial-report");

    if (!report) {
        container.textContent = "No financial report available.";
        return;
    }

    const html = marked.parse(report);
    container.innerHTML = DOMPurify.sanitize(html);
}


// Agent execution status

// Agent execution status and collaboration results
function displayAgentActivity(data) {

    const container = document.getElementById("agent-activity");
    const statusTag = document.getElementById("orchestration-status");

    if (!container || !statusTag) {
        console.error("Agent Activity HTML elements not found.");
        return;
    }

    const logs = data.execution_logs || [];
    const results = data.agent_results || {};

    // All four agents in execution order.
    const agentNames = [
        "Expense Agent",
        "Budget Agent",
        "Anomaly Agent",
        "Senior Financial Analyst"
    ];

    // Update agent status cards.
    const cards = container.querySelectorAll(".agent-card");

    agentNames.forEach((name, index) => {

        const card = cards[index];

        if (!card) return;

        const statusElement = card.querySelector(".agent-status");

        if (!statusElement) return;

        const log = logs.find(item => item.agent === name);

        if (!log) {

            statusElement.textContent = "Not executed";
            statusElement.className = "agent-status pending";

        } else if (log.status === "success") {

            statusElement.textContent =
                name === "Senior Financial Analyst"
                    ? "Report generated"
                    : "Completed";

            statusElement.className = "agent-status success";

        } else if (log.status === "failed") {

            statusElement.textContent = "Failed";
            statusElement.className = "agent-status failed";

        } else {

            statusElement.textContent = "Running";
            statusElement.className = "agent-status pending";
        }
    });

    // Get the actual results from each agent.
    const expense = results.expense_analysis || {};
    const budget = results.budget_plan || {};
    const anomaly = results.anomaly_analysis || {};
    const report = data.financial_report || "";

    // STEP 1: Expense Agent output.
    const expenseResult =
        document.getElementById("expense-workflow-result");

    if (expenseResult) {

        if (expense.error) {

            expenseResult.textContent = "Expense analysis unavailable.";

        } else {

            const categoryCount =
                Object.keys(expense.category_totals || {}).length;

            expenseResult.textContent =
                `Analyzed ${expense.transaction_count || 0} transactions · ` +
                `Income: ${formatCurrency(expense.total_income)} · ` +
                `Expenses: ${formatCurrency(expense.total_expenses)} · ` +
                `${categoryCount} spending categories`;
        }
    }

    // STEP 2: Budget Agent output.
    const budgetResult =
        document.getElementById("budget-workflow-result");

    if (budgetResult) {

        if (budget.error) {

            budgetResult.textContent = "Budget planning unavailable.";

        } else {

            const categoryCount =
                Object.keys(budget.category_budgets || {}).length;

            budgetResult.textContent =
                `Proposed spending limit: ${formatCurrency(budget.spending_limit)} · ` +
                `Savings target: ${formatCurrency(budget.savings_target)} · ` +
                `${categoryCount} category budgets created`;
        }
    }

    // STEP 3: Anomaly Agent output.
    const anomalyResult =
        document.getElementById("anomaly-workflow-result");

    if (anomalyResult) {

        if (anomaly.error) {

            anomalyResult.textContent = "Anomaly analysis unavailable.";

        } else {

            anomalyResult.textContent =
                `${anomaly.anomaly_count || 0} transaction alerts detected · ` +
                `${anomaly.budget_alert_count || 0} budget alerts detected`;
        }
    }

    // STEP 4: Senior Financial Analyst output.
    const analystResult =
        document.getElementById("analyst-workflow-result");

    if (analystResult) {

        const reportGenerated =
            typeof report === "string" &&
            report.trim().length > 0 &&
            !report.toLowerCase().includes("temporarily unavailable");

        analystResult.textContent = reportGenerated
            ? "Combined agent findings into a financial report with recommendations."
            : "Financial report unavailable.";
    }

    // Update overall orchestration status.
    statusTag.textContent =
        data.orchestration_status === "success"
            ? "All agents completed"
            : "Partial success";
}




async function uploadTransactions() {
    const fileInput = document.getElementById("csv-file");
    const uploadButton = document.getElementById("upload-button");
    const status = document.getElementById("upload-status");

    const file = fileInput.files[0];

    if (!file) {
        status.textContent = "Please select a CSV file first.";
        return;
    }

    if (!file.name.toLowerCase().endsWith(".csv")) {
        status.textContent = "Please select a valid CSV file.";
        return;
    }

    if (file.size > 5 * 1024 * 1024) {
        status.textContent = "File is too large. Maximum size is 5 MB.";
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    uploadButton.disabled = true;
    uploadButton.textContent = "Uploading...";
    status.textContent = "Uploading and importing transactions...";

    try {
        const response = await fetch("/api/upload", {
            method: "POST",
            body: formData
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Upload failed.");
        }

        status.textContent =
            result.message + " " +
            result.imported_transactions +
            " new transaction(s) imported.";

        fileInput.value = "";

        await loadDashboard();

    } catch (error) {
        status.textContent = "Error: " + error.message;
        console.error("CSV upload error:", error);

    } finally {
        uploadButton.disabled = false;
        uploadButton.textContent = "↑ Upload CSV";
    }
}
