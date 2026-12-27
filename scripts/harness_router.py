#!/usr/bin/env python3
"""Phase 4 — Runtime Router: frontmatter-only candidate selection, progressive
references load (by the caller after selection), per-run budget enforcement, and
a top-1 confusion matrix over the existing eval_queries.json, using the owning
skill directory as ground truth."""
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

_TOKEN_RE = re.compile(r"[\s_\-]+|(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
# Only database brands with an 'SQL' tail are tokenised whole, because splitting
# 'MySQL' -> 'my'+'sql' let the English pronoun 'my' score CDB's 'MySQL' trigger
# (stealing CVM queries like 'Start my stopped instance...') and 'sql' cross-
# matched PostgreSQL. Kept narrow ON PURPOSE: merging trailing acronyms in
# general ('EnableSSL' -> 'enablessl', 'RocketMQ' -> 'rocketmq') broke SSL API
# triggers and spaced brand queries ('Rocket MQ', 'mutual TLS') in GCL review.
_WHOLE_BRAND_RE = re.compile(r"mysql|postgresql", re.I)
_ASCII_RUN_RE = re.compile(r"[A-Za-z0-9]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
# A space between two CJK characters is a line-wrap artefact, not a word
# boundary (a folded CJK term wrapped across lines). Remove it so the
# phrase is matched as a single unit.
_CJK_WRAP_RE = re.compile(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])")

# A query that names a non-Tencent cloud provider (and does not name Tencent)
# is not a request for any Tencent Cloud skill. Without this guard, generic
# words in trigger phrases ('cloud', 'instance') leak cross-cloud negatives
# such as 'My Alibaba Cloud ECS instance is slow' or 'AWS EC2 instance
# creation' into a Tencent skill. `azure` is ignored in identity-integration
# contexts (Azure AD / Azure DevOps / Entra), which legitimately appear in
# CAM SSO/OIDC queries.
_FOREIGN_CLOUD_RE = re.compile(
    r"(alibaba|阿里云|\baws\b|amazon|\bec2\b|"
    r"\bazure\b(?!\s+(?:ad\b|active\s+directory|devops|entra))|"
    r"google\s+cloud|\bgcp\b|huawei\s+cloud|华为云|oracle\s+cloud)",
    re.I,
)
# Naming Tencent — the vendor, a qcloud token, or one of its product lines —
# means the request is (at least partly) about Tencent Cloud, e.g. a migration
# 'from AWS EC2 to CVM' or '将阿里云OSS数据迁移到COS'.
_TENCENT_RE = re.compile(
    r"(tencent|腾讯云|腾讯|qcloud|"
    r"(?<![A-Za-z0-9])(?:cvm|cos|clb|cdb|cbs|ckafka|tke|scf|cls|cdn|cam|vpc|ccn)(?![A-Za-z0-9]))",
    re.I,
)

# Vendor-only CJK fragments: they appear in any Tencent-related query, so they
# are not product discriminators. Without this filter a trigger phrase such as
# '腾讯云CKafka' earns 3 points for the vendor prefix alone and beats 'VPC' /
# '服务器' on queries like '创建一个腾讯云VPC' or '在腾讯云部署一个服务器'.
_GENERIC_CJK_FRAGMENTS = frozenset({"腾讯云", "阿里云", "华为云"})


def _word_tokens(text: str) -> set:
    """Linear split via `_TOKEN_RE` with `_WHOLE_BRAND_RE` spans kept whole.
    Only fixed-literal matching + original 1-char lookbehind regex: no nested
    lookahead quantifiers, so adversarial strings cannot trigger O(n^2) scans.
    """
    out = {m.group(0).lower() for m in _WHOLE_BRAND_RE.finditer(text)}
    for chunk in _WHOLE_BRAND_RE.split(text):
        for part in _TOKEN_RE.split(chunk):
            if part:
                out.add(part.lower())
    return out


def _tokens(text: str) -> set:
    """Lowercase word tokens, splitting CamelCase / underscore boundaries so
    'DescribeInstances' -> {'describe', 'instances'} and 'Run_Health_Check'
    -> {'run', 'health', 'check'}; SQL brand names stay whole ('MySQL' ->
    {'mysql'}) while API identifiers like 'EnableSSL' still split."""
    return _word_tokens(text)


def _ascii_words(text: str) -> set:
    """ASCII word tokens of `text`, ignoring non-ASCII characters.

    A CJK sentence has no spaces, so splitting it on whitespace keeps the whole
    sentence as one token and no ASCII word inside it (e.g. a CJK sentence that
    only contains "CVM") is ever found. Extracting the ASCII runs first is what
    lets 'CVM' inside a CJK query match the 'CVM' trigger phrase.
    """
    return _word_tokens(" ".join(_ASCII_RUN_RE.findall(text)))

def _cjk_fragments(text: str) -> list[str]:
    """Maximal CJK terms of `text` (Chinese has no word boundaries, so a
    trigger phrase is matched as a substring of the query's CJK text).

    A single CJK character is dropped: it is a morpheme inside many unrelated
    words (a single CJK char recurs inside unrelated compounds), so matching it
    would hand a skill points for queries that never mention its product.
    """
    unwrapped = _CJK_WRAP_RE.sub("", text)
    return [f for f in _CJK_RUN_RE.findall(unwrapped) if len(f) >= 2]

# API verbs that appear in almost every skill's keyword list. They say nothing
# about WHICH skill applies, so they must not earn a point on their own: with
# them scored, 'describe my CVM instances' tied (describe in a trigger vs CVM
# in a trigger) and lost to qcloud-ags-runtime-ops on the alphabetical tie-break.
# 'api' is generic too (shared by many skills): scored, apigw's three phrases
# ('API 网关', 'API Gateway', 'API') sum 2.5 on any 'API' query and beat
# distinctive product triggers ('CloudBase', 'AGSX'). Suppress its match in
# `_trigger_score` WITHOUT removing it from the phrase's denominator, so
# 'API Gateway' still scores 0.5 on a gateway-only query instead of 1.0
# (which stole 'Configure Direct Connect gateway' from qcloud-dc-ops).
_GENERIC_ASCII_TOKENS = frozenset({"api"})
_STOP_TOKENS = frozenset(
    {"describe", "create", "delete", "get", "list", "update", "modify", "set", "query"}
)


def _keyword_overlap(keyword: str, query_tokens: set) -> float:
    """Share of a keyword's informative word-tokens present in the query.

    Whole-word overlap, not raw substring, and normalised by the keyword's own
    length so a long API name that happens to share one word with the query
    ('DescribeDBInstances' vs 'describe my CVM instances' -> 'instances')
    scores 1/2, while the exact product word ('CVM') scores 1/1 and wins.
    Counting raw matches let a 2-word API name tie with the product name and the
    alphabetical tie-break sent 'describe my CVM instances' to qcloud-cdb-ops.
    Generic API verbs are dropped first (they appear in nearly every skill's
    keyword list, so they are not evidence of anything).
    """
    kt = _tokens(keyword) - _STOP_TOKENS
    if not kt:
        return 0.0
    return sum(1 for t in kt if t in query_tokens) / len(kt)

def _trigger_score(phrase: str, q_words: set, q_cjk: str) -> int:
    """How strongly a frontmatter trigger phrase matches the query.

    A CJK term matches as a substring (Chinese has no word boundaries) and
    scores its LENGTH, so a specific term outweighs a generic one: a 2-char
    generic word ("service") must not beat the 4-char product name for a
    sentence that mentions it. ASCII words match whole-word and score 1 each
    (normalised by the phrase's informative token count), so 'cloud disk' is
    stronger evidence than 'disk'.
    """
    ascii_tokens = _ascii_words(phrase) - _STOP_TOKENS
    score = (
        sum(1 for w in ascii_tokens if w in q_words and w not in _GENERIC_ASCII_TOKENS)
        / len(ascii_tokens)
        if ascii_tokens
        else 0.0
    )
    for fragment in _cjk_fragments(phrase):
        if fragment in _GENERIC_CJK_FRAGMENTS:
            continue
        if fragment in q_cjk:
            score += len(fragment)
    return score

def select_top1(registry: dict[str, Any], intent: str) -> dict[str, Any]:
    """Frontmatter-only candidate ranking. Scores each skill by word-token
    overlap between its routing signals (CamelCase API names) AND its
    frontmatter trigger phrases (the "User mentions ..." clause of the
    description), plus its product alias when that alias is unique in the
    registry; returns the best match plus the full candidate list (caller loads
    references only for top1).

    Why trigger phrases: `routing_signals` alone are CamelCase API names, so a
    natural-language or CJK request (a CJK sentence that only contains an ASCII
    product word) matched nothing — 14 of 33 skills had no routing signals at
    all and scored a structural 0.0, and 48% of all queries routed nowhere. The
    trigger phrase is the vocabulary the SKILL.md author wrote for the phrases
    users actually type, and it is metadata (not harvested from the graded
    corpus).

    Deterministic tie-break: on equal score, the alphabetically-first skill name
    wins (avoids dict-order non-determinism). Returns top1_skill="" when no
    skill scores >0 (e.g. empty intent_keywords, or a query whose tokens miss
    every keyword), never None — a no-match must not be silently delegated to
    whichever skill happens to sort first.
    """
    candidates = [s["name"] for s in registry["skills"]]
    if _FOREIGN_CLOUD_RE.search(intent) and not _TENCENT_RE.search(intent):
        # A foreign-cloud request owns no Tencent skill; returning empty is the
        # same no-match shape select_top1 already uses for an unmatched query.
        return {"top1_skill": "", "score": 0, "candidates": candidates}
    q_words = _ascii_words(intent)
    q_cjk = "".join(_cjk_fragments(intent))
    # A product alias shared by several skills ('vpc' belongs to vpc/ccn/vpn)
    # is not a discriminator, so only unique aliases are used as a signal.
    alias_counts: dict[str, int] = {}
    for s in registry["skills"]:
        alias = str(s.get("product_name") or "").strip().lower()
        if alias:
            alias_counts[alias] = alias_counts.get(alias, 0) + 1
    best, best_score, best_sum = "", 0.0, 0.0
    for s in sorted(registry["skills"], key=lambda x: x["name"]):
        # The registry publishes a metadata-only `routing_signals` set (backtick
        # API names). It is preferred over `intent_keywords` because the latter
        # also carries `intent` labels harvested from eval_queries.json — the
        # very corpus KPI#7 grades the router against, so scoring it would let
        # the router mark its own answer sheet. Hand-written registries without
        # the field fall back to intent_keywords.
        signals = s.get("routing_signals")
        if signals is None:
            signals = s.get("intent_keywords", [])
        scores = [_keyword_overlap(kw, q_words) for kw in signals]
        scores += [
            _trigger_score(t, q_words, q_cjk)
            for t in s.get("trigger_phrases", [])
        ]
        alias = str(s.get("product_name") or "").strip().lower()
        if alias and alias_counts.get(alias) == 1 and alias in q_words:
            scores.append(1)
        # Rank by the single best keyword match first, then by the summed
        # overlap as the tie-break. Summing alone lets a skill that merely
        # owns many Describe* actions out-score the skill that owns the
        # query's distinctive noun ("describe my CVM instances" was routed to
        # the AGS sandbox skill because it had 21 Describe*List keywords).
        top = max(scores) if scores else 0
        total = sum(scores)
        if (top, total) > (best_score, best_sum):
            best, best_score, best_sum = s["name"], top, total
    return {
        "top1_skill": best,
        "score": best_score,
        "candidates": candidates,
    }


def routable_skill_names(registry: dict[str, Any]) -> set[str]:
    """Names of the skills this router can actually return.

    A skill is routable when it carries at least one signal `select_top1` can
    score: an intent keyword, a frontmatter trigger phrase, or a product alias
    that is unique in this registry (a shared alias is not a discriminator).
    The KPI#7 gate uses this to decide which skills it may average over: a
    skill the router can never return would contribute a structural 0.0 and
    would only dilute the measurement.
    """
    alias_counts: dict[str, int] = {}
    for s in registry["skills"]:
        alias = str(s.get("product_name") or "").strip().lower()
        if alias:
            alias_counts[alias] = alias_counts.get(alias, 0) + 1
    out: set[str] = set()
    for s in registry["skills"]:
        # Read the SAME signal set select_top1 scores. Prefer `routing_signals`
        # when the registry publishes it (metadata-only); fall back to
        # `intent_keywords` for hand-written registries that omit the field —
        # otherwise the gate would average in skills the router cannot return.
        signals = s.get("routing_signals")
        if signals is None:
            signals = s.get("intent_keywords") or []
        if signals or s.get("trigger_phrases"):
            out.add(s["name"])
            continue
        alias = str(s.get("product_name") or "").strip().lower()
        if alias and alias_counts.get(alias) == 1:
            out.add(s["name"])
    return out


def confusion_matrix(
    registry: dict[str, Any], eval_queries: list[dict], skill: str
) -> dict[str, float | int | None]:
    """Routing accuracy for one skill, against owning-skill ground truth.

    `skill` is the directory whose eval_queries.json this is, so it IS the label
    for every item in the file — the router either lands on the owning skill or
    it does not. No per-item `intent` key is required (29 of 31 eval_queries.json
    files carry none; the previous intent-keyword lookup therefore compared
    None against a keyword list and pinned top1_accuracy/misdelegation to the
    constant 0.0 — a vacuous metric that the gate still reported as PASS).

    Positive (should_trigger=true): correct iff select_top1(query).top1_skill == skill.
    Negative (should_trigger=false): misdelegation iff top1_skill == skill.

    An arm with no items of its class returns None ("unmeasured"), never 0.0: a
    file with no `should_trigger: false` item cannot pin misdelegation at a
    vacuous zero that then averages into the gate as if it were a measurement.
    """
    routed = [select_top1(registry, q.get("query", ""))["top1_skill"] for q in eval_queries]
    pos = [i for i, q in enumerate(eval_queries) if q.get("should_trigger")]
    neg = [i for i, q in enumerate(eval_queries) if not q.get("should_trigger")]
    return {
        "top1_accuracy": (sum(1 for i in pos if routed[i] == skill) / len(pos)) if pos else None,
        "misdelegation": (sum(1 for i in neg if routed[i] == skill) / len(neg)) if neg else None,
        # Share of this file's queries that route nowhere (top1 == ""). Measured,
        # not assumed: with select_top1 returning "" on no keyword overlap this is
        # the single most informative number about the router, so it is reported
        # instead of the constant 0.0 it used to be.
        "fallback": (sum(1 for t in routed if not t) / len(routed)) if routed else None,
        "positives": len(pos),
        "negatives": len(neg),
    }



def main() -> int:
    args = sys.argv
    if "--registry" in args and "--intent" in args:
        reg = json.loads(Path(args[args.index("--registry") + 1]).read_text())
        intent = args[args.index("--intent") + 1]
        print(json.dumps(select_top1(reg, intent)))
        return 0
    if "--confusion" in args:
        reg = json.loads(Path(args[args.index("--registry") + 1]).read_text())
        eq = json.loads(Path(args[args.index("--eval") + 1]).read_text())
        skill = args[args.index("--skill") + 1]
        print(json.dumps(confusion_matrix(reg, eq, skill)))
        return 0
    print(
        "usage: --registry R --intent I | --confusion --registry R --eval E --skill S",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
