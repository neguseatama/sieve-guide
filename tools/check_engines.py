"""The engine environment check of the CI.

The guide's scenarios run on four engine wheels (lens, redact, crowd,
tray).  Before the tests run, this check makes the engine environment
auditable and stops the job when the engines do not match what the
guide declares:

- the installed version of each engine, against the guide's own
  dependency lines (read from the installed guide's metadata),
- each engine wheel's SHA-256 digest and download URL, taken from
  pip's install report (``pip install --report``), so the job's log
  shows where every wheel came from and lets the digests line up
  against the ones the package index publishes,
- the two engine features the link and office scenarios read: the
  crowd ``link`` command and the redact Word (docx) route, probed
  with the scenarios' own engine calls on the bundled samples.

On a mismatch the message says the environment is at fault (exit
code 1): an engine whose files do not match its version label must
not present as a scenario failure.  Standard library only,
deterministic, read-only (the probes write only to a temporary
folder).
"""
import importlib.metadata
import json
import re
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path and (_ROOT / "sieve_guide").is_dir():
    sys.path.insert(0, str(_ROOT))

# the engine wheels the guide declares and the scenarios run on
ENGINES = ("sieve-lens", "sieve-redact", "sieve-crowd", "sieve-tray")

_ENGINE_LINE = re.compile(r"^(sieve-(?:lens|redact|crowd|tray))\s*([^;]*)")
_SPECIFIER = re.compile(r"(>=|<=|==|!=|>|<)\s*([^\s,]+)")

_MISMATCH_HINT = ("the guide's scenarios are not the cause; fix the "
                  "engine installation (check the package index and "
                  "the pip cache the job used) and re-run")


def _version_parts(text):
    """The leading integer of every dot group of one version string
    (``0.11.0`` reads as ``[0, 11, 0]``; a non-numeric tail reads
    as 0)."""
    parts = []
    for chunk in text.split("."):
        digits = ""
        for char in chunk:
            if char.isdigit():
                digits += char
            else:
                break
        parts.append(int(digits or "0"))
    return parts


def _compare(left, right):
    """-1, 0 or 1: the zero-padded order of two version part lists."""
    width = max(len(left), len(right))
    left = left + [0] * (width - len(left))
    right = right + [0] * (width - len(right))
    return (left > right) - (left < right)


def _check_versions():
    """Print one line per engine: the installed version against the
    guide's declared dependency lines.  Returns the problem texts."""
    try:
        declared = importlib.metadata.requires("sieve-guide") or []
    except importlib.metadata.PackageNotFoundError:
        return ["the guide itself is not installed in this environment"]
    requirements = {}
    for line in declared:
        match = _ENGINE_LINE.match(line)
        if match:
            requirements[match.group(1)] = match.group(2).strip()
    problems = []
    for engine in ENGINES:
        spec = requirements.get(engine, "")
        try:
            installed = importlib.metadata.version(engine)
        except importlib.metadata.PackageNotFoundError:
            problems.append("engine %s is not installed (the guide "
                            "declares %s)" % (engine, spec))
            continue
        violations = []
        for operator, floor in _SPECIFIER.findall(spec):
            order = _compare(_version_parts(installed),
                             _version_parts(floor))
            holds = {"<": order < 0, "<=": order <= 0, "==": order == 0,
                     "!=": order != 0, ">": order > 0,
                     ">=": order >= 0}[operator]
            if not holds:
                violations.append(operator + floor)
        print("engine %s %s (the guide declares %s): %s"
              % (engine, installed, spec or "no dependency line",
                 "ok" if not violations
                 else "violates " + ", ".join(violations)))
        if violations:
            problems.append("engine %s %s does not satisfy the guide's "
                            "declared requirement %s"
                            % (engine, installed, spec))
    return problems


