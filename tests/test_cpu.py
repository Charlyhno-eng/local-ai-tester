import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import cpu
import engine


class CPUInference(unittest.TestCase):
    @unittest.skipUnless(
        (cpu.ROOT / "native/engine.h").exists(), "CPU-inference required"
    )
    def test_native_filters(self):
        with TemporaryDirectory() as folder:
            binary = Path(folder) / "filter"
            subprocess.run(
                [
                    "cc",
                    "-std=c11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-Iserver",
                    "-I",
                    cpu.ROOT / "native",
                    "tests/filter.c",
                    "-o",
                    binary,
                ],
                check=True,
            )
            subprocess.run([binary], check=True)

    def test_only_favorites_follow_the_external_catalog(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            backend = root / "backend"
            backend.mkdir()
            (backend / "__init__.py").touch()
            (backend / "server.py").write_text("""
import json
MODELS = FILES = None
class Library:
    def __init__(self, models, files):
        pass
    def update(self, action, key):
        assert action == '/models' and key is None
        with open('catalog.json') as f:
            return json.load(f)
""")
            items = [
                dict(name="One", id="one", path="/one.gguf", favorite=True),
                dict(name="Two", id="two", path="/two.gguf", favorite=False),
            ]
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps(dict(models=items)))
            with (
                patch.object(cpu, "ROOT", root),
                patch.object(engine, "profiles", {}),
                patch.object(engine, "engines", {}),
                patch.object(engine, "catalog_error", ""),
            ):
                engine.reload_profiles()
                name = "One — CPU-inference"
                self.assertEqual(list(engine.engines), [name])
                self.assertEqual(engine.engines[name].keywords["model"], "/one.gguf")
                for item in items:
                    item["favorite"] = not item["favorite"]
                catalog.write_text(json.dumps(dict(models=items)))
                engine.reload_profiles()
                self.assertEqual(list(engine.engines), ["Two — CPU-inference"])
                self.assertFalse(engine.catalog_error)

    def test_source_changes_invalidate_adapter(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / cpu.MODULE
            source.parent.mkdir(parents=True)
            (root / "native/engine.h").touch()
            source.write_text("first")
            before = cpu.revision(root)
            source.write_text("second")
            self.assertNotEqual(before, cpu.revision(root))
