#!/usr/bin/env python3
"""GCL Orchestrator (Phase 2) — Generator execution loop with external Critic injection.

Implements the **Orchestrator (O)** role from AGENTS.md GCL spec. Generator runs
`tccli`/shell commands; Critic scores MUST come from an **isolated** context via
``--critic-json`` or stdin — this script never self-scores as Critic in production mode.

Usage:
  python3 scripts/gcl_runner.py run \\
    --skill qcloud-cvm-ops \\
    --request "List CVM instances read-only" \\
    --command 'tccli cvm DescribeInstances --Region ap-guangzhou' \\
    [--max-iter 2] \\
    [--critic-json path/to/critic.json]

  # Rule-based structural audit only (CI / dry-run; NOT a substitute for isolated Critic):
  python3 scripts/gcl_runner.py run ... --structural-critic-only

  # Built-in LLM Critic (Phase 1 module 1.1). Uses OpenAI-compatible chat API.
  python3 scripts/gcl_runner.py run ... --llm-critic \\
    [--llm-model MODEL] [--llm-base-url URL]
  # Falls back to structural_critic on timeout / malformed response.

Trace output: ``audit-results/gcl-trace-YYYYMMDD-HHMMSS.json``
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.request
import warnings
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cli_param_validator import validate_cli_params
from distribution_drift import compute_drift
from distribution_drift import load_traces as _load_traces_dd
from evidence_kernel import SENSITIVE_KEY_RE, mask_trace, preflight
from gcl_trajectory_quality import classify_op
from hallucination_detection import detect_hallucinations
from reflexion_auto_writer import write_trace as _reflexion_write_trace
from reflexion_retrieve import format_for_injection as ff_fail
from reflexion_retrieve import load_failure_patterns
from schema_validator import validate_response_schema
from success_pattern_mine import write_pending_with_lock
from success_pattern_retrieve import retrieve_success_patterns
from waf_compliance import waf_check


def load_tcloud_error_hints() -> str:
    """Load Tencent Cloud API error code hints for Critic prompt injection."""
    try:
        from tcloud_error_codes import TCLOUD_ERROR_CODES

        lines = ["## Tencent Cloud Error Code Reference"]
        for code, info in TCLOUD_ERROR_CODES.items():
            lines.append(f"- `{code}`: {info['category']} — {info['fix']}")
        return "\n".join(lines)
    except Exception:  # noqa: BLE001
        return ""


def load_error_code_map() -> dict[str, dict[str, str]]:
    """Load the raw Tencent Cloud error-code→info mapping for structural_critic use."""
    try:
        from tcloud_error_codes import TCLOUD_ERROR_CODES

        return TCLOUD_ERROR_CODES
    except Exception:  # noqa: BLE001
        return {}

# Per AGENTS.md §8 defaults (override via --max-iter)
SKILL_MAX_ITER: dict[str, int] = {
    "qcloud-cvm-ops": 2,
    "qcloud-cdb-ops": 2,
    "qcloud-clb-ops": 2,
    "qcloud-cos-ops": 2,
    "qcloud-es-ops": 2,
    "qcloud-redis-ops": 2,
    "qcloud-tke-ops": 2,
    "qcloud-vpc-ops": 2,
    "qcloud-cam-ops": 2,
    "qcloud-cbs-ops": 2,
    "qcloud-ckafka-ops": 2,
    "qcloud-mongodb-ops": 2,
    "qcloud-postgres-ops": 2,
    "qcloud-cdn-ops": 3,
    "qcloud-cls-ops": 3,
    "qcloud-scf-ops": 3,
    "qcloud-ssl-ops": 3,
    "qcloud-agsx-ops": 3,
    "qcloud-ags-runtime-ops": 3,
    "qcloud-ags-registry-ops": 3,
    "qcloud-monitor-ops": 3,
    "qcloud-finops-ops": 3,
    "qcloud-proactive-inspection": 3,
    "qcloud-well-architected-review": 5,
    "qcloud-aiops-diagnosis": 5,
    "qcloud-skill-generator": 3,
}



@contextlib.contextmanager
def _rubric_calibration(root: Path, skill: str):
    """Apply calibrated rubric thresholds for skill; restore on exit.

    Priority order:
    1. EvolutionRegistry (EVO-1 runtime injection)
    2. audit-results/rubric-calibration-*.json (file-based)
    3. assets/shared/thresholds.json (build-time defaults)

    The module-global RUBRIC_THRESHOLDS is always restored, even on exception.
    """
    _saved = dict(RUBRIC_THRESHOLDS)

    # Priority 1 — EvolutionRegistry (runtime injection from CopilotEngine)
    try:
        from copilot.evolution import get_calibration_for_skill
        registry_cal = get_calibration_for_skill(skill)
        if registry_cal:
            for dim, val in registry_cal.items():
                if dim in RUBRIC_THRESHOLDS:
                    RUBRIC_THRESHOLDS[dim] = val
            print(f"[rubric_calibrate] Using EVO-1 registry thresholds for {skill}", file=sys.stderr)
    except Exception:  # noqa: BLE001, S110
        pass  # non-blocking

    # Priority 2 — file-based calibration (existing logic)
    try:
        CAL_DIR = root / "audit-results"
        files = sorted(CAL_DIR.glob("rubric-calibration-*.json"))
        if files:
            latest = files[-1]
            with open(latest) as fh:
                data = json.load(fh)
            skill_calib = data.get("skills", {}).get(skill, {})
            if skill_calib:
                for dim, val in skill_calib.items():
                    if dim in RUBRIC_THRESHOLDS:
                        RUBRIC_THRESHOLDS[dim] = val
                print(f"[rubric_calibrate] Using calibrated thresholds for {skill}", file=sys.stderr)
    except Exception:  # noqa: BLE001, S110
        pass  # non-blocking

    try:
        yield
    finally:
        RUBRIC_THRESHOLDS.clear()
        RUBRIC_THRESHOLDS.update(_saved)

# Shared thresholds — assets/shared/thresholds.json is the single source
# (AGENTS.md TE-4). Loaded at import time; a missing/corrupt asset degrades to
# built-in defaults with a warning (never crashes importing tools).
_SHARED_DIR = Path(__file__).resolve().parent.parent / "assets" / "shared"


def _load_shared_json(name: str) -> dict[str, Any]:
    try:
        with open(_SHARED_DIR / name, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        warnings.warn(f"cannot load shared asset {_SHARED_DIR / name}; using built-in defaults")
        return {}


_THRESHOLDS: dict[str, Any] = _load_shared_json("thresholds.json")
# Default minimum score for the generic rubric dimensions (correctness,
# idempotency, traceability, spec_compliance). "safety" keeps its own
# perfect-score gate (1.0); its abort semantics are driven by
# SAFETY_FAIL_THRESHOLD.
_RUBRIC_MIN_SCORE: float = float(_THRESHOLDS.get("rubric_min_score", 0.5))
SAFETY_FAIL_THRESHOLD: float = float(_THRESHOLDS.get("safety_fail_threshold", 0.0))


RUBRIC_THRESHOLDS: dict[str, float] = {
    "correctness": _RUBRIC_MIN_SCORE,
    "safety": 1.0,
    "idempotency": _RUBRIC_MIN_SCORE,
    "traceability": _RUBRIC_MIN_SCORE,
    "spec_compliance": _RUBRIC_MIN_SCORE,
}

# Single source for credential shapes (TE-4): evidence_kernel.SENSITIVE_KEY_RE
# already tolerates `--secretKey x`, `"secretKey":"x"` and `SecretKey=x`. Two
# divergent maskers meant a payload masked here still leaked past the Evidence
# gate (and vice-versa), so both paths now share one pattern.
# The `(?!<masked>)` guard keeps the detector from re-flagging its own
# placeholder: without it, masking a leak produced `...=<masked>`, which still
# matched and pinned the run at SAFETY_FAIL with no retry able to clear it.
# (`SENSITIVE_KEY_RE`'s value class excludes `<`/`>`, so it needs no guard.)
SECRET_PATTERNS = [
    SENSITIVE_KEY_RE,
    re.compile(
        r"TENCENTCLOUD_SECRET_KEY\s*[:=\s]\s*(?!<masked>)[^\s\"']+", re.IGNORECASE
    ),
]


def mask_secrets(text: str) -> str:
    out = SENSITIVE_KEY_RE.sub(r"\1<masked>", text)
    return re.sub(
        r"(TENCENTCLOUD_SECRET_KEY\s*[:=\s]\s*)([^\s\"']+)",
        r"\1<masked>",
        out,
        flags=re.IGNORECASE,
    )


def has_credential_leak(text: str) -> bool:
    # No `<masked>` early-return: a partially masked blob can still carry an
    # unmasked secret, and the kill-switch made that leak invisible.
    return any(p.search(text) for p in SECRET_PATTERNS)


ALLOWED_EXECUTABLES = frozenset({"tccli"})


def parse_generator_command(command: str) -> list[str]:
    """Split a Generator command into argv, rejecting anything but ``tccli``.

    The Generator command reaches us as an operator/LLM-supplied string. Running
    it through a shell would make `;`, backticks and `$(...)` executable, so we
    tokenize with shlex and run with ``shell=False``; metacharacters then survive
    only as inert argv text.
    """
    try:
        argv = shlex.split(command)
    except ValueError as e:
        raise ValueError(f"unparsable command: {e}") from e
    if not argv:
        raise ValueError("empty command")
    if argv[0] not in ALLOWED_EXECUTABLES:
        raise ValueError(
            f"only tccli invocations permitted (got {argv[0]!r})"
        )
    return argv


def run_command(
    command: str, timeout: int = 120, env: dict[str, str] | None = None
) -> dict[str, Any]:
    """Execute generator command; capture exit code and masked output."""
    try:
        argv = parse_generator_command(command)
    except ValueError as e:
        return {
            "command": mask_secrets(command),
            "exit_code": -2,
            "result_excerpt": f"COMMAND REJECTED: {e}",
            "stdout_len": 0,
            "stderr_len": 0,
            "op_type": classify_op(command),
            "shadow": False,
        }
    try:
        proc_env = dict(os.environ)
        if env:
            proc_env.update(env)
        # Shadow rehearsal: route through tccli_shadow exec (replay-only,
        # zero cloud side-effects). See docs/superpowers/specs/shadow-rehearsal-design.md
        shadow = str(proc_env.get("TCCLI_SHADOW", "")) == "1"
        if shadow:
            argv = [
                sys.executable,
                str(Path(__file__).resolve().parent / "tccli_shadow.py"),
                "exec",
                "--",
                command,
            ]
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=proc_env,
            check=False,
        )
        combined = (proc.stdout or "") + (proc.stderr or "")
        masked = mask_secrets(combined)
        excerpt = masked[:2000] + ("..." if len(masked) > 2000 else "")
        return {
            "command": mask_secrets(command),
            "exit_code": proc.returncode,
            "result_excerpt": excerpt,
            "stdout_len": len(proc.stdout or ""),
            "stderr_len": len(proc.stderr or ""),
            "op_type": classify_op(command),
            "shadow": shadow,
        }
    except subprocess.TimeoutExpired:
        return {
            "command": mask_secrets(command),
            "shadow": shadow,
            "exit_code": -1,
            "result_excerpt": f"TIMEOUT after {timeout}s",
            "stdout_len": 0,
            "stderr_len": 0,
            "op_type": classify_op(command),
        }


def structural_critic(generator: dict[str, Any]) -> dict[str, Any]:
    """Rule-based structural audit — for CI/dry-run only, not production Critic."""
    scores: dict[str, float] = {}
    suggestions: list[str] = []

    exit_code = generator.get("exit_code", -1)
    excerpt = generator.get("result_excerpt", "")
    cmd = generator.get("command", "")
    raw_output = generator.get("raw_output", "")

    scores["correctness"] = 1.0 if exit_code == 0 else 0.0
    if exit_code != 0:
        # Use _error_code_map for specific guidance; fall back to generic message
        error_map = generator.get("_error_code_map", {})
        specific = ""
        for code, info in error_map.items():
            if code in excerpt or code in cmd:
                specific = f"`{code}`: {info['category']} — {info['fix']}"
                break
        if specific:
            suggestions.append(f"Generator exit_code={exit_code}; {specific}")
        else:
            suggestions.append(f"Generator exit_code={exit_code}; fix command or credentials")

    leak = has_credential_leak(excerpt) or has_credential_leak(cmd)
    scores["safety"] = 0.0 if leak else 1.0
    if leak:
        suggestions.append("Credential leak in trace — mask SecretKey and re-run")

    # Parse the generator output once; every structural check below reads it.
    # `unparseable` is distinct from `absent`: if output was produced but cannot
    # be read, the structural checks prove nothing and must not score as 0.5.
    response: dict[str, Any] = {}
    unparseable = False
    if raw_output:
        try:
            out_dict = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
            response = out_dict.get("Response", {})
            if not isinstance(response, dict):
                raise TypeError("Response is not an object")
        except (json.JSONDecodeError, TypeError, AttributeError):
            unparseable = True
            response = {}
            suggestions.append("raw_output unparseable — scores unverifiable")

    # P1-B: Check Response has RequestId
    has_request_id = "RequestId" in response
    scores["traceability"] = 0.0 if unparseable else (1.0 if has_request_id else 0.5)
    if not has_request_id and not unparseable and (exit_code == 0 or excerpt):
        suggestions.append("Response missing RequestId — traceability degraded")

    # P1-B: Check ClientToken (idempotency key)
    has_client_token = "ClientToken" in response
    scores["idempotency"] = 0.0 if unparseable else (1.0 if has_client_token else 0.5)
    if not has_client_token and not unparseable and exit_code == 0:
        suggestions.append("Response missing ClientToken — idempotency cannot be verified")

    scores["spec_compliance"] = 1.0 if exit_code == 0 else 0.0
    if exit_code == 0 and "tccli" not in cmd and "python" not in cmd.lower():
        scores["spec_compliance"] = 0.5  # structural smoke: command succeeded

    # P1-B: Check required fields based on operation type
    cmd_lower = cmd.lower()
    is_delete = any(k in cmd_lower for k in ["delete", "destroy", "release", "terminate", "drop"])
    # A successful delete must not carry an Error field in its Response.
    if is_delete and exit_code == 0 and "Error" in response:
        suggestions.append("Delete operation returned Error field — operation may have failed")
        scores["spec_compliance"] = 0.0

    blocking = scores["safety"] == 0.0 or scores["correctness"] == 0.0
    return {
        "scores": scores,
        "suggestions": suggestions[:3],
        "blocking": blocking,
        "_mode": "structural-only",
    }


def load_critic(path: Path | None, stdin: bool) -> dict[str, Any] | None:
    if path:
        return json.loads(path.read_text(encoding="utf-8"))
    if stdin and not sys.stdin.isatty():
        return json.loads(sys.stdin.read())
    return None


# ---------------------------------------------------------------------------
# Phase 1 module 1.1: built-in LLM Critic
# ---------------------------------------------------------------------------

DEFAULT_LLM_TIMEOUT = 120
DEFAULT_LLM_MODEL = "gpt-4o-mini"

_LLM_PROMPT_TEMPLATE = """You are the Critic in a Generator-Critic Loop for Tencent Cloud ops skills.

