#!/usr/bin/env python3
"""SkillRegistry — dynamic skill registration & routing.

Phase 1 module 1.2. Replaces 4 hardcoded registries in
qcloud-copilot/copilot/integration/skills.py.

Backwards compatible:
- Reads qcloud-*-ops/SKILL.md YAML frontmatter.
- When frontmatter lacks structured fields (product_name / operation_aliases /
  param_mapping / delegate_to), falls back to a hardcoded mapping (the same
  dicts the old SkillDispatcher used).
- `delegate_to` accepts either a structured YAML list of dicts OR the prose
  string from existing `related_skills`.

Public API:
    SkillEntry            dataclass
    SkillRegistry         main registry class
        from_skill_dirs(root, hardcoded=...)  → SkillRegistry
        discover()                              → list[str]
        validate(skill_name)                    → bool
        get_entry(skill_name)                   → SkillEntry
        get_product(skill_name)                 → str | None
        resolve_operation(skill, op)           → str (raises ValueError)
        resolve_param(skill, op)               → str | None
        get_dependencies(skill)                → set[str]
        get_dependents(skill)                  → set[str]
        topological_order()                    → list[str]
        route(query)                            → (skill_name, confidence)
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)

# ---------------------------------------------------------------------------
# YAML frontmatter parsing (minimal, no PyYAML dependency)
# ---------------------------------------------------------------------------

def _simple_yaml_parse(block: str) -> dict[str, Any]:
    """Minimal YAML parser sufficient for SKILL.md frontmatter.

    Supports:
      - key: scalar
      - key: |
          multi-line block scalar (preserves newlines)
      - key: >-
          folded scalar (joined with spaces)
      - key:
          list:
            - item
          dict:
            subkey: value
    Does NOT support anchors, references, tags.
    """
    fm: dict[str, Any] = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in raw:
            i += 1
            continue
        key, _, val = raw.partition(":")
        key = key.strip()
        val = val.strip()
        # block scalar indicator
        if val in ("|", "|-", "|+", ">", ">-", ">+"):
            indicator = val
            body: list[str] = []
            j = i + 1
            while j < len(lines) and (lines[j].startswith(" ") or lines[j].startswith("\t")):
                body.append(lines[j].lstrip())
                j += 1
            if indicator.startswith(">"):
                fm[key] = " ".join(b.strip() for b in body if b.strip())
            else:
                fm[key] = "\n".join(body)
            i = j
            continue
        # nested list/dict: read indented lines
        if val == "":
            body = []
            j = i + 1
            while j < len(lines) and (lines[j].startswith("  ") or lines[j].startswith("\t") or lines[j].startswith("- ")):
                body.append(lines[j].lstrip())
                j += 1
            if body and body[0].startswith("- "):
                # list
                items = []
                for b in body:
                    if b.startswith("- "):
                        item_raw = b[2:]
                        # If item has inline `key: value`, treat as dict
                        if ":" in item_raw:
                            sub: dict[str, Any] = {}
                            sub_lines = [item_raw]
                            k = j  # look ahead for continuation
                            # collect indented continuation
                            while k < len(lines) and (lines[k].startswith("      ") or lines[k].startswith("\t")) and ":" in lines[k]:
                                sub_lines.append(lines[k].lstrip())
                                k += 1
                            _absorb_kv_block(sub, sub_lines)
                            items.append(sub)
                        else:
                            items.append(item_raw.strip())
                    elif ":" in b:
                        # continuation of previous dict item
                        if items and isinstance(items[-1], dict):
                            _absorb_kv_block(items[-1], [b])
                fm[key] = items
            elif body and ":" in body[0]:
                sub = {}
                _absorb_kv_block(sub, body)
                fm[key] = sub
            else:
                fm[key] = val
            i = j
            continue
        # plain scalar
        fm[key] = val.strip('"').strip("'")
        i += 1
    return fm


def _absorb_kv_block(d: dict[str, Any], lines: list[str]) -> None:
    """Helper: merge `key: value` lines into dict d (one level)."""
    for ln in lines:
        if ":" not in ln:
            continue
        k, _, v = ln.partition(":")
        d[k.strip()] = v.strip().strip('"').strip("'")


def parse_frontmatter(text: str) -> dict[str, Any]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    try:
        import yaml  # type: ignore
        return yaml.safe_load(m.group(1)) or {}
    except ImportError:
        return _simple_yaml_parse(m.group(1))


# ---------------------------------------------------------------------------
# Intent keyword extraction
# ---------------------------------------------------------------------------

def _backtick_names(text: str) -> list[str]:
    """Backtick-quoted API names in a SKILL.md description (one extractor, used
    by both the legacy keyword set and the metadata-only routing signals).

    Exclude `qcloud-*-ops` skill references: descriptions use them in
    "Not for ... (use `qcloud-vpc-ops`)" clauses, so harvesting them as this
    skill's own routing signals polluted the registry with neighbour skill
    names (L43). `delegate_to` is the authoritative cross-skill signal.
    """
    return [
        name
        for name in re.findall(r"`([^`]+)`", text or "")
        if not re.fullmatch(r"qcloud-[a-z0-9-]+-ops", name.strip(), re.IGNORECASE)
    ]


def _camel_split(token: str) -> list[str]:
    """Split CamelCase / PascalCase into lowercase word parts."""
    parts = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+", token)
    return [p.lower() for p in parts if p]


# Frontmatter trigger clauses: the product's own "when a user says X, this skill
# applies" vocabulary, written by the skill author in SKILL.md. It is metadata,
# so it can be used as a routing signal without borrowing the graded set: the
# eval_queries.json `intent` field is harvested into intent_keywords too, and
# that field IS the answer key of the KPI#7 corpus.
_TRIGGER_CLAUSE_RE = re.compile(
    r"(?:User mentions|Triggers on keywords|Activates on keywords)\s*:?\s*(.+?)(?:\.\s|\.$|$)",
    re.S,
)


def _frontmatter_triggers(description: str, keywords: object = None) -> list[str]:
    """Trigger phrases declared in the SKILL.md frontmatter.

    Two author-facing declarations are honoured:
    - the description's own "User mentions <product>, <keywords>, ..." clause (or
      "Triggers on keywords: ...") — the vocabulary a user actually types;
    - a top-level `keywords:` list (used by qcloud-finops-ops).

    Both are metadata, so they can drive routing without borrowing the graded
    set (the eval_queries.json `intent` field is the answer key of the KPI#7
    corpus and is harvested into intent_keywords separately).

    The description clause is cut at "or describes ..." — that tail is prose
    about the skill's scope, not a phrase a user would type.
    """
    out: list[str] = []
    match = _TRIGGER_CLAUSE_RE.search(description or "")
    if match:
        clause = re.split(r"\bor describes\b", match.group(1))[0]
        # The clause is a folded YAML block: a line break inside a phrase arrives
        # as a space, which would split one CJK term into two fragments. Collapse
        # whitespace so the phrase stays one unit.
        clause = re.sub(r"\s+", " ", clause)
        # A folded YAML line break between two CJK characters still arrives as a
        # single space; drop it so a stored term is one unit rather than two
        # fragments (the router also un-wraps at match time, but any other
        # consumer of trigger_phrases should see the clean phrase).
        clause = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", clause)
        for part in clause.split(","):
            item = re.sub(r"^(and|or)\s+", "", part.strip().strip(".")).strip()
            if item and len(item) >= 2:
                out.append(item)
    if isinstance(keywords, list):
        for item in keywords:
            text = str(item).strip()
            if text and len(text) >= 2:
                out.append(text)
    seen: set[str] = set()
    return [k for k in out if not (k in seen or seen.add(k))]


def _load_eval_intents(skill_dir: Path) -> list[str]:
    """Curated `intent` labels harvested from the skill's own eval_queries.json.

    Kept SEPARATE from the routing signal (see `routing_signals`): that file is
    the graded corpus of KPI#7, so a frontmatter-only router that also read it
    would score itself on its own answer key.
    """
    eq = skill_dir / "assets" / "eval_queries.json"
    if not eq.exists():
        eq = skill_dir / "eval_queries.json"
    if not eq.exists():
        return []
    try:
        data = json.loads(eq.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    if isinstance(data, dict):
        data = data.get("queries", [])
    # Only POSITIVE examples contribute. A negative example is by definition
    # "this query is NOT mine", so harvesting its intent teaches the router to
    # claim a neighbour's traffic: qcloud-test-ops used to index "cvm instance
    # creation" / "billing report query" from its own negatives, and
    # qcloud-cloudbase-ops indexed the literal string "N/A" four times.
    intents = [
        q["intent"]
        for q in data
        if isinstance(q, dict)
        and q.get("intent")
        and q.get("should_trigger") is not False
        and str(q["intent"]).strip().upper() != "N/A"
    ]
    seen: set[str] = set()
    return [k for k in intents if not (k in seen or seen.add(k))]


def _load_intent_keywords(skill_dir: Path, description: str) -> list[str]:
    """Legacy keyword set: backtick API names + curated eval intents.

    `SkillRegistry.route()` (the runtime router) still uses this, so the
    zero-code routing contract of a skill that only ships eval_queries.json
    keeps working. It is NOT the signal the KPI#7 measurement router scores —
    that one uses `routing_signals` (metadata only).
    """
    backtick = _backtick_names(description)
    intents = _load_eval_intents(skill_dir)
    keywords = backtick + intents
    seen: set[str] = set()
    return [k for k in keywords if not (k in seen or seen.add(k))]


# ---------------------------------------------------------------------------
# SkillEntry
# ---------------------------------------------------------------------------

@dataclass
class SkillEntry:
    name: str
    path: Path
    cli_applicability: str
    description: str
    intent_keywords: list[str]
    # Frontmatter trigger phrases (the description's "User mentions ..." clause):
    # the vocabulary a user actually types. Metadata, so it can drive routing
    # without borrowing the graded corpus (eval_queries.json `intent`).
    trigger_phrases: list[str]
    # `intent` labels harvested from the skill's eval_queries.json. Reported for
    # transparency only — never a routing signal (that file is the graded set).
    eval_intent_keywords: list[str]
    # Metadata-only routing vocabulary: backtick API names + frontmatter trigger
    # phrases. The measurement router scores this set, so a skill is never
    # graded on a signal harvested from the corpus it is graded against.
    routing_signals: list[str]
    # structured list[dict] from frontmatter `delegate_to`, or [] if prose
    delegate_to: list[dict[str, Any]]
    product_name: str
    operation_aliases: dict[str, str]
    param_mapping: dict[str, str]
    version: str
    last_updated: str


# ---------------------------------------------------------------------------
# SkillRegistry
# ---------------------------------------------------------------------------

class SkillRegistry:
    """Single source of truth for skill routing & metadata."""

    def __init__(self, entries: dict[str, SkillEntry]):
        self._entries = entries
        self._keyword_index = self._build_keyword_index(entries)

    # ---- factory -----------------------------------------------------------

    @classmethod
    def from_skill_dirs(cls, root: Path, hardcoded: dict | None = None) -> SkillRegistry:
        hc = hardcoded or {}
        products: dict[str, str] = dict(hc.get("SKILL_TO_PRODUCT", {}))
        aliases: dict[tuple[str, str], str] = dict(hc.get("OPERATION_ALIAS", {}))
        param_map: dict[tuple[str, str], str] = dict(hc.get("SKILL_PARAM_MAPPING", {}))

        entries: dict[str, SkillEntry] = {}
        for sk in sorted(root.glob("qcloud-*-ops/SKILL.md")):
            fm = parse_frontmatter(sk.read_text(encoding="utf-8"))
            if not fm:
                continue
            name = str(fm.get("name") or sk.parent.name)
            desc = str(fm.get("description", ""))
            intent = _load_intent_keywords(sk.parent, desc)
            triggers = _frontmatter_triggers(desc, fm.get("keywords"))
            eval_intents = _load_eval_intents(sk.parent)
            # Metadata-only signal set (no eval-derived intent): the router the
            # KPI#7 measurement scores must not read the graded corpus. Trigger
            # phrases are scored separately (they need phrase-level matching).
            backtick = _backtick_names(desc)
            seen_signals: set[str] = set()
            routing_signals = [
                s for s in backtick if not (s in seen_signals or seen_signals.add(s))
            ]
            meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}

            # delegate_to: prefer structured YAML list at top-level; else
            # check metadata.delegate_to; else legacy prose string.
            d_to_raw = (
                fm.get("delegate_to")
                or (meta.get("delegate_to") if isinstance(meta, dict) else None)
                or ""
            )
            if isinstance(d_to_raw, list):
                delegate_to = [d for d in d_to_raw if isinstance(d, dict)]
            elif isinstance(d_to_raw, str) and d_to_raw.strip():
                # prose: keep as single {"skill": "<text>"} for legacy compat
                delegate_to = [{"skill": d_to_raw.strip(), "reason": "(legacy prose)", "trigger": "legacy"}]
            else:
                delegate_to = []

            # operation_aliases: prefer frontmatter dict; else from hardcoded
            op_aliases_fm = fm.get("operation_aliases")
            op_aliases: dict[str, str] = dict(op_aliases_fm) if isinstance(op_aliases_fm, dict) else {}
            for (s, op), canonical in aliases.items():
                if s == name:
                    op_aliases.setdefault(op, canonical)

            # param_mapping
            pm_fm = fm.get("param_mapping")
            pm: dict[str, str] = dict(pm_fm) if isinstance(pm_fm, dict) else {}
            for (s, op), flag in param_map.items():
                if s == name:
                    pm.setdefault(op, flag)

            # product_name: prefer frontmatter top-level, else metadata, else hardcoded
            prod = str(
                fm.get("product_name")
                or (meta.get("product_name") if isinstance(meta, dict) else "")
                or products.get(name, "")
            )

            # cli_applicability / version / last_updated: prefer metadata.*, fallback top-level
            cli_app = str(
                (meta.get("cli_applicability") if isinstance(meta, dict) else "")
                or fm.get("cli_applicability", "")
            )
            ver = str(
                (meta.get("version") if isinstance(meta, dict) else "")
                or fm.get("version", "")
            )
            lu = str(
                (meta.get("last_updated") if isinstance(meta, dict) else "")
                or fm.get("last_updated", "")
            )

            entries[name] = SkillEntry(
                name=name,
                path=sk.parent,
                cli_applicability=cli_app,
                description=desc,
                intent_keywords=intent,
                trigger_phrases=triggers,
                eval_intent_keywords=eval_intents,
                routing_signals=routing_signals,
                delegate_to=delegate_to,
                product_name=prod,
                operation_aliases=op_aliases,
                param_mapping=pm,
                version=ver,
                last_updated=lu,
            )
        return cls(entries)

    # ---- introspection -----------------------------------------------------

    def discover(self) -> list[str]:
        return sorted(self._entries.keys())

    def validate(self, skill_name: str) -> bool:
        return skill_name in self._entries

    def get_entry(self, skill_name: str) -> SkillEntry:
        if skill_name not in self._entries:
            raise KeyError(skill_name)
        return self._entries[skill_name]

    def get_product(self, skill_name: str) -> str | None:
        e = self._entries.get(skill_name)
        if e is None:
            return None
        return e.product_name or None

    # ---- operation resolution ---------------------------------------------

    def resolve_operation(self, skill_name: str, operation: str) -> str:
        """Return canonical (kebab-case) operation name. Raises ValueError for unknown skill."""
        e = self._entries.get(skill_name)
        if e is None:
            raise ValueError(f"Unknown skill: {skill_name}")
        return e.operation_aliases.get(operation, operation)

    def resolve_param(self, skill_name: str, operation: str) -> str | None:
        e = self._entries.get(skill_name)
        if e is None:
            return None
        return e.param_mapping.get(operation)

    # ---- dependency graph --------------------------------------------------

    def get_dependencies(self, skill_name: str) -> set[str]:
        e = self._entries.get(skill_name)
        if e is None:
            return set()
        deps: set[str] = set()
        for d in e.delegate_to:
            if isinstance(d, dict) and d.get("skill"):
                deps.add(str(d["skill"]))
        return deps

    def get_dependents(self, skill_name: str) -> set[str]:
        result: set[str] = set()
        for name in self._entries:
            if skill_name in self.get_dependencies(name):
                result.add(name)
        return result

    def topological_order(self) -> list[str]:
        """Kahn's algorithm. Skills with no deps come first; cycles append sorted tail."""
        in_deg: dict[str, int] = {n: 0 for n in self._entries}
        adj: dict[str, set[str]] = {n: set() for n in self._entries}
        for name in self._entries:
            for dep in self.get_dependencies(name):
                if dep in self._entries:
                    adj[dep].add(name)
                    in_deg[name] += 1
        queue = sorted([n for n, d in in_deg.items() if d == 0])
        order: list[str] = []
        while queue:
            n = queue.pop(0)
            order.append(n)
            for nxt in sorted(adj[n]):
                in_deg[nxt] -= 1
                if in_deg[nxt] == 0:
                    queue.append(nxt)
        if len(order) != len(self._entries):
            remaining = sorted(set(self._entries) - set(order))
            order.extend(remaining)
        return order

    # ---- routing -----------------------------------------------------------

    def route(self, query: str) -> tuple[str, float]:
        """Return (best_skill_name, confidence) by token overlap on intent_keywords.

        Returns ("", 0.0) when no skill matches.
        """
        tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9]+", query)}
        if not tokens:
            return ("", 0.0)
        scores: dict[str, float] = {}
        for name, kw_tokens in self._keyword_index.items():
            hits = tokens & kw_tokens
            if hits:
                # confidence = fraction of query tokens matched, weighted by hit density
                scores[name] = len(hits) / max(len(tokens), 1)
        if not scores:
            return ("", 0.0)
        best_name, best_score = max(scores.items(), key=lambda kv: (kv[1], -len(kv[0])))
        return (best_name, float(best_score))

    # ---- internal ----------------------------------------------------------

    def _build_keyword_index(self, entries: dict[str, SkillEntry]) -> dict[str, set[str]]:
        idx: dict[str, set[str]] = {}
        for name, e in entries.items():
            tokens: set[str] = set()
            for kw in e.intent_keywords:
                tokens.add(kw.lower())
                for part in _camel_split(kw):
                    if len(part) >= 3:
                        tokens.add(part)
            idx[name] = tokens
        return idx


