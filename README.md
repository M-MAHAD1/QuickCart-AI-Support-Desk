# 🛒 QuickCart AI Support Desk

An AI-powered customer support desk that classifies customer tickets, looks up orders, checks refund eligibility, and prepares support replies—with human agents in control at five important decision points.

**Built with:** Python · LangGraph · Gemini · Streamlit · SQLite · Pytest

---

## ✨ Overview

QuickCart AI Support Desk combines an AI-driven ticket workflow with human-in-the-loop (HITL) review. The workflow classifies each customer request, checks relevant order information, applies refund rules, and routes the case to the appropriate next step.

A human agent can intervene whenever the workflow reaches a checkpoint. LangGraph checkpointing with SQLite saves workflow progress so paused tickets can be resumed.

## 🚀 Features

- **AI ticket classification:** detects category, urgency, sentiment, order ID, refund amount, and confidence.
- **Spam filtering:** automatically closes messages matching configured spam patterns.
- **Order lookup:** searches order records stored in `orders.json`.
- **Refund policy validation:** checks delivery status, refund window, and requested amount.
- **Refund processing:** records approved refunds and generates a reference number.
- **AI reply drafting and review:** drafts customer replies and scores them for quality.
- **Persistent workflow:** saves ticket progress through SQLite checkpointing.
- **Terminal runner:** interact with the workflow using `run_live.py`.
- **Streamlit dashboard:** manage tickets and human decisions through a web interface using `app.py`.

## 🧑‍💻 Five Human-in-the-Loop Checkpoints

| Checkpoint | Human action |
|---|---|
| 1. Triage | Accept or correct category, urgency, and sentiment. |
| 2. Missing order ID | Provide an order ID or skip the lookup. |
| 3. Supervisor refund approval | Approve, partially approve, or deny refunds above Rs 5,000. |
| 4. Senior agent handoff | Write a response for high-urgency, angry customers. |
| 5. Final reply approval | Approve, edit, or reject the AI-generated reply. |

## 🔄 Workflow

```text
Customer Ticket
      |
      v
  Spam Check
      |
      v
  AI Classification
      |
      +---- High urgency + angry ----> Senior Agent Checkpoint
      |
      +---- Low confidence ----------> Triage Checkpoint
      |
      +---- Order-related -----------> Find Order
      |                                  |
      |                                  +--> Missing Order Checkpoint
      |                                  |
      |                                  +--> Refund Policy Check
      |                                           |
      |                                           +--> Supervisor Approval
      |                                           |
      |                                           +--> Refund Payment
      |
      v
  Draft Customer Reply
      |
      v
  AI Quality Review
      |
      v
  Final Human Approval
      |
      v
  Send / Escalate / Close
```

## 🧰 Tech Stack

- **Python** — application and workflow logic
- **LangGraph** — stateful workflow orchestration and human interrupts
- **LangChain Google GenAI** — Gemini integration
- **Google Gemini** — classification, reply generation, and reply review
- **Pydantic** — structured model outputs
- **SQLite** — persistent workflow checkpoints
- **Streamlit** — web-based support desk interface
- **Pytest** — automated testing

## 📁 Project Structure

```text
QuickCart-AI-Support-Desk/
├── app.py                 # Streamlit web interface
├── desk.py                # LangGraph workflow, nodes, and routing
├── live_llm.py            # Gemini model configuration
├── fake_llm.py            # Fake model for testing/development
├── run_live.py            # Interactive terminal runner
├── orders.json            # Sample QuickCart order records
├── test_desk.py           # Assignment tests
├── test_my_desk.py        # Additional tests
├── requirements.txt       # Python dependencies
├── pytest.ini             # Pytest configuration
├── report.md              # Assignment report and run evidence
├── .env                   # Local API key (keep private; do not commit)
└── .gitignore             # Git exclusions
```

## ⚙️ Setup

### 1. Clone the repository

```bash
git clone https://github.com/M-MAHAD1/QuickCart-AI-Support-Desk.git
cd QuickCart-AI-Support-Desk
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

If Streamlit and pandas are not already included in `requirements.txt`, install them:

```bash
pip install streamlit pandas
```

### 4. Configure the Gemini API key

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_gemini_api_key_here
```

Keep your actual API key private. **Never commit or upload `.env` to GitHub.**

## ▶️ Run the Application

### Streamlit interface

```bash
streamlit run app.py
```

Open the local URL shown in the terminal (usually `http://localhost:8501`).

### Interactive terminal workflow

```bash
python run_live.py
```

To run or resume a particular ticket:

```bash
python run_live.py T3
```

The terminal runner prompts for human decisions whenever a ticket reaches a checkpoint.

## 🧪 Run Tests

Run the test suite:

```bash
pytest -v
```

Run the additional tests separately:

```bash
pytest -v test_my_desk.py
```

## 🔐 Security and Local Data

- Keep the Gemini API key in `.env`; never hardcode it in Python files.
- Do not commit `.env`, virtual environments, Python caches, or local SQLite database files.
- `orders.json` provides the sample order data used by the workflow.
- The local SQLite database stores workflow progress and helps resume paused tickets.

## 🎯 Project Goal

This project demonstrates how an AI support workflow can automate repetitive customer-service tasks while keeping people responsible for important decisions—especially refund approvals, escalations, and customer-facing replies.

---

## 👨‍💻 Author

**Muhammad Mahad**

GitHub: [@M-MAHAD1](https://github.com/M-MAHAD1)

---

*Developed as part of an AI learning and workflow engineering assignment.*
