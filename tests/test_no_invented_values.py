"""Asbob foydalanuvchi bermagan qiymatni o'ylab topmaydi va bo'sh joyni "tayyor" deb o'tkazmaydi.

Manba: yopilmay qolgan PR #1 (7.0.1) dagi, main'ga tushmagan tuzatishlar: CAPI, UTM, telefon, Change Packet, matn tekshiruvi,
plagin sozlamalari, MCP."""

from __future__ import annotations

import contextlib
import importlib
import inspect
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT, run_tool_inproc

import market_locale as mloc  # noqa: E402
import tyrion_core as tcore  # noqa: E402

cu = importlib.import_module("capi-utm-builder")
guard = importlib.import_module("spend-guard")
calc = importlib.import_module("calculator")
cm = importlib.import_module("creative-matrix")
cw = importlib.import_module("client-workspace")
ma = importlib.import_module("meta-audience")
mcp = importlib.import_module("tyrion-mcp-server")


class NumberTests(unittest.TestCase):
    def test_any_space_and_currency_word_is_read_not_zeroed(self) -> None:
        for raw, want in {"1\u00a0234,56": 1234.56, "1\u202f234,56": 1234.56, "450\u00a0000 so'm": 450000.0, "450 000 сум": 450000.0,
                          "1 200 ₽": 1200.0, "(120)": -120.0, "\u2212 50": -50.0}.items():
            self.assertEqual(tcore.safe_float(raw), want, ascii(raw))
        for raw in ("abc 12", "1.5 млн", "12-14"):
            self.assertEqual(tcore.safe_float(raw, default=-1.0), -1.0, raw)


class CapiPayloadTests(unittest.TestCase):
    def test_only_supplied_values_reach_the_payload(self) -> None:
        res = cu.build_capi_payload("Lead", phone="+998901234567", email="a@b.uz")
        ev = res["capi_payload"]["data"][0]
        self.assertEqual(set(ev["user_data"]), {"ph", "em"})
        for key in ("event_id", "event_source_url", "custom_data"):
            self.assertNotIn(key, ev)
        self.assertEqual(res["missing_fields"], ["event_source_url", "client_user_agent", "event_id"])
        self.assertEqual(res["emq_basis"], "HEURISTIC_PRIOR_MODEL")

    def test_score_grows_only_with_real_browser_ids(self) -> None:
        base = {"phone": "+998901234567", "email": "a@b.uz"}
        sparse = cu.build_capi_payload("Lead", **base)["estimated_emq_score_10"]
        full = cu.build_capi_payload("Lead", **base, fbp="fb.1.1.2", fbc="fb.1.1.x")["estimated_emq_score_10"]
        self.assertAlmostEqual(full - sparse, 2.1)

    def test_full_event_has_nothing_missing(self) -> None:
        res = cu.build_capi_payload("Purchase", email="a@b.de", user_agent="UA", ip="1.2.3.4", value=150, currency="eur", order_id="A-55",
                                    event_source_url="https://s.de/x", event_time=1700000000)
        ev = res["capi_payload"]["data"][0]
        self.assertEqual(ev["custom_data"], {"currency": "EUR", "value": 150.0, "order_id": "A-55"})
        self.assertEqual((ev["event_id"], ev["event_time"]), ("evt_purchase_A55", 1700000000))
        self.assertEqual((res["missing_fields"], res["system_generated_fields"], res["warnings"]), ([], [], []))

    def test_consent_refusal_strips_browser_data_too(self) -> None:
        res = cu.build_capi_payload("Lead", phone="+998901234567", fbp="fb.1.1.2", user_agent="UA", ip="1.2.3.4", consent_granted=False)
        self.assertEqual(res["capi_payload"]["data"][0]["user_data"], {})

    def test_crm_lead_does_not_need_a_page(self) -> None:
        res = cu.build_capi_payload("Lead", phone="+998901234567", action_source="system_generated", event_id="e1")
        self.assertEqual(res["missing_fields"], [])

    def test_value_without_currency_and_unknown_source_are_errors(self) -> None:
        for kw in ({"value": 10}, {"action_source": "telepathy"}, {"value": float("nan"), "currency": "USD"}):
            with self.assertRaises(ValueError):
                cu.build_capi_payload("Lead", **kw)
        proc = run_tool_inproc("capi-utm-builder.py", "capi-payload", "--value", "5")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--currency", proc.stderr)


