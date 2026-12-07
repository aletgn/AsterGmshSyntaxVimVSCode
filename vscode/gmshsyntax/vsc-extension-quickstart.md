# Develop Gmsh syntax

Edit `scripts/extract_gmsh.py` or `templates/gmsh.tmLanguage.json` at the repository root. Run `python3 -B scripts/generate.py --language gmsh` there to rebuild the Gmsh editor files.

Open this extension directory in VS Code and press **F5** to launch an Extension Development Host. Open `tests/fixtures/specimen.geo` from the repository to inspect tokens. See the [root README](../../README.md) for generation, packaging and automated checks.
