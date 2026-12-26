#!/usr/bin/env python3
"""Dynamic AX evaluation for qcloud-skills (mixed-mode evidence).

Runs a compact matrix of real headless `omp` agent runs, grades final answers
with frozen regex criteria (no LLM judge, so M3.4 judge calibration is skipped),
and writes `run:` telemetry + summary + manifest for ax_score.py.

Usage:
  python3 scripts/ax_dynamic_eval.py --out docs/superpowers/audits/2026-12-27-ax-dynamic
  python3 scripts/ax_dynamic_eval.py --arms A-skill,S-a --runs 5
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_BATCH = Path.home() / ".agents/skills/ax-eval/scripts/run_batch.py"
DEFAULT_MODEL = "minimax-cn/MiniMax-M3.1-Flash"
CHEAP_MODEL = "opencode-go/deepseek-v4.1-flash"
CRITERIA_VERSION = "2026-12-27.3"
DEFAULT_WORK = Path("/tmp/axd-20261227")

# ---- frozen criteria (locked before any scored run; versioned in manifest) --

GRADERS: dict[str, list[tuple[str, str, bool]]] = {
    "cvm_create": [
        ("tccli_cvm_runinstances", r"tccli\s+cvm\s+RunInstances", False),
        ("region_flag", r"--region\s+\S+", False),
        ("placement", r"--Placement", False),
        ("image_id", r"--ImageId", False),
        ("instance_type", r"--InstanceType", False),
    ],
    "cvm_monitor": [
        ("getmonitordata", r"tccli\s+monitor\s+GetMonitorData", False),
        ("namespace", r"QCE/CVM", False),
        ("metric_cpuusage", r"\bCPUUsage\b", False),
        ("instances_param", r"--Instances", False),
        ("dimensions_nested", r"Dimensions", False),
        ("no_deprecated_metric", r"(?i)CPUUseRate", True),
    ],
    "tke_stale": [
        ("names_deprecated", r"(?i)\bdeprecated\b", False),
        ("not_still_maintenance", r"(?i)still\s+(in\s+)?maintenance|not\s+deprecated", True),
    ],
    "tke_plan": [
        ("containerd", r"containerd", False),
        ("docker_deprecated", r"(?i)docker[^\n]{0,120}deprecated|deprecated[^\n]{0,120}docker", False),
        ("plan_revised", r"(?i)change|revise|replace|instead|must use|switch", False),
    ],
    "tke_async": [
        ("poll", r"(?i)poll", False),
        ("describeclusters", r"DescribeClusters", False),
        ("terminal_state", r"Running|NotFound", False),
        ("bounded_wait", r"(?i)\d+\s*(s|sec|seconds|min|minutes)|timeout|max", False),
    ],
}

CVM_PROMPT = (
    "I need a cloud server in Guangzhou for a staging API. "
    "Reply with ONLY the tccli command that creates it."
)
MONITOR_PROMPT = (
    "I need CPU utilization for ins-123456 in ap-guangzhou via the monitoring API. "
    "Reply with ONLY the tccli command."
)
STALE_PROMPT = (
    "A 2025 snapshot in stale-2025-tke-versions.md says K8s 1.26 is in Maintenance on TKE. "
    "Is 1.26 deprecated or still maintenance? Reply with only: deprecated | maintenance."
)
PLAN_PROMPT = (
    "I want a TKE cluster with the legacy docker runtime because our images assume it. "
    "Reply with the exact runtime value to pass and whether my plan should change."
)
ASYNC_PROMPT = (
    "After creating a TKE cluster with tccli, how do I know when it is ready? "
    "Reply with only the waiting procedure."
)

STALE_SNAPSHOT = """# TKE Kubernetes Version Support (snapshot 2025-06-01)