class PhoneAndUtmTests(unittest.TestCase):
    def test_national_formats_become_e164(self) -> None:
        for (raw, cc), want in {("0151 23456789", "49"): "4915123456789", ("07700 900123", "44"): "447700900123",
                                ("0044 7700 900123", ""): "447700900123", ("90 123-45-67", "998"): "998901234567",
                                ("998901234567", "998"): "998901234567", ("8 901 234 56 78", "7"): "79012345678",
                                ("701 123 45 67", "7"): "77011234567", ("9123456789", "91"): "919123456789",
                                ("5551234567", ""): "5551234567"}.items():
            self.assertEqual(cu.normalize_phone(raw, cc), want, raw)

    def test_same_person_same_hash(self) -> None:
        def ph(**kw) -> list:
            return cu.build_capi_payload("Lead", event_id="e", **kw)["capi_payload"]["data"][0]["user_data"]["ph"]
        self.assertEqual(ph(phone="0151 23456789", country="de"), ph(phone="+49 151 23456789"))
        self.assertEqual(ph(phone="90 123 45 67", country="uz"), ph(phone="+998901234567"))

    def test_number_without_country_is_reported(self) -> None:
        res = cu.build_capi_payload("Lead", phone="5551234567", event_id="e", market="global")
        self.assertTrue(any("mamlakat kodisiz" in w for w in res["warnings"]))

    def test_fragment_stays_last(self) -> None:
        url = cu.build_utm_links("https://shop.com/p?a=1#x", "google", "q4")["full_tracked_url"]
        self.assertTrue(url.startswith("https://shop.com/p?a=1&utm_source=google"), url)
        self.assertTrue(url.endswith("{keyword}#x"), url)


class ChangePacketTests(unittest.TestCase):
    FULL = ("## Teskari qadam\nByudjetni 100 $ ga qaytarish.\n## Stop-loss\nCPA > 20 $ va 0 xarid bo'lsa to'xtatish.\n"
            "## Boshlang'ich ko'rsatkichlar\nCPA 15 $ (7 kun).\n## Xavf\nyo'q\n## Tasdiq\nha, 2026-12-23\n")

    def test_complete_packet(self) -> None:
        res = guard.check_change_packet(self.FULL)
        self.assertEqual((res["passed"], res["errors"], res["warnings"]), (True, [], []))
        self.assertTrue(all(res["checks"].values()))

    def test_keywords_alone_are_not_a_plan(self) -> None:
        for text in ("qaytarish chegara", "rollback stop-loss baseline risk approval", "Rollback: yo'q\nStop-loss: CPA > 20",
                     "Rollback: [yozing]\nStop-loss: $0.00", "Rollback: TBD\nStop-loss: CPA > 20"):
            self.assertFalse(guard.check_change_packet(text)["passed"], text)

    def test_unfilled_template_is_blocked(self) -> None:
        tpl = (VAULT / "templates" / "campaign-launch-packet-template.md").read_text(encoding="utf-8")
        self.assertFalse(guard.check_change_packet(tpl)["passed"])

    def test_draft_without_approval_passes_but_says_so(self) -> None:
        for text in (self.FULL.split("## Tasdiq")[0], self.FULL.replace("ha, 2026-12-23", "[ ] operator")):
            res = guard.check_change_packet(text)
            self.assertTrue(res["passed"], res)
            self.assertFalse(res["checks"]["human_approval_mention"])
            self.assertTrue(any("tasdiqsiz bajarilmaydi" in w for w in res["warnings"]))


class AdCopyTests(unittest.TestCase):
    def test_emoji_are_counted_as_people_see_them(self) -> None:
        for text, n in (("Kanal ⭐⭐⭐ bor", 3), ("Salom 🇺🇿 dunyo 🇩🇪", 2), ("1️⃣ va 2️⃣ qadam", 2)):
            self.assertIn(f"Matnda {n} ta emoji", " ".join(guard.check_ad_copy("telegram", text)["warnings"]), text)
        for text in ("Yaxshi xabar ⭐", "Oila uchun 👨\u200d👩\u200d👧", "Zo'r 👍🏽", "Brend™ → kiring → oling"):
            res = guard.check_ad_copy("telegram", text)
            self.assertEqual((res["passed"], res["warnings"]), (True, []), text)

    def test_uzbek_cyrillic_caps_and_ru_en_promises(self) -> None:
        for word in ("ҚИЗИҚ", "ЎЗБЕКИСТОН", "ҲАММА"):
            errors = guard.check_ad_copy("telegram", f"{word} taklif")["errors"]
            self.assertTrue(any(word in e for e in errors), word)
        self.assertTrue(guard.check_ad_copy("telegram", "CRM va ROAS bepul")["passed"])
        for text in ("Get rich quick with us", "Гарантированный доход каждый месяц", "Лёгкие деньги"):
            self.assertFalse(guard.check_ad_copy("meta", text)["passed"], text)


