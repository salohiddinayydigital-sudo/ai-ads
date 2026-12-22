"""Spend-Guard qamrovi: hisobni o'zgartiradigan har MCP asbobi ushlanadi, o'qish asboblari erkin o'tadi.

Meta ro'yxati ulangan rasmiy serverdan olingan (2026-12-22). Yangi asbob qo'shilsa, uni shu yerga yozing.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import unittest
from unittest import mock

from tests._helpers import VAULT

import spend_gate as sg  # noqa: E402

META_WRITES = """ads_activate_entity ads_apply_recommendation ads_boost_ig_post ads_catalog_create ads_catalog_create_feed_rule
ads_catalog_create_product_feed ads_catalog_create_product_feed_upload_session ads_catalog_create_product_set ads_catalog_create_video_template
ads_catalog_delete_product ads_catalog_delete_video_template ads_catalog_event_source_connect ads_catalog_event_source_disconnect
ads_catalog_product_create ads_catalog_product_feed_delete ads_catalog_product_feed_delete_rule ads_catalog_product_set_delete
ads_catalog_update_catalog ads_catalog_update_feed_rule ads_catalog_update_product ads_catalog_update_product_feed ads_catalog_update_product_set
ads_create_ad ads_create_ad_set ads_create_campaign ads_create_creative ads_create_custom_audience ads_create_upload_url
ads_creative_create_image_variations ads_creative_delete ads_creative_update ads_creative_update_image_elements ads_creative_upload_media
ads_dataset_create ads_dataset_send_events ads_dataset_update_automatic_matching ads_delete_custom_audience ads_duplicate_entity
ads_experiment_abtest_create_test ads_experiment_abtest_update_test ads_experiment_lift_create_test ads_finalize_upload
ads_permission_preview_set_asset_permissions ads_pixel_event_create ads_pixel_event_delete ads_pixel_event_update ads_pixel_parameter_create
ads_pixel_parameter_delete ads_pixel_parameter_update ads_update_custom_audience ads_update_entity""".split()
META_READS = """ads_account_get_activity_logs ads_catalog_event_source_get ads_catalog_event_source_get_catalogs ads_catalog_event_source_get_health
ads_catalog_event_source_get_recommendations ads_catalog_get_businesses ads_catalog_get_data_sources ads_catalog_get_diagnostics
ads_catalog_get_dynamic_ads_health ads_catalog_get_feed_rules ads_catalog_get_product_feed_upload_sessions ads_catalog_get_suggested_filter
ads_catalog_list_catalogs ads_catalog_list_dpa_eligible_catalogs ads_catalog_list_guidance ads_catalog_list_image_templates
ads_catalog_list_partner_integrations ads_catalog_list_product_feeds ads_catalog_list_product_sets ads_catalog_list_products
ads_catalog_list_video_template_assets ads_catalog_list_video_templates ads_experiment_abtest_get_test ads_experiment_check_eligibility
ads_experiment_lift_get_test ads_experiment_list_tests ads_get_ad_account_custom_audiences ads_get_ad_account_pages ads_get_ad_accounts
ads_get_ad_entities ads_get_ad_images ads_get_ad_preview ads_get_ad_videos ads_get_async_result ads_get_creative_ads ads_get_creatives
ads_get_custom_audience ads_get_custom_audience_adsets ads_get_customconversions ads_get_dataset_details ads_get_dataset_quality
ads_get_dataset_stats ads_get_datasets ads_get_errors ads_get_field_context ads_get_help_article ads_get_ig_accounts ads_get_ig_media
ads_get_opportunity_score ads_get_pages_for_business ads_get_user_pages ads_insights_advertiser_context ads_insights_anomaly_signal
ads_insights_auction_ranking_benchmarks ads_insights_industry_benchmark ads_insights_performance_trend ads_insights_performance_vs_peers
ads_library_search ads_permission_list_assigned_assets ads_permission_list_assigned_users ads_permission_list_business_users
ads_pixel_event_read ads_pixel_parameter_read""".split()
OTHER_WRITES = """mcp__google-ads__mutate_campaign_budget mcp__googleAds__updateCampaign mcp__google_ads__add_negative_keywords mcp__google_ads__mutate
mcp__meta-ads__pause_campaign mcp__meta_ads__campaign_status_update mcp__yandex-direct__set_bids mcp__yandex-direct__setBids
mcp__tiktok-ads__create_adgroup mcp__linkedin-ads__archive_campaign mcp__facebook__update_adset mcp__g__labels_manage_label_associations""".split()
OTHER_READS = """mcp__google-ads__search mcp__google-ads__run_gaql mcp__google_ads__execute_gaql_query mcp__google_ads__get_change_history
mcp__google_ads__change_history mcp__google_ads__create_report mcp__meta-ads__get_campaigns mcp__meta-ads__ad_set_insights
mcp__downloads__delete_file mcp__Google_Drive__update_file mcp__github__create_issue mcp__plugin_tyrion_tyrion-core__tyrion_meta_audience
mcp__plugin_tyrion_tyrion-core__tyrion_run mcp__mailer__send_email Bash Edit""".split()
NOW = dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.timezone.utc)


def matchers() -> list[re.Pattern[str]]:
    hooks = json.loads((VAULT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    out = [re.compile(h["matcher"]) for ev in ("PreToolUse", "PostToolUse") for h in hooks[ev]
           if h["hooks"][0]["command"].rstrip().endswith((" spend", " spend-post"))]
    assert len(out) == 2
    return out


class CoverageTests(unittest.TestCase):
    def test_every_official_meta_write_is_gated_and_no_read_is(self) -> None:
        for server in ("Facebook_MCP", "plugin_tyrion_meta", "0f2c9d1e-uuid"):
            for n in META_WRITES:
                self.assertTrue(sg.is_write_tool(f"mcp__{server}__{n}"), n)
            for n in META_READS:
                self.assertFalse(sg.is_write_tool(f"mcp__{server}__{n}"), n)

    def test_other_ad_platform_servers(self) -> None:
        for n in OTHER_WRITES:
            self.assertTrue(sg.is_write_tool(n), n)
        for n in OTHER_READS:
            self.assertFalse(sg.is_write_tool(n), n)

    def test_hook_matcher_reaches_every_write_tool(self) -> None:
        """Python qoidasi ushlaydigan har nom hooks.json matcher'iga ham tushishi shart, aks holda hook ishga tushmaydi."""
        names = [f"mcp__Facebook_MCP__{n}" for n in (*META_WRITES, *sg.SEND_FLAGS)] + OTHER_WRITES
        for v in sorted(sg.WRITE_VERBS):
            names += [f"mcp__google-ads__{v}_campaign", f"mcp__metaAds__{v}Campaign", f"mcp__yandex_direct__campaign_{v}"]
        for rx in matchers():
            for n in names:
                self.assertTrue(rx.fullmatch(n), n)

    def test_reads_do_not_start_the_hook(self) -> None:
        for rx in matchers():
            for n in ("ads_get_ad_entities", "ads_get_creatives", "ads_get_datasets", "ads_insights_performance_trend", "ads_library_search"):
                self.assertFalse(rx.search(f"mcp__Facebook_MCP__{n}"), n)

    def test_permission_check_is_free_but_sending_a_request_is_gated(self) -> None:
        for n, flag in sg.SEND_FLAGS.items():
            t = f"mcp__Facebook_MCP__{n}"
            self.assertFalse(sg.is_write_tool(t, {"business_id": "1", "creator": "x"}), n)
            self.assertFalse(sg.is_write_tool(t, {flag: False}), n)
            self.assertTrue(sg.is_write_tool(t, {flag: True}), n)
            ask = sg.evaluate({"tool_name": t, "tool_input": {flag: True}, "cwd": str(VAULT / "tests")}, "standard", NOW)
            self.assertEqual(ask["decision"], "ask")
            self.assertEqual(sg.evaluate({"tool_name": t, "tool_input": {}}, "strict", NOW)["decision"], "allow")

    def test_unapproved_recommendation_and_events_are_stopped(self) -> None:
        for n in ("ads_apply_recommendation", "ads_dataset_send_events"):
            pl = {"tool_name": f"mcp__Facebook_MCP__{n}", "tool_input": {"dataset_id": "9"}, "cwd": str(VAULT / "tests")}
            self.assertEqual(sg.evaluate(pl, "standard", NOW)["decision"], "ask", n)
            self.assertEqual(sg.evaluate(pl, "strict", NOW)["decision"], "deny", n)
        self.assertEqual(sg.payload_entity_ids({"object_selection": ["7", "8"]}), {"7", "8"})


