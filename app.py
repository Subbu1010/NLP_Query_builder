import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import db_setup
from gemini_service import generate_sql_from_question, get_available_generate_models, optimize_sql_query


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "mortgage_upr.db"

load_dotenv()


def ensure_database() -> None:
    if not DB_PATH.exists():
        connection = sqlite3.connect(DB_PATH)
        try:
            db_setup.create_tables(connection)
            db_setup.insert_sample_data(connection)
        finally:
            connection.close()


def run_sql_query(sql_query: str) -> pd.DataFrame:
    connection = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql_query(sql_query, connection)
    finally:
        connection.close()


def reset_database() -> None:
    connection = sqlite3.connect(DB_PATH)
    try:
        db_setup.create_tables(connection)
        db_setup.insert_sample_data(connection)
    finally:
        connection.close()


def main() -> None:
    st.set_page_config(page_title="Mortgage UPR Loan Auditor", page_icon=":bar_chart:", layout="wide")
    st.title("Mortgage UPR Loan Auditor - NLP to SQL")
    st.caption("Ask natural language questions about loans. Gemini generates SQL over your local mortgage tables.")

    ensure_database()
    st.session_state.setdefault("generated_sql", "")
    st.session_state.setdefault("query_history", [])
    st.session_state.setdefault("last_result_df", None)
    st.session_state.setdefault("optimize_mode", False)

    with st.sidebar:
        st.subheader("System")
        if st.button("Reset Sample Database"):
            reset_database()
            st.success("Database reset with sample data.")
        if st.button("Clear Query and Conversation"):
            st.session_state.generated_sql = ""
            st.session_state.query_history = []
            st.session_state.last_result_df = None
            st.session_state.optimize_mode = False
            st.success("Cleared generated SQL and conversation history.")
        st.info("Set GOOGLE_API_KEY in a .env file or environment variable before running queries.")

    default_prompt = "I need retail loans for California where the amount is more than a million dollars."
    user_question = st.text_area(
        "Enter your question",
        value=default_prompt,
        height=100,
        help="Example: Show approved retail loans in California above $1,000,000 with fico > 720",
    )

    try:
        available_models = get_available_generate_models()
    except Exception as error:
        available_models = []
        st.error(f"Failed to load available Gemini models: {error}")

    if not available_models:
        st.warning("No compatible Gemini models are currently available for this API key.")
        st.stop()

    default_model = "gemini-2.0-flash" if "gemini-2.0-flash" in available_models else available_models[0]
    model_name = st.selectbox(
        "Gemini model",
        options=available_models,
        index=available_models.index(default_model),
    )

    if st.button("Generate Query", type="primary"):
        if not user_question.strip():
            st.warning("Please enter a question.")
            st.stop()

        try:
            with st.spinner("Generating SQL with Gemini..."):
                sql_query = generate_sql_from_question(user_question=user_question, model_name=model_name)
            st.session_state.generated_sql = sql_query
            st.session_state.last_result_df = None
            st.session_state.query_history = [sql_query]
            st.session_state.optimize_mode = False
        except Exception as error:
            st.error(f"Failed to process query: {error}")

    if st.session_state.generated_sql:
        action_col1, action_col2 = st.columns(2)
        with action_col1:
            if st.button("Proceed", use_container_width=True):
                try:
                    with st.spinner("Running SQL query on standalone database..."):
                        result_df = run_sql_query(st.session_state.generated_sql)
                    st.session_state.last_result_df = result_df
                except Exception as error:
                    st.error(f"Query execution failed: {error}")

        with action_col2:
            if st.button("Optimize", use_container_width=True):
                st.session_state.optimize_mode = True

        if st.session_state.optimize_mode:
            st.markdown("### Optimize Query")
            optimize_instruction = st.text_area(
                "Tell the system what to improve",
                value="",
                height=80,
                placeholder="Example: Include only approved loans and show fico_score above 720.",
            )
            if st.button("Apply Optimization"):
                if not optimize_instruction.strip():
                    st.warning("Please enter optimization instructions.")
                else:
                    try:
                        with st.spinner("Optimizing SQL with Gemini..."):
                            optimized_sql = optimize_sql_query(
                                current_sql=st.session_state.generated_sql,
                                optimization_instructions=optimize_instruction,
                                model_name=model_name,
                            )
                        st.session_state.generated_sql = optimized_sql
                        st.session_state.query_history.append(optimized_sql)
                        st.session_state.last_result_df = None
                        st.success("SQL query optimized. Review it and click Proceed to run.")
                    except Exception as error:
                        st.error(f"Failed to optimize query: {error}")

        if st.session_state.query_history:
            st.markdown("### SQL Versions")
            for version, sql in enumerate(st.session_state.query_history, start=1):
                st.markdown(f"Version {version}")
                st.code(sql, language="sql")

    if st.session_state.last_result_df is not None:
        result_df = st.session_state.last_result_df
        st.subheader(f"Results ({len(result_df)} rows)")
        st.dataframe(result_df, use_container_width=True)


if __name__ == "__main__":
    main()
