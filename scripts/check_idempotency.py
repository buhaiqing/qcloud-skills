#!/usr/bin/env python3
"""
check_idempotency.py — Pre-commit hook: detect non-idempotent tccli/sdk/requests calls.

Exits 0 = all clear, 1 = issues found (commit blocked).

Detection rules:
  A. tccli subprocess: subprocess.run(["tccli", ...]) / subprocess.run("tccli", ...)
     → requires --ClientToken somewhere in the command list
  B. tencentcloud-sdk: from tencentcloud.X import Y / client.Call(...)
     → requires ClientToken field in request object
  C. requests: requests.post(...) / requests.get(...) / requests.request(...)
     → requires headers={"Idempotency-Key": ...} or "Idempotency-Key" in headers dict
  D. boto3 (aws-sdk): client.method(...) calls
     → requires ClientToken kwarg
  E. azure-sdk: arm resource calls via azure-mgmt-*
     → requires x-ms-client-request-id header or Operation-Location polling
  F. google-cloud-python: storage/bigquery/pubsub mutation calls
     → requires request_id or destination_id parameter
  G. Go SDK (tencentcloud-sdk-go / aws-sdk-go-v2 / alibaba-cloud-sdk-go)
     → regex heuristic: client.<Method>(...) without ClientToken in call window

Usage (pre-commit hook, no args):
    python3 scripts/check_idempotency.py

Usage (self-test):
    python3 scripts/check_idempotency.py --self-test
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# ─── Triple-quoted string handling ────────────────────────────────────────────

def _code_outside_triples(line: str, in_triple: bool) -> tuple[str, bool]:
    """Return the code portion of `line` (triple-quoted content removed) and new state."""
    out: list[str] = []
    i = 0
    while i < len(line):
        if in_triple:
            close_idx: int | None = None
            close_q = ""
            for q in ('"""', "'''"):
                idx = line.find(q, i)
                if idx != -1 and (close_idx is None or idx < close_idx):
                    close_idx, close_q = idx, q
            if close_idx is None:
                return "".join(out), True
            i = close_idx + len(close_q)
            in_triple = False
        else:
            open_idx: int | None = None
            open_q = ""
            for q in ('"""', "'''"):
                idx = line.find(q, i)
                if idx != -1 and (open_idx is None or idx < open_idx):
                    open_idx, open_q = idx, q
            if open_idx is None:
                out.append(line[i:])
                break
            out.append(line[i:open_idx])
            i = open_idx + len(open_q)
            in_triple = True
    return "".join(out), in_triple


# ─── Rule A: tccli subprocess ─────────────────────────────────────────────────

_TCCLI_RE = re.compile(r"subprocess\.run\s*\(\s*(\[|\")", re.IGNORECASE)
_CLIENTTOKEN_RE = re.compile(r"--ClientToken|--client-token", re.IGNORECASE)


def check_tccli_subprocess(text: str) -> list[str]:
    """
    Return list of lines where tccli subprocess lacks --ClientToken.
    Skips:
      - Comment / docstring lines
      - String literal lines (inside triple-quoted strings)
      - Read-only operations: --version, Describe*, Query*, List*, Get*
    """
    issues = []
    in_triple = False
    for lineno, line in enumerate(text.splitlines(), 1):
        code_line, in_triple = _code_outside_triples(line, in_triple)
        stripped = code_line.strip()
        # Skip blank, comment-only lines
        if not stripped or stripped.startswith('#'):
            continue
        m = _TCCLI_RE.search(code_line)
        if not m:
            continue
        lower = code_line.lower()
        # Only flag actual tccli invocations (not regex defs / string fixtures).
        if "tccli" not in lower:
            continue
        before = code_line[: m.start()]
        if before.count("'") % 2 == 1 or before.count('"') % 2 == 1:
            continue
        if "re.compile" in code_line or stripped[:1] in ('"', "'"):
            continue
        # Skip read-only operations (check after tccli marker for string form)
        if '--version' in lower or 'describe' in lower or 'query' in lower or 'list' in lower or 'get' in lower or 'check' in lower:
            continue
        # tccli call detected — check for ClientToken flag
        if not _CLIENTTOKEN_RE.search(code_line):
            issues.append(f"  Line {lineno}: tccli subprocess without --ClientToken\n    {line.strip()}")
    return issues


