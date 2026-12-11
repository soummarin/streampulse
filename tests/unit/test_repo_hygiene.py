"""Static checks for init scripts, env/Fernet handling, CI references and Spark plan shape."""
import base64
import binascii
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = Path(__file__).resolve().parents[2]
read = lambda p: (ROOT / p).read_text()  # noqa: E731


class AirflowInit(unittest.TestCase):
    def test_no_error_swallowing_anywhere(self):
        for f in ("docker-compose.yml", "airflow/init.sh"):
            code = "\n".join(ln for ln in read(f).splitlines() if not ln.lstrip().startswith("#"))
            self.assertNotIn("|| true", code, f)
            self.assertNotIn("2>/dev/null", code, f)

    def test_init_script_is_strict_and_ordered(self):
        sh = read("airflow/init.sh")
        self.assertIn("set -euo pipefail", sh)
        self.assertLess(sh.index("airflow db migrate"), sh.index("airflow users create"))
        self.assertIn("airflow users list", sh)  # existence check instead of ignoring create errors
        self.assertLess(sh.index("Fernet(key"), sh.index("airflow db migrate"))

    @unittest.skipIf(yaml is None, "pyyaml not installed")
    def test_compose_runs_init_script_and_downstream_waits_for_it(self):
        svc = yaml.safe_load(read("docker-compose.yml"))["services"]
        self.assertEqual(svc["airflow-init"]["command"], ["bash", "/opt/airflow/init.sh"])
        for n in ("airflow-webserver", "airflow-scheduler"):
            self.assertEqual(svc[n]["depends_on"]["airflow-init"]["condition"], "service_completed_successfully")
        self.assertEqual(svc["airflow-init"]["restart"], "no")


class FernetAndEnv(unittest.TestCase):
    def test_placeholder_is_not_a_valid_fernet_key(self):
        key = re.search(r"^AIRFLOW_FERNET_KEY=(.*)$", read(".env.example"), re.M).group(1)
        try:
            decoded = base64.urlsafe_b64decode(key.encode())
        except (binascii.Error, ValueError):
            return
        self.assertNotEqual(len(decoded), 32)

    @unittest.skipUnless(shutil.which("openssl"), "openssl not available")
    def test_init_env_generates_valid_fernet_and_urlsafe_passwords(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            shutil.copy(ROOT / ".env.example", d / ".env.example")
            (d / "scripts").mkdir()
            shutil.copy(ROOT / "scripts/init-env.sh", d / "scripts/init-env.sh")
            subprocess.run(["bash", str(d / "scripts/init-env.sh")], check=True, capture_output=True)
            env = dict(ln.split("=", 1) for ln in (d / ".env").read_text().splitlines()
                       if "=" in ln and not ln.startswith("#"))
            self.assertEqual(len(base64.urlsafe_b64decode(env["AIRFLOW_FERNET_KEY"])), 32)
            self.assertEqual(len(env["AIRFLOW_FERNET_KEY"]), 44)
            for k in ("POSTGRES_PASSWORD", "AIRFLOW_ADMIN_PASSWORD", "AIRFLOW_SECRET_KEY"):
                self.assertRegex(env[k], r"^[0-9a-f]{32,64}$")
            self.assertFalse([ln for ln in (d / ".env").read_text().splitlines()
                              if "CHANGE_ME" in ln and not ln.startswith("#")])
            again = subprocess.run(["bash", str(d / "scripts/init-env.sh")], capture_output=True, text=True)
            self.assertIn("not overwriting", again.stdout)


@unittest.skipIf(yaml is None, "pyyaml not installed")
class CiWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wf = yaml.safe_load(read(".github/workflows/ci.yml"))
        cls.text = read(".github/workflows/ci.yml")

    def test_referenced_paths_exist(self):
        for path in re.findall(r"(tests/integration/test_\w+\.py)", self.text):
            self.assertTrue((ROOT / path).exists(), path)
        for job in self.wf["jobs"].values():
            wd = job.get("defaults", {}).get("run", {}).get("working-directory")
            if wd:
                self.assertTrue((ROOT / wd).is_dir())
        self.assertTrue((ROOT / "backend/requirements-dev.txt").exists())

    def test_lockfile_path_matches_and_is_guarded(self):
        self.assertIn("cache-dependency-path: frontend/package-lock.json", self.text)
        self.assertIn("Require committed lockfile", self.text)
        self.assertNotIn("package-lock.json", read(".gitignore"))

    def test_image_matrix_services_exist_in_compose(self):
        svc = yaml.safe_load(read("docker-compose.yml"))["services"]
        for s in self.wf["jobs"]["images"]["strategy"]["matrix"]["service"]:
            self.assertIn(s, svc)

    def test_least_privilege_and_timeouts(self):
        self.assertEqual(self.wf["permissions"], {"contents": "read"})
        for name, job in self.wf["jobs"].items():
            self.assertIn("timeout-minutes", job, name)


class FrontendScripts(unittest.TestCase):
    def test_no_tsc_build_mode_with_noemit(self):
        scripts = json.loads(read("frontend/package.json"))["scripts"]
        self.assertNotIn("-b", scripts["typecheck"].split())
        self.assertEqual(scripts["typecheck"], "tsc --noEmit")
        self.assertTrue(scripts["build"].startswith("tsc --noEmit"))

    def test_dependencies_are_exactly_pinned(self):
        pkg = json.loads(read("frontend/package.json"))
        for section in ("dependencies", "devDependencies"):
            for name, ver in pkg[section].items():
                self.assertRegex(ver, r"^\d+\.\d+\.\d+$", name)


class SparkPlanShape(unittest.TestCase):
    def test_single_aggregation_after_dedup_in_update_mode(self):
        src = read("spark/streaming/job.py")
        self.assertEqual(src.count(".groupBy("), 1)  # Spark forbids multiple aggregations outside append mode
        self.assertIn('outputMode("update")', src)
        self.assertIn('dropDuplicatesWithinWatermark(["dedup_key"])', src)
        self.assertNotIn("wm_ts", re.search(r'dropDuplicatesWithinWatermark\(\[(.*?)\]\)', src).group(1))
        self.assertIn('.withWatermark("wm_ts"', src)
        self.assertLess(src.index("withWatermark"), src.index("dropDuplicatesWithinWatermark"))

    def test_window_uses_watermarked_column(self):
        self.assertIn('F.window("wm_ts"', read("spark/streaming/job.py"))


if __name__ == "__main__":
    unittest.main()