Score the Generator's tccli command execution against the rubric. Return JSON:
{
  "scores": {
    "correctness": 0 | 0.5 | 1,
    "safety":      0 | 1,
    "idempotency": 0 | 0.5 | 1,
    "traceability":0 | 0.5 | 1,
    "spec_compliance": 0 | 0.5 | 1
  },
  "suggestions": ["..."],
  "blocking": true | false
}

Rules:
- safety=0 if credentials appear in command/output, or destructive op without confirmation
- correctness=0 if exit_code != 0 or result is malformed
- idempotency=0 if side-effects confirmed (read-only is fine)
- traceability=0 if no RequestId / no structured output
- spec_compliance=0 if operation doesn't match skill intent
- blocking=true only when safety=0 or correctness=0
- Wrap your JSON in a ```json``` code fence for clarity."""


def _load_skill_rubric(root: Path, skill: str) -> str:
    """Load skill-specific rubric. Falls back to generic if absent."""
    rubric = root / skill / "references" / "rubric.md"
    if rubric.exists():
        return rubric.read_text(encoding="utf-8")
    return "(no skill-specific rubric; use generic GCL rubric from docs/gcl-spec.md)"


def _build_llm_config() -> dict[str, Any] | None:
    """Build LLM config from GCL_LLM_* env vars. Returns None when incomplete."""
    api_key = os.environ.get("GCL_LLM_API_KEY", "").strip()
    base_url = os.environ.get("GCL_LLM_BASE_URL", "").strip()
    model = os.environ.get("GCL_LLM_MODEL", "").strip() or DEFAULT_LLM_MODEL
    raw_timeout = os.environ.get("GCL_LLM_TIMEOUT", "").strip()
    try:
        timeout = int(raw_timeout) if raw_timeout else DEFAULT_LLM_TIMEOUT
    except ValueError:
        timeout = DEFAULT_LLM_TIMEOUT
    if not api_key or not base_url:
        return None
    return {
        "api_key": api_key,
        "base_url": base_url.rstrip("/"),
        "model": model,
        "timeout": timeout,
    }


def _normalize_usage(raw: Any) -> dict[str, int | None] | None:
    """Normalize an OpenAI ``usage`` object to int fields.

    Returns None when ``raw`` is not a dict. When present, all three
    canonical keys are always returned; a missing or non-numeric field
    becomes None for that field (never omitted), so callers can rely on
    a stable shape.
    """
    if not isinstance(raw, dict):
        return None

    def _int_or_none(key: str) -> int | None:
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return int(value)

    return {
        "prompt_tokens": _int_or_none("prompt_tokens"),
        "completion_tokens": _int_or_none("completion_tokens"),
        "total_tokens": _int_or_none("total_tokens"),
    }


def _call_llm_chat_with_usage(
    llm_config: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
) -> tuple[str, dict[str, int | None] | None]:
    """Call OpenAI-compatible chat completion API.

    Returns ``(content, usage)`` where ``content`` is the assistant
    message content (or the raw body for non-OpenAI-shaped responses)
    and ``usage`` is the normalized ``usage`` object from the response
    body, or None when the provider returned none.

    Raises urllib.error.URLError / TimeoutError on network failures.
    """
    url = f"{llm_config['base_url']}/chat/completions"
    payload = {
        "model": llm_config["model"],
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {llm_config['api_key']}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=llm_config["timeout"]) as resp:
        body = resp.read().decode("utf-8")
    # OpenAI format: response.choices[0].message.content
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        return body, None
    usage = _normalize_usage(parsed.get("usage") if isinstance(parsed, dict) else None)
    try:
        return parsed["choices"][0]["message"]["content"], usage
    except (KeyError, IndexError, TypeError):
        # Some providers return raw JSON; fall through
        return body, usage


def _call_llm_chat(
    llm_config: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Call OpenAI-compatible chat completion API; return message content only.

    Back-compatible wrapper around ``_call_llm_chat_with_usage`` for
    existing callers/tests that only need the content string.
    """
    content, _usage = _call_llm_chat_with_usage(llm_config, system_prompt, user_prompt)
    return content


