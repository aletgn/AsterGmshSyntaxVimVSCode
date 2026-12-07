# Code_Aster and Gmsh Syntax Highlighting for Vim and Visual Studio Code

## Build From a Fresh Checkout

Select the upstream source archives manually. Bare archive names resolve under `~/Downloads/src/`. Use `./` for paths relative to your current directory or supply absolute paths. Upstream versions default to `0.0.0` and are recorded in the catalogues. VSIX filenames use the extension versions in `package.json`.

```bash
ASTER_ARCHIVE=code_aster-16.8.0-source.tar.gz ASTER_VERSION=16.8.0 \
GMSH_ARCHIVE=gmsh-4.15.2-source.tgz GMSH_VERSION=4.15.2 \
bash build.sh
```

The build extracts both catalogues, generates highlighting and VS Code keyword completion, checks the generated files, runs regression tests, and writes the two VSIX files and two Vim ZIPs to `release/`. Set `VSCODE_ELECTRON` to the installed VS Code Electron executable to also run the existing TextMate tests with its bundled engine. Set `VSCODE_APP_ROOT` if its `resources/app` directory needs to be specified explicitly.

To work on one language, run `bash build.sh --interactive`. Select the language and enter its archive path and upstream version. The build always extracts, generates, and checks reproducibility before prompting for regression tests and distribution packages.

You can invoke `build.sh` by its path from any working directory. Use the same approach for the following commands when running them outside the repository root.

## Run Individual Steps

The following example builds Code_Aster. Use `extract_gmsh.py`, `gmsh`, and `gmshsyntax` for Gmsh.

```bash
python3 -B scripts/extract_aster.py code_aster-16.8.0-source.tar.gz 16.8.0
python3 -B scripts/generate.py --language aster
python3 -B scripts/generate.py --language aster --check
python3 -B tests/test_project.py --language aster ProjectTests
python3 -B scripts/package_vscode.py codeastersyntax
python3 -B scripts/package_vim.py aster
```

Omit `--language` from generation or checking to process both languages. The extractors write to `catalogues/`. Generation uses the maintained files in `templates/`, and `--check` reports missing or outdated output without writing files.

Run `python3 -B tests/test_project.py DistributionTests` to additionally verify package contents and installation in a temporary Vim runtime inside `aux/`. Add `--language aster` or `--language gmsh` to verify one language.

## Install for Vim

After generation, run `bash install_vim.sh aster` for `.comm` files, `bash install_vim.sh gmsh` for `.geo` files, or `bash install_vim.sh` for both. The installer copies the selected files into `~/.vim/ftdetect/` and `~/.vim/syntax/`. Use `--runtime-dir PATH` to select another Vim runtime directory. Each `*-vim.zip` in `release/` also contains installation instructions.

## Install for VS Code

In VS Code, choose **Install from VSIX** and select the language’s VSIX file from `release/`.

## Upstream sources

The keyword catalogues are generated from the official Code_Aster and Gmsh source archives, available at:

- [Code_Aster source releases](https://gitlab.com/codeaster/src/-/tags)
- [Gmsh source releases](https://gmsh.info/src/)

The upstream source archives and generated catalogues are not distributed with this repository. Users must obtain the source archives separately to regenerate the syntax highlighting and autocompletion files.