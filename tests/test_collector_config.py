import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class CollectorConfigPathTests(unittest.TestCase):
    def test_uses_bundled_template_when_private_config_is_missing(self):
        # Importar collector al cargar este módulo fijaría CONFIG_DIR antes de que
        # test_rua.py prepare su entorno aislado. Importamos dentro del test:
        # unittest ya habrá cargado los módulos de pruebas y su configuración.
        import collector
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(collector.core, "CONFIG_DIR", Path(directory)):
                self.assertEqual(collector._config_file("sources.json"), collector.core.ROOT / "sources.json")

    def test_private_config_overrides_bundled_template(self):
        import collector
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory) / "sources.json"
            private.write_text("[]", encoding="utf-8")
            with patch.object(collector.core, "CONFIG_DIR", Path(directory)):
                self.assertEqual(collector._config_file("sources.json"), private)


if __name__ == "__main__":
    unittest.main()
