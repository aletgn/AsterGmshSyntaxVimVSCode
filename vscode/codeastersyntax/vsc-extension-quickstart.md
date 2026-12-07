# Develop Code_Aster syntax

Edit `scripts/extract_aster.py` or `templates/aster.tmLanguage.json` at the repository root. Run `python3 -B scripts/generate.py --language aster` there to rebuild the Code_Aster editor files.

Build the VSIX package using the provided packaging script. In VS Code, open the Extensions panel, select Install from VSIX..., and choose the generated package from the release/ directory. Open `tests/fixtures/plate.comm` from the repository to inspect tokens. See the [root README](../../README.md) for generation, packaging and automated checks.

