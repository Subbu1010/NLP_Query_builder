import sqlite3
import tempfile
import unittest
from pathlib import Path

import app
import db_setup
import gemini_service


class TestMortgageQueryFlow(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = Path(self.temp_dir.name) / "test_mortgage_upr.db"
        self.original_db_path = app.DB_PATH
        app.DB_PATH = self.test_db_path

        connection = sqlite3.connect(self.test_db_path)
        try:
            db_setup.create_tables(connection)
            db_setup.insert_sample_data(connection)
        finally:
            connection.close()

    def tearDown(self) -> None:
        app.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_florida_single_family_above_1_5m(self) -> None:
        # Prompt under test:
        # "Give me single family home in Florida and amount is more than a 1.5 million dollars."
        generated_sql = """
            SELECT
                lp.loan_id,
                lp.borrower_name,
                lp.state,
                lp.amount,
                lad.property_type
            FROM loan_pool lp
            JOIN loan_additional_details lad ON lp.loan_id = lad.loan_id
            WHERE lp.state = 'Florida'
              AND lad.property_type = 'Single Family'
              AND lp.amount > 1500000
            LIMIT 200
        """

        result_df = app.run_sql_query(generated_sql)
        self.assertEqual(len(result_df), 1)
        self.assertEqual(int(result_df.iloc[0]["loan_id"]), 1004)
        self.assertEqual(result_df.iloc[0]["state"], "Florida")
        self.assertEqual(result_df.iloc[0]["property_type"], "Single Family")
        self.assertGreater(float(result_df.iloc[0]["amount"]), 1500000.0)

    def test_state_code_normalization(self) -> None:
        normalized = gemini_service._normalize_user_question(
            "Give me single family home in FL and amount is more than 1.5 million dollars"
        )
        self.assertIn("in Florida", normalized)
        self.assertNotIn(" in FL", normalized)

    def test_state_code_in_sql_is_converted_to_full_name(self) -> None:
        sql = """
            SELECT loan_id
            FROM loan_pool
            WHERE state = 'FL'
              AND amount > 1000000
        """
        normalized_sql = gemini_service._normalize_state_codes_in_sql(sql)
        self.assertIn("state = 'Florida'", normalized_sql)
        self.assertNotIn("state = 'FL'", normalized_sql)


if __name__ == "__main__":
    unittest.main()
