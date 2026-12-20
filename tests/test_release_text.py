"""The release text: the CHANGELOG section extraction and the
public-text watch over the release body."""

import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys_path = str(_ROOT / "tools")
if sys_path not in __import__("sys").path:
    __import__("sys").path.append(sys_path)

try:
    import extract_changelog  # noqa: E402
except ImportError:  # the sdist does not ship tools/
    extract_changelog = None

_TOOLS_PRESENT = extract_changelog is not None


@unittest.skipUnless(_TOOLS_PRESENT, "tools/ is not in the sdist")
class TestExtractChangelog(unittest.TestCase):

    def test_one_section_between_headings(self):
        text = "\n".join([
            "# CHANGELOG",
            "## [0.2.0] - 2026-12-31",
            "- second",
            "## [0.1.0] - 2026-01-02",
            "- first",
        ]) + "\n"
        self.assertEqual(extract_changelog.extract(text, "0.1.0"),
                         "- first\n")
        self.assertEqual(extract_changelog.extract(text, "0.2.0"),
                         "- second\n")

    def test_a_missing_section_is_empty(self):
        self.assertEqual(extract_changelog.extract("# CHANGELOG\n",
                                                   "9.9.9"), "")

    def test_the_bundled_head_section_reads_back(self):
        # the release body is the newest CHANGELOG section; the tag is
        # cut only after the section exists, so the version the
        # package carries has its section
        from sieve_guide import __version__
        changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        body = extract_changelog.extract(changelog, __version__)
        self.assertTrue(body, "no CHANGELOG section for %s" % __version__)

    @unittest.skipUnless(_TOOLS_PRESENT, "tools/ is not in the sdist")
    def test_the_release_body_passes_the_public_text_watch(self):
        import check_public_text as cpt
        from sieve_guide import __version__
        changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        body = extract_changelog.extract(changelog, __version__)
        self.assertEqual(cpt.scan_text(body, test_numbers=True,
                                       dates=True), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
