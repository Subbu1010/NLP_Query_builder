import os
import re
from typing import Final

import google.generativeai as genai


ALLOWED_TABLES: Final[set[str]] = {
    "loan_pool",
    "loan_additional_details",
    "loan_decisioning_history",
}

STATE_CODE_TO_NAME: Final[dict[str, str]] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}


SCHEMA_CONTEXT: Final[str] = """
Database: SQLite

Table: loan_pool
- loan_id INTEGER PRIMARY KEY
- borrower_name TEXT
- loan_type TEXT (Retail, Wholesale, Correspondent)
- state TEXT
- county TEXT
- amount REAL
- interest_rate REAL
- term_months INTEGER
- product_type TEXT
- purpose TEXT
- origination_date TEXT (YYYY-MM-DD)
- status TEXT
- servicer_name TEXT

Table: loan_additional_details
- detail_id INTEGER PRIMARY KEY
- loan_id INTEGER (FK -> loan_pool.loan_id)
- property_type TEXT
- occupancy_type TEXT
- dti_ratio REAL
- ltv_ratio REAL
- fico_score INTEGER
- annual_income REAL
- first_time_homebuyer TEXT
- escrow_waiver TEXT
- channel TEXT

Table: loan_decisioning_history
- decision_id INTEGER PRIMARY KEY
- loan_id INTEGER (FK -> loan_pool.loan_id)
- decision_status TEXT
- decision_reason TEXT
- decision_date TEXT (YYYY-MM-DD)
- underwriter_name TEXT
- risk_grade TEXT
- fraud_score INTEGER
- exception_count INTEGER
- appraisal_flag TEXT
"""


PROMPT_TEMPLATE: Final[str] = """
You are an expert SQL generator for a Mortgage UPR loan auditor tool.
Generate ONLY a valid SQLite SELECT query based on the user's natural language question.

Rules:
1) Return exactly one SQL SELECT query and nothing else.
2) Use only these tables: loan_pool, loan_additional_details, loan_decisioning_history.
3) Use explicit JOINs when data spans multiple tables.
4) Use these join keys:
   - loan_pool.loan_id = loan_additional_details.loan_id
   - loan_pool.loan_id = loan_decisioning_history.loan_id
5) If the question references fields from multiple tables, include all necessary joins in one query.
6) Prefer selecting business-useful columns from each referenced table (not only SELECT *).
7) Never produce INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA, ATTACH, or multiple statements.
8) Limit results to at most 200 rows unless the user asks otherwise.
9) Normalize property terms before filtering:
   - "single family home" or "single family house" -> property_type = "Single Family"
   - "multi family home" or "multi family house" -> property_type = "Multi Family"
   - Ignore trailing generic words like "home", "house", "property" when mapping property_type.
10) Treat U.S. state full names and 2-letter codes as equivalent (example: CA = California, FL = Florida).

Schema:
{schema_context}

User question:
{user_question}
"""

OPTIMIZE_PROMPT_TEMPLATE: Final[str] = """
You are an expert SQL optimizer for a Mortgage UPR loan auditor tool.
Given an existing SQL query and user optimization instructions, produce an improved SQLite SELECT query.

Rules:
1) Return exactly one SQL SELECT query and nothing else.
2) Use only these tables: loan_pool, loan_additional_details, loan_decisioning_history.
3) Keep user intent intact while applying optimization instructions.
4) When the logic spans tables, use explicit JOINs with these keys:
   - loan_pool.loan_id = loan_additional_details.loan_id
   - loan_pool.loan_id = loan_decisioning_history.loan_id
5) Keep or add all necessary tables required by filters and selected fields.
6) Never produce INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA, ATTACH, or multiple statements.
7) Limit results to at most 200 rows unless user explicitly asks otherwise.

Schema:
{schema_context}

Current SQL query:
{current_sql}

Optimization instructions:
{optimization_instructions}
"""

