"""Catalogue, generation, manifest and local installation regression tests."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from generate import generated_files, load_catalogue, main as generate_main
from package_vscode import EXTENSIONS, VSIX_NS, package


class ProjectTests(unittest.TestCase):
    def test_catalogues(self):
        aster = load_catalogue(ROOT / "catalogues/aster.json", "aster")
        self.assertIn("DEFI_MATERIAU", aster["commands"]["definition"])
        self.assertIn("AFFE_MODELE", aster["commands"]["assignment"])
        self.assertIn("ELAS", aster["operands"]["both"])
        self.assertIn("E", aster["operands"]["simple"])
        self.assertNotIn("MODE_ITER_INVMODE_ITER_SIMULT", {
            name for group in aster["commands"].values() for name in group
        })
        gmsh = load_catalogue(ROOT / "catalogues/gmsh.json", "gmsh")
        self.assertIn("For", gmsh["keywords"]["control"])
        self.assertNotIn("for", gmsh["keywords"]["control"])
        self.assertIn("Mesh.MeshSizeMax", gmsh["options"])

    def test_duplicate_definitions_rejected(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "gmsh.json"
            original = (ROOT / "catalogues/gmsh.json").read_text(encoding="utf-8")
            path.write_text('{"schema_version": 1, "schema_version": 1}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                load_catalogue(path, "gmsh")
            catalogue = json.loads(original)
            catalogue["keywords"]["control"].append("For")
            path.write_text(json.dumps(catalogue), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate name"):
                load_catalogue(path, "gmsh")
            catalogue["keywords"]["control"].pop()
            catalogue["keywords"]["geometry"].append("For")
            path.write_text(json.dumps(catalogue), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "conflicting names"):
                load_catalogue(path, "gmsh")

    def test_reproducible_editor_files(self):
        files = generated_files()
        self.assertEqual(files, generated_files())
        self.assertEqual(len(files), 6)
        for path, content in files.items():
            with self.subTest(path=path):
                self.assertEqual(path.read_bytes(), content.encode("utf-8"))
                if path.name.endswith(".tmLanguage.json"):
                    self.assertTrue(json.loads(content)["patterns"])

    def test_check_reports_stale_output(self):
        stale = ROOT / "vim/syntax/aster.vim"
        with patch("generate.generated_files", return_value={stale: "stale"}):
            with patch.object(sys, "argv", ["generate.py", "--check"]):
                with patch("sys.stderr") as stderr:
                    self.assertEqual(generate_main(), 1)
        self.assertIn("vim/syntax/aster.vim", stderr.write.call_args_list[0].args[0])

    def test_extension_manifests(self):
        for extension, language, suffix in (("codeastersyntax", "aster", ".comm"),
                                           ("gmshsyntax", "gmsh", ".geo")):
            with self.subTest(extension=extension):
                folder = ROOT / "vscode" / extension
                manifest = json.loads((folder / "package.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["name"], extension)
                self.assertRegex(manifest["publisher"], r"^[A-Za-z0-9][A-Za-z0-9-]*$")
                self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
                self.assertRegex(manifest["engines"]["vscode"], r"^\^\d+\.\d+\.\d+$")
                self.assertNotIn("main", manifest)
                self.assertNotIn("browser", manifest)
                language_entry, = manifest["contributes"]["languages"]
                grammar_entry, = manifest["contributes"]["grammars"]
                snippet_entry, = manifest["contributes"]["snippets"]
                self.assertEqual(language_entry["id"], language)
                self.assertEqual(grammar_entry["language"], language)
                self.assertEqual(snippet_entry["language"], language)
                self.assertEqual(language_entry["extensions"], [suffix])
                configuration = json.loads((folder / language_entry["configuration"]).read_text(
                    encoding="utf-8"))
                self.assertEqual(len(configuration["brackets"]), 3)
                for pattern in configuration["indentationRules"].values():
                    re.compile(pattern)
                grammar = json.loads((folder / grammar_entry["path"]).read_text(encoding="utf-8"))
                self.assertEqual(grammar_entry["scopeName"], grammar["scopeName"])
                self.assertEqual((folder / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_snippets_match_catalogues(self):
        for extension, language in (("codeastersyntax", "aster"), ("gmshsyntax", "gmsh")):
            with self.subTest(language=language):
                catalogue = load_catalogue(ROOT / "catalogues" / f"{language}.json", language)
                if language == "aster":
                    names = set(catalogue["constructors"]).union(*catalogue["commands"].values(),
                                                                  *catalogue["operands"].values())
                else:
                    names = set(catalogue["options"]).union(catalogue["fields"], catalogue["field_properties"],
                                                           catalogue["geometry_phrases"],
                                                           *catalogue["keywords"].values(),
                                                           *catalogue["contextual"].values())
                folder = ROOT / "vscode" / extension
                manifest = json.loads((folder / "package.json").read_text(encoding="utf-8"))
                snippet_entry, = manifest["contributes"]["snippets"]
                snippets = json.loads((folder / snippet_entry["path"]).read_text(encoding="utf-8"))
                self.assertEqual(snippets, {name: {"prefix": name, "body": name} for name in names})

    @unittest.skipUnless(shutil.which("vim"), "headless Vim is unavailable")
    def test_vim_highlighting(self):
        result = subprocess.run(
            ["vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "-es", "-V1", "-S",
             str(ROOT / "tests/test_vim.vim")],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which("bash") and shutil.which("install"), "Vim installer tools are unavailable")
    def test_vim_install(self):
        with TemporaryDirectory() as temporary:
            destination = Path(temporary) / "runtime with spaces"
            destination.mkdir()
            existing = destination / "vimrc"
            existing.write_text("set number\n", encoding="utf-8")
            command = ["bash", ROOT / "vim/installSyntax.sh", destination]
            subprocess.run(command, cwd=temporary, check=True, capture_output=True)
            runtime_files = {
                "ftdetect/aster.vim", "ftdetect/gmsh.vim", "syntax/aster.vim", "syntax/gmsh.vim"
            }
            self.assertEqual({path.relative_to(destination).as_posix()
                              for path in destination.rglob("*") if path.is_file()},
                             runtime_files | {"vimrc"})
            timestamps = {}
            for file in runtime_files:
                self.assertEqual((destination / file).read_bytes(), (ROOT / "vim" / file).read_bytes())
                timestamps[file] = (destination / file).stat().st_mtime_ns
            subprocess.run(command, cwd=temporary, check=True, capture_output=True)
            self.assertEqual(timestamps, {file: (destination / file).stat().st_mtime_ns
                                          for file in runtime_files})
            self.assertEqual(existing.read_text(encoding="utf-8"), "set number\n")
            blocked = Path(temporary) / "blocked"
            (blocked / "syntax" / "gmsh.vim").mkdir(parents=True)
            result = subprocess.run(["bash", ROOT / "vim/installSyntax.sh", blocked],
                                    cwd=temporary, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Installed", result.stdout)
            self.assertFalse((blocked / "ftdetect").exists())

    def test_vsix_contents_and_reproducibility(self):
        with TemporaryDirectory() as temporary:
            for extension in EXTENSIONS:
                with self.subTest(extension=extension):
                    directory = Path(temporary)
                    first = package(extension, directory / "first")
                    second = package(extension, directory / "second")
                    self.assertEqual(first.read_bytes(), second.read_bytes())
                    with ZipFile(first) as archive:
                        self.assertIsNone(archive.testzip())
                        manifest = json.loads(archive.read("extension/package.json"))
                        vsix = ET.fromstring(archive.read("extension.vsixmanifest"))
                        content_types = ET.fromstring(archive.read("[Content_Types].xml"))
                        self.assertTrue(content_types.tag.endswith("}Types"))
                        identity = vsix.find(f".//{{{VSIX_NS}}}Identity")
                        self.assertEqual(identity.get("Id"), extension)
                        self.assertEqual(identity.get("Version"), manifest["version"])
                        for asset in vsix.iter(f"{{{VSIX_NS}}}Asset"):
                            self.assertIn(asset.get("Path"), archive.namelist())
                        self.assertIn("extension/LICENSE", archive.namelist())
                        grammar, = manifest["contributes"]["grammars"]
                        self.assertIn("extension/" + grammar["path"].removeprefix("./"), archive.namelist())
                        snippets, = manifest["contributes"]["snippets"]
                        snippet_path = snippets["path"].removeprefix("./")
                        self.assertEqual(archive.read("extension/" + snippet_path),
                                         (ROOT / "vscode" / extension / snippet_path).read_bytes())
                        self.assertFalse(any(".vscode" in name for name in archive.namelist()))