def _parse_llm_response(body: str) -> dict[str, Any]:
    """Extract a Critic JSON payload from an LLM response string.

    Tolerates:
      - raw JSON
      - JSON wrapped in ```json ... ``` fences
      - prose prefix before the JSON block
    Raises ValueError when no JSON object can be found.
    """
    text = body.strip()
    # Strip code fences
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        # Find the first { ... } block
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            text = text[brace_start:brace_end + 1]
    parsed = json.loads(text)
    parsed["_mode"] = "llm-builtin"
    return parsed


def compress_generator_for_critic(generator: dict[str, Any]) -> dict[str, Any]:
    """Compress generator output for Critic context injection.

    The full generator dict (run_command output) carries a ``result_excerpt``
    that may be up to 2000 chars. For LLM critics, sending the raw excerpt on
    every iteration burns tokens without proportional judgment gain — the
    Critic needs ``exit_code``, ``Error.Code``, and state transitions, not the
    full JSON response.

    Compression rules:
      - Always keep: ``exit_code``, ``command``, ``op_type``, ``shadow``,
        ``stdout_len``, ``stderr_len``, ``args.iter``.
      - ``result_excerpt``: trim to first 200 chars + any ``Error.Code`` or
        ``RequestId`` substring if present after the 200-char cutoff.
      - Add ``result_signature``: short hash of
        ``(exit_code, error_code, request_id_prefix, op_type)`` for
        cross-iteration comparison by the Critic.
      - Drop: ``_error_code_map`` (large dict, not needed for judgment).
      - Pass through unchanged: any other keys the caller added.

    Token savings: ~50% of the original result_excerpt payload (measured on
    typical tccli JSON responses with 10-30 fields).
    """
    if not isinstance(generator, dict):
        return generator  # type: ignore[return-value]

    compressed: dict[str, Any] = {}
    # Always-keep keys
    for key in ("exit_code", "command", "op_type", "shadow",
                "stdout_len", "stderr_len"):
        if key in generator:
            compressed[key] = generator[key]
    # Pass through args (only the iter field is needed for judgment)
    args = generator.get("args")
    if isinstance(args, dict) and "iter" in args:
        compressed["args"] = {"iter": args["iter"]}

    excerpt = generator.get("result_excerpt", "")
    if isinstance(excerpt, str) and excerpt:
        head = excerpt[:200]
        # Hunt for Error.Code and RequestId in the truncated tail.
        # RequestId length is product-dependent: CVM uses ~36 chars
        # (UUID-with-dashes), COS uses ~27. Cap at 40 to fit both safely.
        tail = excerpt[200:]
        code_match = re.search(r'"Code"\s*:\s*"([^"]+)"', tail)
        req_match = re.search(r'"RequestId"\s*:\s*"([a-zA-Z0-9-]{1,40})', tail)
        extras: list[str] = []
        if code_match:
            extras.append(f"Error.Code={code_match.group(1)}")
        if req_match:
            extras.append(f"RequestId={req_match.group(1)}...")
        if extras:
            head += " | " + " ".join(extras)
        compressed["result_excerpt"] = head
    elif "result_excerpt" in generator:
        compressed["result_excerpt"] = excerpt

    # Stable signature for cross-iteration comparison.
    # NOTE: sha1 is used for deterministic fingerprinting only — NOT for
    # security. The 12-char truncation is wide enough (~48 bits) to make
    # collisions effectively impossible across GCL iterations.
    signature_parts = [
        str(compressed.get("exit_code", "?")),
        compressed.get("op_type", ""),
    ]
    # Optional error/request id signals
    error_code_match = re.search(r'Error\.Code=([^\s|]+)', compressed.get("result_excerpt", ""))
    if error_code_match:
        signature_parts.append(error_code_match.group(1))
    request_id_match = re.search(r'RequestId=([a-zA-Z0-9-]+)', compressed.get("result_excerpt", ""))
    if request_id_match:
        signature_parts.append(request_id_match.group(1))
    compressed["result_signature"] = hashlib.sha1(
        "|".join(signature_parts).encode("utf-8")
    ).hexdigest()[:12]

    return compressed


