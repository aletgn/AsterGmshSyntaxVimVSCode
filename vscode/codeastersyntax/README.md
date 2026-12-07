# Code_Aster Syntax for VS Code

Highlights `.comm` files using the bundled Python grammar and the Code_Aster 16.8.0 catalogue. It distinguishes command roles, `_F` calls, and simple and factor operands while preserving Python comments, strings and numbers.

Type the start of a keyword and select its snippet from the suggestion list to insert the exact catalogue spelling.

## Install

After generating the Code_Aster files, copy this directory into your VS Code extensions directory and reload VS Code. The default on Linux and macOS is `~/.vscode/extensions`. Alternatively, build from the repository root with `python3 -B scripts/package_vscode.py codeastersyntax` and select **Install from VSIX** for the file in `release/`. The highlighting-only package was installed and verified using the VS Code 1.148.0 CLI.

The VS Code language ID is `aster`. The TextMate root scope is `source.python.aster`. Operand highlighting recognises known names inside catalogue calls and is lexical.

This extension is distributed under [GPL-3.0-only](LICENSE). The vocabulary comes from the [Code_Aster 16.8.0 command catalogue](https://gitlab.com/codeaster/src/-/tags/16.8.0).