REPAIR_SQL_PROMPT_TEMPLATE: Final[str] = """
You are a SQL sanitizer for a Mortgage UPR loan auditor tool.
Convert the provided model output into exactly one valid SQLite read-only query.

Rules:
1) Return only SQL text, no markdown, no explanation.
2) Output must be a SELECT query (WITH ... SELECT is allowed).
3) Use only tables: loan_pool, loan_additional_details, loan_decisioning_history.
4) Never output INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA, ATTACH, DETACH, TRUNCATE.
5) Add LIMIT 200 if not present.

Model output to sanitize:
{raw_output}
"""


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _normalize_user_question(user_question: str) -> str:
    normalized = user_question
    replacements = [
        (r"\bsingle\s*-\s*family\s+(home|house|property)\b", "single family"),
        (r"\bsingle\s+family\s+(home|house|property)\b", "single family"),
        (r"\bmulti\s*-\s*family\s+(home|house|property)\b", "multi family"),
        (r"\bmulti\s+family\s+(home|house|property)\b", "multi family"),
    ]
    for pattern, replacement in replacements:
        normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)

    # Normalize common state code usage to full names so SQL matches stored state values.
    for code, state_name in STATE_CODE_TO_NAME.items():
        normalized = re.sub(
            rf"\b(state\s*(is|=)\s*){code}\b",
            rf"\1{state_name}",
            normalized,
            flags=re.IGNORECASE,
        )
        normalized = re.sub(
            rf"\bin\s+{code}\b",
            f"in {state_name}",
            normalized,
            flags=re.IGNORECASE,
        )

    return normalized.strip()


def _extract_sql_query(text: str) -> str:
    cleaned = _strip_code_fences(text)
    lowered = cleaned.lower()

    # If the response contains extra prose, pick the first SQL-looking segment.
    select_idx = lowered.find("select ")
    with_idx = lowered.find("with ")

    start_candidates = [idx for idx in [select_idx, with_idx] if idx >= 0]
    if start_candidates:
        start_idx = min(start_candidates)
        cleaned = cleaned[start_idx:].strip()

    # Keep only the first statement if model adds trailing explanation.
    if ";" in cleaned:
        first_stmt = cleaned.split(";", 1)[0].strip()
        if first_stmt:
            cleaned = first_stmt

    return cleaned


def _normalize_state_codes_in_sql(sql_query: str) -> str:
    def replace_equals(match: re.Match[str]) -> str:
        prefix = match.group(1)
        code = match.group(2).upper()
        state_name = STATE_CODE_TO_NAME.get(code)
        if not state_name:
            return match.group(0)
        return f"{prefix}'{state_name}'"

    normalized = re.sub(
        r"((?:\b[a-zA-Z_][a-zA-Z0-9_]*\.)?state\s*=\s*)'([A-Za-z]{2})'",
        replace_equals,
        sql_query,
        flags=re.IGNORECASE,
    )

    def replace_in_clause(match: re.Match[str]) -> str:
        prefix = match.group(1)
        content = match.group(2)
        suffix = match.group(3)

        def replace_literal(literal_match: re.Match[str]) -> str:
            code = literal_match.group(1).upper()
            state_name = STATE_CODE_TO_NAME.get(code)
            if not state_name:
                return literal_match.group(0)
            return f"'{state_name}'"

        updated_content = re.sub(r"'([A-Za-z]{2})'", replace_literal, content)
        return f"{prefix}{updated_content}{suffix}"

    normalized = re.sub(
        r"((?:\b[a-zA-Z_][a-zA-Z0-9_]*\.)?state\s+in\s*\()([^)]*)(\))",
        replace_in_clause,
        normalized,
        flags=re.IGNORECASE,
    )

    return normalized


