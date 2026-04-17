import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "mortgage_upr.db"


def create_tables(connection: sqlite3.Connection) -> None:
    cursor = connection.cursor()
    cursor.executescript(
        """
        DROP TABLE IF EXISTS loan_decisioning_history;
        DROP TABLE IF EXISTS loan_additional_details;
        DROP TABLE IF EXISTS loan_pool;

        CREATE TABLE loan_pool (
            loan_id INTEGER PRIMARY KEY,
            borrower_name TEXT NOT NULL,
            loan_type TEXT NOT NULL,
            state TEXT NOT NULL,
            county TEXT NOT NULL,
            amount REAL NOT NULL,
            interest_rate REAL NOT NULL,
            term_months INTEGER NOT NULL,
            product_type TEXT NOT NULL,
            purpose TEXT NOT NULL,
            origination_date TEXT NOT NULL,
            status TEXT NOT NULL,
            servicer_name TEXT NOT NULL
        );

        CREATE TABLE loan_additional_details (
            detail_id INTEGER PRIMARY KEY,
            loan_id INTEGER NOT NULL,
            property_type TEXT NOT NULL,
            occupancy_type TEXT NOT NULL,
            dti_ratio REAL NOT NULL,
            ltv_ratio REAL NOT NULL,
            fico_score INTEGER NOT NULL,
            annual_income REAL NOT NULL,
            first_time_homebuyer TEXT NOT NULL,
            escrow_waiver TEXT NOT NULL,
            channel TEXT NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loan_pool (loan_id)
        );

        CREATE TABLE loan_decisioning_history (
            decision_id INTEGER PRIMARY KEY,
            loan_id INTEGER NOT NULL,
            decision_status TEXT NOT NULL,
            decision_reason TEXT NOT NULL,
            decision_date TEXT NOT NULL,
            underwriter_name TEXT NOT NULL,
            risk_grade TEXT NOT NULL,
            fraud_score INTEGER NOT NULL,
            exception_count INTEGER NOT NULL,
            appraisal_flag TEXT NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loan_pool (loan_id)
        );
        """
    )
    connection.commit()