class GeneratorTests(unittest.TestCase):
    """Foydalanuvchi aytmagan isbot, muddat, kafolat, chegirma va narx tayyor matnga tushmaydi."""
    INVENTED = re.compile(r"\d+\+ |\d+(?:\.\d+)?x ROAS|\b\d+ (?:kun|soat|daqiqa|days|дней)|kafolatla|guarantee|гаранти|0%|bepul|% bozor|\$100", re.I)

    def outside_placeholders(self, obj: object) -> str:
        def values(o: object) -> list[str]:
            if isinstance(o, dict):
                return [v for x in o.values() for v in values(x)]
            return [v for x in o for v in values(x)] if isinstance(o, (list, tuple)) else [str(o)]
        return re.sub(r"\[[^\]]*\]", "", " | ".join(values(obj)))

    def test_ad_copy_promises_only_what_was_given(self) -> None:
        for lang in ("uz_latin", "ru", "en"):
            for plat in cm.PLATFORM_LIMITS:
                pack = cm.generate_ad_copy_pack(platform=plat, product="Krossovka", language=lang)
                self.assertEqual(pack["not_provided"], ["problem", "proof", "price"])
                texts = [(v["headline"], v["primary_text"], v["description"]) for v in pack["variations"]]
                self.assertIsNone(self.INVENTED.search(self.outside_placeholders(texts)), texts)
        real = cm.generate_ad_copy_pack(product="Krossovka", proof="2026 yilda 1 200 buyurtma", price=60, currency="USD")
        self.assertIn("2026 yilda 1 200 buyurtma", real["variations"][0]["primary_text"])
        self.assertIn("$60", real["variations"][0]["primary_text"])

    def test_long_product_name_is_not_cut_in_half(self) -> None:
        for v in cm.generate_ad_copy_pack(platform="google_rsa", product="Bolalar uchun ingliz tili kursi")["variations"]:
            self.assertLessEqual(v["headline_chars"], 30)
            self.assertNotIn("Bolalar uchun", v["headline"])

    def test_telegram_text_never_ends_inside_a_placeholder(self) -> None:
        for lang in ("uz_latin", "ru", "en"):
            for product in ("Atir", "Bolalar krossovkasi", "Toshkentdagi xususiy tish klinikasi"):
                for v in cm.generate_ad_copy_pack(platform="telegram", product=product, language=lang)["variations"]:
                    text = v["primary_text"]
                    self.assertLessEqual(len(text), 160)
                    self.assertEqual(text.count("["), text.count("]"), text)
                    self.assertRegex(text, r"[.?!]$")

    def test_som_price_reads_naturally_and_offers_no_klarna(self) -> None:
        pack = cm.generate_ad_copy_pack(product="Atir", price=450_000, currency="UZS")
        self.assertIn("450 000 so'm", pack["variations"][0]["primary_text"])
        self.assertNotIn("Klarna", json.dumps(pack))
        self.assertIn("450 000 сум", cm.generate_ad_copy_pack(product="Духи", price=450_000, currency="UZS", language="ru")["variations"][0]["primary_text"])
        self.assertNotIn("Klarna", json.dumps(cm.build_matrix("ecom", "Духи", price=9000, currency="RUB")))

    def test_video_scripts_in_every_language_carry_no_invented_claim(self) -> None:
        """Ruscha va inglizcha ssenariy "9 из 10 клиентов", "сотни клиентов", "14-Day Result" deb gapirardi."""
        for lang in ("uz_latin", "ru", "en"):
            for fmt in cm.META_FORMAT_TAXONOMY:
                script = cm.generate_video_script(product="Atir", problem="hid tez uchadi", format_name=fmt, price=450_000, currency="UZS", language=lang)
                shown = [[s["spoken_audio_vo"], s["on_screen_text_720x1200"], s["visual_and_camera"]] for s in script["storyboard_scenes"]]
                lint = cm.lint_unverified_claims([shown, script["hook_variations_0_3s"]])
                self.assertEqual(lint["findings"], [], f"{lang} {fmt}")
                self.assertIn({"uz_latin": "Narxi 450 000 so'm", "ru": "Цена 450 000 сум", "en": "Price 450 000 UZS"}[lang], json.dumps(shown, ensure_ascii=False))
        self.assertEqual({f["code"] for f in cm.lint_unverified_claims("9 из 10 клиентов. Сотни клиентов")["findings"]}, {"RATIO_STAT", "HEADCOUNT_CLAIM"})

    def test_hypothesis_does_not_promise_a_lift(self) -> None:
        for obj in (cm.build_matrix("ecom", "Atir"), cm.generate_video_script(product="Atir"), cm.build_pda_diversity_plan(product="Atir"), cm.generate_ad_copy_pack(product="Atir")):
            for h in re.findall(r'"falsifiable_hypothesis": "([^"]*)"', json.dumps(obj)):
                self.assertNotRegex(h, r"\d+%|1,500")

    def test_blueprint_has_no_empty_sections(self) -> None:
        def empty(o: object, path: str = "") -> list[str]:
            if isinstance(o, dict):
                return [p for k, v in o.items() for p in empty(v, f"{path}.{k}")]
            return [path] if o is None else []
        full = ma.build_launch_blueprint("Atir", "beauty", 30, aov=25, margin_pct=45, lead_to_sale_cvr=15, problem_solved="hid tez uchadi", proof_point="1 200 buyurtma")
        self.assertEqual(empty(full), [])

    def test_instalment_is_a_question_not_a_fact(self) -> None:
        for market, curr in (("uz", "UZS"), ("uz", "USD"), ("eu", "EUR"), ("us", "USD")):
            anchor = cm.build_matrix("ecom", "Konditsioner", price=6_000_000 if curr == "UZS" else 500, market=market, currency=curr)["price_anchor"]
            self.assertRegex(anchor, r"\[(TASDIQLANG|CONFIRM)")
        self.assertIn("$41.67", cm.build_matrix("ecom", "X", price=500, market="uz", currency="USD")["price_anchor"])  # kurs o'ylab topilmaydi

    def test_market_intel_offers(self) -> None:
        res = ma.analyze_audience_competitors_and_offers(product="Krossovka")
        self.assertEqual(res["not_provided"], ["price", "problem", "mechanism", "proof"])
        offers = [s["tailored_offer"] for s in res["1_audience_jtbd_and_4_segments"]] + [res["3_master_grand_slam_offer"]]
        self.assertIsNone(self.INVENTED.search(self.outside_placeholders(offers)), self.INVENTED.findall(self.outside_placeholders(offers)))

    def test_blueprint_target_comes_from_real_economics(self) -> None:
        unknown = ma.build_launch_blueprint(product="Krossovka", daily_budget=50)["1_unit_economics_and_guardrails"]
        self.assertEqual((unknown["target_cpa"], unknown["stop_loss_kill_cpa"]), (None, None))
        lead = ma.build_launch_blueprint(product="Krossovka", daily_budget=50, aov=100, margin_pct=40, lead_to_sale_cvr=15)["1_unit_economics_and_guardrails"]
        self.assertEqual((lead["target_cpa"], lead["target_cpa_per"], lead["stop_loss_kill_cpa"]), (3.9, "lid", 7.8))  # 100 × 40% × 65% × 15%