def _extract_and_validate_or_repair(raw_text: str, model: genai.GenerativeModel) -> str:
    sql_candidate = _extract_sql_query(raw_text)
    sql_candidate = _normalize_state_codes_in_sql(sql_candidate)
    try:
        validate_sql(sql_candidate)
        return sql_candidate
    except ValueError:
        repair_prompt = REPAIR_SQL_PROMPT_TEMPLATE.format(raw_output=raw_text)
        repair_response = model.generate_content(repair_prompt)
        if not repair_response or not repair_response.text:
            raise RuntimeError("Gemini returned non-SQL output and repair step failed.")

        repaired_sql = _extract_sql_query(repair_response.text)
        repaired_sql = _normalize_state_codes_in_sql(repaired_sql)
        validate_sql(repaired_sql)
        return repaired_sql


def validate_sql(sql_query: str) -> None:
    lowered = sql_query.strip().lower()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise ValueError("Only SELECT queries are allowed.")

    if ";" in lowered.rstrip(";"):
        raise ValueError("Multiple SQL statements are not allowed.")

    blocked_keywords = [
        "insert ",
        "update ",
        "delete ",
        "drop ",
        "alter ",
        "truncate ",
        "pragma ",
        "attach ",
        "detach ",
    ]
    for keyword in blocked_keywords:
        if keyword in lowered:
            raise ValueError(f"Blocked SQL keyword detected: {keyword.strip().upper()}")

    referenced_tables = set(
        table.lower()
        for table in re.findall(
            r"(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
            lowered,
            flags=re.IGNORECASE,
        )
    )
    disallowed = referenced_tables - ALLOWED_TABLES
    if disallowed:
        raise ValueError(f"Query references disallowed table(s): {', '.join(sorted(disallowed))}")


def get_available_generate_models() -> list[str]:
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("Missing GOOGLE_API_KEY. Set it in your environment or .env file.")

    genai.configure(api_key=api_key)
    models = genai.list_models()
    available = []
    for model in models:
        methods = getattr(model, "supported_generation_methods", []) or []
        name = getattr(model, "name", "")
        if "generateContent" in methods and name.startswith("models/"):
            available.append(name.replace("models/", "", 1))

    # Keep deterministic ordering for UI and fallback behavior.
    return sorted(set(available))


def _pick_fallback_model(available_models: list[str]) -> str:
    preferred_prefixes = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
        "gemini-2.5-pro",
        "gemini-2.0-pro",
        "gemini-1.5-pro",
    ]
    for prefix in preferred_prefixes:
        for model in available_models:
            if model.startswith(prefix):
                return model
    return available_models[0]


def _build_model(model_name: str) -> genai.GenerativeModel:
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("Missing GOOGLE_API_KEY. Set it in your environment or .env file.")

    genai.configure(api_key=api_key)
    available_models = get_available_generate_models()
    if not available_models:
        raise RuntimeError("No Gemini models available for generateContent with this API key.")

    selected_model = model_name if model_name in available_models else _pick_fallback_model(available_models)
    return genai.GenerativeModel(model_name=selected_model)


def generate_sql_from_question(user_question: str, model_name: str = "gemini-1.5-flash") -> str:
    model = _build_model(model_name)
    normalized_question = _normalize_user_question(user_question)
    prompt = PROMPT_TEMPLATE.format(schema_context=SCHEMA_CONTEXT, user_question=normalized_question)
    response = model.generate_content(prompt)
    if not response or not response.text:
        raise RuntimeError("Gemini did not return SQL output.")

    return _extract_and_validate_or_repair(response.text, model)


def optimize_sql_query(
    current_sql: str,
    optimization_instructions: str,
    model_name: str = "gemini-1.5-flash",
) -> str:
    model = _build_model(model_name)
    prompt = OPTIMIZE_PROMPT_TEMPLATE.format(
        schema_context=SCHEMA_CONTEXT,
        current_sql=current_sql,
        optimization_instructions=optimization_instructions,
    )
    response = model.generate_content(prompt)
    if not response or not response.text:
        raise RuntimeError("Gemini did not return optimized SQL output.")

    return _extract_and_validate_or_repair(response.text, model)
