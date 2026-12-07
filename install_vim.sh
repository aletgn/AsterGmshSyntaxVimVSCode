#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: %s [aster|gmsh] [--runtime-dir PATH]\n' "${0##*/}"
}

language=
destination=
while (( $# )); do
    case $1 in
        aster|gmsh)
            if [[ -n $language ]]; then usage >&2; exit 2; fi
            language=$1
            ;;
        --runtime-dir)
            if [[ -z ${2-} || -n $destination ]]; then usage >&2; exit 2; fi
            destination=$2
            shift
            ;;
        --help|-h) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
    shift
done

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
destination=${destination:-"${HOME:?Set HOME or provide --runtime-dir}/.vim"}
files=()
if [[ $language != gmsh ]]; then
    files+=(codeaster/ftdetect/aster.vim codeaster/syntax/aster.vim)
fi
if [[ $language != aster ]]; then
    files+=(gmsh/ftdetect/gmsh.vim gmsh/syntax/gmsh.vim)
fi

for file in "${files[@]}"; do
    source_file="$root/vim/$file"
    target="$destination/${file#*/}"
    if [[ ! -f $source_file || ! -r $source_file ]]; then
        printf 'Missing or unreadable Vim runtime file: %s\n' "$source_file" >&2
        exit 1
    fi
    if [[ -L "$target" || ( -e "$target" && ! -f "$target" ) ]]; then
        printf 'Expected a regular destination file: %s\n' "$target" >&2
        exit 1
    fi
done

mkdir -p -- "$destination/ftdetect" "$destination/syntax"
for file in "${files[@]}"; do
    source_file="$root/vim/$file"
    target="$destination/${file#*/}"
    if ! cmp -s -- "$source_file" "$target"; then
        install -m 0644 -- "$source_file" "$target"
    fi
done
case $language in
    aster) name=Code_Aster ;;
    gmsh) name=Gmsh ;;
    *) name='Code_Aster and Gmsh' ;;
esac
printf 'Installed %s runtime files in %s\n' "$name" "$destination"
