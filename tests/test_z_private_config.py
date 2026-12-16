import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import private_config


class PrivateConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.target = self.root / "target"
        self.source.mkdir()
        self.target.mkdir()
        self.bundle = self.root / "private-backup.json"
        self.instance = {
            "name": "Agenda de prueba",
            "geographic_mode": "unrestricted",
            "municipalities": [],
        }
        self.profile = {
            "name": "Perfil privado de prueba",
            "highlight": ["rap"],
            "notify": [],
            "interests": {"rap": {"keywords": ["rap"]}},
            "category_rules": {},
        }
        (self.source / "instance.json").write_text(json.dumps(self.instance), encoding="utf-8")
        (self.source / "profile.json").write_text(json.dumps(self.profile), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_export_and_import_round_trip(self):
        with patch.object(private_config.core, "CONFIG_DIR", self.source):
            private_config.export_bundle(self.bundle)
        with patch.object(private_config.core, "CONFIG_DIR", self.target):
            paths = private_config.import_bundle(self.bundle)
        self.assertEqual([p.name for p in paths], ["instance.json", "profile.json"])
        restored_instance = json.loads((self.target / "instance.json").read_text(encoding="utf-8"))
        restored_profile = json.loads((self.target / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(restored_instance["name"], "Agenda de prueba")
        self.assertEqual(restored_profile["name"], "Perfil privado de prueba")
        self.assertEqual(restored_profile["highlight"], ["rap"])

    def test_import_refuses_to_overwrite_without_explicit_replace(self):
        with patch.object(private_config.core, "CONFIG_DIR", self.source):
            private_config.export_bundle(self.bundle)
        (self.target / "profile.json").write_text("{}", encoding="utf-8")
        with patch.object(private_config.core, "CONFIG_DIR", self.target):
            with self.assertRaises(FileExistsError):
                private_config.import_bundle(self.bundle)
            private_config.import_bundle(self.bundle, replace=True)
        self.assertEqual(json.loads((self.target / "profile.json").read_text(encoding="utf-8"))["name"],
                         "Perfil privado de prueba")

    def test_invalid_profile_is_rejected_before_writing(self):
        bundle = {
            "format": private_config.FORMAT,
            "version": private_config.VERSION,
            "instance": self.instance,
            "profile": {"reach": {"anchors": []}},
        }
        self.bundle.write_text(json.dumps(bundle), encoding="utf-8")
        with patch.object(private_config.core, "CONFIG_DIR", self.target):
            with self.assertRaises(ValueError):
                private_config.import_bundle(self.bundle)
        self.assertFalse((self.target / "instance.json").exists())
        self.assertFalse((self.target / "profile.json").exists())


if __name__ == "__main__":
    unittest.main()