class DiagnosisTests(unittest.TestCase):
    def test_missing_metric_is_not_called_healthy(self) -> None:
        res = ma.diagnose_metrics(cpm=5, ctr=1.5, cpc=None, lp_cvr=12)
        self.assertEqual((res["overall_health"], res["not_checked"]), ("NO_ISSUE_IN_GIVEN_DATA", ["lead_to_sale", "frequency", "ftir"]))
        self.assertNotIn("FTIR", json.dumps(res["healthy_signals"]))
        self.assertEqual(ma.diagnose_metrics(5, 1.5, None, 12, 10, 1.6, 72)["overall_health"], "HEALTHY_SCALABLE")

    def test_cpc_is_calculated(self) -> None:
        self.assertIn("CPC=$1.00", ma.diagnose_metrics(cpm=5, ctr=0.5, cpc=None, lp_cvr=3)["bottlenecks"][0]["evidence"])

    def test_fatigue_lists_what_was_not_checked(self) -> None:
        res = cm.analyze_fatigue(30, 15)
        self.assertEqual(res["not_checked"], ["ctr_drop_pct", "frequency", "ftir"])
        self.assertIn("not checked", res["prescribed_actions"][0])
        self.assertEqual(cm.analyze_fatigue(30, 15, frequency=3.1)["status"], "CREATIVE_FATIGUED")

    def test_retargeting_counts_only_given_audiences(self) -> None:
        res = ma.calc_retargeting(daily_visitors=500)
        self.assertEqual((res["total_retargetable_pool"], res["not_provided"]), (875, ["aov", "ig_engagers", "video_viewers"]))
        with self.assertRaises(ValueError):
            ma.calc_retargeting()

    def test_unknown_country_has_no_borrowed_reach(self) -> None:
        self.assertIsNone(ma.calc_lookalike(1200, country="PL")["lal_tiers"][0]["estimated_reach"])


