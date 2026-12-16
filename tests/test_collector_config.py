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

    def test_run_loads_bundled_sources_without_private_config(self):
        import collector
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(collector.core, "CONFIG_DIR", Path(directory)), \
                 patch.object(collector.core, "init_db"), \
                 patch.object(collector, "collect", return_value=[]) as collect:
                collector.run(dry=True)
                # Se ha cargado la plantilla real y se ha recorrido sin red:
                # collect está simulado para que el test sea determinista.
                self.assertGreater(collect.call_count, 0)

    def test_private_config_overrides_bundled_template(self):
        import collector
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory) / "sources.json"
            private.write_text("[]", encoding="utf-8")
            with patch.object(collector.core, "CONFIG_DIR", Path(directory)):
                self.assertEqual(collector._config_file("sources.json"), private)


if __name__ == "__main__":
    unittest.main()
