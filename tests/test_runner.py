"""The runner: the two scenarios end to end, the byte-exact outputs,
the deterministic repeat, and the mismatch exit."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sieve_guide import scenarios
from sieve_guide.runner import run_scenario

_ROOT = Path(__file__).resolve().parent.parent

_EXPECTED = json.loads(
    (_ROOT / "tests" / "expected_outputs.json").read_text(
        encoding="utf-8"))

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


class TestRuns(unittest.TestCase):

    def test_first_scenario_matches_the_fixed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("first-3-minutes",
                                          Path(tmp) / "out"), 0)
            self.assertEqual(_tree(Path(tmp) / "out"),
                             _EXPECTED["first-3-minutes"])

    def test_second_scenario_matches_the_fixed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("pre-publication-check",
                                          Path(tmp) / "out"), 0)
            self.assertEqual(_tree(Path(tmp) / "out"),
                             _EXPECTED["pre-publication-check"])

    def test_the_office_scenario_matches_the_fixed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("office-hidden-content",
                                          Path(tmp) / "out"), 0)
            self.assertEqual(_tree(Path(tmp) / "out"),
                             _EXPECTED["office-hidden-content"])

    def test_the_link_scenario_matches_the_fixed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("external-table-link",
                                          Path(tmp) / "out"), 0)
            self.assertEqual(_tree(Path(tmp) / "out"),
                             _EXPECTED["external-table-link"])

    def test_the_new_scenarios_repeat_the_same_bytes(self):
        for scenario_id in ("office-hidden-content",
                            "external-table-link"):
            with tempfile.TemporaryDirectory() as tmp:
                first = Path(tmp) / "one"
                second = Path(tmp) / "two"
                self.assertEqual(run_scenario(scenario_id, first), 0)
                self.assertEqual(run_scenario(scenario_id, second), 0)
                self.assertEqual(_tree(first), _tree(second), scenario_id)

    def test_the_same_input_reads_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "one"
            second = Path(tmp) / "two"
            self.assertEqual(run_scenario("first-3-minutes", first), 0)
            self.assertEqual(run_scenario("first-3-minutes", second), 0)
            self.assertEqual(_tree(first), _tree(second))

    def test_both_languages_write_the_same_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            ja = Path(tmp) / "ja"
            en = Path(tmp) / "en"
            self.assertEqual(run_scenario("first-3-minutes", ja,
                                          lang="ja"), 0)
            self.assertEqual(run_scenario("first-3-minutes", en,
                                          lang="en"), 0)
            self.assertEqual(_tree(ja), _tree(en))

    def test_the_new_scenarios_write_the_same_files_in_both_languages(self):
        for scenario_id in ("office-hidden-content",
                            "external-table-link"):
            with tempfile.TemporaryDirectory() as tmp:
                ja = Path(tmp) / "ja"
                en = Path(tmp) / "en"
                self.assertEqual(run_scenario(scenario_id, ja,
                                              lang="ja"), 0)
                self.assertEqual(run_scenario(scenario_id, en,
                                              lang="en"), 0)
                self.assertEqual(_tree(ja), _tree(en), scenario_id)

    def test_an_existing_folder_exits_2_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            out.mkdir()
            (out / "keep.txt").write_text("keep\n", encoding="utf-8",
                                          newline="\n")
            self.assertEqual(run_scenario("first-3-minutes", out), 2)
            self.assertEqual([path.name for path in out.iterdir()],
                             ["keep.txt"])

    def test_an_unknown_scenario_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("no-such-scenario",
                                          Path(tmp) / "out"), 2)

    def test_the_originals_never_change(self):
        sample_root = scenarios.data_root() / "sample" / "welcome"
        before = _tree(sample_root)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_scenario("pre-publication-check",
                                          Path(tmp) / "out"), 0)
        self.assertEqual(_tree(sample_root), before)


class TestMismatch(unittest.TestCase):

    def test_a_broken_sample_stops_the_run_with_1(self):
        # a copy of the bundled data whose a.txt carries one more
        # phone number: the replacement total reads 8, the scenario
        # expects 7, the run stops with the expected and the actual
        # on one line and exit code 1
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(scenarios.data_root(), root)
            target = root / "sample" / "welcome" / "notes" / "a.txt"
            target.write_text(
                "鈴木一郎です。連絡は 090-1234-5678 まで。あと "
                "090-0000-0001。\n", encoding="utf-8", newline="\n")
            out = Path(tmp) / "out"
            import io
            import contextlib
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = run_scenario("first-3-minutes", out,
                                    lang="en", data_root=root)
            self.assertEqual(code, 1)
            text = buffer.getvalue()
            self.assertIn("expected 7, actual 8", text)


class TestCommandLine(unittest.TestCase):

    def _run(self, *args):
        # the child writes UTF-8 whatever the OS code page is (the
        # command reconfigures its stdio), so the parent decodes UTF-8
        # instead of the locale's ANSI code page on Windows
        return subprocess.run(
            [sys.executable, "-m", "sieve_guide", *args],
            capture_output=True, encoding="utf-8", timeout=600,
            env={**__import__("os").environ, "PYTHONPATH": str(_ROOT)})

    def test_version(self):
        proc = self._run("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertTrue(proc.stdout.startswith("sieve-guide "))

    def test_list_shows_both_ids(self):
        proc = self._run("list")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("first-3-minutes", proc.stdout)
        self.assertIn("pre-publication-check", proc.stdout)

    def test_list_shows_the_new_ids(self):
        proc = self._run("list")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("office-hidden-content", proc.stdout)
        self.assertIn("external-table-link", proc.stdout)

    def test_show_prints_the_call_shapes_without_running(self):
        proc = self._run("show", "first-3-minutes")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("lens", proc.stdout)
        self.assertIn("{sample}", proc.stdout)
        self.assertIn("totals.redactions == 7", proc.stdout)

    def test_show_resolves_the_word_tokens_of_the_checks(self):
        # the check steps' equals may name an engine word; show prints
        # the actual word (0.1.1), not the unresolved {engine.group.word}
        proc = self._run("show", "pre-publication-check")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("status == 'satisfied'", proc.stdout)
        self.assertIn("status == 'not_satisfied'", proc.stdout)
        self.assertIn("kind == 'sieve-manifest'", proc.stdout)
        self.assertNotIn("{crowd.status.satisfied}", proc.stdout)
        self.assertNotIn("{crowd.status.not-satisfied}", proc.stdout)
        self.assertNotIn("{seal.kind.manifest}", proc.stdout)

    def test_show_prints_the_new_calls(self):
        proc = self._run("show", "office-hidden-content")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("memo.docx", proc.stdout)
        self.assertIn("memo-masked.docx", proc.stdout)
        proc = self._run("show", "external-table-link")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("link", proc.stdout)
        self.assertIn("public.csv", proc.stdout)
        self.assertIn("one_match_permille == 250", proc.stdout)

    def test_run_with_an_existing_folder_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            out.mkdir()
            proc = self._run("run", "first-3-minutes", "--out", str(out))
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(list(out.iterdir()), [])

    def test_no_command_prints_usage(self):
        proc = self._run()
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