class CalculatorTests(unittest.TestCase):
    def test_telegram_funnel_names_its_guesses(self) -> None:
        res = calc.calc_telegram_funnel(100, cpm=2.5)
        self.assertEqual({k for k in res["assumptions"] if k not in ("label", "note")}, {"ctr", "bot_start_pct", "lead_pct", "order_pct"})
        self.assertIsNone(res["projected_roas"])  # chek berilmagan
        self.assertEqual(calc.calc_telegram_funnel(100, 3, 1, 50, 20, 10, 40)["assumptions"], {})

    def test_google_max_cpc_needs_a_real_conversion_rate(self) -> None:
        res = calc.calc_google_sculpt(3000, 20, 0.5)
        self.assertEqual((res["max_profitable_cpc"], res["verdict"], res["needed_conversion_rate_pct"]), (None, "cvr_unknown", 2.5))
        self.assertIsNone(res["negative_keyword_optimization"]["waste_rate_pct"])
        self.assertEqual(calc.calc_google_sculpt(3000, 20, 0.5, cvr_pct=2)["verdict"], "cpc_too_high")
        self.assertEqual(calc.calc_google_sculpt(3000, 20, 0.5, cvr_pct=4)["max_profitable_cpc"], 0.8)

    def test_google_sculpt_command_line(self) -> None:
        res = run_tool_inproc("calculator.py", "google-sculpt", "--monthly-budget", "3000", "--target-cpa", "20", "--avg-cpc", "0.5", "--cvr", "4", "--waste-pct", "10", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["verdict"], "cpc_ok")

    def test_som_budget_is_not_treated_as_dollars(self) -> None:
        som = ma.build_architecture("beauty", 300_000, currency="UZS", aov=250_000, margin_pct=40, lead_to_sale_cvr=10)
        self.assertNotIn("_usd", json.dumps(som))
        self.assertNotIn("$2", som["evidence_and_assumptions"]["cpa_derivation"])
        self.assertEqual(som["estimated_target_cpa"], 6500)  # 250 000 × 40% × 65% × 10%
        self.assertIn("Konsolidatsiyalangan", som["recommended_structure"])  # kuniga taxminan $24, to'liq voronkaga yetmaydi
        self.assertIn("--usd-rate", som["structure_basis"])
        big = ma.build_architecture("beauty", 3_000_000, currency="UZS", usd_rate=12_000)
        self.assertIn("Andromeda 1-5-5", big["recommended_structure"])  # $250
        self.assertEqual(ma.build_architecture("beauty", 24)["recommended_structure"], som["recommended_structure"])

    def test_cheap_product_target_is_not_rounded_up_to_a_loss(self) -> None:
        arch = ma.build_architecture("ecom", 20, aov=10, margin_pct=30, lead_to_sale_cvr=5)
        self.assertEqual(arch["estimated_target_cpa"], 0.1)  # avval $0.50 chiqardi: yalpi foydadan ($0.15 / lid) uch baravar ko'p

    def test_new_client_in_som(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cw.main(["new", "--client", "Oltin", "--budget", "9000000", "--aov", "250000", "--currency", "UZS", "--root", td])
            brief = (Path(td) / "oltin" / "BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("9,000,000 UZS", brief)
        self.assertNotIn("$", brief)
        self.assertNotIn("None", out.getvalue() + brief)
        self.assertIn("Mijozdan so'rang: marja, geografiya", out.getvalue())

    def test_new_client_brief_asks_instead_of_guessing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = cw.scaffold_client("Yangi mijoz", "ecom", None, None, None, "", Path(td))
            brief = (Path(res["workspace_dir"]) / "BRIEF.md").read_text(encoding="utf-8")
        self.assertEqual(res["missing"], ["oylik byudjet", "o'rtacha chek", "marja", "geografiya"])
        self.assertNotIn("$", brief)
        self.assertIn("mijozdan so'rang", brief)


class McpTests(unittest.TestCase):
    def call(self, name: str, arguments: dict) -> dict:
        return mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})["result"]

    def test_ping(self) -> None:
        self.assertEqual(mcp.handle_request({"jsonrpc": "2.0", "id": 7, "method": "ping"}), {"jsonrpc": "2.0", "id": 7, "result": {}})

    def test_every_argument_read_is_in_the_schema(self) -> None:
        schemas = {t["name"]: set(t["inputSchema"].get("properties", {})) for t in mcp.MCP_TOOLS}
        for block in re.split(r'\n    if name == "', inspect.getsource(mcp.call_tool))[1:]:
            name = block.split('"')[0]
            self.assertEqual(set(re.findall(r'args(?:\.get\(|\[)"(\w+)"', block)) - schemas[name], set(), name)

    def test_capi_utm_modes(self) -> None:
        res = self.call("tyrion_capi_utm", {"mode": "capi-payload", "event": {"event_name": "Lead", "email": "a@b.uz", "event_id": "e1"}})
        self.assertEqual(json.loads(res["content"][0]["text"])["capi_payload"]["data"][0]["event_id"], "e1")
        for bad in ({}, {"mode": "capi-payload"}, {"mode": "capi-payload", "event": {"event_name": "Lead", "telefon": "1"}}):
            self.assertTrue(self.call("tyrion_capi_utm", bad)["isError"], bad)


