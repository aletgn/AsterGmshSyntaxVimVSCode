#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
cd "$root"

shopt -s nullglob

# Remove generated catalogues
rm -f -- catalogues/aster.json catalogues/gmsh.json

# Remove generated Vim syntax files
rm -f -- vim/codeaster/syntax/aster.vim
rm -f -- vim/gmsh/syntax/gmsh.vim

# Remove generated VS Code grammars
rm -f -- vscode/codeastersyntax/syntaxes/aster.tmLanguage.json
rm -f -- vscode/gmshsyntax/syntaxes/gmsh.tmLanguage.json

# Remove generated completion files
rm -f -- vscode/codeastersyntax/aster.snippets.json
rm -f -- vscode/gmshsyntax/gmsh.snippets.json

# Remove distribution packages
rm -f -- release/codeastersyntax-*.vsix
rm -f -- release/gmshsyntax-*.vsix
rm -f -- release/codeastersyntax-vim.zip
rm -f -- release/gmshsyntax-vim.zip

# Remove output directories only if empty
rmdir -- catalogues \
    vim/codeaster/syntax \
    vim/gmsh/syntax \
    vscode/codeastersyntax/syntaxes \
    vscode/gmshsyntax/syntaxes \
    release aux 2>/dev/null || true

printf 'Build files cleaned successfully.\n'