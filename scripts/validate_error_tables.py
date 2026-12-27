#!/usr/bin/env python3
"""CI gate: validate every error table in every qcloud-*-ops/SKILL.md.

Phase 1.3 linter. Walks the repo, parses tables, and checks:

1. **Action validity** — every parsed Action is in {HALT, RETRY, FIX, DELEGATE}.
2. **delegate_to is registered** — every non-empty delegate_to target exists
   in the SkillRegistry (or KNOWN_SKILLS fallback if the registry output is
   unavailable).
3. **Backoff is parseable** — explicit ``"2s,4s,8s"`` lists and the
   ``"exponential"`` keyword are recognised.
4. **Max retries is non-negative** — sanity check.
5. **Within-table duplicates** — same error code twice in one SKILL.md
   *table* is a copy-paste bug. (Same code across *different* operation
   tables is intentional and not flagged.)

Exit code:

* ``0`` — all checks pass
* ``1`` — at least one violation

Usage:
    python3 scripts/validate_error_tables.py           # full sweep
    python3 scripts/validate_error_tables.py --skill qcloud-cvm-ops
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from gate_inputs import require_nonempty

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from error_escalator import Action, ErrorRule
from error_table_parser import _extract_tables, parse_error_table

MIN_RULES = 10
# Stub skills exempt from the error-rule floor. Reason must be explicit.
FLOOR_EXEMPT_SKILLS: dict[str, str] = {
    "qcloud-test-ops": "M3 acceptance stub, zero-code, no product API",
}


def _load_known_skills(repo_root: Path) -> set[str]:
    """Read the registry JSON if present, otherwise scan dirs.

    Falls back to a direct glob of ``qcloud-*-ops/`` so the linter stays
    usable before the registry has been built.
    """
    audit = repo_root / "audit-results" / "skill-registry.json"
    if audit.is_file():
        try:
            data = json.loads(audit.read_text(encoding="utf-8"))
            names = {s["name"] for s in data.get("skills", [])}
            if names:
                return names
        except (json.JSONDecodeError, KeyError):
            pass
    return {p.parent.name for p in repo_root.glob("qcloud-*-ops/SKILL.md")}


def _collect_rule_texts(skill_dir: Path) -> list[str]:
    """Return markdown texts to parse for error rules (SKILL.md + references)."""
    texts: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        texts.append(skill_md.read_text(encoding="utf-8"))
    refs = skill_dir / "references"
    if refs.is_dir():
        for p in sorted(refs.glob("*.md")):
            texts.append(p.read_text(encoding="utf-8"))
    return texts


def _count_rules(texts: list[str]) -> int:
    """Count parsed error rules across multiple markdown texts."""
    return sum(len(parse_error_table(t)) for t in texts)


def _validate_floor(
    skill: str,
    rule_count: int,
    *,
    min_rules: int = MIN_RULES,
) -> list[str]:
    """Enforce the P0 error-code floor for non-exempt skills."""
    if skill in FLOOR_EXEMPT_SKILLS:
        return []
    if rule_count < min_rules:
        reason = (
            f"[{skill}] error-rule floor: {rule_count} < {min_rules} "
            f"(counted across SKILL.md + references/*.md; "
            f"exempt={sorted(FLOOR_EXEMPT_SKILLS)})"
        )
        return [reason]
    return []


def _validate_rules(
    skill: str,
    rules: list[ErrorRule],
    known_skills: set[str],
) -> list[str]:
    """Return a list of human-readable violation messages.

    Note: duplicates are NOT flagged here — the same error code appearing
    under multiple operations (e.g. RunInstances + StopInstances both
    referencing ``RequestLimitExceeded``) is intentional. Duplicates are
    scoped within a single table only (see ``_validate_within_table_duplicates``).
    """
    violations: list[str] = []

    for r in rules:
        # Action validity (already enforced by enum but assert defensively).
        if r.action not in {a for a in Action}:
            violations.append(
                f"[{skill}] {r.code}: invalid action {r.action!r}"
            )
        # delegate_to must be a known skill (or None / empty).
        if r.delegate_to and r.delegate_to not in known_skills:
            violations.append(
                f"[{skill}] {r.code}: delegate_to={r.delegate_to!r} "
                f"not in SkillRegistry (known: {sorted(known_skills)[:5]}…)"
            )
        # Max retries non-negative.
        if r.max_retries < 0:
            violations.append(
                f"[{skill}] {r.code}: max_retries={r.max_retries} < 0"
            )
        # Backoff_seconds elements non-negative (skip when empty).
        for i, sec in enumerate(r.backoff_seconds):
            if sec < 0:
                violations.append(
                    f"[{skill}] {r.code}: backoff_seconds[{i}]={sec} < 0"
                )
        # Backoff_strategy must be a known strategy (we only emit "fixed"
        # or "exponential" — anything else is a parser bug worth flagging).
        if r.backoff_strategy not in ("fixed", "exponential"):
            violations.append(
                f"[{skill}] {r.code}: backoff_strategy={r.backoff_strategy!r} "
                f"unknown (use 'fixed' or 'exponential')"
            )

    return violations


def _validate_within_table_duplicates(skill: str, skill_md_text: str) -> list[str]:
    """Flag duplicate codes within a single error table only.

    The same code appearing under different operations is legitimate, but
    two identical rows in the same table is a copy-paste bug worth flagging.

    Only error tables (those whose header looks like an error-code column)
    are considered; pre-flight check tables are skipped.
    """
    from error_table_parser import _detect_format  # local import to avoid cycle
    violations: list[str] = []
    for table in _extract_tables(skill_md_text):
        if not table:
            continue
        if _detect_format(table[0]) is None:
            continue
        seen: dict[str, int] = {}
        for row in table[1:]:
            if not row or not row[0].strip():
                continue
            code = row[0].strip().strip("`").strip()
            if not code:
                continue
            seen[code] = seen.get(code, 0) + 1
        for code, n in seen.items():
            if n > 1:
                violations.append(
                    f"[{skill}] {code}: appears {n} times in same table"
                )
    return violations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=ROOT,
        help="Repo root (default: parent of this script)",
    )
    parser.add_argument(
        "--skill", type=str, default=None,
        help="Restrict to a single skill name (debug)",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Emit JSON instead of human-readable summary",
    )
    args = parser.parse_args()

    known_skills = _load_known_skills(args.root)
    targets: list[Path]
    if args.skill:
        targets = [args.root / args.skill]
    else:
        targets = sorted((args.root).glob("qcloud-*-ops"))

    all_violations: list[str] = []
    scanned: list[dict] = []
    for skill_dir in targets:
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        texts = _collect_rule_texts(skill_dir)
        # Quality checks keep legacy scope (SKILL.md only) to avoid breaking
        # pre-existing reference tables; floor counts across SKILL.md + refs.
        skill_md_text = texts[0] if texts else ""
        rules = parse_error_table(skill_md_text) if skill_md_text else []
        violations = _validate_rules(skill_dir.name, rules, known_skills)
        if skill_md_text:
            violations.extend(_validate_within_table_duplicates(skill_dir.name, skill_md_text))
        aggregated_count = _count_rules(texts)
        violations.extend(_validate_floor(skill_dir.name, aggregated_count))
        scanned.append({
            "skill": skill_dir.name,
            "rule_count": aggregated_count,
            "violations": violations,
        })
        all_violations.extend(violations)

    summary = {
        "skills_scanned": len(scanned),
        "total_rules": sum(s["rule_count"] for s in scanned),
        "violations": all_violations,
        "per_skill": scanned,
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        for s in scanned:
            verdict = "OK " if not s["violations"] else "FAIL"
            print(f"{verdict} {s['skill']:<24} rules={s['rule_count']:>3}")
            for v in s["violations"]:
                print(f"    {v}")
        if not require_nonempty(summary["skills_scanned"], "qcloud-*-ops skill dirs", args.root):
            return 1
        print(f"\n{summary['skills_scanned']} skills, "
              f"{summary['total_rules']} rules, "
              f"{len(all_violations)} violations")

    return 1 if all_violations else 0


if __name__ == "__main__":
    sys.exit(main())