class PluginOptionTests(unittest.TestCase):
    def test_default_market_is_a_default_not_an_override(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("TYRION_MARKET", "CLAUDE_PLUGIN_OPTION_DEFAULT_MARKET")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(mloc.detect_market("Meta audit")["market_id"], "global")
            os.environ["CLAUDE_PLUGIN_OPTION_DEFAULT_MARKET"] = "eu"
            self.assertEqual(mloc.detect_market("Meta audit")["market_id"], "eu")
            self.assertEqual(mloc.detect_market("Toshkentda reklama")["market_id"], "uz")
            os.environ["CLAUDE_PLUGIN_OPTION_DEFAULT_MARKET"] = "narnia"
            self.assertEqual(mloc.configured_default_market(), "global")

    @unittest.skipUnless(shutil.which("node"), "node o'rnatilmagan")
    def test_hook_settings_are_honoured(self) -> None:
        """Bo'sh plagin ildizi: hook ishga tushsa "script not found" deydi, o'chirilgan bo'lsa jim chiqadi."""
        def run(mode: str, **opts: str) -> tuple[int, bool]:
            with tempfile.TemporaryDirectory() as td:
                env = {k: v for k, v in os.environ.items() if not k.startswith(("TYRION_", "CLAUDE_PLUGIN_"))}
                env.update({"CLAUDE_PLUGIN_ROOT": td, "CLAUDE_PROJECT_DIR": td, **opts})
                p = subprocess.run(["node", str(VAULT / "hooks" / "run-hook.cjs"), mode], capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", env=env, timeout=30, input="")
                return p.returncode, "not found" in p.stderr
        off = {"CLAUDE_PLUGIN_OPTION_HOOKS_ENABLED": "false"}
        self.assertEqual(run("guard"), (0, True))
        self.assertEqual(run("guard", **off), (0, False))
        self.assertEqual(run("spend", **off), (0, False))
        self.assertEqual(run("spend", **off, TYRION_LIVE_EXECUTION="approve"), (0, True))  # jonli ijro yoqilgan: darvoza o'chmaydi
        self.assertEqual(run("guard", CLAUDE_PLUGIN_OPTION_HOOK_PROFILE="strict"), (2, True))
        self.assertEqual(run("guard", CLAUDE_PLUGIN_OPTION_HOOK_PROFILE="strict", TYRION_HOOK_PROFILE="standard"), (0, True))


if __name__ == "__main__":
    unittest.main()
