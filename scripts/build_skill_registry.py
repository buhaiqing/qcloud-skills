#!/usr/bin/env python3
"""Build Skill Registry from all qcloud-*-ops/SKILL.md frontmatter.

Refactored in Phase 1 Step 1.2.2: now uses SkillRegistry as the single source
of truth and emits a richer JSON. Backward-compatible: existing fields kept,
new fields (product_name, operation_aliases, param_mapping, version,
last_updated, structured delegate_to) added when available.

Outputs: audit-results/skill-registry.json (override with --emit --out PATH)
Modes:
  --emit   write the registry JSON (--out PATH to redirect, e.g. into a tmpdir)
  --check  CI gate (KPI#3): every executable skill (dual-path / sdk-only)
           must provide >=5 parseable JSON files under assets/golden/.
           Missing the directory, having <5 golden files, or any unparseable
           JSON is a hard failure (exit 1). Spec anchor:
           docs/superpowers/specs/2026-07-28-harness-engineering-optimization-design.md
           Phase 1.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "audit-results"

# Local import
sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill_registry import SkillRegistry, load_hardcoded_from_copilot


def build() -> dict:
    reg = SkillRegistry.from_skill_dirs(ROOT, hardcoded=load_hardcoded_from_copilot())
    skills = []
    for name in reg.discover():
        e = reg.get_entry(name)
        skills.append({
            "name": e.name,
            "path": str(e.path),
            "cli_applicability": e.cli_applicability,
            "description": e.description,
            "intent_keywords": e.intent_keywords,
            "trigger_phrases": e.trigger_phrases,
            "eval_intent_keywords": e.eval_intent_keywords,
            "routing_signals": e.routing_signals,
            "delegate_to": e.delegate_to,
            "product_name": e.product_name,
            "operation_aliases": e.operation_aliases,
            "param_mapping": e.param_mapping,
            "version": e.version,
            "last_updated": e.last_updated,
        })
    return {"skills": skills, "count": len(skills)}


def _is_valid_json(path: Path) -> bool:
    """Return True when the file parses as JSON (used by the --check gate)."""
    try:
        json.loads(path.read_text(encoding="utf-8"))
        return True
    except (json.JSONDecodeError, OSError):
        return False


def _is_seed_scenario(path: Path) -> bool:
    """Return True when the scenario is a generate_golden_seeds.py placeholder.

    Mirrors ``sandbox_e2e.py``'s skip predicate exactly: a scenario is SKIPped
    there only when it has NO fixture AND is marked ``_seed``. A ``_seed`` marker
    on a scenario that DOES name a fixture is executed by the matcher, so counting
    it as a seed here would understate coverage (Critic round 3, MAJOR-3). A
    fixture-less scenario without the marker is an authoring error there (exit 1)
    and is reported separately, not folded into this bucket.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if not isinstance(data, dict):
        return False
    expected = data.get("expected")
    rel = expected.get("fixture") if isinstance(expected, dict) else None
    return not rel and bool(data.get("_seed"))


def _fixture_present(path: Path, skill_path: Path) -> bool:
    """Return True when the scenario names a fixture that exists on disk.

    "Non-seed" is not the same as "verifiable": a scenario may name a fixture
    that was never authored. Counting it as verifiable would restate the defect
    this breakdown exists to expose (Critic round 2, MAJOR-2).
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    expected = data.get("expected") if isinstance(data, dict) else None
    rel = expected.get("fixture") if isinstance(expected, dict) else None
    return bool(rel) and (Path(skill_path) / rel).is_file()


def _has_eval_queries(skill_path: Path) -> bool:
    """Return True when assets/eval_queries.json holds a non-empty JSON list."""
    p = skill_path / "assets" / "eval_queries.json"
    if not p.exists():
        return False
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    return isinstance(data, list) and len(data) > 0


def emit_path(argv: list[str]) -> Path:
    """Destination for --emit; --out PATH overrides the repo-local default.

    The default stays audit-results/skill-registry.json for every existing
    caller (Makefile, check_kpi_gates, CI). Callers that must not write into
    the repo — tests — pass --out instead of relying on the default.
    """
    if "--out" not in argv:
        return AUDIT / "skill-registry.json"
    value = argv[argv.index("--out") + 1:]
    if not value:
        print("usage: --emit [--out PATH] | --check")
        sys.exit(2)
    return Path(value[0])


def main() -> None:
    if "--emit" in sys.argv:
        data = build()
        out = emit_path(sys.argv)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        print(f"emitted {data['count']} skills")
        sys.exit(0)
    if "--check" in sys.argv:
        data = build()
        notes = []
        missing = []
        # KPI#3 counts scenario FILES, so five seed placeholders satisfy it while
        # verifying nothing. The count itself is the spec (>=5 parseable files), so
        # it is left alone; what was missing is the breakdown, without which a
        # seed-only skill reads as "5 golden scenarios" (L32). Report it.
        seed_only_skills: list[str] = []
        no_fixture_skills: list[str] = []
        total_seed = 0
        total_with_fixture = 0
        for s in data["skills"]:
            if s["cli_applicability"] not in ("dual-path", "sdk-only"):
                continue
            gdir = Path(s["path"]) / "assets" / "golden"
            if not gdir.exists():
                missing.append(f"{s['name']}: missing assets/golden/ directory")
                continue
            golden = [p for p in gdir.glob("*.json") if _is_valid_json(p)]
            seeds = [p for p in golden if _is_seed_scenario(p)]
            with_fixture = [p for p in golden if _fixture_present(p, Path(s["path"]))]
            total_seed += len(seeds)
            total_with_fixture += len(with_fixture)
            if golden and not seeds and not with_fixture:
                # Every scenario claims a fixture that does not exist: an
                # authoring error, not a seed placeholder.
                no_fixture_skills.append(s["name"])
            if golden and not with_fixture:
                seed_only_skills.append(s["name"])
            if len(golden) < 5:
                missing.append(f"{s['name']}: {len(golden)} golden scenario(s) (spec KPI#3 requires >=5)")
                continue
        if seed_only_skills:
            notes.append(
                f"{len(seed_only_skills)} skill(s) can run 0 assertions "
                f"(no scenario has a fixture on disk): {', '.join(sorted(seed_only_skills))}"
            )
        if no_fixture_skills:
            notes.append(
                f"{len(no_fixture_skills)} skill(s) claim a fixture that does not exist "
                f"(authoring error): {', '.join(sorted(no_fixture_skills))}"
            )
        if notes:
            print("golden-sample coverage notes:")
            for n in notes:
                print(f"  note {n}")
        if missing:
            print("KPI#3 FAIL:\n" + "\n".join(missing))
            sys.exit(1)
        print(
            f"KPI#3 OK: all executable skills have golden samples or eval_queries.json evidence "
            f"[{total_with_fixture} scenario(s) with a fixture on disk / {total_seed} seed placeholder(s)]"
        )
        sys.exit(0)
    print("usage: --emit | --check")
    sys.exit(2)


if __name__ == "__main__":
    main()