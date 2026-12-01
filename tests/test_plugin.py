import datetime as dt
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

PLUGIN_PATH = Path(__file__).resolve().parents[1] / "plugin" / "copilot-usage.5m.py"
SPEC = importlib.util.spec_from_file_location("copilot_usage_plugin", PLUGIN_PATH)
assert SPEC is not None and SPEC.loader is not None
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


SAMPLE_PAYLOAD = {
    "login": "octocat",
    "copilot_plan": "business",
    "quota_reset_date": "2027-01-01",
    "quota_snapshots": {
        "chat": {"unlimited": True},
        "completions": {"unlimited": True},
        "premium_interactions": {
            "entitlement": 1000,
            "remaining": 877,
            "percent_remaining": 87.7,
            "unlimited": False,
            "overage_permitted": True,
            "overage_count": 0,
        },
    },
}


class PluginTests(unittest.TestCase):
    def test_format_compact_count(self) -> None:
        self.assertEqual(PLUGIN.format_compact_count(0), "0")
        self.assertEqual(PLUGIN.format_compact_count(300), "300")
        self.assertEqual(PLUGIN.format_compact_count(6107), "6.1k")
        self.assertEqual(PLUGIN.format_compact_count(50000), "50k")
        self.assertEqual(PLUGIN.format_compact_count(125000), "125k")

    def test_progress_bar(self) -> None:
        self.assertEqual(PLUGIN.make_progress_bar(50.0, width=10), "▰▰▰▰▰▱▱▱▱▱")
        self.assertEqual(PLUGIN.make_progress_bar(1.0, width=10), "▰▱▱▱▱▱▱▱▱▱")
        self.assertEqual(PLUGIN.make_progress_bar(0.0, width=10), "▱▱▱▱▱▱▱▱▱▱")

    def test_detect_refresh_interval(self) -> None:
        self.assertEqual(PLUGIN.detect_refresh_interval("/tmp/copilot-usage.1m.py"), "1m")
        self.assertEqual(PLUGIN.detect_refresh_interval("copilot-usage.10m.py"), "10m")
        self.assertEqual(PLUGIN.detect_refresh_interval("copilot-usage.py"), "5m")

    def test_extract_and_render_balanced(self) -> None:
        now = dt.datetime(2026, 12, 1, 8, 35, 0)
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD, now=now)
        out = PLUGIN.render_snapshot(snap, style="balanced", today=dt.date(2026, 12, 1), interval="1m")
        first_line = out.splitlines()[0]
        self.assertTrue(first_line.startswith("123/1k (12%) | sfimage=sparkles sfcolor="))
        self.assertIn("**GitHub Copilot** | md=true size=13", out)
        self.assertIn("badge=Business", out)
        self.assertIn("**Premium: 123 / 1,000** | md=true size=13", out)
        self.assertIn("badge=12.3%", out)
        self.assertIn('▰▰▱▱▱▱▱▱▱▱▱▱▱▱ | color=#16A34A,#4ADE80 size=15 badge="Reset Jan 01 (31d)"', out)
        self.assertNotIn("Remaining:", out)
        self.assertIn("Overage | size=11", out)
        self.assertIn('badge="Permitted (0)"', out)
        self.assertIn("Chat / Completions | size=11", out)
        self.assertIn('badge="Unlimited"', out)
        self.assertIn("Refresh now | refresh=true sfimage=arrow.clockwise shortcut=CMD+R", out)
        self.assertIn("Updated: 08:35 · auto every 1m", out)

    def test_bar_styles(self) -> None:
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD)
        self.assertEqual(PLUGIN.format_bar_label(snap, "compact"), "12%")
        self.assertEqual(PLUGIN.format_bar_label(snap, "remaining"), "877 left")
        self.assertEqual(PLUGIN.format_bar_label(snap, "balanced"), "123/1k (12%)")

    def test_severity_thresholds_and_overage(self) -> None:
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD)
        self.assertEqual(PLUGIN.pick_severity(snap, 70, 90, stale=False), "ok")

        snap["premium"]["used_pct"] = 75.0
        self.assertEqual(PLUGIN.pick_severity(snap, 70, 90, stale=False), "warn")

        snap["premium"]["used_pct"] = 95.0
        self.assertEqual(PLUGIN.pick_severity(snap, 70, 90, stale=False), "crit")

        snap["premium"]["used_pct"] = 100.0
        snap["premium"]["overage_count"] = 12
        self.assertEqual(PLUGIN.format_bar_label(snap, "compact"), "100% (+12)")
        self.assertEqual(PLUGIN.pick_severity(snap, 70, 90, stale=True), "stale")

    def test_read_auth_token_and_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            with self.assertRaises(RuntimeError):
                PLUGIN.read_auth_token(missing)

            auth_file = Path(tmp) / "auth.json"
            auth_file.write_text(json.dumps({"github-copilot": {"refresh": "test_token_value"}}), encoding="utf-8")
            self.assertEqual(PLUGIN.read_auth_token(auth_file), "test_token_value")

    def test_cache_roundtrip_and_no_token_stored(self) -> None:
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD)
        with tempfile.TemporaryDirectory() as tmp:
            cache_path = Path(tmp) / "last.json"
            PLUGIN.save_cache(cache_path, snap)
            loaded = PLUGIN.load_cache(cache_path)
            self.assertEqual(loaded, snap)
            self.assertNotIn("token", cache_path.read_text(encoding="utf-8").lower())

    def test_stale_fallback_rendering(self) -> None:
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD)
        out = PLUGIN.render_snapshot(snap, stale_error="Network error: offline")
        self.assertTrue(out.splitlines()[0].startswith("123/1k (12%) ! | "))
        self.assertIn("Offline / stale: Network error: offline", out)
        self.assertIn("param1=--copy", out)

    def test_format_copy_summary(self) -> None:
        snap = PLUGIN.extract_snapshot(SAMPLE_PAYLOAD)
        self.assertEqual(
            PLUGIN.format_copy_summary(snap),
            "GitHub Copilot (Business, octocat): 123/1,000 (12.3%), remaining 877, reset 2027-01-01",
        )


if __name__ == "__main__":
    unittest.main()