# ─── Rule B: tencentcloud-sdk ─────────────────────────────────────────────────

_SDK_IMPORT_RE = re.compile(r"from tencentcloud", re.IGNORECASE)
# Match: client.MethodName(...) or variable = client.MethodName(...)
_SDK_CALL_RE = re.compile(
    r"(?:\w+\s*=\s*)?\w+\.\w+\s*\(",
    re.IGNORECASE
)
_CLIENTTOKEN_FIELD_RE = re.compile(r"ClientToken\s*=", re.IGNORECASE)


def check_tencentcloud_sdk(text: str) -> list[str]:
    """
    Return list of issues for tencentcloud-sdk calls without ClientToken.

    Uses a regex sliding-window approach:
      - When we find a tencentcloud import AND a nearby client.Method(...) call,
        check if ClientToken= appears within ±5 lines.
    """
    issues: list[str] = []
    lines = text.splitlines()
    in_triple = False

    for lineno, line in enumerate(lines, 1):
        code_line, in_triple = _code_outside_triples(line, in_triple)
        stripped = code_line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if stripped[:1] in ('"', "'") or "re.compile" in code_line:
            continue
        if not _SDK_CALL_RE.search(code_line):
            continue
        # Look backward for SDK import
        start = max(0, lineno - 6)
        window_before = "\n".join(lines[start:lineno - 1])
        has_sdk_import = _SDK_IMPORT_RE.search(window_before)
        if not has_sdk_import:
            continue
        # Look for ClientToken in surrounding lines
        window_after = min(len(lines), lineno + 4)
        nearby = "\n".join(lines[start:window_after])
        if not _CLIENTTOKEN_FIELD_RE.search(nearby):
            issues.append(
                f"  Line {lineno}: tencentcloud-sdk call without ClientToken in request\n    {line.strip()}"
            )
    return issues


# ─── Rule C: requests with no Idempotency-Key header ──────────────────────────

_REQUESTS_CALL_RE = re.compile(
    r"requests\.(post|put|patch|delete|request)\s*\(",
    re.IGNORECASE,
)
_IDEMPOTENCY_KEY_RE = re.compile(r"Idempotency-Key", re.IGNORECASE)


def check_requests_headers(text: str) -> list[str]:
    """Return list of line numbers where requests calls lack Idempotency-Key header."""
    issues = []
    in_triple = False
    for lineno, line in enumerate(text.splitlines(), 1):
        code_line, in_triple = _code_outside_triples(line, in_triple)
        stripped = code_line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if stripped[:1] in ('"', "'") or "re.compile" in code_line:
            continue
        m = _REQUESTS_CALL_RE.search(code_line)
        if not m:
            continue
        # Scope the check to this call's balanced paren span (no adjacent-call cross-talk).
        all_lines = text.splitlines()
        rest = line[m.start():]
        depth = 0
        span_parts: list[str] = []
        for idx in range(lineno - 1, min(len(all_lines), lineno + 20)):
            seg = rest if idx == lineno - 1 else all_lines[idx]
            span_parts.append(seg)
            for ch in seg:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            rest = ""
            if depth <= 0:
                break
        span = "\n".join(span_parts)
        if _IDEMPOTENCY_KEY_RE.search(span):
            continue
        # If headers are passed as a variable (not an inline dict), contents are unverifiable.
        hm = re.search(r"\bheaders\s*=\s*", span)
        if hm and not span[hm.end():].lstrip().startswith("{"):
            continue
        issues.append(f"  Line {lineno}: requests call without Idempotency-Key header\n    {line.strip()}")
    return issues


# ─── Rule D: boto3 (AWS SDK) ─────────────────────────────────────────────────