def insert_sample_data(connection: sqlite3.Connection) -> None:
    cursor = connection.cursor()

    loan_pool_rows = [
        (1001, "Olivia Carter", "Retail", "California", "Los Angeles", 1250000, 6.45, 360, "Fixed", "Purchase", "2024-01-05", "Active", "PrimeServ"),
        (1002, "Noah Ramirez", "Wholesale", "Texas", "Travis", 780000, 6.10, 360, "ARM", "Refinance", "2023-11-18", "Active", "HomeTrust"),
        (1003, "Emma Johnson", "Retail", "California", "Orange", 980000, 5.95, 240, "Fixed", "Purchase", "2023-09-12", "Servicing", "PrimeServ"),
        (1004, "Liam Patel", "Correspondent", "Florida", "Miami-Dade", 1520000, 6.80, 360, "Fixed", "Cash-Out Refi", "2024-02-21", "Pending", "Coastline"),
        (1005, "Sophia Green", "Retail", "New York", "Kings", 2150000, 6.25, 360, "Jumbo", "Purchase", "2024-03-04", "Active", "MetroLoan"),
        (1006, "Mason Lewis", "Retail", "California", "San Diego", 2675000, 6.35, 360, "Jumbo", "Purchase", "2024-01-29", "Active", "PrimeServ"),
        (1007, "Ava Thompson", "Wholesale", "Washington", "King", 690000, 5.85, 180, "Fixed", "Rate-Term Refi", "2023-10-31", "Denied", "Cascade"),
        (1008, "Ethan Ward", "Retail", "Nevada", "Clark", 1100000, 6.55, 360, "Fixed", "Purchase", "2024-04-10", "Pending", "HomeTrust"),
        (1009, "Isabella Hall", "Retail", "California", "Santa Clara", 1895000, 6.15, 360, "Fixed", "Purchase", "2024-05-14", "Active", "PrimeServ"),
        (1010, "James Rivera", "Correspondent", "Arizona", "Maricopa", 845000, 6.05, 300, "ARM", "Refinance", "2024-02-03", "Servicing", "DesertBank"),
        (1011, "Mia Brooks", "Retail", "Colorado", "Denver", 1340000, 6.40, 360, "Fixed", "Purchase", "2024-06-01", "Pending", "FrontRange"),
        (1012, "Benjamin Scott", "Retail", "California", "Alameda", 2300000, 6.20, 360, "Jumbo", "Cash-Out Refi", "2024-05-27", "In Active", "PrimeServ"),
    ]
    cursor.executemany(
        """
        INSERT INTO loan_pool (
            loan_id, borrower_name, loan_type, state, county, amount,
            interest_rate, term_months, product_type, purpose,
            origination_date, status, servicer_name
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        loan_pool_rows,
    )

    loan_detail_rows = [
        (1, 1001, "Single Family", "Primary", 35.2, 72.0, 742, 315000, "No", "No", "Direct"),
        (2, 1002, "Condo", "Primary", 41.8, 80.5, 701, 184000, "Yes", "Yes", "Broker"),
        (3, 1003, "Townhome", "Secondary", 33.4, 68.7, 758, 260000, "No", "No", "Direct"),
        (4, 1004, "Single Family", "Investment", 44.1, 76.0, 690, 410000, "No", "Yes", "Correspondent"),
        (5, 1005, "Multi Family", "Investment", 38.0, 70.3, 735, 525000, "No", "No", "Direct"),
        (6, 1006, "Single Family", "Primary", 36.9, 74.8, 721, 460000, "No", "No", "Direct"),
        (7, 1007, "Condo", "Primary", 47.0, 85.1, 662, 142000, "Yes", "Yes", "Broker"),
        (8, 1008, "Single Family", "Secondary", 39.5, 78.0, 710, 238000, "No", "No", "Direct"),
        (9, 1009, "Single Family", "Primary", 31.7, 66.2, 768, 510000, "No", "No", "Direct"),
        (10, 1010, "Condo", "Primary", 40.8, 79.4, 706, 201000, "Yes", "Yes", "Correspondent"),
        (11, 1011, "Single Family", "Primary", 37.9, 73.3, 726, 332000, "No", "No", "Direct"),
        (12, 1012, "Single Family", "Investment", 42.2, 77.6, 714, 498000, "No", "Yes", "Direct"),
    ]
    cursor.executemany(
        """
        INSERT INTO loan_additional_details (
            detail_id, loan_id, property_type, occupancy_type,
            dti_ratio, ltv_ratio, fico_score, annual_income,
            first_time_homebuyer, escrow_waiver, channel
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        loan_detail_rows,
    )

    decision_rows = [
        (1, 1001, "Approved", "Meets all criteria", "2024-01-10", "J. Kim", "A", 122, 0, "No"),
        (2, 1002, "Approved with Conditions", "Needs updated pay stubs", "2023-11-22", "R. Shah", "B", 341, 1, "No"),
        (3, 1003, "Approved", "Strong borrower profile", "2023-09-20", "J. Kim", "A", 98, 0, "No"),
        (4, 1004, "Pending Review", "Manual review for investment property", "2024-02-25", "M. Lee", "C", 455, 2, "Yes"),
        (5, 1005, "Approved", "High reserve assets", "2024-03-09", "R. Shah", "A", 134, 0, "No"),
        (6, 1006, "Approved", "Acceptable risk metrics", "2024-02-03", "M. Lee", "B", 287, 1, "No"),
        (7, 1007, "Denied", "DTI exceeds policy", "2023-11-03", "J. Kim", "D", 612, 3, "Yes"),
        (8, 1008, "Pending Review", "Verification of employment pending", "2024-04-12", "R. Shah", "B", 305, 1, "No"),
        (9, 1009, "Approved", "Strong cash-flow profile", "2024-05-20", "M. Lee", "A", 105, 0, "No"),
        (10, 1010, "Approved with Conditions", "Require HOA docs", "2024-02-14", "J. Kim", "B", 322, 1, "No"),
        (11, 1011, "Pending Review", "Income verification in progress", "2024-06-06", "R. Shah", "B", 298, 1, "No"),
        (12, 1012, "Approved with Conditions", "Additional reserves required", "2024-06-02", "M. Lee", "B", 374, 2, "Yes"),
    ]
    cursor.executemany(
        """
        INSERT INTO loan_decisioning_history (
            decision_id, loan_id, decision_status, decision_reason,
            decision_date, underwriter_name, risk_grade, fraud_score,
            exception_count, appraisal_flag
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        decision_rows,
    )

    connection.commit()


def main() -> None:
    connection = sqlite3.connect(DB_PATH)
    try:
        create_tables(connection)
        insert_sample_data(connection)
    finally:
        connection.close()
    print(f"Database initialized at: {DB_PATH}")


if __name__ == "__main__":
    main()
