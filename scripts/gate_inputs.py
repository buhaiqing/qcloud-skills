"""Fail-closed guard for gates that scan a directory tree (L32).

Every gate in `assets/shared/validation_commands.yaml` resolves its input from a
root directory. When that root is wrong (or empty), the loop body never runs and
the gate reports success having checked nothing: `0 skills scanned: OK`,
`0/0 skills conform`, `0 file(s) with drift`. That is the same false-green shape
as counting skipped scenarios as passed.

`require_nonempty` turns "scanned nothing" into a failure, so a misconfigured or
redirected root can never be read as a clean run.
"""

from __future__ import annotations

import sys


def require_nonempty(count: int, subject: str, root: object) -> bool:
    """Return True when ``count`` > 0; otherwise print a FAIL and return False.

    Call it immediately before a gate's success path::

        if not require_nonempty(len(skills), "SKILL.md", root):
            return 1
        print(f"OK: {len(skills)} ...")
    """
    if count > 0:
        return True
    print(
        f"FAIL: {subject}: nothing found under {root} "
        f"(0 inputs is not a pass)",
        file=sys.stderr,
    )
    return False
