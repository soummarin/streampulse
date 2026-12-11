"""Static cross-component consistency checks (no services needed).

migrations <-> ORM models <-> Spark sinks <-> dbt sources/staging <-> API routes <-> TS client/types.
"""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NON_COLUMN = ("primary", "constraint", "foreign", "unique", "check")


def migration_tables() -> dict[str, set[str]]:
    tables: dict[str, set[str]] = {}
    for f in sorted((ROOT / "infrastructure/migrations").glob("V*.sql")):
        sql = re.sub(r"--[^\n]*", "", f.read_text())
        for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", sql, re.S):
            cols = set()
            for line in m.group(2).split("\n"):
                tok = line.strip().split(" ")[0].strip(",")
                if tok and not tok.lower().startswith(NON_COLUMN) and re.fullmatch(r"\w+", tok):
                    cols.add(tok)
            tables[m.group(1)] = cols
        for m in re.finditer(r"ALTER TABLE (\w+) ADD COLUMN (\w+)", sql):
            tables[m.group(1)].add(m.group(2))
    return tables


def class_fields(path: Path) -> dict[str, list[str]]:
    out = {}
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.ClassDef):
            out[node.name] = [n.target.id for n in node.body
                              if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
    return out


def literal_tuple(path: Path, name: str) -> tuple:
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name:
            return ast.literal_eval(node.value)
    raise KeyError(name)


class SchemaContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = migration_tables()

    def test_orm_models_map_to_real_columns(self):
        src = (ROOT / "backend/app/models.py").read_text()
        for node in ast.parse(src).body:
            if isinstance(node, ast.ClassDef):
                table = next((ast.literal_eval(n.value) for n in node.body
                              if isinstance(n, ast.Assign) and n.targets[0].id == "__tablename__"), None)
                if table is None:
                    continue
                self.assertIn(table, self.tables, node.name)
                cols = {n.target.id for n in node.body if isinstance(n, ast.AnnAssign)}
                self.assertFalse(cols - self.tables[table], f"{node.name}: {cols - self.tables[table]}")

    def test_spark_sink_columns_exist(self):
        sinks = ROOT / "spark/streaming/sinks.py"
        self.assertLessEqual(set(literal_tuple(sinks, "EVENT_COLS")), self.tables["processed_events"])
        self.assertEqual(set(literal_tuple(sinks, "AGG_COLS")) | {"updated_at"}, self.tables["agg_minute_facts"])

    def test_refresh_sql_columns_exist(self):
        sql = (ROOT / "airflow/dags/sql/refresh_aggregates.sql").read_text()
        m = re.search(r"INSERT INTO agg_minute_facts\s*\((.*?)\)\s*SELECT", sql, re.S)
        cols = {c.strip() for c in m.group(1).split(",")}
        self.assertLessEqual(cols, self.tables["agg_minute_facts"])
        self.assertEqual(cols, set(literal_tuple(ROOT / "spark/streaming/sinks.py", "AGG_COLS")))

    def test_generator_fields_match_processed_events(self):
        from streampulse.schema import ALL_FIELDS
        expected = {"event_ts" if f == "timestamp" else f for f in ALL_FIELDS}
        self.assertEqual(expected, self.tables["processed_events"] - {"processed_at"})

    def test_airflow_dq_sql_uses_existing_tables(self):
        import sys
        sys.path.insert(0, str(ROOT / "airflow/dags"))
        from dq_checks import CHECKS, FRESHNESS_SQL
        for _, sql, _ in CHECKS:
            for t in re.findall(r"(?:FROM|JOIN)\s+(\w+)", sql):
                self.assertIn(t, self.tables, sql)
        self.assertIn("processed_events", FRESHNESS_SQL)


class DbtContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = migration_tables()
        cls.models = {p.stem for p in (ROOT / "dbt/models").rglob("*.sql")}

    def test_sources_declared_exist_in_db(self):
        text = (ROOT / "dbt/models/sources.yml").read_text()
        for t in re.findall(r"- name: (\w+)", text.split("tables:")[1]):
            self.assertIn(t, self.tables)

    def test_staging_selects_real_columns(self):
        for f in (ROOT / "dbt/models/staging").glob("*.sql"):
            sql = f.read_text()
            table = re.search(r"source\('streampulse', '(\w+)'\)", sql).group(1)
            body = re.search(r"select(.*?)from", sql, re.S | re.I).group(1)
            depth, cur, items = 0, "", []
            for ch in body:
                depth += ch == "(" ; depth -= ch == ")"
                if ch == "," and depth == 0:
                    items.append(cur); cur = ""
                else:
                    cur += ch
            items.append(cur)
            for it in (i.strip() for i in items if i.strip()):
                m = re.fullmatch(r"(\w+)( as \w+)?", it, re.I)
                if m:
                    self.assertIn(m.group(1), self.tables[table], f"{f.name}: {it}")

    def test_all_refs_resolve(self):
        for f in (ROOT / "dbt").rglob("*.sql"):
            for ref in re.findall(r"ref\('(\w+)'\)", f.read_text()):
                self.assertIn(ref, self.models, f"{f.name} -> {ref}")


class ApiContracts(unittest.TestCase):
    def test_frontend_calls_only_existing_routes(self):
        api = (ROOT / "backend/app/routers/api.py").read_text()
        routes = {"/api" + r for r in re.findall(r'@router\.get\("([^"]+)"', api)}
        used = set()
        for f in (ROOT / "frontend/src").rglob("*.ts*"):
            if ".test." not in f.name:
                used |= set(re.findall(r"['\"](/api/[a-z/]+)['\"]", f.read_text()))
        self.assertTrue(used)
        self.assertLessEqual(used, routes)

    def test_typescript_types_mirror_pydantic(self):
        py = class_fields(ROOT / "backend/app/schemas.py")
        ts = (ROOT / "frontend/src/api/types.ts").read_text()
        pairs = {"Transaction": "TransactionOut", "RevenuePoint": "RevenuePoint", "TopProduct": "TopProduct",
                 "CategoryRow": "CategoryRow", "CountryRow": "CountryRow", "CustomerPoint": "CustomerPoint",
                 "StreamEvent": "EventOut"}
        for ts_name, py_name in pairs.items():
            body = re.search(rf"interface {ts_name} \{{(.*?)\n?\}}", ts, re.S).group(1)
            fields = set(re.findall(r"(?:^|[;\n{])\s*(\w+)\??:", body))
            self.assertEqual(fields, set(py[py_name]), ts_name)
        for name in ("Overview", "StreamStatus", "CustomersOut"):
            py_name = {
                "Overview": "OverviewOut",
                "StreamStatus": "StreamStatusOut",
                "CustomersOut": "CustomersOut",
            }[name]
            body = re.search(rf"interface {name} \{{(.*?)\n\}}", ts, re.S).group(1)
            top = set(re.findall(r"(?:^|[;\n{])\s*(\w+)\??:", body))
            self.assertLessEqual(set(py[py_name]), top, name)

    def test_backend_error_handler_registered_for_starlette_base(self):
        src = (ROOT / "backend/app/errors.py").read_text()
        self.assertIn("exception_handler(StarletteHTTPException)", src)


if __name__ == "__main__":
    unittest.main()
