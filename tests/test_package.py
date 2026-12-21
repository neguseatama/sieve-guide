"""The distribution test: the wheel installs into a fresh venv outside
the repository, every scenario runs in both languages, every file of
the output folders matches the fixed sha256 list, and the wheel
metadata carries the declared dependencies.

The dependency install puts the engines after the tray wheel on
purpose: the tray wheel carries its own copies of the redact and the
crowd modules at the same top-level paths, so a plain install order
would leave the tray copies on disk and the newer engine releases
would not run.  The floors in pyproject.toml name the releases whose
bodies the scenarios fix.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path

from sieve_guide import scenarios

_ROOT = Path(__file__).resolve().parent.parent

_EXPECTED = json.loads(
    (_ROOT / "tests" / "expected_outputs.json").read_text(
        encoding="utf-8"))

def _normalized_requires(lines) -> list:
    """The declared dependencies as (name, sorted specifiers) - the
    metadata layer may reorder the version specifiers."""
    import re
    rows = []
    for line in lines:
        name = re.split(r"[<>=!~]", line, 1)[0]
        parts = re.findall(r"[<>=!~]+[^,;]+", line)
        rows.append((name.strip(), sorted(part.strip() for part in parts)))
    return sorted(rows)


_REQUIRES_DIST = sorted((
    ("sieve-lens", sorted([">=0.26.0", "<1"])),
    ("sieve-redact", sorted([">=0.14.0", "<1"])),
    ("sieve-crowd", sorted([">=0.11.0", "<1"])),
    ("sieve-tray", sorted([">=2.37.0", "<3"])),
))


# the seal receipt's own version fields: the tray release stamps its
# version into tool.version, and the receipt's digest covers that
# field, so both move with a tray update while every other byte of
# the receipt stays fixed.  The fixed-bytes comparison holds them
# out (both _tree helpers in the tests do the same).
_VERSIONED_RECEIPT = "handoff/manifest-receipt.json"


def _fixed_bytes(path: Path, rel: str) -> bytes:
    """One file's bytes for the fixed comparison: the file's own
    bytes, with the versioned receipt's tool.version and digest held
    out (the rest of the receipt stays fixed)."""
    data = path.read_bytes()
    if rel == _VERSIONED_RECEIPT:
        payload = json.loads(data.decode("utf-8"))
        payload.pop("digest", None)
        tool = payload.get("tool")
        if isinstance(tool, dict):
            tool.pop("version", None)
        data = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
    return data


def _tree(root: Path) -> dict:
    files = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            files[rel] = hashlib.sha256(
                _fixed_bytes(path, rel)).hexdigest()
    return files


class TestInstalledWheel(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        dist = base / "dist"
        subprocess.run(
            [sys.executable, "-m", "pip", "wheel", ".", "--no-deps",
             "-w", str(dist)],
            cwd=_ROOT, check=True, capture_output=True, timeout=600)
        wheels = list(dist.glob("sieve_guide-*.whl"))
        cls.wheel = wheels[0]
        cls.venv_dir = base / "venv"
        venv.create(cls.venv_dir, with_pip=True)
        python = cls.venv_python()
        # the tray wheel first, the engines after it: the tray wheel
        # carries copies of the redact and the crowd modules at the
        # same top-level paths, and the engines' own files have to be
        # the ones left on disk (see the module docstring)
        subprocess.run(
            [python, "-m", "pip", "install", str(cls.wheel),
             "--no-deps"],
            check=True, capture_output=True, timeout=1200)
        subprocess.run(
            [python, "-m", "pip", "install", "sieve-tray>=2.37.0,<3"],
            check=True, capture_output=True, timeout=1200)
        subprocess.run(
            [python, "-m", "pip", "install", "sieve-lens>=0.26.0,<1",
             "sieve-redact>=0.14.0,<1", "sieve-crowd>=0.11.0,<1"],
            check=True, capture_output=True, timeout=1200)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @classmethod
    def venv_python(cls):
        # the venv's executable: Scripts\python.exe on Windows, bin/python
        # elsewhere (os.name == "nt" / sys.platform == "win32")
        if os.name == "nt" or sys.platform == "win32":
            return str(cls.venv_dir / "Scripts" / "python.exe")
        return str(cls.venv_dir / "bin" / "python")

    def test_the_declared_dependencies(self):
        proc = subprocess.run(
            [self.venv_python(), "-c",
             "import importlib.metadata as m; "
             "print('\\n'.join(m.metadata('sieve-guide')"
             ".get_all('Requires-Dist')))"],
            capture_output=True, encoding="utf-8", check=True, timeout=120)
        runtime = [line for line in proc.stdout.splitlines()
                   if line.strip() and 'extra == "test"' not in line]
        self.assertEqual(_normalized_requires(runtime), _REQUIRES_DIST)

    def test_self_check_passes_from_the_venv(self):
        proc = subprocess.run(
            [self.venv_python(), "-m", "sieve_guide", "--self-check"],
            capture_output=True, encoding="utf-8", timeout=300)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_every_scenario_matches_the_fixed_bytes_in_both_languages(self):
        for scenario_id in scenarios.scenario_ids():
            for lang in ("ja", "en"):
                with self.subTest(scenario=scenario_id, lang=lang):
                    out = Path(self._tmp.name) / "runs" / (
                        "%s.%s" % (scenario_id, lang))
                    proc = subprocess.run(
                        [self.venv_python(), "-m", "sieve_guide",
                         "run", scenario_id, "--out", str(out),
                         "--lang", lang],
                        capture_output=True, encoding="utf-8", timeout=1200)
                    self.assertEqual(proc.returncode, 0,
                                     proc.stdout[-2000:] + proc.stderr)
                    self.assertEqual(_tree(out), _EXPECTED[scenario_id])

    def _run_in_venv(self, *args):
        # the child's working directory stays outside the repository,
        # so the child imports the installed wheel, not the checkout
        return subprocess.run(
            [self.venv_python(), "-m", "sieve_guide", *args],
            capture_output=True, encoding="utf-8", timeout=1200,
            cwd=self._tmp.name)

    def test_the_language_flag_works_in_both_positions_for_list(self):
        for lang in ("ja", "en"):
            with self.subTest(lang=lang):
                front = self._run_in_venv("--lang", lang, "list")
                back = self._run_in_venv("list", "--lang", lang)
                self.assertEqual(front.returncode, 0, front.stderr)
                self.assertEqual(back.returncode, 0, back.stderr)
                self.assertEqual(front.stdout, back.stdout)
                if lang == "ja":
                    # the Japanese list's own bytes, as the command
                    # prints them (the id column keeps its width)
                    self.assertEqual(front.stdout.splitlines()[:2],
                                     ["external-table-link"
                                      "    外部の表との突き合わせ",
                                      "                       "
                                      "所要  3 分  crowd"])

    def test_the_language_flag_works_in_both_positions_for_show(self):
        for lang in ("ja", "en"):
            with self.subTest(lang=lang):
                front = self._run_in_venv("--lang", lang, "show",
                                          "office-hidden-content")
                back = self._run_in_venv("show", "office-hidden-content",
                                         "--lang", lang)
                self.assertEqual(front.returncode, 0, front.stderr)
                self.assertEqual(back.returncode, 0, back.stderr)
                self.assertEqual(front.stdout, back.stdout)
                if lang == "ja":
                    self.assertEqual(front.stdout.splitlines()[0],
                                     "# office-hidden-content "
                                     "Office 文書の隠れた内容")

    def test_the_language_flag_works_in_both_positions_for_run(self):
        for lang in ("ja", "en"):
            with self.subTest(lang=lang):
                front_out = Path(self._tmp.name) / "runs" / (
                    "lang-front.%s" % lang)
                back_out = Path(self._tmp.name) / "runs" / (
                    "lang-back.%s" % lang)
                front = self._run_in_venv("--lang", lang, "run",
                                          "office-hidden-content",
                                          "--out", str(front_out))
                back = self._run_in_venv("run", "office-hidden-content",
                                         "--lang", lang,
                                         "--out", str(back_out))
                self.assertEqual(front.returncode, 0,
                                 front.stdout[-2000:] + front.stderr)
                self.assertEqual(back.returncode, 0,
                                 back.stdout[-2000:] + back.stderr)
                # the printed lines carry the {out} token, never the
                # folder's own path, so the two outputs compare whole
                self.assertEqual(front.stdout, back.stdout)
                self.assertEqual(_tree(front_out), _tree(back_out))

    def test_the_position_after_the_subcommand_wins(self):
        back_ja = self._run_in_venv("list", "--lang", "ja")
        self.assertEqual(back_ja.returncode, 0, back_ja.stderr)
        mixed = self._run_in_venv("--lang", "en", "list", "--lang", "ja")
        self.assertEqual(mixed.returncode, 0, mixed.stderr)
        self.assertEqual(mixed.stdout, back_ja.stdout)
        back_en = self._run_in_venv("list", "--lang", "en")
        self.assertEqual(back_en.returncode, 0, back_en.stderr)
        mixed = self._run_in_venv("--lang", "ja", "list", "--lang", "en")
        self.assertEqual(mixed.returncode, 0, mixed.stderr)
        self.assertEqual(mixed.stdout, back_en.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