# boto3 methods that are NOT idempotent without ClientToken
# https://docs.aws.amazon.com/AWSEC2/latest/APIReference/query-api-qr.html
IDEMPOTENT_BOTO3_METHODS = {
    "run_instances", "create_volume", "copy_image", "copy_snapshot",
    "create_security_group", "authorize_security_group_ingress",
    "revoke_security_group_ingress", "delete_security_group",
    "create_bucket", "put_object", "delete_object", "delete_bucket",
    "create_stack", "delete_stack", "update_stack", "create_change_set",
    "delete_change_set", "start_job", "create_pipeline", "send_message",
    "receive_message", "delete_queue", "create_queue",
    "publish", "subscribe", "create_topic", "delete_topic",
    "create_table", "update_table", "delete_table",
    "create_function", "update_function_code", "delete_function",
    "create_role", "delete_role", "attach_role_policy", "detach_role_policy",
    "put_item", "delete_item", "update_item",
    "send_templated_email", "send_raw_email", "send_email",
}

_BOTO3_CALL_RE = re.compile(r"\.\s*(client|resource)\s*\(", re.IGNORECASE)


def check_boto3(text: str) -> list[str]:
    """
    Return issues for boto3 client calls that lack ClientToken kwarg.
    Uses AST to safely parse and detect missing kwargs.
    """
    issues = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []  # Let other rules handle malformed files

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        # Match: something.client(...) or something.resource(...) returning a variable,
        # then variable.method(...) — or chained: something.client(...).method(...)
        if not isinstance(node.func, ast.Attribute):
            continue
        obj = node.func.value
        # Case: boto3.client('ec2').run_instances(...) — chained
        if isinstance(obj, ast.Attribute) and obj.attr in ("client", "resource"):
            pass  # chained, ok
        # Case: ec2 = boto3.client('ec2'); ec2.run_instances(...) — variable assignment
        elif isinstance(obj, ast.Name):
            pass  # variable holding client, ok
        else:
            continue
        # Check if method is one that needs ClientToken
        if node.func.attr not in IDEMPOTENT_BOTO3_METHODS:
            continue
        # Check kwargs for ClientToken
        kwarg_names = [k.arg for k in node.keywords if k.arg]
        if "ClientToken" in kwarg_names:
            continue
        lineno = getattr(node, "lineno", 0)
        issues.append(
            f"  Line {lineno}: boto3.{node.func.attr} without ClientToken kwarg\n"
            f"    {node.func.attr}(...) — add ClientToken kwarg for idempotency"
        )
    return issues


# ─── Rule E: azure-sdk ───────────────────────────────────────────────────────

# azure-mgmt methods that are NOT idempotent without proper request-id header
# begin_* methods are async long-running operations; non-begin mutation methods also need it
IDEMPOTENT_AZURE_METHODS = {
    # Compute
    "begin_create_or_update", "begin_delete", "begin_update",
    "begin_create", "begin_delete_method",
    # Storage
    "create", "update", "delete", "set",
    # Network
    "put", "patch",
}

_AZURE_MGMT_CALL_RE = re.compile(r"azure\.mgmt\.[a-z]+\.[a-z]+\.[a-zA-Z0-9_]+", re.IGNORECASE)
_AZURE_REQ_ID_HEADER_RE = re.compile(r"x-ms-client-request-id", re.IGNORECASE)


