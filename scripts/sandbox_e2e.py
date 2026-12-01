"""Sandbox E2E golden-scenario matcher (stdlib only).

Walks <skill-dir>/golden/*.json (or assets/golden/*.json), loads each
scenario, reads the referenced fixture (relative to skill-dir), and runs
JSON-pointer assertions.

A scenario with no fixture that is marked ``_seed: true`` is SKIPped, not
verified. Skipped scenarios never inflate the verified count, and the summary
reports the counts separately. A directory that verifies nothing FAILS by
default: "checked nothing" must not read as "green". Pass ``--allow-empty``
only while scaffolding a brand-new skill whose fixtures are not authored yet.

Exit codes (2 is overloaded on purpose: callers treat anything non-zero as
"do not trust this directory", and splitting it would break them):
  0  every verified scenario matched (a seed-only directory exits 0 only
     under ``--allow-empty``)
  1  a scenario failed: assertion mismatch, invalid JSON, a non-seed scenario
     with no fixture, or a fixture with an empty assertions list
  2  could not verify anything: bad CLI usage, no golden/ directory, no
     scenario files, or a seed-only directory (the default; opt out with
     ``--allow-empty`` while scaffolding)
"""

import json
import re
import sys
from pathlib import Path
from typing import Any


def get_path(obj: Any, pointer: str) -> Any:
    """Resolve a `$.a.b[0].c` style pointer against obj.

    Raises KeyError on a missing dict key, IndexError on an out-of-range list
    index, ValueError on a malformed pointer segment.
    """
    if not pointer.startswith("$"):
        raise ValueError(f"pointer must start with '$': {pointer}")
    segment_re = re.compile(r"\.([^.\[\]]+)|\[(\d+)\]")
    pos = 1  # skip leading '$'
    current: Any = obj
    last_end = pos
    for match in segment_re.finditer(pointer, pos):
        key, idx = match.group(1), match.group(2)
        if idx is not None:
            current = current[int(idx)]
        else:
            current = current[key]
        last_end = match.end()
    # A trailing unparsed tail (e.g. "$.a." or "$.a@b") means a malformed
    # pointer — raise instead of silently returning the wrong value.
    if last_end != len(pointer):
        raise ValueError(f"malformed pointer tail: {pointer[last_end:]!r} in {pointer!r}")
    return current


def _eval_assertion(target: Any, assertion: dict) -> None:
    """Run one assertion; raise ValueError describing the failure."""
    path = assertion["path"]
    op = assertion["op"]
    try:
        actual = get_path(target, path)
    except (KeyError, IndexError) as exc:
        raise ValueError(f"path {path} not found: {exc}") from exc
    except ValueError as exc:
        raise ValueError(f"path {path} invalid: {exc}") from exc

    if op == "exists":
        return
    if op == "exists_not":
        raise ValueError(f"path {path} exists but op=exists_not")
    if op == "==":
        if actual != assertion["value"]:
            raise ValueError(f"path {path}: {actual!r} != {assertion['value']!r}")
        return
    if op == ">=":
        if not actual >= assertion["value"]:
            raise ValueError(f"path {path}: {actual!r} < {assertion['value']!r}")
        return
    raise ValueError(f"unknown op: {op}")


def check_scenario(scenario: dict, skill_dir: Path) -> list[str] | None:
    """Return a list of failure messages (empty == pass), or None == SKIP.

    SKIP is a distinct outcome, never an empty failure list: seed placeholders
    produced by generate_golden_seeds.py have no fixture, so no assertion ever
    runs for them. Collapsing SKIP into "[]" let a directory of pure seeds
    report every scenario as passed while verifying nothing (L32).
    """
    failures: list[str] = []
    expected = scenario.get("expected")
    if not isinstance(expected, dict):
        return ["scenario missing 'expected'"]
    fixture_rel = expected.get("fixture")
    if not fixture_rel:
        if scenario.get("_seed"):
            return None  # SKIP — scaffolding, not a regression check
        return ["scenario missing 'expected.fixture'"]
    fixture_path = skill_dir / fixture_rel
    try:
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        return [f"fixture not found: {fixture_rel} ({exc})"]
    except json.JSONDecodeError as exc:
        return [f"fixture invalid JSON: {fixture_rel} ({exc})"]

    intent = scenario.get("intent", "<no intent>")
    assertions = expected.get("assertions") or []
    if not assertions:
        # A fixture with zero assertions still verifies nothing. Counting it as
        # verified would reproduce the very defect this accounting removes,
        # one level down (Critic M-1). Treat it as an authoring error.
        return [f"[{intent}] scenario has a fixture but no assertions"]
    for assertion in assertions:
        try:
            _eval_assertion(fixture, assertion)
        except ValueError as exc:
            failures.append(f"[{intent}] {exc}")
    return failures