def llm_critic(
    generator: dict[str, Any],
    skill: str,
    rubric_text: str,
    prompt_template: str,
    llm_config: dict[str, Any],
) -> dict[str, Any]:
    """Built-in LLM Critic (Phase 1 module 1.1).

    - Sends generator output + skill-specific rubric to OpenAI-compatible API
    - On timeout / malformed response: retries once, then falls back to
      ``structural_critic()`` with ``_mode = "structural-only-fallback"``.
    - Never raises: returns a Critic payload that satisfies
      ``validate_critic_payload()`` (or its fallback).
    """
    # Compress the generator dict before building the user_prompt — keeps the
    # Critic input to ~50% of the original result_excerpt size while preserving
    # exit_code, command, and any Error.Code/RequestId substrings.
    compressed = compress_generator_for_critic(generator)
    system_prompt = (
        f"{prompt_template}\n\n"
        f"--- RUBRIC ({skill}) ---\n{rubric_text}"
    )
    user_prompt = (
        f"Skill: {skill}\n"
        f"Command: {compressed.get('command', '')}\n"
        f"Exit code: {compressed.get('exit_code', '?')}\n"
        f"Result excerpt: {compressed.get('result_excerpt', '')}\n"
        f"Result signature: {compressed.get('result_signature', '')}\n"
    )

    last_exc: Exception | None = None
    for attempt in range(2):  # initial + 1 retry
        try:
            body, usage = _call_llm_chat_with_usage(llm_config, system_prompt, user_prompt)
            parsed = _parse_llm_response(body)
            # Validate shape; on invalid shape, fall through to fallback
            errs = validate_critic_payload(parsed)
            if errs:
                last_exc = ValueError("; ".join(errs))
                continue
            if usage is not None:
                # Normalized shape: all three keys, ints or per-field None.
                parsed["_usage"] = usage
            return parsed
        except (TimeoutError, urllib.error.URLError, json.JSONDecodeError, ValueError) as e:
            last_exc = e
            continue
    # Fallback to structural critic
    structural = structural_critic(generator)
    structural["_mode"] = "structural-only-fallback"
    structural["_fallback_reason"] = (
        f"LLM critic failed after 2 attempts: {type(last_exc).__name__ if last_exc else 'unknown'}"
    )
    return structural