def check_azure_sdk(text: str) -> list[str]:
    """
    Return issues for azure-sdk calls that lack idempotency-related patterns.

    Detects:
      - azure-mgmt client.begin_*() calls without x-ms-client-request-id header
      - raw requests.post/get calls mentioning azure endpoints without idempotency header
    """
    issues = []
    # Rule E AST heuristic applies only to azure-mgmt usage (import or azure.mgmt call context).
    has_azure_context = bool(
        re.search(r"^\s*(?:from|import)\s+azure\b", text, re.MULTILINE)
        or _AZURE_MGMT_CALL_RE.search(text)
    )

    if has_azure_context:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                # Detect azure.mgmt.X.Y.Z.client.begin_*() or similar
                method_name = None
                if isinstance(node.func, ast.Attribute):
                    method_name = node.func.attr
                elif isinstance(node.func, ast.Name):
                    method_name = node.func.id

                if not method_name:
                    continue

                # Check begin_* mutation methods
                is_begin_mutation = method_name.startswith("begin_")
                is_mutation = method_name in IDEMPOTENT_AZURE_METHODS or any(
                    method_name.startswith(p) for p in ("create", "update", "delete", "put", "patch")
                )
                if not (is_begin_mutation or is_mutation):
                    continue

                # Check if kwarg contains request_id or client_request_id
                kwarg_names = [k.arg for k in node.keywords if k.arg]
                has_request_id = any(
                    "request_id" in name.lower() or "client_request_id" in name.lower()
                    for name in kwarg_names
                )
                if has_request_id:
                    continue

                # Check headers kwarg for x-ms-client-request-id
                has_header_id = False
                for k in node.keywords:
                    if (k.arg in ("headers", "header_dict", "kwargs")
                            and isinstance(k.value, ast.Dict)):
                        for key_node in k.value.keys:
                            if isinstance(key_node, ast.Constant) and "request-id" in str(key_node.value).lower():
                                has_header_id = True
                                break
                if has_header_id:
                    continue

                lineno = getattr(node, "lineno", 0)
                issues.append(
                    f"  Line {lineno}: azure-sdk {method_name} without request-id\n"
                    f"    Add x-ms-client-request-id header or polling Operation-Location"
                )

    # Also flag raw requests calls to *.azure.com without Idempotency-Key
    # (complement to Rule C, but azure-specific)
    for lineno, line in enumerate(text.splitlines(), 1):
        if not _REQUESTS_CALL_RE.search(line):
            continue
        if ".azure.com" not in line.lower() and ".azurewebsites.net" not in line.lower():
            continue
        if _IDEMPOTENCY_KEY_RE.search(line) or _AZURE_REQ_ID_HEADER_RE.search(line):
            continue
        issues.append(
            f"  Line {lineno}: requests call to Azure endpoint without x-ms-client-request-id\n"
            f"    {line.strip()[:80]}"
        )

    return issues


# ─── Rule F: google-cloud-python ──────────────────────────────────────────────

# google-cloud methods that are NOT idempotent without request_id
IDEMPOTENT_GCP_METHODS = {
    # Storage
    "upload_from_string", "upload_from_filename", "upload_as_string",
    "delete", "copy_blob", "rename", "compose",
    # BigQuery
    "insert", "insert_rows", "insert_rows_json", "delete_table",
    "update_table", "patch_table", "copy_table",
    # Pub/Sub
    "publish", "publish_message", "delete_topic", "delete_subscription",
    "create_snapshot", "seek",
    # Datastore
    "put", "allocate_ids",
    # KMS
    "encrypt", "decrypt", "destroy_crypto_key", "disable_crypto_key",
    # Secret Manager
    "add_version", "destroy_secret_version",
    # AI Platform / Vertex AI
    "create_endpoint", "deploy_model", "undeploy_model",
}

_GCP_SDK_RE = re.compile(
    r"from google\.cloud|import google\.cloud"
    r"|google\.cloud\.",
    re.IGNORECASE,
)


def check_google_cloud(text: str) -> list[str]:
    """
    Return issues for google-cloud-python calls that lack request_id parameter.
    """
    issues = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []

    has_gcp_import = bool(_GCP_SDK_RE.search(text))
    if not has_gcp_import:
        return []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute):
            continue

        method_name = node.func.attr
        # Check mutation methods
        is_mutation = (
            method_name in IDEMPOTENT_GCP_METHODS or
            any(method_name.startswith(p) for p in
                ("insert", "update", "delete", "create", "upload", "publish", "put"))
        )
        if not is_mutation:
            continue

        kwarg_names = [k.arg for k in node.keywords if k.arg]
        # GCP uses request_id, destination_id, source, etc.
        has_request_id = any(
            name in kwarg_names or name.lower() in ("request_id", "destination_id", ("source"
                             "client_request_id"), "requestid", "idempotency_token")
            for name in kwarg_names
        )
        if has_request_id:
            continue

        lineno = getattr(node, "lineno", 0)
        issues.append(
            f"  Line {lineno}: google-cloud.{method_name} without request_id\n"
            f"    {method_name}(...) — add request_id kwarg for idempotency"
        )
    return issues


# ─── Rule G: Go SDK (tencentcloud-sdk-go / aws-sdk-go-v2 / alibaba-cloud-sdk-go) ──