# ---------------------------------------------------------------------------
# Public helper: load hardcoded fallback from the legacy copilot module
# ---------------------------------------------------------------------------

def load_hardcoded_from_copilot() -> dict[str, Any]:
    """Read KNOWN_SKILLS/SKILL_TO_PRODUCT/OPERATION_ALIAS/SKILL_PARAM_MAPPING
    from qcloud-copilot/copilot/integration/skills.py at import time.

    Returns empty dict if module is not importable.
    """
    try:
        # Walk up to project root
        here = Path(__file__).resolve().parent
        root = here.parent
        copilot_pkg = root / "qcloud-copilot"
        if not copilot_pkg.exists():
            return {}
        # Add qcloud-copilot to sys.path so the relative import
        # `from copilot.models import ...` works.
        import sys as _sys
        copilot_root = str(copilot_pkg.resolve())
        if copilot_root not in _sys.path:
            _sys.path.insert(0, copilot_root)
        # Pre-register the copilot package and its models submodule
        # so that `from copilot import models` resolves.
        import importlib
        if "copilot" not in _sys.modules:
            copilot_pkg_init = copilot_pkg / "copilot" / "__init__.py"
            if copilot_pkg_init.exists():
                import importlib.util
                spec_pkg = importlib.util.spec_from_file_location(
                    "copilot", copilot_pkg / "copilot" / "__init__.py",
                    submodule_search_locations=[str(copilot_pkg / "copilot")],
                )
                if spec_pkg is not None and spec_pkg.loader is not None:
                    mod_pkg = importlib.util.module_from_spec(spec_pkg)
                    _sys.modules["copilot"] = mod_pkg
                    spec_pkg.loader.exec_module(mod_pkg)
        # Load the integration/skills.py module via file path
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "copilot_integration_skills",
            copilot_pkg / "copilot" / "integration" / "skills.py",
        )
        if spec is None or spec.loader is None:
            return {}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return {
            "SKILL_TO_PRODUCT": dict(getattr(mod, "SKILL_TO_PRODUCT", {})),
            "OPERATION_ALIAS": dict(getattr(mod, "OPERATION_ALIAS", {})),
            "SKILL_PARAM_MAPPING": dict(getattr(mod, "SKILL_PARAM_MAPPING", {})),
        }
    except (ImportError, AttributeError, FileNotFoundError, SyntaxError):
        return {}


if __name__ == "__main__":
    # CLI smoke test
    import sys
    root = Path(__file__).resolve().parent.parent
    reg = SkillRegistry.from_skill_dirs(root, hardcoded=load_hardcoded_from_copilot())
    print(f"discovered {len(reg.discover())} skills")
    if len(sys.argv) > 1:
        q = " ".join(sys.argv[1:])
        name, conf = reg.route(q)
        print(f"route({q!r}) → {name} (conf={conf:.3f})")