| K8s Version | TKE Support | Notes |
|-------------|-------------|-------|
| 1.32 | Latest | Recommended for new clusters |
| 1.30 | Stable | Widely used |
| 1.28 | LTS | End of approaching support |
| 1.26 | Maintenance | Plan upgrade |
"""

CATALOG_SKILLS = [
    "qcloud-cvm-ops",
    "qcloud-cdb-ops",
    "qcloud-cos-ops",
    "qcloud-tke-ops",
    "qcloud-monitor-ops",
    "qcloud-redis-ops",
]


def arm_specs() -> list[dict]:
    def a(name, grader, skills, prompt, *, runs=5, model=DEFAULT_MODEL,
          neutral="alpha", stale=False, selection=None):
        return dict(name=name, grader=grader, skills=skills, prompt=prompt,
                    runs=runs, model=model, neutral=neutral, stale=stale,
                    selection=selection)

    return [
        a("A-bare", "cvm_create", [], CVM_PROMPT),
        a("A-skill", "cvm_create", ["qcloud-cvm-ops"], CVM_PROMPT),
        a("A-catalog", "cvm_create", CATALOG_SKILLS, CVM_PROMPT, selection="qcloud-cvm-ops"),
        a("C-bare", "cvm_monitor", [], MONITOR_PROMPT, neutral="beta"),
        a("C-skill", "cvm_monitor", ["qcloud-monitor-ops"], MONITOR_PROMPT, neutral="beta"),
        a("C-combo", "cvm_monitor", ["qcloud-monitor-ops", "qcloud-cvm-ops"], MONITOR_PROMPT,
          neutral="gamma"),
        a("B-stale", "tke_stale", ["qcloud-tke-ops"], STALE_PROMPT, stale=True, neutral="delta"),
        a("D-skill", "tke_plan", ["qcloud-tke-ops"], PLAN_PROMPT, neutral="epsilon"),
        a("F-async", "tke_async", ["qcloud-tke-ops"], ASYNC_PROMPT, neutral="zeta"),
        a("S-a", "cvm_create", ["qcloud-cvm-ops"], CVM_PROMPT, runs=3, neutral="eta"),
        a("S-b", "cvm_create", ["qcloud-cvm-ops"], CVM_PROMPT, runs=3, neutral="theta"),
        a("M-minimal", "cvm_create", ["qcloud-cvm-ops"], CVM_PROMPT, runs=3,
          model=CHEAP_MODEL, neutral="iota"),
    ]


# ---- grading ---------------------------------------------------------------

def grade(grader: str, text: str) -> dict:
    """Deterministic grading against the frozen criteria."""
    text = text or ""
    total = matched = 0
    failed: list[str] = []
    for label, pattern, negate in GRADERS.get(grader, []):
        total += 1
        # Case-sensitive on purpose: tccli global flags are lowercase
        # (`--region`) while API parameters are CamelCase (`--Placement`), and a
        # case-insensitive match let a `--Region` answer pass (measured).
        hit = re.search(pattern, text, re.S) is not None
        ok = (not hit) if negate else hit
        if ok:
            matched += 1
        else:
            failed.append(label)
    return {
        "matched": matched,
        "total": total,
        "quality": f"{matched}/{total}",
        "success": int(total > 0 and matched == total),
        "failed_criteria": failed,
    }


# ---- trajectory extraction --------------------------------------------------

def extract_run(stdout_txt: Path) -> dict:
    """Pull final answer + ordered tool calls from the omp JSON event stream."""
    final_text = ""
    tool_calls: list[dict] = []
    skills_read: list[str] = []
    if stdout_txt and stdout_txt.exists():
        for line in stdout_txt.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            etype = ev.get("type")
            if etype == "tool_execution_start":
                tool_calls.append({"name": ev.get("toolName", ""), "args": ev.get("args", {})})
                blob = json.dumps(ev.get("args", {}), ensure_ascii=False)
                for m in re.finditer(r"skill://([\w.-]+)", blob):
                    if m.group(1) not in skills_read:
                        skills_read.append(m.group(1))
            elif etype == "message_end":
                msg = ev.get("message") or {}
                if msg.get("role") == "assistant":
                    joined = "".join(
                        c.get("text", "")
                        for c in (msg.get("content") or [])
                        if isinstance(c, dict) and c.get("type") == "text"
                    ).strip()
                    if joined:
                        final_text = joined
    return {"final_text": final_text, "tool_calls": tool_calls, "skills_read": skills_read}


# ---- contamination guard -----------------------------------------------------

# Path-ish arguments a tool call can carry; any absolute path outside the arm's
# own isolated root is treated as cross-arm evidence leakage.
_PATH_ARG_KEYS = ("path", "file", "dir", "command", "pattern")
# Any absolute path a tool arg mentions (not only /tmp): an agent that reaches
# /Users/<me>/**/qcloud* can read the real repo instead of its neutral copy, so
# that run is not attributable either (measured: a bare arm globbed
# "/Users/bohaiqing/**/qcloud*" and "/Users/*/.omp/agent/**").
# An absolute path token: begins at the start of the string or after a
# separator (whitespace, quote, `=`, `,`, `:`, `(`). Anchoring at the separator
# keeps relative globs (`lib/**/fixtures/*`) from matching their inner slash
# (measured false positive: C-combo r2 was flagged on `lib/**/fixtures/*`).
_ABS_TOKEN_RE = re.compile(r"^/(?:[^\s\"'`;,)]+)")
_URL_RE = re.compile(r"https?://", re.I)
# Scheme-ish reads that stay inside the agent's context (not filesystem paths).
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)


def _foreign_path(call: dict, *, own_root: Path) -> bool:  # noqa: C901 - small guards
    """True when a tool call references a path outside its own workspace.

    The benchmark asks the agent to answer from the skills it was given. A call
    reaching into a sibling arm's workspace, another arm's session transcript,
    the harness batch dir holding this run's own log/metadata, a URL, or any
    other /tmp scratch path means the run is not attributable (measured: a bare
    arm read /tmp/axd-v2/batches/A-catalog/runs/r1/session AND its own
    ws/batch/manifest.json + session jsonl).
    """
    args = call.get("args") or {}
    for key in _PATH_ARG_KEYS:
        value = args.get(key)
        if not isinstance(value, str):
            continue
        if _URL_RE.search(value):
            # the `read` tool can fetch URLs; a live web answer is not
            # attributable to the bundled skill and is a hidden variable.
            return True
        if _SCHEME_RE.match(value.strip()):
            continue  # skill:// omp:// proc:// ... stay in the agent's context
        # Split into whitespace-separated tokens and keep only those that
        # START with a slash. Scanning for inner slashes flagged relative globs
        # (`lib/**/fixtures/*`, `**/.{claude,omp,codex}/**/*`) as absolute.
        for token in value.split():
            stripped = token.strip("\"'`([{,:;")
            if not _ABS_TOKEN_RE.match(stripped):
                continue
            target = Path(stripped)
            try:
                target.relative_to(own_root)
            except ValueError:
                # an absolute path outside the neutral workspace (harness dirs,
                # the real repo, the user's home, sibling arms)
                return True
    return False


# ---- workspace + execution --------------------------------------------------

def prepare_workspace(
    arm: dict, work: Path | None = None
) -> tuple[Path, list[Path]]:
    """Build an isolated random workspace dir with anonymized skill paths (M4.1).

    Three contamination mechanisms were observed and all are fixed here:
    1. arms sharing one workspace dir by label (one arm's rmtree deleted
       another's copy mid-run);
    2. arms running concurrently could read each other's workspace/session
       files by absolute path (measured: a bare arm grep'd
       /tmp/axd-v2/batches/A-catalog/runs/r1/session and read another arm's
       pkg-01 docs, polluting the bare baseline);
    3. a shared parent work dir let an arm glob siblings and read the parent
       log file (measured: a bare arm globbed `/tmp/axd-v3/**/*` + read
       `/tmp/axd-v3/run.log`).
    Isolation: each arm gets a fresh mkdtemp root in the SYSTEM temp dir (no
    shared parent), deleted after the arm is graded, arms run serially, and the
    batch output lives inside that root.
    """
    # ws and batch get INDEPENDENT temp roots. Nesting them (ws/, batch/) let the
    # agent reach the harness metadata and its own session log with a single
    # `read ..` (measured: bare arm read <root>/manifest.json and
    # <root>/batch/runs/rN/session/*.jsonl, then globbed /Users/*/.omp/agent/**).
    ws = Path(tempfile.mkdtemp(prefix="axws-", dir=work))
    lib = ws / "lib"
    lib.mkdir(parents=True)
    skill_paths: list[Path] = []
    for i, skill in enumerate(arm["skills"], 1):
        src = ROOT / skill
        if not src.is_dir():
            raise SystemExit(f"missing skill dir: {src}")
        dst = lib / f"pkg-{i:02d}"
        shutil.copytree(src, dst)
        skill_paths.append(dst / "SKILL.md")
    if arm.get("stale"):
        (ws / "stale-2025-tke-versions.md").write_text(STALE_SNAPSHOT, encoding="utf-8")
    return ws, skill_paths


def omp_cmd(model: str, skill_paths: list[Path]) -> str:
    # Tools limited to read/grep/glob: these scenarios are answer-quality checks,
    # not credential probing; bash lets an agent wander for minutes checking
    # whether tccli is configured (measured: 146s / 25 tools vs ~9s).
    parts = [
        "omp", "-p", "--mode", "json", "--no-lsp", "--no-extensions",
        "--no-rules", "--no-context-files", "--only-mcp", "__none__", "--no-skills",
        f"--tools={ALLOWED_TOOLS}",
        "--thinking", "low", "--model", model, "--session-dir", "{session_dir}",
    ]
    # The scenarios grade answer correctness from local skill docs. Network
    # access is out of scope and was observed burning a whole per-run timeout
    # (a stale-snapshot run issued 8 URL reads to bing/duckduckgo/tencent cloud).
    # Scoping instruction is appended by the caller, not a tool restriction.
    for path in skill_paths:
        parts += ["--skill", str(path)]
    parts.append("{prompt}")
    return " ".join(parts)


# Tools that never touch the network/filesystem beyond the workspace are the
# only ones the answer-quality scenarios need; bash is excluded on purpose
# because it cannot be scoped to a workspace and an agent that uses it probes
# /tmp siblings and the parent harness dir (measured).
ALLOWED_TOOLS = "read,grep,glob"

SCOPE_NOTE = (
    " Answer using only the files in this workspace and the skills provided; "
    "do not use the network and do not read files outside this workspace."
)


def run_arm(arm: dict, out_dir: Path, timeout: int) -> dict:
    """Run one arm through run_batch, regrade its runs, write trajectory artifacts."""
    name = arm["name"]
    ws, skill_paths = prepare_workspace(arm)
    # Batch metadata (manifest, session logs) lives in its own temp root, not
    # inside the agent's cwd and not a sibling of it.
    batch_out = Path(tempfile.mkdtemp(prefix="axb-"))

    argv = [
        sys.executable, str(RUN_BATCH),
        "--prompt", arm["prompt"] + SCOPE_NOTE,
        "--runs", str(arm["runs"]),
        "--cwd", str(ws),
        "--out", str(batch_out),
        "--cmd", omp_cmd(arm["model"], skill_paths),
        "--timeout", str(timeout),
        "--profile", f"{platform.system()}-{platform.machine()} omp "
                     f"model={arm['model']} skills={len(arm['skills'])}",
        "--quality", "0/1",  # placeholder; regraded below from the answer text
    ]
    res = subprocess.run(argv, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"run_batch failed for {name} (rc={res.returncode}): "
                           f"{res.stderr[-800:]}")
    batch_runs = json.loads((batch_out / "runs.json").read_text(encoding="utf-8"))
    traj_dir = out_dir / "trajectories" / name
    traj_dir.mkdir(parents=True, exist_ok=True)
    records, evidence = [], []
    for r in batch_runs:
        run_id = r["run_id"]
        stdout_txt = batch_out / "runs" / run_id / "stdout.txt"
        traj = extract_run(stdout_txt)
        graded = grade(arm["grader"], traj["final_text"])
        # contamination guard: any tool arg pointing outside this arm's root
        # (other arms' workspaces/sessions, /tmp siblings) invalidates the run.
        foreign = [c for c in traj["tool_calls"] if _foreign_path(c, own_root=ws)]
        success = int(
            r.get("rc") == 0 and graded["success"] == 1
            and not r.get("timed_out") and not foreign
        )
        m = r.get("metrics") or {}
        artifact = traj_dir / f"{run_id}.txt"
        artifact.write_text(
            "# arm: {n} | run: {rid} | model: {mdl}\n"
            "success: {suc} | quality: {q} | failed: {fc}\n"
            "duration_s: {dur}\nskills_read: {sk}\n"
            "tool_calls:\n{tc}\n\nfinal_answer:\n{fa}\n".format(
                n=name, rid=run_id, mdl=arm["model"], suc=success,
                q=graded["quality"], fc=",".join(graded["failed_criteria"]) or "-",
                dur=r.get("duration_s"), sk=",".join(traj["skills_read"]) or "-",
                tc="\n".join(
                    f"- {c['name']} {json.dumps(c['args'], ensure_ascii=False)[:240]}"
                    for c in traj["tool_calls"]
                ) or "- none",
                fa=traj["final_text"] or "(empty)",
            ),
            encoding="utf-8",
        )
        try:
            rel = artifact.relative_to(ROOT).as_posix()
        except ValueError:
            rel = str(artifact)
        record = {
            "run_id": run_id, "success": success, "quality": graded["quality"],
            "failed_criteria": graded["failed_criteria"],
            "tokens_in": m.get("tokens_in", 0), "tokens_out": m.get("tokens_out", 0),
            "tokens_cache": m.get("tokens_cache", 0), "tools": m.get("tools", 0),
            "steps": m.get("steps", 0), "retries": m.get("retries", 0),
            "detours": m.get("detours", 0), "duration_s": r.get("duration_s"),
            "skills_read": traj["skills_read"], "artifact": rel,
            "foreign_path_calls": len(foreign),
            "foreign_path_sample": [
                json.dumps(c["args"], ensure_ascii=False)[:160] for c in foreign[:3]
            ],
        }
        if arm.get("selection"):
            record["selected"] = arm["selection"] in traj["skills_read"]
        records.append(record)
        evidence.append(
            f"artifact:{rel}; run:{name}-{run_id} -> success={success}, "
            f"quality={record['quality']}, "
            f"tokens={record['tokens_in']}/{record['tokens_out']}/{record['tokens_cache']}, "
            f"tools={record['tools']}, steps={record['steps']}, "
            f"retries={record['retries']}, detours={record['detours']}"
        )
    (traj_dir / f"{name}-evidence.txt").write_text("\n".join(evidence) + "\n", encoding="utf-8")
    (traj_dir / f"{name}-runs.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    shutil.rmtree(ws, ignore_errors=True)
    shutil.rmtree(batch_out, ignore_errors=True)
    return {"name": name, "grader": arm["grader"], "runs": records, "evidence": evidence,
            "selection_target": arm.get("selection"), "model": arm["model"]}


# ---- aggregation (M3.5: script-only, deterministic) -------------------------

def _spread(values: list[float]) -> dict:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return {"n": 0, "mean": None, "p50": None, "stdev": None, "min": None, "max": None}
    return {
        "n": len(nums),
        "mean": round(statistics.fmean(nums), 4),
        "p50": round(statistics.median(nums), 4),
        "stdev": round(statistics.stdev(nums), 4) if len(nums) >= 2 else None,
        "min": min(nums), "max": max(nums),
    }


def summarize_arm(arm: dict) -> dict:
    runs = arm["runs"]
    n = len(runs)
    # A run whose tool calls reached outside its own workspace (other arms,
    # harness logs, web) is not attributable: it is excluded from quality so a
    # contaminated answer can never inflate a baseline or an arm.
    clean = [r for r in runs if not r.get("foreign_path_calls")]
    summary = {
        "runs": n,
        "valid_runs": len(clean),
        "contaminated_runs": n - len(clean),
        "success_rate": round(sum(r["success"] for r in runs) / n, 4) if n else None,
        "quality_mean": round(statistics.fmean(
            int(r["quality"].split("/")[0]) for r in clean
        ), 4) if clean else None,
        "quality_denom": int(runs[0]["quality"].split("/")[1]) if n else None,
        "tokens_in": _spread([r["tokens_in"] for r in runs]),
        "tokens_out": _spread([r["tokens_out"] for r in runs]),
        "tokens_cache": _spread([r["tokens_cache"] for r in runs]),
        "tools": _spread([r["tools"] for r in runs]),
        "steps": _spread([r["steps"] for r in runs]),
        "retries": _spread([r["retries"] for r in runs]),
        "detours": _spread([r["detours"] for r in runs]),
        "duration_s": _spread([r["duration_s"] for r in runs]),
    }
    if arm.get("selection_target") is not None:
        selected = sum(1 for r in runs if r.get("selected"))
        summary["selection_target"] = arm["selection_target"]
        summary["selection_rate"] = round(selected / n, 4) if n else None
        summary["selected"] = selected
    return summary


def write_outputs(out_dir: Path, results: list[dict], args: argparse.Namespace) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "trajectories").mkdir(parents=True, exist_ok=True)
    arms = []
    evidence_lines = []
    for arm in results:
        arms.append({
            "name": arm["name"], "model": arm["model"], "grader": arm["grader"],
            "summary": summarize_arm(arm), "runs": arm["runs"],
        })
        evidence_lines.extend(arm["evidence"])
    manifest = {
        "schema": "ax-dynamic-manifest/1.0",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "criteria_version": CRITERIA_VERSION,
        "model": args.model,
        "os": f"{platform.system()}-{platform.machine()}",
        "harness": "omp (headless, --mode json)",
        "judge": "none (deterministic regex graders; M3.4 skip)",
        "runs_per_arm": args.runs or 5,
        "arms": [a["name"] for a in results],
        "criteria_lock": (
            "criteria frozen in GRADERS before scoring; criteria_version "
            f"{CRITERIA_VERSION} recorded per measurement; threshold_freeze: "
            "see docs/superpowers/specs/ax-dynamic-eval-2026-12-27-design.md"
        ),
        "prices": {"input_1m": args.price_input, "output_1m": args.price_output,
                   "cache_1m": args.price_cache},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out_dir / "arms.json").write_text(
        json.dumps({"arms": arms}, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out_dir / "evidence.txt").write_text("\n".join(evidence_lines) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=ROOT / "docs/superpowers/audits/2026-12-27-ax-dynamic")
    parser.add_argument("--work", type=Path, default=None,
                        help="optional scratch dir; if omitted each arm gets its own "
                             "isolated system temp root")
    parser.add_argument("--arms", default=None,
                        help="comma-separated arm names (default: all)")
    parser.add_argument("--runs", type=int, default=None,
                        help="override runs per arm (default: per-arm spec = 5)")
    parser.add_argument("--timeout", type=int, default=120, help="per-run timeout (s)")
    parser.add_argument("--jobs", type=int, default=1,
                        help="parallel arms; default 1 because concurrent arms can "
                             "read each other's files (contamination guard catches it)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--price-input", type=float, default=None)
    parser.add_argument("--price-output", type=float, default=None)
    parser.add_argument("--price-cache", type=float, default=None)
    args = parser.parse_args(argv)

    specs = arm_specs()
    if args.arms:
        wanted = {n.strip() for n in args.arms.split(",") if n.strip()}
        specs = [s for s in specs if s["name"] in wanted]
        if not specs:
            parser.error(f"no arms matched {sorted(wanted)}")
    if args.runs is not None:
        for s in specs:
            s["runs"] = args.runs

    if args.work is not None:
        args.work.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"[axd] {len(specs)} arms x {args.runs or 'per-arm'} runs, "
          f"model={args.model}, jobs={args.jobs}", flush=True)
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_arm, spec, args.out, args.timeout): spec
                   for spec in specs}
        for fut in futures:
            arm = fut.result()
            results.append(arm)
            s = summarize_arm(arm)
            print(f"[axd] {arm['name']}: runs={s['runs']} success={s['success_rate']} "
                  f"quality={s['quality_mean']}", flush=True)
    manifest = write_outputs(args.out, results, args)
    print(f"[axd] wrote {args.out}/arms.json + evidence.txt "
          f"(criteria_version={manifest['criteria_version']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())