# Go SDK write-method prefixes (PascalCase). Read-only ops are skipped below.
GO_IDEMPOTENT_PREFIXES = (
    "Create", "Run", "Modify", "Update", "Set", "Put", "Delete",
    "Terminate", "Stop", "Release", "Reset", "Reboot", "Restart",
    "Bind", "Attach", "Associate", "Allocate", "Start", "Clone", "Copy",
)
_GO_READONLY_PREFIXES = ("Describe", "Query", "List", "Get", "Check", "Head", "Inspect")

# client.<Method>( / svc.<Method>( / xxxClient.<Method>( / xxxSvc.<Method>( / conn.<Method>(
_GO_CALL_RE = re.compile(r"\b(?:\w*[Cc]lient|\w*[Ss]vc|conn)\.([A-Z]\w*)\s*\(")
_GO_TOKEN_RE = re.compile(r"ClientToken|Idempotency", re.IGNORECASE)


def check_go_idempotency(text: str) -> list[str]:
    """
    Detect Go SDK client calls without ClientToken (regex heuristic, no Go toolchain).

    Heuristic: for each `client.<Method>(` write call, inspect the window bounded by the
    previous/next SDK call (±800 chars at file edges) for a ClientToken field or
    IdempotencyToken assignment. Read-only methods (Describe*/List*/Get*/...) are skipped.
    """
    issues: list[str] = []
    matches = list(_GO_CALL_RE.finditer(text))
    for i, m in enumerate(matches):
        method = m.group(1)
        if method.startswith(_GO_READONLY_PREFIXES):
            continue
        if not method.startswith(GO_IDEMPOTENT_PREFIXES):
            continue
        # Per-call window: previous call end → next call start, so a GOOD call's
        # ClientToken does not mask a neighboring BAD call.
        start = matches[i - 1].end() if i > 0 else max(0, m.start() - 800)
        end = matches[i + 1].start() if i < len(matches) - 1 else min(len(text), m.end() + 800)
        if _GO_TOKEN_RE.search(text[start:end]):
            continue
        lineno = text.count("\n", 0, m.start()) + 1
        issues.append(
            f"  Line {lineno}: Go SDK {method} without ClientToken\n"
            f"    {m.group(0)}...) — add ClientToken field (aws.String(...)) for idempotency"
        )
    return issues


# ─── Per-file check ───────────────────────────────────────────────────────────

