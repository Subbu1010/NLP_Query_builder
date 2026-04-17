# Mortgage UPR Loan Auditor (NLP Query Builder)

This project converts natural language mortgage audit questions into SQLite queries using a Gemini backend, then executes those queries and displays results in Streamlit.

## What is included

- `loan_pool`, `loan_additional_details`, `loan_decisioning_history` tables
- Sample mortgage data for all 3 tables
- NLP question -> Gemini generated SQL
- SQL safety validation (SELECT-only, allowed tables only)
- Streamlit UI to ask questions and view results

## Project files

- `app.py` - Streamlit frontend
- `gemini_service.py` - Gemini prompt + SQL generation + SQL validation
- `db_setup.py` - Creates SQLite tables and inserts sample data
- `mortgage_upr.db` - SQLite file (auto-created)
- `requirements.txt` - Python dependencies
- `.env.example` - Environment variable template

## Setup

1) Create and activate a Python virtual environment (recommended).

2) Install dependencies:

```bash
pip install -r requirements.txt
```

3) Configure Gemini API key:

- Copy `.env.example` to `.env`
- Add your key:

```env
GOOGLE_API_KEY=your_real_api_key
```

4) Initialize sample database (optional - app auto-creates it if missing):

```bash
python db_setup.py
```

5) Run the Streamlit app:

```bash
streamlit run app.py
```

## Example prompt

`I need retail loans for California where the amount is more than a million dollars`

## Notes

- This app is intentionally independent from any Smart MARC knowledge base.
- The SQL guardrails allow only read queries on the 3 configured tables.
