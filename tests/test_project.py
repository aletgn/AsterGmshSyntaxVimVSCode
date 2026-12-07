"""Catalogue, generation, manifest and local installation regression tests."""

import argparse
import json
import os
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
from package_vim import package as package_vim
from package_vscode import VSIX_NS, package

TARGETS = {
    "aster": ("codeaster", "codeastersyntax", ".comm"),
    "gmsh": ("gmsh", "gmshsyntax", ".geo"),
}
LANGUAGES = tuple(TARGETS)


def temporary_workspace():
    return TemporaryDirectory(prefix=".test-", dir=ROOT)


class ProjectTests(unittest.TestCase):
    def test_aster_catalogue(self):
        if "aster" not in LANGUAGES:
            self.skipTest("Code_Aster was not selected")
        aster = load_catalogue(ROOT / "catalogues/aster.json", "aster")
        self.assertIn("DEFI_MATERIAU", aster["commands"]["definition"])
        self.assertIn("AFFE_MODELE", aster["commands"]["assignment"])
        self.assertIn("ELAS", aster["operands"]["both"])
        self.assertIn("E", aster["operands"]["simple"])
        self.assertNotIn("MODE_ITER_INVMODE_ITER_SIMULT", {
            name for group in aster["commands"].values() for name in group
        })

    def test_gmsh_catalogue(self):
        if "gmsh" not in LANGUAGES:
            self.skipTest("Gmsh was not selected")
        gmsh = load_catalogue(ROOT / "catalogues/gmsh.json", "gmsh")
        self.assertIn("For", gmsh["keywords"]["control"])
        self.assertNotIn("for", gmsh["keywords"]["control"])
        self.assertIn("Mesh.MeshSizeMax", gmsh["options"])

    def test_duplicate_definitions_rejected(self):
        if "gmsh" not in LANGUAGES:
            self.skipTest("Gmsh was not selected")
        with temporary_workspace() as temporary:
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
        language = LANGUAGES[0] if len(LANGUAGES) == 1 else None
        files = generated_files(language=language)
        self.assertEqual(files, generated_files(language=language))
        self.assertEqual(len(files), 3 * len(LANGUAGES))
        for path, content in files.items():
            with self.subTest(path=path):
                self.assertEqual(path.read_bytes(), content.encode("utf-8"))
                if path.name.endswith(".tmLanguage.json"):
                    self.assertTrue(json.loads(content)["patterns"])

    def test_check_reports_stale_output(self):
        language = LANGUAGES[0]
        runtime, _, _ = TARGETS[language]
        stale = Path("vim") / runtime / "syntax" / f"{language}.vim"
        with patch("generate.generated_files", return_value={ROOT / stale: "stale"}) as generate:
            with patch.object(sys, "argv", ["generate.py", "--check", "--language", language]):
                with patch("sys.stderr") as stderr:
                    self.assertEqual(generate_main(), 1)
        generate.assert_called_once_with(language=language)
        self.assertIn(stale.as_posix(), stderr.write.call_args_list[0].args[0])

    def test_generation_in_clean_workspace(self):
        for language in LANGUAGES:
            with self.subTest(language=language), temporary_workspace() as temporary:
                directory = Path(temporary)
                shutil.copytree(ROOT / "scripts", directory / "scripts",
                                ignore=shutil.ignore_patterns("__pycache__"))
                (directory / "templates").mkdir(parents=True, exist_ok=True)
                for suffix in (".vim", ".tmLanguage.json"):
                    shutil.copyfile(ROOT / "templates" / f"{language}{suffix}",
                                    directory / "templates" / f"{language}{suffix}")
                catalogue = Path("catalogues") / f"{language}.json"
                (directory / catalogue).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / catalogue, directory / catalogue)

                runtime, extension, _ = TARGETS[language]
                output_paths = {
                    Path("vim") / runtime / "syntax" / f"{language}.vim",
                    Path("vscode") / extension / "syntaxes" / f"{language}.tmLanguage.json",
                    Path("vscode") / extension / f"{language}.snippets.json",
                }
                command = [sys.executable, directory / "scripts/generate.py", "--language", language]
                before = {path.relative_to(directory) for path in directory.rglob("*")}
                check = subprocess.run([*command, "--check"], cwd=directory / "scripts",
                                       capture_output=True, text=True, timeout=30)
                self.assertEqual(check.returncode, 1, check.stderr)
                for path in output_paths:
                    self.assertIn(f"Out of date: {path}", check.stderr)
                self.assertEqual(before, {path.relative_to(directory) for path in directory.rglob("*")})

                subprocess.run([sys.executable, "-B", *command[1:]], cwd=directory / "scripts",
                               check=True, timeout=30)
                files = {path.relative_to(directory) for path in directory.rglob("*") if path.is_file()}
                self.assertEqual(output_paths, files - before)
                timestamps = {path: path.stat().st_mtime_ns for path in directory.rglob("*")}
                subprocess.run([*command, "--check"], cwd=directory / "scripts", check=True, timeout=30)
                self.assertEqual(timestamps, {path: path.stat().st_mtime_ns for path in directory.rglob("*")})
                for path in output_paths:
                    self.assertEqual((directory / path).read_bytes(), (ROOT / path).read_bytes())

    def test_extension_manifests(self):
        for language in LANGUAGES:
            _, extension, suffix = TARGETS[language]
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
        for language in LANGUAGES:
            _, extension, _ = TARGETS[language]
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
        environment = {**os.environ, "SYNTAX_TEST_LANGUAGE": LANGUAGES[0] if len(LANGUAGES) == 1 else ""}
        result = subprocess.run(
            ["vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "-es", "-V1", "-S",
             str(ROOT / "tests/test_vim.vim")],
            capture_output=True, text=True, timeout=30, env=environment,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class DistributionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bash") and shutil.which("install"), "Vim installer tools are unavailable")
    def test_vim_install(self):
        selections = [(language,) for language in LANGUAGES]
        if len(LANGUAGES) > 1:
            selections.append(LANGUAGES)
        for selected in selections:
            with self.subTest(languages=selected), temporary_workspace() as temporary:
                self.check_vim_install(Path(temporary), selected)

    def check_vim_install(self, temporary, languages):
        destination = temporary / "runtime with spaces"
        destination.mkdir(parents=True, exist_ok=True)
        existing = destination / "vimrc"
        existing.write_text("set number\n", encoding="utf-8")
        command = ["bash", ROOT / "install_vim.sh"]
        if len(languages) == 1:
            command.append(languages[0])
        command.extend(["--runtime-dir", destination])
        subprocess.run(command, cwd=temporary, check=True, capture_output=True)
        runtime_files = {
            f"{folder}/{language}.vim": ROOT / "vim" / TARGETS[language][0] / folder / f"{language}.vim"
            for language in languages for folder in ("ftdetect", "syntax")
        }
        self.assertEqual({path.relative_to(destination).as_posix()
                          for path in destination.rglob("*") if path.is_file()},
                         set(runtime_files) | {"vimrc"})
        timestamps = {}
        for file, source in runtime_files.items():
            self.assertEqual((destination / file).read_bytes(), source.read_bytes())
            timestamps[file] = (destination / file).stat().st_mtime_ns
        subprocess.run(command, cwd=temporary, check=True, capture_output=True)
        self.assertEqual(timestamps, {file: (destination / file).stat().st_mtime_ns
                                      for file in runtime_files})
        self.assertEqual(existing.read_text(encoding="utf-8"), "set number\n")
        blocked = temporary / "blocked"
        (blocked / "syntax" / f"{languages[-1]}.vim").mkdir(parents=True, exist_ok=True)
        result = subprocess.run([*command[:-1], blocked], cwd=temporary, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Installed", result.stdout)
        self.assertFalse((blocked / "ftdetect").exists())

    def test_vsix_contents_and_reproducibility(self):
        with temporary_workspace() as temporary:
            for language in LANGUAGES:
                _, extension, _ = TARGETS[language]
                with self.subTest(extension=extension):
                    directory = Path(temporary)
                    first = package(extension, directory / "first/release")
                    second = package(extension, directory / "second/release")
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
                        self.assertEqual(first.name, f'{extension}-{manifest["version"]}.vsix')
                        self.assertEqual(set(archive.namelist()), {
                            "[Content_Types].xml", "extension.vsixmanifest", "extension/package.json",
                            "extension/README.md", "extension/CHANGELOG.md", "extension/LICENSE",
                            "extension/" + grammar["path"].removeprefix("./"), "extension/" + snippet_path,
                            *("extension/" + item["configuration"].removeprefix("./")
                              for item in manifest["contributes"]["languages"]),
                        })

    def test_vim_zip_contents_and_reproducibility(self):
        for language in LANGUAGES:
            with self.subTest(language=language), temporary_workspace() as temporary:
                runtime, extension, suffix = TARGETS[language]
                directory = Path(temporary)
                first = package_vim(language, directory / "first/release")
                second = package_vim(language, directory / "second/release")
                self.assertEqual(first.name, f"{extension}-vim.zip")
                self.assertEqual(first.read_bytes(), second.read_bytes())
                detection = f"ftdetect/{language}.vim"
                syntax = f"syntax/{language}.vim"
                with ZipFile(first) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertEqual(set(archive.namelist()), {"README.md", "LICENSE", detection, syntax})
                    self.assertEqual(archive.read("LICENSE"), (ROOT / "LICENSE").read_bytes())
                    instructions = archive.read("README.md").decode("utf-8")
                    for entry in (detection, syntax):
                        self.assertEqual(archive.read(entry), (ROOT / "vim" / runtime / entry).read_bytes())
                        self.assertIn(entry, instructions)
                    self.assertIn(suffix, instructions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--language", choices=TARGETS)
    arguments, unittest_args = parser.parse_known_args()
    if arguments.language:
        LANGUAGES = (arguments.language,)
    unittest.main(argv=[sys.argv[0], *unittest_args])
