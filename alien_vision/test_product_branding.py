"""Rebrand display values without breaking locale schema or external integration."""
import json
from pathlib import Path
import unittest
import tempfile
from brand_frontend import product_text, rebrand_locale_values, brand_locales, brand_native_restart_literals

ROOT = Path(__file__).resolve().parents[1]

class BrandingTests(unittest.TestCase):
    def test_native_restart_and_confirmation(self):
        for file in ("common.json", "components/dialog.json"):
            raw = json.loads((ROOT / "web/public/locales/en" / file).read_text())
            result = rebrand_locale_values(raw)
            if file == "common.json":
                self.assertEqual(result["menu"]["restart"], "Restart ALIEN VISION")
                self.assertEqual(result["menu"]["documentation"]["label"], "ALIEN VISION documentation")
            else:
                self.assertIn("ALIEN VISION", result["restart"]["title"])
                self.assertNotIn("Frigate", result["restart"]["description"])
            self.assertEqual(rebrand_locale_values(result), result)

    def test_preserve_machine_values_and_third_party_brands(self):
        protected = [
            "Frigate+", "Frigate Plus", "Frigate, Inc.", "Frigate™",
            "frigate", "frigate/events", "FRIGATE_MQTT_PASSWORD",
            "Frigate.db", "Frigate-API", "https://docs.frigate.video/",
            "<code>Frigate</code>", "\x60Frigate\x60", "{{Frigate}}",
            '<a href="https://docs.frigate.video/">Frigate+</a>',
        ]
        for value in protected:
            with self.subTest(value=value):
                self.assertEqual(product_text(value), value)
        self.assertEqual(product_text("Restart Frigate. Frigate+ remains external."),
                         "Restart ALIEN VISION. Frigate+ remains external.")
        self.assertEqual(product_text("Frigate uses {{camera}} and <em>person</em>."),
                         "ALIEN VISION uses {{camera}} and <em>person</em>.")
        self.assertEqual(product_text("Frigate NVR"), "ALIEN VISION")
        self.assertEqual(rebrand_locale_values({"Frigate":"Restart Frigate","telemetry":{"version_check":{"description":"Check for a newer Frigate version"}}}),
                         {"Frigate":"Restart ALIEN VISION","telemetry":{"version_check":{"description":"Check for a newer Frigate version"}}})
    
    def test_multilingual_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for lang, old in {"en":"Restart Frigate","pt":"Reiniciar","de":"Frigate neu starten","ja":"Frigateを再起動","fr":"Redémarrer Frigate"}.items():
                locale = root / "locales" / lang
                (locale / "components").mkdir(parents=True)
                (locale / "common.json").write_text(json.dumps({"menu":{"restart":old},"path":"frigate/events"}))
                (locale / "components/dialog.json").write_text(json.dumps({"restart":{"title":old+"?","description":"Frigate"}}))
            assets = root / "assets"
            assets.mkdir()
            sidebar = assets / "av-sidebar-01121.js"
            sidebar.write_text("const legacyLabels=new Map(); /* AV_LOCALE_RESTART_MAP */")
            native = assets / "index-av01102.js"
            native.write_text('const label="Restart Frigate",path="locales/{{lng}}/{{ns}}.json";')
            brand_locales(root)
            brand_native_restart_literals(root)
            for p in (root/"locales").glob("*/common.json"):
                data = json.loads(p.read_text())
                self.assertIn("ALIEN VISION",data["menu"]["restart"])
                self.assertNotIn("Frigate",data["menu"]["restart"])
                self.assertEqual(data["path"],"frigate/events")
            self.assertIn("Frigate neu starten",sidebar.read_text())
            self.assertIn("Restart ALIEN VISION",native.read_text())
            self.assertIn("?v=av01102",native.read_text())

    def test_portuguese_overlay(self):
        data = json.loads((ROOT / "alien_vision/pt_pt_overrides.json").read_text())
        common = {tuple(row["keys"]):row["value"] for row in data["common.json"]}
        self.assertEqual(common[("menu","restart")],"Reiniciar ALIEN VISION")
        self.assertEqual(common[("menu","documentation","label")],"Documentação ALIEN VISION")

if __name__ == "__main__":
    unittest.main()
