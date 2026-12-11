import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DataQualityDefinitions(unittest.TestCase):
    def test_checks_are_read_only_selects_with_unique_names(self):
        from dq_checks import CHECKS, classify_freshness

        names = [c[0] for c in CHECKS]
        self.assertEqual(len(names), len(set(names)))
        for _, sql, limit in CHECKS:
            self.assertTrue(sql.lstrip().upper().startswith("SELECT"))
            self.assertGreaterEqual(limit, 0)
        self.assertEqual(classify_freshness(5), "ok")
        self.assertEqual(classify_freshness(120), "warn")
        self.assertEqual(classify_freshness(1e9), "fail")


class MigrationFiles(unittest.TestCase):
    def test_versions_are_sequential(self):
        files = sorted((ROOT / "infrastructure/migrations").glob("V*__*.sql"))
        nums = [int(re.match(r"V(\d+)__", f.name).group(1)) for f in files]
        self.assertEqual(nums, list(range(1, len(nums) + 1)))

    def test_core_tables_present_with_keys(self):
        sql = "".join(f.read_text() for f in (ROOT / "infrastructure/migrations").glob("V*.sql")).lower()
        for t in ("customers", "products", "orders", "order_items", "payments", "raw_events",
                  "processed_events", "agg_minute_facts", "invalid_events"):
            self.assertIn(f"create table {t}", sql)
        self.assertIn("references orders (order_id)", sql)
        self.assertIn("references customers (customer_id)", sql)

    def test_refresh_sql_matches_aggregate_columns(self):
        refresh = (ROOT / "airflow/dags/sql/refresh_aggregates.sql").read_text()
        migration = (ROOT / "infrastructure/migrations/V002__aggregates.sql").read_text()
        for col in ("orders", "units", "revenue", "views", "payments_total", "payments_success",
                    "paid_revenue", "activities", "events_total"):
            self.assertIn(col, refresh)
            self.assertIn(col, migration)


class DbtProject(unittest.TestCase):
    def test_every_model_has_a_documented_entry(self):
        for layer in ("staging", "intermediate", "marts"):
            d = ROOT / "dbt/models" / layer
            schema = (d / "schema.yml").read_text()
            for sql in d.glob("*.sql"):
                self.assertIn(f"name: {sql.stem}", schema, f"{sql.name} undocumented")


if __name__ == "__main__":
    unittest.main()
