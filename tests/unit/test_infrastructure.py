import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipIf(yaml is None, "pyyaml not installed")
class ComposeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]

    def test_required_services(self):
        for s in ("postgres", "kafka", "kafka-init", "db-migrate", "data-generator", "spark-streaming",
                  "dlq-consumer", "backend", "frontend", "airflow-init", "airflow-webserver",
                  "airflow-scheduler"):
            self.assertIn(s, self.compose)

    def test_dependencies_reference_existing_services(self):
        for name, svc in self.compose.items():
            deps = svc.get("depends_on", {})
            for dep in (deps if isinstance(deps, list) else deps.keys()):
                self.assertIn(dep, self.compose, f"{name} -> {dep}")

    def test_long_running_services_have_healthcheck_or_restart(self):
        for name in ("postgres", "kafka", "backend", "frontend", "spark-streaming"):
            self.assertTrue("healthcheck" in self.compose[name] or "restart" in self.compose[name], name)

    def test_no_hardcoded_secrets(self):
        text = (ROOT / "docker-compose.yml").read_text()
        for bad in ("password: ", "PASSWORD: dev", "PASSWORD=dev"):
            self.assertNotIn(bad, text)

    def test_only_expected_host_ports_and_loopback_bound(self):
        for name, svc in self.compose.items():
            for p in svc.get("ports", []):
                self.assertTrue(str(p).startswith("127.0.0.1:"), f"{name} exposes {p} publicly")
        self.assertNotIn("ports", self.compose["kafka"])


class EnvExampleTests(unittest.TestCase):
    def test_env_example_has_no_real_secrets_and_covers_compose_vars(self):
        env = (ROOT / ".env.example").read_text()
        self.assertIn("CHANGE_ME", env)
        import re
        used = set(re.findall(r"\$\{([A-Z_]+)", (ROOT / "docker-compose.yml").read_text()))
        defined = {ln.split("=")[0] for ln in env.splitlines() if "=" in ln and not ln.startswith("#")}
        self.assertFalse(used - defined, f"compose uses undefined vars: {used - defined}")

    def test_dotenv_is_gitignored(self):
        self.assertIn(".env", (ROOT / ".gitignore").read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
