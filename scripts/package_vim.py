"""Package the Vim runtime files for one language."""

import argparse
from pathlib import Path

from package_vscode import ROOT, write_archive

LANGUAGES = {
    "aster": ("codeaster", "Code_Aster", ".comm"),
    "gmsh": ("gmsh", "Gmsh", ".geo"),
}


def package(language: str, output_dir: Path) -> Path:
    """Create a reproducible ZIP with one language's Vim runtime and licence."""
    runtime, name, suffix = LANGUAGES[language]
    instructions = (
        f"# {name} syntax for Vim\n\n"
        "Open the ZIP and copy the following files into your Vim runtime directory "
        "(`~/.vim/` on Linux and macOS). Create the subdirectories if needed.\n\n"
        f"- `ftdetect/{language}.vim`\n"
        f"- `syntax/{language}.vim`\n\n"
        "Enable `filetype on` and `syntax enable` in Vim, then reopen a "
        f"`{suffix}` file.\n"
    )
    files = {"README.md": instructions.encode("utf-8"), "LICENSE": (ROOT / "LICENSE").read_bytes()}
    for subdirectory in ("ftdetect", "syntax"):
        path = f"{subdirectory}/{language}.vim"
        files[path] = (ROOT / "vim" / runtime / path).read_bytes()
    return write_archive(output_dir / f"{runtime}syntax-vim.zip", files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=LANGUAGES)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "release")
    args = parser.parse_args()
    try:
        print(package(args.language, args.out_dir))
    except OSError as error:
        parser.exit(1, f"Could not package {args.language} for Vim: {error}\n")