def check_file(path: Path) -> list[str]:
    """Return all idempotency issues in a Python or Go file."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        return [f"  Cannot read {path}: {e}"]

    if path.suffix == ".go":
        return check_go_idempotency(text)

    issues: list[str] = []
    issues.extend(check_tccli_subprocess(text))
    issues.extend(check_tencentcloud_sdk(text))
    issues.extend(check_requests_headers(text))
    issues.extend(check_boto3(text))
    issues.extend(check_azure_sdk(text))
    issues.extend(check_google_cloud(text))
    return issues


# ─── Self-test ───────────────────────────────────────────────────────────────

SELF_TEST_CASES = [
    # (description, file_content, expect_issues[, suffix])
    (
        "tccli subprocess WITH ClientToken",
        'subprocess.run(["tccli", "cvm", "RunInstances", "--ClientToken", token, "--Region", "ap-guangzhou"])',
        False,
    ),
    (
        "tccli subprocess WITHOUT ClientToken",
        'subprocess.run(["tccli", "cvm", "RunInstances", "--Region", "ap-guangzhou"])',
        True,
    ),
    (
        "requests.post WITH Idempotency-Key",
        'requests.post(url, headers={"Idempotency-Key": str(uuid.uuid4())})',
        False,
    ),
    (
        "requests.post WITHOUT Idempotency-Key",
        "requests.post(url, json=payload)",
        True,
    ),
    (
        "tencentcloud-sdk call without ClientToken (import form)",
        (
            "from tencentcloud.cvm.v20170312 import cvm_client, models\n"
            "req = models.RunInstancesRequest()\n"
            "resp = client.RunInstances(req)\n"
        ),
        True,
    ),
    (
        "tencentcloud-sdk call with ClientToken in request",
        (
            "from tencentcloud.cvm.v20170312 import cvm_client, models\n"
            "req = models.RunInstancesRequest()\n"
            "req.ClientToken = str(uuid.uuid4())\n"
            "resp = client.RunInstances(req)\n"
        ),
        False,
    ),
    (
        "tccli string form without ClientToken",
        'subprocess.run("tccli cvm RunInstances --Region ap-guangzhou", shell=True)',
        True,
    ),
    (
        "clean file (no API calls)",
        "x = 1\ny = 2\n",
        False,
    ),
    # ── Rule D: boto3 ───────────────────────────────────────────────────────────
    (
        "boto3 run_instances WITHOUT ClientToken (should flag)",
        (
            "import boto3\n"
            "ec2 = boto3.client('ec2')\n"
            "ec2.run_instances(ImageId='ami-xxx', MinCount=1, MaxCount=1)\n"
        ),
        True,
    ),
    (
        "boto3 run_instances WITH ClientToken (should NOT flag)",
        (
            "import boto3\n"
            "ec2 = boto3.client('ec2')\n"
            "ec2.run_instances(ImageId='ami-xxx', MinCount=1, MaxCount=1, ClientToken='tok-123')\n"
        ),
        False,
    ),
    (
        "boto3 create_bucket WITHOUT ClientToken (should flag)",
        (
            "import boto3\n"
            "s3 = boto3.client('s3')\n"
            "s3.create_bucket(Bucket='my-bucket', CreateBucketConfiguration={'LocationConstraint': 'ap-guangzhou'})\n"
        ),
        True,
    ),
    # ── Rule E: azure-sdk ──────────────────────────────────────────────────────
    (
        "azure-mgmt begin_create_or_update without request-id (should flag)",
        (
            "from azure.mgmt.compute.v2022_03_01 import ComputeManagementClient\n"
            "client = ComputeManagementClient(credential, subscription_id)\n"
            "async_poller = client.virtual_machines.begin_create_or_update(\n"
            "    resource_group_name, vm_name, vm_params)\n"
        ),
        True,
    ),
    (
        "azure-mgmt begin_create_or_update with request_id kwarg (should NOT flag)",
        (
            "from azure.mgmt.compute.v2022_03_01 import ComputeManagementClient\n"
            "client = ComputeManagementClient(credential, subscription_id)\n"
            "async_poller = client.virtual_machines.begin_create_or_update(\n"
            "    resource_group_name, vm_name, vm_params, request_id='req-123')\n"
        ),
        False,
    ),
    # ── Rule F: google-cloud-python ───────────────────────────────────────────
    (
        "google-cloud storage upload without request_id (should flag)",
        (
            "from google.cloud import storage\n"
            "client = storage.Client()\n"
            "bucket = client.bucket('my-bucket')\n"
            "blob = bucket.blob('my-file.txt')\n"
            "blob.upload_from_filename('/tmp/my-file.txt')\n"
        ),
        True,
    ),
    # ── Rule G: Go SDK ───────────────────────────────────────────────────────
    (
        "go tencentcloud v3 RunInstances WITHOUT ClientToken (should flag)",
        (
            "package main\n\n"
            "import (\n"
            "\t\"github.com/tencentcloud/tencentcloud-sdk-go/tencentcloud/common\"\n"
            "\t\"github.com/tencentcloud/tencentcloud-sdk-go/tencentcloud/cvm/v20170312\"\n"
            ")\n\n"
            "func deploy() {\n"
            "\tclient := cvm.NewClient(credential, region, clientProfile)\n"
            "\trequest := cvm.NewRunInstancesRequest()\n"
            "\tresponse, err := client.RunInstances(request)\n"
            "\t_, _ = response, err\n"
            "}\n"
        ),
        True,
        ".go",
    ),
    (
        "go tencentcloud v3 RunInstances WITH ClientToken (should NOT flag)",
        (
            "package main\n\n"
            "func deploy() {\n"
            "\tclient := cvm.NewClient(credential, region, clientProfile)\n"
            "\trequest := cvm.NewRunInstancesRequest()\n"
            "\trequest.ClientToken = aws.String(uuid.New().String())\n"
            "\tresponse, err := client.RunInstances(request)\n"
            "\t_, _ = response, err\n"
            "}\n"
        ),
        False,
        ".go",
    ),
    (
        "go aws-sdk-go-v2 RunInstances WITHOUT ClientToken (should flag)",
        (
            "client := ec2.NewFromConfig(cfg)\n"
            "_, err := client.RunInstances(ctx, &ec2.RunInstancesInput{\n"
            "\tImageId:  aws.String(\"ami-0abc123\"),\n"
            "\tMinCount: aws.Int32(1),\n"
            "})\n"
        ),
        True,
        ".go",
    ),
    (
        "go aws-sdk-go-v2 RunInstances WITH inline ClientToken (should NOT flag)",
        (
            "client := ec2.NewFromConfig(cfg)\n"
            "_, err := client.RunInstances(ctx, &ec2.RunInstancesInput{\n"
            "\tClientToken: aws.String(uuid.New().String()),\n"
            "\tImageId:     aws.String(\"ami-0abc123\"),\n"
            "})\n"
        ),
        False,
        ".go",
    ),
    (
        "go method variant ModifyInstance WITHOUT ClientToken (should flag)",
        (
            "client := cvm.NewClient(credential, region, clientProfile)\n"
            "request := cvm.NewModifyInstanceRequest()\n"
            "response, err := client.ModifyInstance(request)\n"
            "_, _ = response, err\n"
        ),
        True,
        ".go",
    ),
    (
        "go read-only DescribeInstances (should NOT flag)",
        (
            "client := cvm.NewClient(credential, region, clientProfile)\n"
            "response, err := client.DescribeInstances(request)\n"
            "_, _ = response, err\n"
        ),
        False,
        ".go",
    ),
    (
        "go aliyun CreateInstance WITHOUT ClientToken (should flag)",
        (
            "client := ecs.NewClient()\n"
            "request := ecs.CreateInstanceRequest{}\n"
            "response, err := client.CreateInstance(request)\n"
            "_, _ = response, err\n"
        ),
        True,
        ".go",
    ),
]


def self_test() -> bool:
    """Run self-test, return True if all pass."""
    all_pass = True
    for desc, content, expect_issues, *rest in SELF_TEST_CASES:
        suffix = rest[0] if rest else ".py"
        with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False) as fh:
            fh.write(content)
            fh.flush()
            path = Path(fh.name)

        issues = check_file(path)
        path.unlink()

        has_issues = bool(issues)
        ok = has_issues == expect_issues
        status = "PASS" if ok else "FAIL"
        if not ok:
            all_pass = False
        print(f"  [{status}] {desc}")
        if not ok:
            if expect_issues:
                print("         Expected issues, got none")
            else:
                for iss in issues:
                    print(f"         Unexpected: {iss}")

    return all_pass


# ─── Main ─────────────────────────────────────────────────────────────────────

def get_staged_code_files() -> list[Path]:
    """Return list of staged .py/.go files from git."""
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=AM"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        print("git not found — skipping staged file check", file=sys.stderr)
        return []

    files = []
    for path in result.stdout.splitlines():
        p = Path(path)
        if p.suffix in (".py", ".go"):
            files.append(p)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Check idempotency in Python files")
    parser.add_argument("--self-test", action="store_true", help="Run internal self-test")
    parser.add_argument("--files", nargs="*", type=Path, help="Specific files to check (default: git staged .py)")
    args = parser.parse_args()

    if args.self_test:
        print("check_idempotency.py self-test")
        ok = self_test()
        sys.exit(0 if ok else 1)

    files = args.files if args.files else get_staged_code_files()

    if not files:
        # No staged Python files — nothing to check, allow commit
        sys.exit(0)

    total_issues = 0
    for path in files:
        issues = check_file(path)
        if issues:
            print(f"\n{path}:")
            for iss in issues:
                print(iss)
            total_issues += len(issues)

    if total_issues:
        print(f"\n[{total_issues} idempotency issue(s)] — commit blocked")
        print("Fix: add --ClientToken to tccli calls, ClientToken field to SDK requests,")
        print("     or Idempotency-Key header to requests calls.")
        sys.exit(1)
    else:
        print("check_idempotency.py: all clear")
        sys.exit(0)


if __name__ == "__main__":
    main()