def _print_wheels(report_paths):
    """One block per engine wheel: the file pip downloaded, its
    SHA-256 digest and the URL it came from (the install reports of
    ``pip install --report``, one per install step).  The first
    report that names an engine wins."""
    seen = set()
    for report_path in report_paths:
        try:
            payload = json.loads(
                Path(report_path).read_text(encoding="utf-8"))
        except OSError:
            print("wheel digest: the install report %s is not readable"
                  % report_path)
            continue
        except ValueError:
            print("wheel digest: the install report %s is not JSON"
                  % report_path)
            continue
        for item in payload.get("install", []):
            metadata = item.get("metadata", {})
            name = str(metadata.get("name", "")).lower().replace("_", "-")
            if name not in ENGINES or name in seen:
                continue
            seen.add(name)
            download = item.get("download_info", {})
            archive = download.get("archive_info", {})
            digest = archive.get("hashes", {}).get("sha256", "")
            print("wheel %s==%s" % (name, metadata.get("version", "")))
            print("  sha256=%s" % (digest or "not recorded"))
            print("  url=%s" % (download.get("url", "")
                                or "not recorded"))
    for engine in ENGINES:
        if engine not in seen:
            print("wheel %s: not in the install report (no wheel was "
                  "downloaded for it)" % engine)


def _probe_crowd_link():
    """The join feature the external-table-link scenario reads: the
    crowd link call on the bundled linkage sample, the same call the
    scenario's run step makes (the ``{findings}`` slot rides the
    guide's own engine call, which swaps the temp file in).  Returns
    the problem text, or None."""
    from sieve_guide import engines, scenarios
    sample = scenarios.data_root() / "sample" / "linkage"
    code, data = engines.call(
        "crowd",
        ["link", "--table", str(sample / "public.csv"),
         "--external", str(sample / "external.csv"),
         "--on", "age", "--on", "zip",
         "-c", str(sample / "config.json"),
         "--findings-json", "{findings}"],
        sample, sample)
    if code != 0:
        return ("the crowd link call ended with rc=%d (the "
                "scenario expects rc=0)" % code)
    for key in ("public_records", "external_records",
                "one_match_permille"):
        if not isinstance(data, dict) or key not in data:
            return ("the crowd link findings do not carry %s"
                    % key)
    return None


def _probe_redact_docx():
    """The Word (docx) feature the office-hidden-content scenario
    reads: one masking run on the bundled office sample, the same
    call the scenario's run step makes.  Returns the problem text,
    or None."""
    from sieve_guide import engines, scenarios
    sample = scenarios.data_root() / "sample" / "office"
    with tempfile.TemporaryDirectory(prefix="sieve-guide-") as tmp:
        tmp = Path(tmp)
        code, data = engines.call(
            "redact",
            [str(sample / "memo.docx"),
             "-o", str(tmp / "memo-masked.docx"),
             "--rule", "鈴木一郎:same-value",
             "--builtin", "phone-jp:same-value"],
            sample, tmp)
        if code != 0:
            return ("the redact Word call ended with rc=%d (the "
                    "scenario expects rc=0)" % code)
        if not isinstance(data, dict) or "docx" not in data:
            return "the redact receipt does not carry the docx fields"
    return None


_PROBES = (("crowd link", _probe_crowd_link),
           ("redact docx", _probe_redact_docx))


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass  # an embedded non-console stream has no reconfigure
    report_paths = []
    rest = list(argv)
    while rest:
        if rest[0] == "--report" and len(rest) >= 2:
            report_paths.append(rest[1])
            del rest[:2]
            continue
        print("usage: check_engines.py [--report PIP_REPORT.json] ...",
              file=sys.stderr)
        return 2
    problems = _check_versions()
    if report_paths:
        _print_wheels(report_paths)
    for name, probe in _PROBES:
        try:
            problem = probe()
        except Exception as exc:  # a probe crash reads as an
            problem = ("the probe itself could not run: %s: %s"
                       % (type(exc).__name__, exc))  # environment fault
        if problem is None:
            print("feature %s: ok" % name)
        else:
            problems.append("feature %s: %s" % (name, problem))
    if problems:
        for problem in problems:
            print("environment mismatch: %s" % problem)
        print(_MISMATCH_HINT)
        return 1
    print("engine environment: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