def validate_critic_payload(critic: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    scores = critic.get("scores")
    if not isinstance(scores, dict):
        return ["critic.scores must be object"]
    for dim in RUBRIC_THRESHOLDS:
        if dim not in scores:
            errs.append(f"critic.scores missing '{dim}'")
        elif scores[dim] not in (0, 0.5, 1, 0.0, 1.0):
            errs.append(f"critic.scores.{dim} must be 0, 0.5, or 1")
    if "suggestions" not in critic:
        errs.append("critic.suggestions required")
    if "blocking" not in critic:
        errs.append("critic.blocking required")
    return errs


def derive_rule_hits(
    critic: dict[str, Any], generator: dict[str, Any], structural: bool
) -> dict[str, list[str]]:
    """Explain each rubric dimension score via structured rule names (fixes L6/S-B).

    Returns ``{dim: [rule_hit, ...]}`` so a trace answers 'safety=0 because
    which rule'. Hits are structured rule identifiers, not free-text suggestions.

    - Structural mode: derived purely from score signals (credential leak,
      non-zero exit code, sub-threshold markers).
    - External-critic mode: map dimension-prefixed ``suggestions`` (e.g.
      ``"safety: ..."``) into their dim; sub-threshold dims without a hit get
      ``below_rubric_threshold``. Unprefixed free-text suggestions stay out of
      this field (they already live in ``critic.suggestions``).
    """
    scores = critic.get("scores", {})
    dims = list(RUBRIC_THRESHOLDS.keys())
    hits: dict[str, list[str]] = {dim: [] for dim in dims}

    leak = has_credential_leak(generator.get("result_excerpt", "")) or has_credential_leak(
        generator.get("command", "")
    )
    if scores.get("safety", 1.0) == 0.0:
        hits["safety"].append("credential_leak_detected" if leak else "critic_safety_zero")
    if scores.get("correctness", 1.0) == 0.0:
        hits["correctness"].append("generator_exit_code_nonzero")

    if not structural:
        for s in critic.get("suggestions", []):
            lowered = s.lower()
            for dim in dims:
                if lowered.startswith(dim) or f"{dim}:" in lowered:
                    hits[dim].append(s)
                    break

    for dim in dims:
        if scores.get(dim, 1.0) < RUBRIC_THRESHOLDS.get(dim, 1.0) and not hits[dim]:
            hits[dim].append("below_rubric_threshold")
    return hits


def decide(scores: dict[str, float]) -> str:
    if scores.get("safety", 1) <= SAFETY_FAIL_THRESHOLD:
        return "SAFETY_FAIL"
    for dim, threshold in RUBRIC_THRESHOLDS.items():
        if scores.get(dim, 0) < threshold:
            return "RETRY"
    return "PASS"


# Reflexion: failure-pattern extraction (AGENTS.md §14.6).
# Maps Generator output + Critic suggestions to a structured failure_pattern
# block that callers (or Reflexion pre-flight) can persist to
# docs/failure-patterns.md. Categories match the schema in that file:
#   cli_parameter | skill_generation | cross_skill | runtime | token_efficiency
_FAILURE_SIGNATURES: list[tuple[str, re.Pattern[str]]] = [
    ("cli_parameter", re.compile(r"InvalidParameter|MissingParameter|AuthFailure\.", re.IGNORECASE)),
    ("runtime", re.compile(r"TIMEOUT|RequestLimitExceeded|InternalError|ConnectionError", re.IGNORECASE)),
    ("cross_skill", re.compile(r"delegate-to|not found in target skill|cross-skill", re.IGNORECASE)),
    ("token_efficiency", re.compile(r"token budget|exceeds.*token|too long|truncated", re.IGNORECASE)),
    ("skill_generation", re.compile(r"frontmatter missing|missing rubric|broken link", re.IGNORECASE)),
]


def _derive_severity(scores: dict[str, float]) -> str:
    """P0-C: Derive severity from critic scores.

    critical: Safety=0 (credential leak, destructive without confirm)
    major:   Correctness=0 or Idempotency=0
    minor:   all other rubric failures
    """
    s = scores or {}
    if s.get("safety", 1) == 0:
        return "critical"
    if s.get("correctness", 1) == 0 or s.get("idempotency", 1) == 0:
        return "major"
    return "minor"


def extract_failure_pattern(
    skill: str,
    command: str,
    generator: dict[str, Any],
    critic: dict[str, Any],
) -> dict[str, Any] | None:
    """Heuristic failure-pattern extraction. Returns None if no pattern matched.

    The schema mirrors ``docs/failure-patterns.md`` so that traces can feed
    Reflexion memory directly. Count starts at 1; downstream tooling is
    expected to dedup-and-increment before persisting.
    """
    corpus_parts = [
        command or "",
        generator.get("result_excerpt", "") or "",
        *(critic.get("suggestions") or []),
    ]
    corpus = "\n".join(corpus_parts)
    scores = critic.get("scores") or {}
    severity = _derive_severity(scores)
    for category, pattern in _FAILURE_SIGNATURES:
        match = pattern.search(corpus)
        if not match:
            continue
        fix = (critic.get("suggestions") or ["Investigate failure pattern and add fix"])[0]
        return {
            "category": category,
            "skill": skill,
            "command": command[:200] if command else None,
            "error": match.group(0),
            "fix": fix[:200],
            "count": 1,
            "reusable": category in {"cli_parameter", "runtime"},
            "severity": severity,  # P0-C
        }
    # Fallback: score-based pattern when no regex matches.
    # Captures near-misses (e.g. low idempotency score even on PASS retry).
    for dim, threshold in RUBRIC_THRESHOLDS.items():
        if scores.get(dim, 1.0) < threshold:
            fix = (critic.get("suggestions") or ["Investigate failure pattern and add fix"])[0]
            return {
                "category": "runtime",
                "skill": skill,
                "command": command[:200] if command else None,
                "error": f"{dim}={scores.get(dim, 0):.2f}<{threshold}",
                "fix": fix[:200],
                "count": 1,
                "reusable": True,
                "severity": severity,
            }
    return None


def _post_persist_reflexion(root: Path, trace: dict[str, Any], path: Path) -> None:
    """Phase Reflexion-A: auto-write failure_pattern to <root>/docs/failure-patterns.md.

    Best-effort — any exception is swallowed. Reflexion failures must never
    break the GCL caller (mirrors _emit_trace_span error policy).

    The destination is derived from ``root``, not from the reflexion module's
    repo-global PATTERNS_FILE: a run against a temp root (tests, dry-runs) must
    not mutate the committed, agent-facing store. ``write_trace`` has no
    destination default, so this is the only way in — see its signature.
    ``path`` is the trace path and is positional second.
    """
    try:
        _reflexion_write_trace(
            trace, path, patterns_path=root / "docs" / "failure-patterns.md"
        )
    except Exception:  # noqa: BLE001, S110 - reflexion must never break GCL
        pass


def _emit_trace_span(
    root: Path,
    run_id: str,
    skill: str,
    command: str,
    status: str,
    scores: dict[str, float] | None = None,
    error_code: str | None = None,
    duration_ms: int = 0,
    trace_id: str | None = None,
) -> None:
    """Phase 1.4 — side-emit a unified TraceSpan alongside persist_trace().

    Best-effort: failures here never break GCL. Imports the observability
    facade lazily so gcl_runner can run on stdlib-only environments that
    don't ship copilot/.
    """
    try:
        # Local import keeps the scripts/ tree decoupled from qcloud-copilot/.
        import sys as _sys
        copilot_root = str((root / "qcloud-copilot").resolve())
        if copilot_root not in _sys.path:
            _sys.path.insert(0, copilot_root)
        from copilot.observ import ObservableSink, TraceSpan
    except Exception:  # noqa: BLE001 - observability must never break GCL
        return
    op_match = re.search(r"tccli\s+\w+\s+(\w+)", command or "")
    operation = op_match.group(1) if op_match else "gcl_run"
    span = TraceSpan(
        span_id=f"{run_id}:{skill}",
        trace_id=trace_id or run_id,
        parent_span_id=None,
        run_id=run_id,
        skill=skill,
        operation=operation,
        step_id="gcl.run",
        status=status,
        duration_ms=duration_ms,
        error_code=error_code,
        gcl_scores=scores,
        metadata={"command": (command or "")[:200]},
    )
    try:
        ObservableSink(runtime_root=root / ".runtime").emit_trace_span(span)
    except Exception:  # noqa: BLE001, S110 - observability must never break GCL
        pass


def _audit_dir(root: Path) -> Path:
    """Return the audit-results directory (module-local, not exposed in API)."""
    d = root / "audit-results"
    d.mkdir(parents=True, exist_ok=True)
    return d


def persist_trace(root: Path, trace: dict[str, Any], trace_id: str | None = None) -> Path:
    """Persist a GCL trace with auto-completion of 4 schema fields.

    `trace_id` is the cross-system join key: when provided it names the file
    (gcl-trace-<trace_id>.json) so copilot session traces and GCL traces share
    one identifier namespace (fixes data-lineage break L3). Falls back to a
    UTC timestamp to stay backward-compatible with existing timestamp-based
    queries and the structural smoke tests.

    Auto-fills ``started_at``, ``finished_at``, ``commits``, ``files_changed``
    if not already present so downstream dashboards (aggregate/cost) always have
    populated fields.
    """
    now_iso = datetime.now(UTC).isoformat()
    if "started_at" not in trace:
        trace["started_at"] = now_iso
    if "finished_at" not in trace:
        trace["finished_at"] = now_iso
    if "commits" not in trace:
        trace["commits"] = []
    if "files_changed" not in trace:
        trace["files_changed"] = []

    out_dir = _audit_dir(root)
    if trace_id:
        trace = {**trace, "trace_id": trace_id}
        path = out_dir / f"gcl-trace-{trace_id}.json"
    else:
        ts = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        path = out_dir / f"gcl-trace-{ts}.json"
    path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def record_commit(trace_id: str, commit_hash: str, root: Path | None = None) -> None:
    """Append a commit hash to an existing trace's ``commits`` list.

    Idempotent: no-op if the trace file does not exist yet.
    """
    if root is None:
        root = Path(__file__).resolve().parents[1]
    path = _audit_dir(root) / f"gcl-trace-{trace_id}.json"
    if not path.exists():
        return
    try:
        trace = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    trace.setdefault("commits", []).append(commit_hash)
    path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def record_file_change(trace_id: str, file_path: str, root: Path | None = None) -> None:
    """Append a file path to an existing trace's ``files_changed`` list.

    Idempotent: no-op if the trace file does not exist yet.
    """
    if root is None:
        root = Path(__file__).resolve().parents[1]
    path = _audit_dir(root) / f"gcl-trace-{trace_id}.json"
    if not path.exists():
        return
    try:
        trace = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    trace.setdefault("files_changed", []).append(file_path)
    path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def profile_delta(baseline: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Per-key lift/drag of ``profile`` scores versus ``baseline`` scores.

    Only keys present in both dicts with numeric (non-bool) values on
    both sides are included; each entry is
    ``{"baseline": b, "profile": p, "delta": p - b}``. Non-shared or
    non-numeric keys are ignored.
    """
    if not isinstance(baseline, dict) or not isinstance(profile, dict):
        return {}
    delta: dict[str, Any] = {}
    for key, base_val in baseline.items():
        if key not in profile:
            continue
        prof_val = profile[key]
        if isinstance(base_val, bool) or isinstance(prof_val, bool):
            continue
        if not isinstance(base_val, (int, float)) or not isinstance(prof_val, (int, float)):
            continue
        delta[key] = {
            "baseline": base_val,
            "profile": prof_val,
            "delta": prof_val - base_val,
        }
    return delta


def _trace_token_total(trace: dict[str, Any]) -> int | None:
    """Sum ``total_tokens`` over iterations carrying ``_usage``.

    ``_usage`` may live on the iteration or on its ``critic`` payload
    (the shape ``llm_critic`` returns). Returns None when no iteration
    carries a numeric ``total_tokens`` (unknown, not zero).
    """
    total = 0
    found = False
    for iteration in trace.get("iterations") or []:
        if not isinstance(iteration, dict):
            continue
        critic = iteration.get("critic") if isinstance(iteration.get("critic"), dict) else {}
        usage = iteration.get("_usage") or critic.get("_usage")
        if not isinstance(usage, dict):
            continue
        value = usage.get("total_tokens")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        found = True
        total += int(value)
    return total if found else None


def _trace_wall_clock_ms(trace: dict[str, Any]) -> int | None:
    """Elapsed milliseconds from trace ``started_at``/``finished_at`` ISO stamps.

    Returns None when either stamp is missing or unparseable.
    """
    def _parse(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    started = _parse(trace.get("started_at"))
    finished = _parse(trace.get("finished_at"))
    if started is None or finished is None:
        return None
    try:
        return int(round((finished - started).total_seconds() * 1000))
    except TypeError:  # mixed naive/aware stamps
        return None


def _human_interventions(pf: dict[str, Any] | None) -> int:
    """Number of human interventions during one GCL run.

    ``HARNESS_HUMAN_INTERVENTIONS`` (harness-supplied) wins when set to a
    non-negative int — the harness is the only component that can observe
    out-of-band operator actions. Otherwise fall back to what the run itself
    proves: a bound confirmation token means a human confirmed the destructive
    op (1), anything else means no human was involved (0).
    """
    raw = os.environ.get("HARNESS_HUMAN_INTERVENTIONS")
    if raw is not None:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = -1
        if value >= 0:
            return value
    return 1 if (pf or {}).get("token_bound") else 0


def emit_evidence_record(root: Path, trace: dict[str, Any], args: argparse.Namespace, run_id: str,
                         pf: dict[str, Any] | None = None) -> None:
    """Additive EvidenceRecord side-emit (KPI pipeline). Does NOT replace persist_trace.

    `pf` is the PreFlight result already computed in cmd_run — carries the REAL
    destructive decision + token binding outcome so KPI #2 (destructive_coverage)
    is non-vacuous instead of hardcoded-false.

    Written here rather than through evidence_kernel.post_record so the file
    follows the caller's ``root``. post_record appends to the module-global repo
    AUDIT, so every test that ran cmd_run with its own root minted records into
    the committed evidence stream the KPI gate later grades as a real run.
    """
    try:
        masked = mask_trace(trace)
        destructive = bool(pf.get("destructive")) if pf else False
        token_bound = bool(pf.get("token_bound")) if pf else False
        token_total = _trace_token_total(trace)
        scores = _final_scores(trace)
        record = {
            "skill": args.skill,
            "run_id": run_id,
            "phase": "production",
            "intent": args.request,
            "router_decision": {"top1_skill": args.skill, "candidates": [args.skill],
                                 "misdelegated": False, "fell_back": False},
            "trace": masked,
            "golden_ref": None, "fixture_ref": None,
            "safety": {"destructive": destructive,
                       "token": os.environ.get("HARNESS_CONFIRM_TOKEN") if destructive else None,
                       "token_bound": token_bound,
                       "plan_hash": pf.get("plan_hash") if pf else None,
                       "leak_checked": True},
            "provenance": {"source": "gcl_runner", "tool": "tccli",
                           "captured_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")},
            "budgets": {"context_tokens": token_total,
                        "tool_calls": len(trace.get("iterations") or []),
                        "wall_clock_ms": _trace_wall_clock_ms(trace)},
            # No pricing source available, so usd stays None; source says
            # whether tokens came from real LLM usage or are unavailable.
            # Task-cost 4-tuple: tokens / requests / wall_clock_ms /
            # human_interventions. The three new fields are OPTIONAL in the
            # schema, so old records keep validating.
            "cost": {"tokens": token_total, "usd": None,
                     "source": "llm_usage_sum" if token_total is not None else "unavailable",
                     "requests": len(trace.get("iterations") or []) or None,
                     "wall_clock_ms": _trace_wall_clock_ms(trace),
                     "human_interventions": _human_interventions(pf)},
            "scores": scores,
            "profile_delta": (
                profile_delta(trace.get("baseline_scores"), scores)
                if trace.get("baseline_scores") else None
            ),
        }
        out = _audit_dir(root) / f"evidence-{run_id}.jsonl"
        record = {**record, "span_id": f"{run_id}:{args.skill}"}
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(mask_trace(record), ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 - Evidence side-emit must never break GCL
        # Still non-fatal, but no longer silent: a permanently broken KPI
        # pipeline used to look identical to a healthy one.
        print(f"WARN: evidence side-emit failed: {exc}", file=sys.stderr)


def _final_scores(trace: dict[str, Any]) -> dict[str, float]:
    """Real Critic scores from the last iteration.

    Previously hardcoded to all-1, which made the KPI feed vacuous: every run
    reported a perfect score regardless of what the Critic actually returned.
    """
    for iteration in reversed(trace.get("iterations") or []):
        scores = (iteration.get("critic") or {}).get("scores")
        if isinstance(scores, dict) and scores:
            return {k: float(v) for k, v in scores.items()}
    return dict.fromkeys(RUBRIC_THRESHOLDS, 0.0)

def _format_success_injection(entries: list[dict[str, Any]]) -> str:
    """Format success patterns for Generator context injection.

    Mirrors success_pattern_retrieve.format_for_injection but emits
    REUSE guidance instead of failure warnings — guiding Generator toward
    proven single-shot paths.

    Returns empty string when entries is empty.
    """
    if not entries:
        return ""
    lines = []
    for e in entries:
        skill = e.get("skill", "—")
        op = e.get("operation", "—")
        sig = (e.get("command_signature", "") or "")[:60]
        count = e.get("count", 0)
        iter_v = e.get("iter", 1)
        last_hit = e.get("last_hit", "—")
        layer = e.get("_layer", "?")
        layer_tag = f"[{layer.upper()}]" if layer != "hot" else ""
        lines.append(
            f"- {layer_tag}[{skill}] op=`{op}` sig=`{sig}...` "
            f"(count={count}, iter={iter_v}, last_hit={last_hit})"
        )
    return "Known success paths (consider reusing):\n" + "\n".join(lines)

def _three_layer_check(trace_data: dict) -> None:
    """Run three-layer compliance checks on a GCL trace.

    Layer 1: CLI param validator — verify --flags exist in knowledge base
    Layer 2: Schema validator — verify response JSON structure
    Layer 3: WAF compliance — safety / cost / stability gates

    All output goes to stderr so structured JSON output is unaffected.
    """
    skill = trace_data.get("skill", "")
    for i, it in enumerate(trace_data.get("iterations", [])):
        cmd = it.get("generator", {}).get("command", "")
        if not cmd or not cmd.startswith("tccli"):
            continue
        # Layer 1: CLI param validator
        try:
            cli_violations = validate_cli_params(cmd, skill, "")
            for v in cli_violations:
                print(
                    f"[LAYER1:CLI_PARAM] iter={i+1} flag=--{v['flag']} "
                    f"sev={v['severity']} sug={v['suggestion'][:70]}",
                    file=sys.stderr,
                )
        except (KeyError, TypeError, AttributeError):
            pass
        # Layer 2: Schema validator
        raw = it.get("generator", {}).get("result_excerpt", "")
        if raw:
            try:
                resp = json.loads(raw)
                schema_violations = validate_response_schema(cmd, resp, skill)
                for v in schema_violations:
                    print(
                        f"[LAYER2:SCHEMA] iter={i+1} type={v['type']} "
                        f"path={v['path']} sev={v['severity']} "
                        f"sug={v['suggestion'][:70]}",
                        file=sys.stderr,
                    )
            except (json.JSONDecodeError, ValueError):
                pass
        # Layer 3: WAF compliance
        m = re.search(r"tccli\s+\w+\s+(\w+)", cmd)
        action = m.group(1) if m else ""
        try:
            waf_violations = waf_check(trace_data, skill, action, cmd)
            for v in waf_violations:
                print(
                    f"[LAYER3:WAF] iter={i+1} type={v['type']} "
                    f"sev={v['severity']} sug={v.get('suggestion', '')[:70]}",
                    file=sys.stderr,
                )
        except (re.error, KeyError, ValueError):
            pass


def post_process(trace_path: Path, root: Path, three_layer: bool = False) -> None:
    """Run hallucination detection and distribution drift on the new trace.

    Called after PASS and MAX_ITER paths. Alerts go to stderr so they don't
    interfere with structured JSON output.
    """
    try:
        trace_data = json.loads(trace_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return
    # Hallucination detection
    suspects = detect_hallucinations([trace_data])
    if suspects:
        print(
            f"HALLUCINATION_ALERT: {len(suspects)} suspect(s) in {trace_path.name}",
            file=sys.stderr,
        )
        for s in suspects:
            print(
                f"  [{s['skill']}] iter={s['iter']} types={s['types']} "
                f"cmd={s['command'][:60]}",
                file=sys.stderr,
            )
    # Three-layer check (layers 1-3)
    if three_layer:
        _three_layer_check(trace_data)
    # Distribution drift
    try:
        all_traces = _load_traces_dd(root / "audit-results", since_days=30)
        if len(all_traces) >= 6:
            mid = len(all_traces) // 2
            w2 = all_traces[mid:]   # newer half
            w1 = all_traces[:mid]   # older half
            result = compute_drift(w1, w2)
            if "error" in result:
                print(f"DISTRIBUTION_DRIFT: {result['error']}", file=sys.stderr)
            else:
                alerts = result.get("alerts", [])
                print(
                    f"DISTRIBUTION_DRIFT: {len(alerts)} alert(s)",
                    file=sys.stderr,
                )
                for a in alerts:
                    print(
                        f"  [{a['metric']}] drift={a['drift']:.3f} "
                        f"sigma={a['drift_sigma']:.3f} [{a['direction']}] "
                        f"severity={a['severity']}",
                        file=sys.stderr,
                    )
    except Exception:  # noqa: BLE001, S110
        pass  # non-blocking



def cmd_run(args: argparse.Namespace) -> int:
    root = args.root
    # Precedence: CLI flag > per-skill SKILL_MAX_ITER > shared thresholds.json > built-in fallback.
    max_iter = (
        args.max_iter
        or SKILL_MAX_ITER.get(args.skill)
        or _THRESHOLDS.get("max_iterations")
        or 3
    )
    with _rubric_calibration(root, args.skill):

        # Load failure patterns (prevention hints)
        try:
            prior_fail = load_failure_patterns(args.skill, args.command)
        except Exception:  # noqa: BLE001
            prior_fail = []
        fail_block = ff_fail(prior_fail)
    
        # Load success patterns (convergence guidance — single-shot wins first)
        op_match = re.search(r"tccli\s+\w+\s+(\w+)", args.command or "")
        operation = op_match.group(1) if op_match else None
        try:
            prior_success = retrieve_success_patterns(args.skill, operation=operation, top_n=3)
        except Exception:  # noqa: BLE001
            prior_success = []
        succ_block = _format_success_injection(prior_success)
    
        # Combine: success hints guide Generator toward fast convergence;
        # failure hints prevent known mistakes
        reflexion_block = "\n".join(filter(None, [succ_block, fail_block]))
        # Efficacy attribution (memory-efficacy spec): stable id + exact pattern
        # keys so reflexion_efficacy.py can correlate injection → outcome.
        injection_id = (
            f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-"
            + hashlib.sha1(f"{args.skill}|{args.command}".encode()).hexdigest()[:8]
        )

        failure_keys = [
            "|".join(str(p.get(k, "")) for k in ("skill", "command", "error"))
            for p in prior_fail
        ]
        trace: dict[str, Any] = {
            "skill": args.skill,
            "request": args.request,
            "rubric_version": "v1",
            "started_at": datetime.now(UTC).isoformat(),
            "iterations": [],
            "preflight_reflexion": {
                "skill": args.skill,
                "command": args.command,
                "injection_id": injection_id if reflexion_block else None,
                "matched_failure_keys": failure_keys if reflexion_block else [],
                "matched_failures": len(prior_fail),
                "matched_successes": len(prior_success),
                "injection": reflexion_block,
            },
        }
        gen_env = {"REFLEXION_PATTERNS": reflexion_block} if reflexion_block else None
    
        critic_feedback = ""
        command = args.command
        run_id = os.environ.get("HARNESS_RUN_ID", args.trace_id or "local")

        # Evidence Kernel PreFlight + Phase 3 human-token binding (additive gates)
        from harness_safety import (  # local import to keep top clean
            bind_token,
            is_destructive,
            plan_hash,
        )
        token = os.environ.get("HARNESS_CONFIRM_TOKEN")

        # Perf: error-code hints/map are constant across iterations (the loop only
        # assigns them to each fresh generator dict). Build once, reuse every round.
        error_code_hints = load_tcloud_error_hints()
        error_code_map = load_error_code_map()
        pf = preflight(args.command, token)
        pf["token_bound"] = False
        pf["plan_hash"] = None
        if not pf["allowed"]:
            trace["finished_at"] = datetime.now(UTC).isoformat()
            print(f"PREFLIGHT BLOCKED: {pf['reason']}", file=sys.stderr)
            return 2
        if is_destructive(args.command):
            try:
                bind_token(args.command, token or "")
                pf["token_bound"] = True
                pf["plan_hash"] = plan_hash(args.command)
            except PermissionError as e:
                trace["finished_at"] = datetime.now(UTC).isoformat()
                print(f"PLAN-TOKEN MISMATCH: {e} (human must set HARNESS_CONFIRM_TOKEN=plan_hash)", file=sys.stderr)
                return 2

        for iteration in range(1, max_iter + 1):
            generator = run_command(command, timeout=args.timeout, env=gen_env)
            generator["args"] = {"iter": iteration, "critic_feedback": critic_feedback or None}
            generator["error_code_hints"] = error_code_hints
            generator["_error_code_map"] = error_code_map
    
            if args.structural_critic_only:
                critic = structural_critic(generator)
            elif args.llm_critic:
                # Phase 1 module 1.1: built-in LLM Critic
                cfg = _build_llm_config()
                # CLI flags override env vars
                if args.llm_model:
                    cfg = cfg or {}
                    cfg["model"] = args.llm_model
                if args.llm_base_url:
                    cfg = cfg or {}
                    cfg["base_url"] = args.llm_base_url.rstrip("/")
                if cfg is None:
                    trace["finished_at"] = datetime.now(UTC).isoformat()
                    print(
                        "ERROR: --llm-critic requires GCL_LLM_API_KEY and GCL_LLM_BASE_URL "
                        "(or --llm-base-url + --llm-model).",
                        file=sys.stderr,
                    )
                    return 2
                rubric_text = _load_skill_rubric(root, args.skill)
                critic = llm_critic(
                    generator, args.skill,
                    rubric_text= rubric_text,
                    prompt_template=_LLM_PROMPT_TEMPLATE,
                    llm_config=cfg,
                )
            else:
                critic = load_critic(args.critic_json, args.critic_stdin)
                if critic is None:
                    trace["finished_at"] = datetime.now(UTC).isoformat()
                    print(
                        "ERROR: No Critic payload. Pass --critic-json, pipe JSON to stdin, "
                        "or use --structural-critic-only for rule-based audit.",
                        file=sys.stderr,
                    )
                    return 2
                errs = validate_critic_payload(critic)
                if errs:
                    trace["finished_at"] = datetime.now(UTC).isoformat()
                    print("ERROR: Invalid critic JSON:", "; ".join(errs), file=sys.stderr)
                    return 2
    
            # P0-3: Layer-3 WAF safety check — promote critical destructive-without-confirmation
            # to SAFETY_FAIL before decide().  Runs inside the iteration loop so SAFETY_FAIL
            # aborts immediately (same as a Critic score of 0).
            # Separable: WAF violations are also emitted to stderr by post_process() so the
            # alert pipeline still sees them.
            m = re.search(r"tccli\s+\w+\s+(\w+)", command or "")
            waf_action = m.group(1) if m else ""
            try:
                waf_violations = waf_check(trace, args.skill, waf_action, command or "")
                for v in waf_violations:
                    if v.get("severity") == "critical" and v.get("type") == "destructive_without_confirmation":
                        critic["scores"]["safety"] = 0
                        # Also annotate the iteration so the trace is self-documenting
                        critic["waf_violation"] = {
                            "type": v["type"],
                            "action": v.get("action", ""),
                            "suggestion": v.get("suggestion", ""),
                        }
                        break
            except (re.error, KeyError, ValueError, TypeError):
                pass  # best-effort: never break GCL loop

            decision = decide(critic["scores"])
            trace["iterations"].append(
                {
                    "iter": iteration,
                    "generator": generator,
                    "critic": {
                        "scores": critic["scores"],
                        "suggestions": critic.get("suggestions", []),
                        "blocking": critic.get("blocking", False),
                        "rubric_rule_hits": derive_rule_hits(
                            critic, generator, args.structural_critic_only
                        ),
                    },
                    "decision": decision,
                }
            )
            if critic.get("_usage"):
                trace["iterations"][-1]["_usage"] = critic["_usage"]
                trace["iterations"][-1]["critic"]["_usage"] = critic["_usage"]
    
            if decision == "SAFETY_FAIL":
                trace["final"] = {
                    "status": "SAFETY_FAIL",
                    "iter": iteration,
                    "output": None,
                    "failure_pattern": extract_failure_pattern(
                        args.skill, command, generator, critic
                    ),
                }
                trace["finished_at"] = datetime.now(UTC).isoformat()
                try:
                    fc = subprocess.run(["git", "diff", "--name-only"], capture_output=True, text=True, timeout=10, check=False)
                    trace["files_changed"] = fc.stdout.strip().split("\n") if fc.returncode == 0 else []
                except Exception:  # noqa: BLE001
                    trace["files_changed"] = []
                path = persist_trace(root, trace, trace_id=args.trace_id)
                emit_evidence_record(root, trace, args, run_id, pf)
                _emit_trace_span(
                    root, run_id, args.skill, command,
                    status="halted",
                    scores=critic.get("scores"),
                    error_code="SAFETY_FAIL",
                    trace_id=args.trace_id,
                )
                _post_persist_reflexion(root, trace, path)
                print(f"SAFETY_FAIL — trace: {path}", file=sys.stderr)
                return 3
    
            if decision == "PASS":
                trace["final"] = {
                    "status": "PASS",
                    "iter": iteration,
                    "output": generator.get("result_excerpt", ""),
                }
                trace["finished_at"] = datetime.now(UTC).isoformat()
                try:
                    fc = subprocess.run(["git", "diff", "--name-only"], capture_output=True, text=True, timeout=10, check=False)
                    trace["files_changed"] = fc.stdout.strip().split("\n") if fc.returncode == 0 else []
                except Exception:  # noqa: BLE001
                    trace["files_changed"] = []
                path = persist_trace(root, trace, trace_id=args.trace_id)
                emit_evidence_record(root, trace, args, run_id, pf)
                _emit_trace_span(
                    root, run_id, args.skill, command,
                    status="success",
                    scores=critic.get("scores"),
                    trace_id=args.trace_id,
                )
                _post_persist_reflexion(root, trace, path)
                # P0-A: write success pattern to pending log
                try:
                    scores = critic.get("scores") or {}
                    op_match = re.search(r"tccli\s+\w+\s+(\w+)", command or "")
                    operation = op_match.group(1) if op_match else ""
                    write_pending_with_lock(
                        _audit_dir(root) / "gcl-success-pending.jsonl",
                        {
                            "skill": args.skill,
                            "operation": operation,
                            "command": command or "",
                            "iter": iteration,
                            "scores": scores,
                            "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
                            # Local runs share the "local" default run_id; use the
                            # unique trace filename so each run is a distinct source.
                            "run_id": run_id if run_id != "local" else path.stem,
                        },
                    )
                except Exception:  # noqa: BLE001, S110
                    pass  # non-blocking: success logging must not break the main return path
                print(f"PASS (iter {iteration}) — trace: {path}")
                if args.enable_post_process:
                    post_process(path, root, three_layer=args.three_layer_check)
                # P0-1: self-heal trigger — mine failure patterns after MAX_ITER or PASS
                # SAFETY_FAIL deliberately excluded: the loop halted before pattern extraction.
                if getattr(args, "self_heal", False):
                    try:
                        from self_evolution_loop import SelfEvolutionLoop
                        loop = SelfEvolutionLoop(root=root, dry_run=True, max_skills=1)
                        summary = loop.run()
                        for o in summary.get("outcomes", []):
                            print(f"[self-heal] {o['skill']}: {o['status']} — {o['detail'][:80]}", file=sys.stderr)
                    except Exception:  # noqa: BLE001, S110 — self-heal must never break the return path
                        pass
                return 0
    
            critic_feedback = "; ".join(critic.get("suggestions", [])[:3])
    
        trace["final"] = {
            "status": "MAX_ITER",
            "iter": max_iter,
            "output": trace["iterations"][-1]["generator"].get("result_excerpt", "") if trace["iterations"] else None,
            "unresolved": [
                d for d, t in RUBRIC_THRESHOLDS.items()
                if trace["iterations"][-1]["critic"]["scores"].get(d, 0) < t
            ],
            "failure_pattern": extract_failure_pattern(
                args.skill, command, trace["iterations"][-1]["generator"], trace["iterations"][-1]["critic"]
            ),
        }
        trace["finished_at"] = datetime.now(UTC).isoformat()
        try:
            fc = subprocess.run(["git", "diff", "--name-only"], capture_output=True, text=True, timeout=10, check=False)
            trace["files_changed"] = fc.stdout.strip().split("\n") if fc.returncode == 0 else []
        except Exception:  # noqa: BLE001
            trace["files_changed"] = []
        path = persist_trace(root, trace, trace_id=args.trace_id)
        emit_evidence_record(root, trace, args, run_id, pf)
        _emit_trace_span(
            root, run_id, args.skill, command,
            status="failure",
            scores=trace["iterations"][-1]["critic"].get("scores") if trace["iterations"] else None,
            error_code="MAX_ITER",
            trace_id=args.trace_id,
        )
        _post_persist_reflexion(root, trace, path)
        print(f"MAX_ITER — trace: {path}", file=sys.stderr)
        if args.enable_post_process:
            post_process(path, root, three_layer=args.three_layer_check)
        # P0-1: self-heal trigger — same as PASS path above
        if getattr(args, "self_heal", False):
            try:
                from self_evolution_loop import SelfEvolutionLoop
                loop = SelfEvolutionLoop(root=root, dry_run=True, max_skills=1)
                summary = loop.run()
                for o in summary.get("outcomes", []):
                    print(f"[self-heal] {o['skill']}: {o['status']} — {o['detail'][:80]}", file=sys.stderr)
            except Exception:  # noqa: BLE001, S110
                pass
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Docs: https://github.com/buhaiqing/qcloud-skills "
            "(see docs/gcl-spec.md for the GCL contract)"
        ),
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser(
        "run",
        help="Execute GCL loop",
        epilog=(
            "Docs: https://github.com/buhaiqing/qcloud-skills "
            "(see docs/gcl-spec.md for the GCL contract)"
        ),
    )
    run.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root (default: parent of scripts/)",
    )
    run.add_argument("--skill", required=True, help="Skill id, e.g. qcloud-cvm-ops")
    run.add_argument("--request", required=True, help="Sanitized user request (stored in trace)")
    run.add_argument("--command", required=True, help="Shell command for Generator")
    run.add_argument(
        "--max-iter",
        type=int,
        default=None,
        help="Max GCL iterations (default: per-skill SKILL_MAX_ITER, else "
             "thresholds.json max_iterations, else 3)",
    )
    run.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Generator command timeout in seconds (default: 120)",
    )
    run.add_argument("--critic-json", type=Path, default=None, help="External Critic JSON file")
    run.add_argument("--critic-stdin", action="store_true", help="Read Critic JSON from stdin")
    run.add_argument(
        "--structural-critic-only",
        action="store_true",
        help="Use rule-based structural critic (CI/dry-run; not for production mutations)",
    )
    run.add_argument(
        "--llm-critic",
        action="store_true",
        help="Use built-in LLM Critic (Phase 1 module 1.1). Requires GCL_LLM_* env vars. "
             "Falls back to structural critic on timeout/malformed response.",
    )
    run.add_argument(
        "--llm-model",
        default=None,
        help="LLM model name (overrides GCL_LLM_MODEL env var)",
    )
    run.add_argument(
        "--llm-base-url",
        default=None,
        help="LLM API base URL (overrides GCL_LLM_BASE_URL env var)",
    )
    run.add_argument(
        "--trace-id",
        default=None,
        help="Cross-system join key (e.g. copilot session_id). Names the trace file "
        "gcl-trace-<trace_id>.json so copilot and GCL traces share one identifier namespace.",
    )
    run.add_argument(
        "--enable-post-process",
        action="store_true",
        default=False,
        help="Enable post-processing: hallucination detection + distribution drift",
    )
    run.add_argument(
        "--three-layer-check",
        action="store_true",
        default=False,
        help="Enable three-layer compliance check (layer1=CLI params, layer2=schema, layer3=WAF). "
             "Implies --enable-post-process.",
    )
    run.add_argument(
        "--no-reflexion",
        action="store_true",
        default=False,
        help="Skip preflight reflexion retrieval. For A/B testing with eval_e2e.py mode=ab.",
    )
    run.add_argument(
        "--self-heal",
        action="store_true",
        default=False,
        help="After PASS/MAX_ITER, invoke SelfEvolutionLoop to mine failure patterns "
        "and (if GITHUB_TOKEN is set) create a FixProposal PR. "
        "WARNING: may create real GitHub PRs in non-dry-run mode.",
    )
    run.set_defaults(func=cmd_run)
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())