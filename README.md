# FinWise — Personal Finance Agent

**FinWise** is an AI-powered personal finance analysis system that helps users understand their spending, create budget plans, identify unusual transactions, and receive actionable financial insights.

Built for **RAG-A-THON 2026 — Problem Statement 5**.

## Features

- **Expense Analysis:** Analyzes income, expenses, spending categories, and frequent merchants.
- **Budget Planning:** Creates a proposed budget with a 20% savings target and category-wise spending limits.
- **Anomaly Detection:** Identifies unusually large transactions, category outliers, concentrated spending, and possible recurring payments.
- **AI Financial Analyst:** Combines the findings of specialist agents into a financial report with risks and recommendations.
- **Agent Orchestration:** Coordinates four agents and passes their results between stages.
- **Interactive Dashboard:** Displays financial summaries, spending charts, budget information, alerts, and AI-generated insights.
- **CSV Upload:** Allows users to upload transaction data for analysis.

## Agent Architecture

FinWise uses four specialized agents:

1. **Expense Agent** — Analyzes transactions and identifies spending patterns.
2. **Budget Agent** — Uses expense analysis to propose monthly budgets and savings targets.
3. **Anomaly Agent** — Uses transaction and budget information to identify unusual activity and potential risks.
4. **Senior Financial Analyst** — Combines the specialist agents' outputs into a consolidated financial report.

### Workflow

```text
       Transaction Data
              |
              v
        Expense Agent
              |
              v
         Budget Agent
              |
              v
        Anomaly Agent
              |
              v
    Senior Financial Analyst
              |
              v
      Financial Report
```

## Technology Stack

**Backend**
- Python
- FastAPI
- SQLite
- Google Gemini API

**Frontend**
- HTML
- CSS
- JavaScript
- Chart.js
- Marked.js
- DOMPurify

**Other Tools**
- CSV for transaction data
- Uvicorn for the development server
- python-dotenv for environment configuration

## Project Structure

```text
RAG-A-THON/
│
├── main.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── orchestrator.py
│   │
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── expense_agent.py
│   │   ├── budget_agent.py
│   │   ├── anomaly_agent.py
│   │   └── analyst_agent.py
│   │
│   └── services/
│       └── transaction_service.py
│
├── data/
│   └── sample_transactions.csv
│
└── static/
    ├── index.html
    ├── css/
    │   └── style.css
    └── js/
        └── app.js
```

The SQLite database is generated automatically when the application starts.

## Getting Started

### 1. Clone the repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd RAG-A-THON
```

### 2. Install dependencies

Python 3.15 is used for development.

```bash
python3.15 -m pip install -r requirements.txt
```

### 3. Configure the Gemini API key

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Keep your API key private. Never commit your `.env` file.

### 4. Start the application

```bash
python3.15 -m uvicorn main:app --reload
```

### 5. Open FinWise

Visit:

- **Dashboard:** http://127.0.0.1:8000
- **API Documentation:** http://127.