def main(argv: list[str]) -> int:
    args = argv[1:]
    allow_empty = "--allow-empty" in args
    strict_opt_in = "--require-verified" in args
    if allow_empty and strict_opt_in:
        # Contradictory intent: silently preferring one would let a caller
        # believe it ran strict when it did not.
        print(
            "--allow-empty and --require-verified are contradictory; "
            "drop --allow-empty to keep the default fail-closed behaviour",
            file=sys.stderr,
        )
        return 2
    if allow_empty:
        args = [a for a in args if a != "--allow-empty"]
    # Backwards-compatible alias: strict is now the default, so the old opt-in
    # flag stays accepted but no longer changes behaviour.
    args = [a for a in args if a != "--require-verified"]
    if len(args) != 2 or args[0] != "--skill-dir":
        print(
            "usage: sandbox_e2e.py --skill-dir <path> [--allow-empty]",
            file=sys.stderr,
        )
        return 2
    skill_dir = Path(args[1])
    golden_dir = skill_dir / "assets" / "golden"
    if not golden_dir.is_dir():
        golden_dir = skill_dir / "golden"
    if not golden_dir.is_dir():
        print(f"GOLDEN MISMATCH: no golden/ dir in {skill_dir}", file=sys.stderr)
        return 2

    all_failures: list[str] = []
    scenario_files = sorted(golden_dir.glob("*.json"))
    if not scenario_files:
        print(f"GOLDEN MISMATCH: no scenarios in {golden_dir}", file=sys.stderr)
        return 1
    verified = 0
    failed = 0
    skipped = 0
    for sf in scenario_files:
        try:
            scenario = json.loads(sf.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            all_failures.append(f"{sf.name}: invalid JSON ({exc})")
            failed += 1
            continue
        result = check_scenario(scenario, skill_dir)
        if result is None:
            skipped += 1
            continue
        if result:
            all_failures.extend(result)
            failed += 1
            continue
        verified += 1  # assertions ran and all of them passed

    if all_failures:
        print("GOLDEN MISMATCH:", file=sys.stderr)
        for msg in all_failures:
            print(f"  - {msg}", file=sys.stderr)
        print(
            f"  (passed={verified}, failed={failed}, skipped={skipped} seed placeholder(s))",
            file=sys.stderr,
        )
        return 1
    if verified == 0:
        # Seeds verify nothing, so a seed-only directory FAILS by default:
        # "checked nothing" reading as "green" is the defect this accounting
        # exists to prevent (L32). P1-1's concern — scaffolding must not block a
        # brand-new skill — is served by the explicit --allow-empty opt-out,
        # not by making the unsafe behaviour the default.
        if allow_empty:
            print(
                f"GOLDEN SKIPPED: 0 verified, {skipped} skipped (seed placeholder) "
                f"— nothing was verified (--allow-empty)"
            )
            return 0
        print(
            f"GOLDEN NO-OP: 0 verified ({skipped} seed placeholder(s) skipped). "
            f"Author at least one scenario with a real expected.fixture, or pass "
            f"--allow-empty while scaffolding.",
            file=sys.stderr,
        )
        return 2
        return 0
    print(f"GOLDEN OK: {verified} verified, {skipped} skipped (seed placeholder)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
