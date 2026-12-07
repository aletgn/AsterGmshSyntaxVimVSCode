# Develop Gmsh syntax

Edit `scripts/extract_gmsh.py` or `templates/gmsh.tmLanguage.json` at the repository root. Run `python3 -B scripts/generate.py --language gmsh` there to rebuild the Gmsh editor files.

Build the VSIX package using the provided packaging script. In VS Code, open the Extensions panel, select Install from VSIX..., and choose the generated package from the release/ directory. Open `tests/fixtures/specimen.geo` from the repository to inspect tokens. See the [root README](../../README.md) for generation, packaging and automated checks.