class LiveModeTests(unittest.TestCase):
    def test_removals_are_refused_on_other_platforms(self) -> None:
        for tool, args in (("mcp__google_ads__mutate", {"operations": [{"remove": "customers/1/campaigns/2"}]}),
                           ("mcp__google_ads__removeKeyword", {"id": "1"}), ("mcp__meta-ads__archive_campaign", {"id": "1"}),
                           ("mcp__google_ads__update_campaign", {"campaign_id": "1", "status": "REMOVED"})):
            with mock.patch.dict(os.environ, {"TYRION_LIVE_EXECUTION": "approve"}):
                r = sg.evaluate({"tool_name": tool, "tool_input": args, "cwd": str(VAULT / "tests")}, "standard", NOW)
            self.assertEqual(r["decision"], "deny", tool)
            self.assertIn("taqiqlangan", r["reason"], tool)

    def test_google_budget_step_is_capped_too(self) -> None:
        def draft(new: int) -> dict:
            return sg.build_v2({"change_type": "budget", "reason": "test", "evidence": {"label": "MEASURED_ACCOUNT_DATA"},
                                "entity": {"id": "55"}, "pre_state": {"amount_micros": 10_000_000},
                                "call": {"tool": "mcp__google_ads__update_campaign_budget", "args": {"budget_id": "55", "amount_micros": new}},
                                "expected_post_state": {"amount_micros": new},
                                "rollback": {"tool": "update_campaign_budget", "args": {"budget_id": "55", "amount_micros": 10_000_000}}}, "demo", NOW)
        self.assertEqual(sg.validate_v2(draft(11_500_000), NOW), [])
        self.assertTrue(any(w.startswith("budget amount_micros") for w in sg.validate_v2(draft(20_000_000), NOW)))


if __name__ == "__main__":
    unittest.main()
