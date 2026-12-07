# Gmsh Syntax for VS Code

Highlights `.geo` files using a standalone, case-sensitive grammar for Gmsh 4.15.2. It recognises geometry, OpenCASCADE operations, control flow, mesh constraints, fields, option names and built-in functions.

Type the start of a keyword and select its snippet from the suggestion list to insert the exact catalogue spelling.

## Install

After generating the Gmsh files, copy this directory into your VS Code extensions directory and reload VS Code. The default on Linux and macOS is `~/.vscode/extensions`. Alternatively, build from the repository root with `python3 -B scripts/package_vscode.py gmshsyntax` and select **Install from VSIX** for the file in `release/`. The highlighting-only package was installed and verified using the VS Code 1.148.0 CLI.

The VS Code language ID is `gmsh`. Use `source.gmsh` for TextMate theme overrides. Some parser-dependent words and indexed options use lexical matching.

This extension is distributed under [GPL-3.0-only](LICENSE). The vocabulary comes from the [Gmsh 4.15.2 source archive](https://gmsh.info/src/gmsh-4.15.2-source.tgz) and [reference manual](https://gmsh.info/doc/texinfo/gmsh.html).
