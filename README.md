# code_aster and Gmsh syntax highlight for Vim and Visual Studio Code

## Vim
To install the syntax files, run:

```bash
. ./installSyntax.sh
```

from the cloned folder of this repository. The script actually copies:

- `ftdetect` folder
- `syntax` folder
- `filetype.vim`

in `~/.vim`. Note that files in  `ftdetect` allows `.comm` and `.geo` files to be automatically recognised.

## Visual Studio Code

TODO

# need to config creation of folders (catalogues)
1) python3 -B scripts/extract_aster.py ~/Downloads/src/code_aster-16.8.0-source.tar.gz 16.8.0 > catalogues/aster.json
2) python3 -B scripts/extract_gmsh.py ~/Downloads/src/gmsh-4.15.2-source.tgz 4.15.2 > catalogues/gmsh.json

# need to config creation of folders (templates)
3) python3 -B scripts/generate.py --check

# need to config creation of folders
/home/ale/Downloads/syn/AsterGmshSyntaxVimVSCode/vim/syntax/aster.vim
/home/ale/Downloads/syn/AsterGmshSyntaxVimVSCode/vim/syntax/gmsh.vim
/home/ale/Downloads/syn/AsterGmshSyntaxVimVSCode/vscode/codeastersyntax/syntaxes/aster.tmLanguage.json'
'/home/ale/Downloads/syn/AsterGmshSyntaxVimVSCode/vscode/gmshsyntax/syntaxes/gmsh.tmLanguage.json'
4) python3 -B scripts/generate.py

# package
python -B scripts/package_vscode.py codeastersyntax --out-dir release/
python -B scripts/package_vscode.py gmshsyntax --out-dir release/