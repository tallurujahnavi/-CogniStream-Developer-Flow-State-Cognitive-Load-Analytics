"""Day 8 verification tests for ClickHouse Docker Compose and MergeTree DDL schemas."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.warehouse import (
    CORE_TABLES,
    DEFAULT_SCHEMA_PATH,
    build_schema_statements,
    load_schema_sql,
)


class TestDay8ClickHouseInfra(unittest.TestCase):
    def test_docker_compose_configures_clickhouse_ports_and_init_sql(self) -> None:
        compose_path = ROOT / "docker-compose.yml"
        self.assertTrue(compose_path.exists())
        compose_text = compose_path.read_text(encoding="utf-8")

        self.assertIn("clickhouse/clickhouse-server", compose_text)
        self.assertIn(":8123", compose_text)
        self.assertIn("9000:9000", compose_text)
        self.assertIn("./warehouse/sql/001_init_schema.sql", compose_text)
        self.assertIn("/docker-entrypoint-initdb.d/001_init_schema.sql", compose_text)
        self.assertIn("healthcheck:", compose_text)

    def test_clickhouse_ddl_defines_all_mergetree_tables_with_partition_and_order(self) -> None:
        self.assertTrue(DEFAULT_SCHEMA_PATH.exists())
        statements = build_schema_statements(database="cognistream")

        # 1 CREATE DATABASE + 4 CREATE TABLE statements
        self.assertEqual(len(statements), 5)
        self.assertTrue(statements[0].startswith("CREATE DATABASE IF NOT EXISTS cognistream"))

        table_statements = statements[1:]
        for table_name, stmt in zip(CORE_TABLES, table_statements, strict=True):
            self.assertIn(f"CREATE TABLE IF NOT EXISTS cognistream.{table_name}", stmt)
            self.assertIn("MergeTree", stmt)
            self.assertIn("PARTITION BY toYYYYMM(event_ts)", stmt)
            self.assertIn("ORDER BY (team_id, developer_id, event_ts,", stmt)

    def test_build_schema_statements_supports_custom_database_name(self) -> None:
        raw_sql = load_schema_sql()
        self.assertIn("ReplacingMergeTree(ingested_at)", raw_sql)

        custom_stmts = build_schema_statements(database="cognistream_ci")
        self.assertTrue(custom_stmts[0].startswith("CREATE DATABASE IF NOT EXISTS cognistream_ci"))
        for table_name, stmt in zip(CORE_TABLES, custom_stmts[1:], strict=True):
            self.assertIn(f"cognistream_ci.{table_name}", stmt)

        with self.assertRaises(ValueError):
            build_schema_statements(database="bad-db-name;")


if __name__ == "__main__":
    unittest.main()
