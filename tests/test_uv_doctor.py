import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from uv_doctor import check_project, format_result
from uv_doctor.cli import main as cli_main


class TestUvDoctor(unittest.TestCase):
    def test_healthy_uv_project_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".python-version").write_text("3.12\n", encoding="utf-8")
            (root / "pyproject.toml").write_text(
                '[project]\nname = "demo"\nrequires-python = ">=3.11"\ndependencies = ["httpx>=0.27"]\n',
                encoding="utf-8",
            )
            (root / "uv.lock").write_text(
                'version = 1\nrequires-python = ">=3.11"\n\n[[package]]\nname = "httpx"\nversion = "0.27.0"\n',
                encoding="utf-8",
            )
            res = check_project(tmp)
            self.assertTrue(res.ok)
            self.assertEqual(0, res.errors)
            self.assertEqual(0, res.warnings)

    def test_detects_python_version_drift_and_stale_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".python-version").write_text("3.14\n", encoding="utf-8")
            (root / "pyproject.toml").write_text(
                '[project]\nname = "demo"\nrequires-python = ">=3.11,<3.14"\ndependencies = ["rich>=13", "httpx"]\n',
                encoding="utf-8",
            )
            (root / "uv.lock").write_text(
                'version = 1\nrequires-python = ">=3.10"\n\n[[package]]\nname = "rich"\nversion = "13.0.0"\n',
                encoding="utf-8",
            )
            res = check_project(tmp)
            codes = [d.code for d in res.diagnostics]
            self.assertEqual(["UVD004", "UVD010", "UVD011"], codes)
            self.assertFalse(res.ok)

    def test_detects_non_portable_sources_and_deprecated_dev_deps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "demo"\nrequires-python = ">=3.11"\n'
                '[tool.uv]\ndev-dependencies = ["pytest"]\n'
                '[tool.uv.sources]\n'
                'localpkg = { path = "C:\\\\work\\\\localpkg" }\n'
                'gitpkg = { git = "https://github.com/example/repo.git" }\n',
                encoding="utf-8",
            )
            res = check_project(tmp)
            codes = [d.code for d in res.diagnostics]
            self.assertIn("UVD005", codes)
            self.assertIn("UVD006", codes)
            self.assertIn("UVD007", codes)
            self.assertIn("UVD008", codes)

    def test_cli_json_and_missing_dir_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            self.assertEqual(0, cli_main(["--cwd", tmp, "--format", "json"]))
            parsed = json.loads(format_result(check_project(tmp), fmt="json"))
            self.assertTrue(parsed["ok"])

        self.assertEqual(2, cli_main(["--cwd", "Z:/definitely_missing_dir_12345"]))


if __name__ == "__main__":
    unittest.main()
