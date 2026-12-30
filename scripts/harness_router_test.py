#!/usr/bin/env python3
"""Unit tests for Phase 4 runtime router (harness_router)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_skill_registry
import harness_router

# Two-skill registry where each skill is matched by distinct tokens, so the
# owning-skill ground truth is unambiguous (no alphabetical tie-break involved).
TWO_SKILLS = {
    "skills": [
        {"name": "qcloud-cvm-ops", "intent_keywords": ["RunCvmInstance"]},
        {"name": "qcloud-cdb-ops", "intent_keywords": ["DescribeDbCluster"]},
    ]
}


class HarnessRouterTest(unittest.TestCase):
    def test_router_selects_top1_in_memory(self) -> None:
        registry = {
            "skills": [
                {
                    "name": "qcloud-cvm-ops",
                    "cli_applicability": "dual-path",
                    "description": "CVM `DescribeInstances` `RunInstances`",
                    "intent_keywords": ["DescribeInstances", "RunInstances"],
                    "path": "qcloud-cvm-ops",
                    "delegate_to": "",
                },
                {
                    "name": "qcloud-cdb-ops",
                    "cli_applicability": "dual-path",
                    "description": "CDB `DescribeDBInstances`",
                    "intent_keywords": ["DescribeDBInstances"],
                    "path": "qcloud-cdb-ops",
                    "delegate_to": "",
                },
            ]
        }
        result = harness_router.select_top1(registry, "describe my CVM instances")
        self.assertEqual(result["top1_skill"], "qcloud-cvm-ops")

    def test_router_selects_cvm_on_real_registry(self) -> None:
        """L5/L6: prove the algorithm ranks cvm first for a clear cvm query
        (token-overlap on 'describe'+'instances'), not just that it returns
        *a* name. Guards against vacuous ranking. The companion confusion-matrix
        test asserts the metric is meaningfully > 0 across the full eval set."""
        registry = build_skill_registry.build()
        top = harness_router.select_top1(registry, "describe my CVM instances")["top1_skill"]
        self.assertEqual(top, "qcloud-cvm-ops", f"clear cvm query -> {top}")

    def test_confusion_matrix_from_eval_queries(self) -> None:
        registry = build_skill_registry.build()
        eval_path = ROOT / "qcloud-cvm-ops" / "assets" / "eval_queries.json"
        if not eval_path.exists():
            self.skipTest(f"eval fixture missing: {eval_path}")
        eval_queries = json.loads(eval_path.read_text())
        result = harness_router.confusion_matrix(registry, eval_queries, "qcloud-cvm-ops")
        for key in ("top1_accuracy", "misdelegation", "fallback"):
            self.assertIn(key, result)
            self.assertIsInstance(result[key], float)
            self.assertGreaterEqual(result[key], 0.0)
            self.assertLessEqual(result[key], 1.0)
        # L5/L6: the matrix must be meaningful, not vacuous zeros. cvm's own
        # positive eval queries should route to cvm (top1_accuracy > 0).
        self.assertGreater(
            result["top1_accuracy"], 0.0,
            "cvm positive queries must route to cvm (non-vacuous accuracy)",
        )

    # --- ground truth is the owning skill, not a per-item `intent` key ---

    def test_confusion_matrix_without_intent_field_is_not_constant(self) -> None:
        """L5/L8: 29 of 31 eval_queries.json carry no `intent` key. The metric
        must still measure something (previously it was a structural 0.0)."""
        eval_queries = [
            {"query": "run cvm instance", "should_trigger": True},
            {"query": "cvm instance please", "should_trigger": True},
            {"query": "describe db cluster", "should_trigger": False},
        ]
        self.assertFalse(any("intent" in q for q in eval_queries))
        result = harness_router.confusion_matrix(TWO_SKILLS, eval_queries, "qcloud-cvm-ops")
        self.assertEqual(result["top1_accuracy"], 1.0)  # both positives land on cvm
        self.assertEqual(result["misdelegation"], 0.0)  # the negative lands on cdb

    def test_unmatched_query_returns_empty_top1(self) -> None:
        """L6: no silent alphabet fallback — an unmatched query routes nowhere
        rather than to whichever skill sorts first."""
        result = harness_router.select_top1(TWO_SKILLS, "write me a poem")
        self.assertEqual(result["top1_skill"], "")
        self.assertEqual(result["score"], 0)
        # The old bug returned the alphabetically-first skill here.
        self.assertNotEqual(result["top1_skill"], "qcloud-cdb-ops")
        self.assertEqual(result["candidates"], ["qcloud-cvm-ops", "qcloud-cdb-ops"])

    def test_negative_query_matching_owner_counts_as_misdelegation(self) -> None:
        """A negative query that DOES route to the owning skill is a false
        positive and must be counted as misdelegation."""
        eval_queries = [
            {"query": "run cvm instance", "should_trigger": True},
            {"query": "cvm instance for my blog", "should_trigger": False},
            {"query": "cvm instance again", "should_trigger": False},
        ]
        result = harness_router.confusion_matrix(TWO_SKILLS, eval_queries, "qcloud-cvm-ops")
        self.assertEqual(result["top1_accuracy"], 1.0)
        self.assertEqual(result["misdelegation"], 1.0)

    # --- unmeasured arms must not be reported as measured zeros ---

    def test_arms_without_items_are_unmeasured_not_zero(self) -> None:
        """A file with no negatives cannot pin misdelegation at 0.0 (the old
        `if neg else 0.0` reported a vacuous zero the gate then averaged in),
        and a file with no positives cannot pin top1_accuracy."""
        positives_only = [{"query": "run cvm instance", "should_trigger": True}]
        result = harness_router.confusion_matrix(TWO_SKILLS, positives_only, "qcloud-cvm-ops")
        self.assertIsNone(result["misdelegation"])
        self.assertEqual(result["top1_accuracy"], 1.0)
        self.assertEqual((result["positives"], result["negatives"]), (1, 0))

        negatives_only = [{"query": "cvm instance for my blog", "should_trigger": False}]
        result = harness_router.confusion_matrix(TWO_SKILLS, negatives_only, "qcloud-cvm-ops")
        self.assertIsNone(result["top1_accuracy"])
        self.assertEqual(result["misdelegation"], 1.0)

    def test_fallback_is_measured_not_a_vacuous_constant(self) -> None:
        """fallback used to be a hardcoded 0.0 that nothing read. With
        select_top1 returning "" on no overlap it is the share of queries that
        route nowhere — the router's most informative number."""
        eval_queries = [
            {"query": "run cvm instance", "should_trigger": True},
            {"query": "describe db cluster", "should_trigger": False},
            {"query": "write me a poem", "should_trigger": False},
            {"query": "cook me dinner", "should_trigger": False},
        ]
        result = harness_router.confusion_matrix(TWO_SKILLS, eval_queries, "qcloud-cvm-ops")
        self.assertEqual(result["fallback"], 0.5)  # 2 of 4 route nowhere
        self.assertNotEqual(result["fallback"], 0.0)
        # ...and it is genuinely non-zero on the real corpus (all-negatives or
        # all-matched fixtures could still hide a constant-zero bug).
        registry = build_skill_registry.build()
        eval_path = ROOT / "qcloud-cvm-ops" / "assets" / "eval_queries.json"
        if eval_path.exists():
            real = harness_router.confusion_matrix(
                registry, json.loads(eval_path.read_text()), "qcloud-cvm-ops")
            self.assertGreater(real["fallback"], 0.0)


    def test_chinese_query_routes_to_owner_via_trigger_phrases(self) -> None:
        """KPI#7: natural-language Chinese queries now reach the owning skill
        through its frontmatter trigger phrases (previously 48% routed nowhere)."""
        registry = build_skill_registry.build()
        cvm = harness_router.select_top1(registry, "帮我创建一个CVM实例")
        self.assertEqual(cvm["top1_skill"], "qcloud-cvm-ops", cvm)
        self.assertGreater(cvm["score"], 0)
        cdn = harness_router.select_top1(registry, "配置一下CDN域名")
        self.assertEqual(cdn["top1_skill"], "qcloud-cdn-ops", cdn)
        self.assertGreater(cdn["score"], 0)
        # Pure-CJK queries have no ASCII product alias to fall back on, so only
        # the trigger-phrase signal can route them.
        cam = harness_router.select_top1(registry, "帮我配置访问管理用户")
        self.assertEqual(cam["top1_skill"], "qcloud-cam-ops", cam)
        self.assertGreater(cam["score"], 0)

    def test_skill_without_intent_keywords_routes_via_trigger_phrases(self) -> None:
        """A skill with no intent_keywords at all is still routable via its
        frontmatter trigger phrases (no repo files needed)."""
        registry = {
            "skills": [
                {
                    "name": "qcloud-cam-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["CAM", "访问管理"],
                }
            ]
        }
        r = harness_router.select_top1(registry, "帮我查看访问管理里的用户")
        self.assertEqual(r["top1_skill"], "qcloud-cam-ops")
        # A CJK trigger scores its length (访问管理 = 4 chars): a specific term
        # must outweigh a generic one (服务 = 2 chars) for the same query.
        self.assertEqual(r["score"], 4)

    def test_trigger_score_cjk_ascii_and_nonmatch(self) -> None:
        # CJK fragment matches as a substring of the query's CJK text
        self.assertGreater(
            harness_router._trigger_score("访问管理", set(), "帮我查看访问管理用户"), 0
        )
        # ASCII whole-word match ('cvm' in q_words)
        self.assertEqual(harness_router._trigger_score("CVM", {"cvm"}, ""), 1)
        self.assertEqual(harness_router._trigger_score("CVM", {"cvms"}, ""), 0)
        # non-matching phrase scores 0
        self.assertEqual(harness_router._trigger_score("CAM", {"cvm"}, "中文"), 0)

    def test_shared_product_alias_is_not_a_signal_unique_alias_is(self) -> None:
        shared = {
            "skills": [
                {"name": "qcloud-vpc-ops", "intent_keywords": [], "trigger_phrases": [], "product_name": "vpc"},
                {"name": "qcloud-ccn-ops", "intent_keywords": [], "trigger_phrases": [], "product_name": "vpc"},
            ]
        }
        # alias shared by two skills -> neither wins on the alias alone
        r = harness_router.select_top1(shared, "vpc")
        self.assertEqual(r["top1_skill"], "", r)
        unique = {
            "skills": [
                {"name": "qcloud-cdn-ops", "intent_keywords": [], "trigger_phrases": [], "product_name": "cdn"},
                {"name": "qcloud-cvm-ops", "intent_keywords": [], "trigger_phrases": [], "product_name": "cvm"},
            ]
        }
        r = harness_router.select_top1(unique, "cdn")
        self.assertEqual(r["top1_skill"], "qcloud-cdn-ops", r)

    def test_unmatched_query_with_trigger_phrases_still_returns_empty(self) -> None:
        """Trigger phrases do not introduce a silent alphabetical fallback."""
        registry = {
            "skills": [
                {"name": "qcloud-cam-ops", "intent_keywords": [], "trigger_phrases": ["CAM"]},
                {"name": "qcloud-cvm-ops", "intent_keywords": [], "trigger_phrases": ["CVM"]},
            ]
        }
        r = harness_router.select_top1(registry, "write me a poem")
        self.assertEqual(r["top1_skill"], "")
        self.assertEqual(r["score"], 0)

    # --- routable_skill_names: the definition the KPI#7 gate averages over ---

    def test_routable_includes_intent_keywords_only(self) -> None:
        registry = {"skills": [{"name": "a", "intent_keywords": ["RunInstances"]}]}
        self.assertEqual(harness_router.routable_skill_names(registry), {"a"})

    def test_routable_includes_trigger_phrases_only(self) -> None:
        registry = {"skills": [{"name": "a", "intent_keywords": [], "trigger_phrases": ["云服务器"]}]}
        self.assertEqual(harness_router.routable_skill_names(registry), {"a"})

    def test_routable_includes_unique_product_alias(self) -> None:
        registry = {
            "skills": [
                {"name": "a", "intent_keywords": [], "trigger_phrases": [], "product_name": "cdn"},
                {"name": "b", "intent_keywords": [], "trigger_phrases": [], "product_name": "cvm"},
            ]
        }
        self.assertEqual(harness_router.routable_skill_names(registry), {"a", "b"})

    def test_routable_excludes_shared_product_alias(self) -> None:
        registry = {
            "skills": [
                {"name": "a", "intent_keywords": [], "trigger_phrases": [], "product_name": "vpc"},
                {"name": "b", "intent_keywords": [], "trigger_phrases": [], "product_name": "vpc"},
            ]
        }
        self.assertEqual(harness_router.routable_skill_names(registry), set())

    def test_routable_excludes_skill_with_no_signals(self) -> None:
        registry = {
            "skills": [
                {"name": "a", "intent_keywords": [], "trigger_phrases": [], "product_name": ""},
            ]
        }
        self.assertEqual(harness_router.routable_skill_names(registry), set())

    # --- foreign-cloud guard: another provider's query owns no Tencent skill ---

    def test_foreign_cloud_query_is_not_routed_to_tencent_skill(self) -> None:
        """A query naming another cloud provider (without naming Tencent) owns
        no Tencent skill, so shared generic words ('cloud', 'instance') must not
        leak it. A query naming both providers (migration) still routes, and a
        plain Tencent query is unaffected."""
        registry = {
            "skills": [
                {
                    "name": "qcloud-cvm-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["Tencent Cloud instance", "CVM"],
                },
            ]
        }
        for q in ("My Alibaba Cloud ECS instance is slow", "AWS EC2 instance creation"):
            r = harness_router.select_top1(registry, q)
            self.assertEqual(r["top1_skill"], "", q)
            self.assertEqual(r["score"], 0, q)
            self.assertEqual(r["candidates"], ["qcloud-cvm-ops"])
        # Positive controls: naming Tencent (vendor or its product line) keeps
        # the route (migration), and a plain Tencent query is unchanged.
        for q in (
            "Migrate my Alibaba Cloud instance to Tencent Cloud",
            "Migrate from AWS EC2 to CVM",
            "Create a Tencent Cloud instance",
        ):
            r = harness_router.select_top1(registry, q)
            self.assertEqual(r["top1_skill"], "qcloud-cvm-ops", q)
            self.assertGreater(r["score"], 0, q)

    def test_foreign_cloud_guard_ignores_azure_identity_context(self) -> None:
        """'Azure AD' / 'Azure DevOps' are identity integrations a CAM query
        legitimately mentions; the guard must not block them as foreign-cloud
        resource queries."""
        registry = {
            "skills": [
                {
                    "name": "qcloud-cam-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["CAM", "SAML", "SSO", "OIDC", "role"],
                },
            ]
        }
        for q in (
            "Configure SAML SSO with Azure AD for our team",
            "Set up OIDC role for Azure DevOps in CAM",
        ):
            r = harness_router.select_top1(registry, q)
            self.assertEqual(r["top1_skill"], "qcloud-cam-ops", q)
            # Azure as a resource provider is still blocked.
        r = harness_router.select_top1(registry, "Azure VM SAML role setup")
        self.assertEqual(r["top1_skill"], "", r)

    def test_foreign_cloud_guard_holds_on_real_registry(self) -> None:
        registry = build_skill_registry.build()
        for q in (
            "My Alibaba Cloud ECS instance is slow",
            "AWS EC2 instance creation",
            "阿里云账单对一下",
        ):
            self.assertEqual(
                harness_router.select_top1(registry, q)["top1_skill"], "", q
            )
        # Migration queries that name a Tencent product line still route (the
        # migration vocabulary now owns the data-migration phrasing).
        self.assertEqual(
            harness_router.select_top1(registry, "将阿里云OSS数据迁移到COS")["top1_skill"],
            "qcloud-migration-ops",
        )
        self.assertEqual(
            harness_router.select_top1(registry, "Migrate from AWS EC2 to CVM")["top1_skill"],
            "qcloud-cvm-ops",
        )

    def test_vendor_only_cjk_fragment_scores_zero(self) -> None:
        """A vendor prefix ('腾讯云') inside a trigger phrase is not a product
        discriminator: '腾讯云CKafka' must not score from '腾讯云' alone, while a
        query naming the product still routes through the product's own phrase."""
        self.assertEqual(
            harness_router._trigger_score("腾讯云CKafka", set(), "腾讯云部署"), 0
        )
        self.assertGreater(
            harness_router._trigger_score("腾讯云CKafka", {"kafka"}, "腾讯云部署"), 0
        )

    def test_vendor_prefixed_real_queries_route_to_product(self) -> None:
        """Real-registry teeth: the vendor fragment alone must not hand
        vendor-prefixed product queries (VPC / cvm) to qcloud-ckafka-ops."""
        registry = build_skill_registry.build()
        self.assertEqual(
            harness_router.select_top1(registry, "创建一个腾讯云VPC")["top1_skill"],
            "qcloud-vpc-ops",
        )
        self.assertEqual(
            harness_router.select_top1(registry, "在腾讯云部署一个服务器")["top1_skill"],
            "qcloud-cvm-ops",
        )

    def test_tencent_cloud_lb_instance_routes_to_clb_not_cvm(self) -> None:
        """Round 2 accepted regression: clb must own its own 'Tencent Cloud LB'
        query even though cvm's phrases also match 'cloud' and 'instance'."""
        registry = build_skill_registry.build()
        r = harness_router.select_top1(registry, "Create a Tencent Cloud LB instance")
        self.assertEqual(r["top1_skill"], "qcloud-clb-ops", r)

    def test_round4_vocabulary_routes_low_skills(self) -> None:
        """Representative misses fixed by the Round 4 trigger vocabulary (one
        per edited skill family; each phrase is worded from the skill's own
        SKILL.md concept list, not copied from the eval file)."""
        registry = build_skill_registry.build()
        cases = {
            "Create a logset for application logs": "qcloud-cls-ops",
            "Create a log topic in my logset": "qcloud-cls-ops",
            "List all logsets in my account": "qcloud-cls-ops",
            "配置防盗链": "qcloud-cdn-ops",
            "账户余额还有多少": "qcloud-finops-ops",
            "在命名空间 ns-prod 下新建一个 topic": "qcloud-tdmq-ops",
            "配置服务间 mTLS": "qcloud-service-mesh-ops",
            "Check pre-cache image task status for image img-default-python311": "qcloud-agsx-ops",
        }
        for q, want in cases.items():
            got = harness_router.select_top1(registry, q)["top1_skill"]
            self.assertEqual(got, want, q)

    def test_cdn_certificate_trigger_does_not_steal_ssl_query(self) -> None:
        """CDN's bare '证书' trigger gets its own CDN certificate query without
        taking the SSL skill's HTTPS-certificate query (adding 'HTTPS 证书'
        instead broke that ssl item, so the bare form is the tested choice)."""
        registry = build_skill_registry.build()
        self.assertEqual(
            harness_router.select_top1(
                registry, "Enable HTTPS on my CDN with SSL cert"
            )["top1_skill"],
            "qcloud-ssl-ops",
        )
        self.assertEqual(
            harness_router.select_top1(registry, "配置CDN的HTTPS证书")["top1_skill"],
            "qcloud-cdn-ops",
        )

    def test_acronym_tail_brand_not_split_into_pronoun_or_sql(self) -> None:
        """'MySQL' split into {'my','sql'} scored on any query containing the
        pronoun 'my' (stealing CVM 'Start my stopped instance...' and 'My
        instance is stuck...') and on PostgreSQL queries via 'sql'. Brands
        ending in an all-caps acronym must stay one token."""
        self.assertEqual(harness_router._ascii_words("MySQL"), {"mysql"})
        self.assertEqual(harness_router._ascii_words("PostgreSQL"), {"postgresql"})
        # Explicit literal token sets (not built by _ascii_words) so cross-
        # matching assertions do not depend on the query-side tokenizer.
        self.assertEqual(harness_router._trigger_score("MySQL", {"my", "instance"}, ""), 0)
        self.assertEqual(harness_router._trigger_score("MySQL", {"sql", "postgresql"}, ""), 0)
        # Non-brand CamelCase API names and spaced-brand triggers must split
        # EXACTLY as before (guards general trailing-acronym merging that broke
        # 'EnableSSL' and 'Rocket MQ' during review).
        self.assertEqual(harness_router._ascii_words("EnableSSL"), {"enable", "ssl"})
        self.assertEqual(
            harness_router._ascii_words("DescribeDBInstances"),
            {"describe", "db", "instances"},
        )
        self.assertEqual(
            harness_router._ascii_words("CreateAPIKey"), {"create", "api", "key"}
        )

        registry = build_skill_registry.build()
        self.assertEqual(
            harness_router.select_top1(
                registry, "Start my stopped instance ins-xxx"
            )["top1_skill"],
            "qcloud-cvm-ops",
        )
        self.assertEqual(
            harness_router.select_top1(
                registry, "Enable SSL on my PostgreSQL instance"
            )["top1_skill"],
            "qcloud-postgres-ops",
        )
        # Non-brand API / spaced-brand probes unchanged from baseline.
        self.assertEqual(
            harness_router.select_top1(
                registry, "EnableSSL on my load balancer"
            )["top1_skill"],
            "qcloud-ssl-ops",
        )
        self.assertEqual(
            harness_router.select_top1(registry, "Rocket MQ cluster")["top1_skill"],
            "qcloud-tdmq-ops",
        )

    def test_cvm_snapshot_trigger_routes_without_cbs_steal(self) -> None:
        """CVM's 'snapshot backup' concept (in its SKILL.md description) wins
        CVM-instance snapshot queries WITHOUT Goodhart-stealing CBS disk/SSD
        queries that never reach eval_queries.json (GCL held-out probes showed
        bare 'SSD', 'disk size' and 'attach ssd' all steal CBS queries)."""
        registry = build_skill_registry.build()
        cases = {
            "Create a snapshot backup for my instance": "qcloud-cvm-ops",
            # CBS positives that must stay with CBS.
            "Attach disk disk-xxx to instance ins-xxx": "qcloud-cbs-ops",
            "Expand disk disk-xxx to 500GB": "qcloud-cbs-ops",
            "Create a snapshot backup for my cloud disk": "qcloud-cbs-ops",
            # Held-out (non-eval) CBS SSD probes — must never route to CVM.
            "Create an SSD cloud disk for my database": "qcloud-cbs-ops",
            "Create a 200GB SSD cloud disk in Guangzhou": "qcloud-cbs-ops",
            "Expand the SSD disk size": "qcloud-cbs-ops",
            "Attach an SSD cloud disk to my instance": "qcloud-cbs-ops",
            "Attach an SSD cloud disk to instance ins-xxx": "qcloud-cbs-ops",
            "Attach an SSD disk to instance ins-xxx": "qcloud-cbs-ops",
            "Create a Tencent Cloud LB instance": "qcloud-clb-ops",
        }
        for q, want in cases.items():
            got = harness_router.select_top1(registry, q)["top1_skill"]
            self.assertEqual(got, want, q)

    # --- routing_signals preferred over eval-derived intent_keywords ---

    def test_select_top1_prefers_routing_signals_over_intent_keywords(self) -> None:
        """A's eval-derived intent_keywords must not score; its metadata-only
        routing_signals is empty, so B's routing_signals wins."""
        registry = {
            "skills": [
                {
                    "name": "qcloud-a-ops",
                    "intent_keywords": ["RunInstances"],
                    "routing_signals": [],
                },
                {
                    "name": "qcloud-b-ops",
                    "intent_keywords": [],
                    "routing_signals": ["DescribeInstances"],
                },
            ]
        }
        r = harness_router.select_top1(registry, "describe instances")
        self.assertEqual(r["top1_skill"], "qcloud-b-ops", r)

        # Discriminating tie case: if intent_keywords were still scored, A
        # (alphabetically first) would win; preferring an empty routing_signals
        # keeps A at 0 so B wins.
        registry2 = {
            "skills": [
                {
                    "name": "qcloud-a-ops",
                    "intent_keywords": ["DescribeInstances"],
                    "routing_signals": [],
                },
                {
                    "name": "qcloud-b-ops",
                    "intent_keywords": [],
                    "routing_signals": ["DescribeInstances"],
                },
            ]
        }
        r2 = harness_router.select_top1(registry2, "describe instances")
        self.assertEqual(r2["top1_skill"], "qcloud-b-ops", r2)

    # --- CJK specificity: longer term outranks a generic short one ---

    def test_ascii_overlap_is_normalised_by_keyword_length(self) -> None:
        """A long API name sharing ONE word with the query must not tie with the
        product name: 'DescribeDBInstances' vs 'describe my CVM instances' is
        1/2 after dropping the generic verb, while 'CVM' is 1/1. Raw counting
        tied them and the alphabetical tie-break picked qcloud-cdb-ops."""
        registry = {
            "skills": [
                {"name": "qcloud-cdb-ops", "routing_signals": ["DescribeDBInstances"],
                 "intent_keywords": [], "trigger_phrases": []},
                {"name": "qcloud-cvm-ops", "routing_signals": [],
                 "intent_keywords": [], "trigger_phrases": ["CVM"]},
            ]
        }
        top = harness_router.select_top1(registry, "describe my CVM instances")["top1_skill"]
        self.assertEqual(top, "qcloud-cvm-ops", f"product name must beat a shared word, got {top}")

    def test_cjk_longer_term_outranks_generic_term(self) -> None:
        registry = {
            "skills": [
                {
                    "name": "qcloud-aaa-service-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["服务"],
                },
                {
                    "name": "qcloud-zzz-server-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["云服务器"],
                },
            ]
        }
        r = harness_router.select_top1(registry, "我要创建一台云服务器")
        self.assertEqual(r["top1_skill"], "qcloud-zzz-server-ops", r)
        self.assertGreater(r["score"], 2)

    def test_single_cjk_character_trigger_scores_zero(self) -> None:
        self.assertEqual(harness_router._trigger_score("库", set(), "修改数据库密码"), 0)
        # Positive control: the full term still matches.
        self.assertGreater(harness_router._trigger_score("数据库", set(), "修改数据库密码"), 0)
        registry = {
            "skills": [
                {"name": "qcloud-cdb-ops", "intent_keywords": [], "trigger_phrases": ["库"]}
            ]
        }
        r = harness_router.select_top1(registry, "修改数据库密码")
        self.assertEqual(r["top1_skill"], "")

    def test_cjk_line_wrap_space_is_removed(self) -> None:
        # The wrap artefact is removed BEFORE fragmenting, so the phrase is one
        # 4-char term (云数据库), not 云数据 (3 chars) + a dropped 库.
        self.assertEqual(
            harness_router._trigger_score("云数据 库 MySQL", set(), "云数据库"), 4
        )
        # Ranking teeth: with the wrap removed the specific 4-char skill beats
        # the 3-char prefix skill; without it both score 3, the tie goes to the
        # alphabetically-first qcloud-aaa skill, and this assertion fails.
        registry = {
            "skills": [
                {
                    "name": "qcloud-aaa-fragment-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["云数据"],
                },
                {
                    "name": "qcloud-zzz-wrapped-ops",
                    "intent_keywords": [],
                    "trigger_phrases": ["云数据 库"],
                },
            ]
        }
        r = harness_router.select_top1(registry, "帮我查看云数据库状态")
        self.assertEqual(r["top1_skill"], "qcloud-zzz-wrapped-ops", r)
        self.assertEqual(r["score"], 4)

    def test_generic_api_token_suppression_keeps_products_distinct(self) -> None:
        """'api' is a generic token: with it scored, apigw's 'API 网关' /
        'API Gateway' / 'API' triggers summed 2.5 on any 'API' query and stole
        CloudBase / AGSX API-key queries. Suppressing the match must keep the
        phrase denominator ('API Gateway' -> 0.5 on gateway-only queries) so
        neighbouring skills are not robbed."""
        registry = build_skill_registry.build()
        cases = {
            # Fixed: distinctive product triggers beat the generic 'api' token.
            "List CloudBase API keys": "qcloud-cloudbase-ops",
            "Show me my AGSX API key ak-1234567890abcdef": "qcloud-agsx-ops",
            "List AGSX API keys and delete key ak-old123 after confirmation": "qcloud-agsx-ops",
            # Anti-steal: apigw must keep its own queries.
            "Create an API Gateway with a usage plan": "qcloud-apigw-ops",
            "Configure a custom domain for API Gateway": "qcloud-apigw-ops",
            "API 网关 限流配置": "qcloud-apigw-ops",
            # Non-regression for neighbours sharing 'API'-adjacent or SSL tokens.
            "Enable SSL on my PostgreSQL instance": "qcloud-postgres-ops",
            "Create a VPN Gateway in vpc-xxx": "qcloud-vpn-ops",
            # Denominator preserved: 'API Gateway' must not become 1.0 on a
            # gateway-only query and steal Direct Connect.
            "Configure Direct Connect gateway": "qcloud-dc-ops",
        }
        for q, want in cases.items():
            got = harness_router.select_top1(registry, q)["top1_skill"]
            self.assertEqual(got, want, q)

    def test_cnb_routes_without_stealing_cicd_and_neighbors(self) -> None:
        """CNB trigger vocabulary must own CNB queries and must not steal
        CODING CI/CD or neighbouring product queries (shared CJK words like
        '流水线' belong to qcloud-cicd-ops)."""
        registry = build_skill_registry.build()
        cases = {
            "帮我查看 CNB 仓库的 Issue 列表": "qcloud-cnb-ops",
            "Check the CNB build status and logs for sn cnb-123": "qcloud-cnb-ops",
            "Review this CNB pull request and tell me its CI status": "qcloud-cnb-ops",
            "List docker packages in our CNB artifact registry": "qcloud-cnb-ops",
            # CNB-qualified CJK pipeline phrases must beat cicd's bare 流水线.
            "检查 CNB 仓库的流水线构建状态": "qcloud-cnb-ops",
            "CNB 流水线构建失败，帮我看构建日志": "qcloud-cnb-ops",
            # Anti-steal: CODING DevOps and neighbours keep their own queries.
            "Create a CODING CI/CD pipeline for my repository": "qcloud-cicd-ops",
            "帮我配置一条 CODING 流水线，构建后部署到测试环境": "qcloud-cicd-ops",
            "Deploy a container workload to TKE cluster": "qcloud-tke-ops",
            "Create a CVM instance in ap-guangzhou": "qcloud-cvm-ops",
        }
        for q, want in cases.items():
            got = harness_router.select_top1(registry, q)["top1_skill"]
            self.assertEqual(got, want, q)


if __name__ == "__main__":
    unittest.main()
