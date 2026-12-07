#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: %s [runtime-directory]\n' "${0##*/}"
}

if [[ ${1-} == --help || ${1-} == -h ]]; then
    usage
    exit 0
fi
if (( $# > 1 )); then
    usage >&2
    exit 2
fi

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
destination=${1:-"${HOME:?Set HOME or provide a runtime directory}/.vim"}
files=(ftdetect/aster.vim ftdetect/gmsh.vim syntax/aster.vim syntax/gmsh.vim)

for file in "${files[@]}"; do
    target="$destination/$file"
    if [[ ! -f "$source_dir/$file" ]]; then
        printf 'Missing runtime file: %s\n' "$source_dir/$file" >&2
        exit 1
    fi
    if [[ -L "$target" || ( -e "$target" && ! -f "$target" ) ]]; then
        printf 'Expected a regular destination file: %s\n' "$target" >&2
        exit 1
    fi
done

mkdir -p -- "$destination/ftdetect" "$destination/syntax"
for file in "${files[@]}"; do
    if ! cmp -s -- "$source_dir/$file" "$destination/$file"; then
        install -m 0644 -- "$source_dir/$file" "$destination/$file"
    fi
done
printf 'Installed Code_Aster and Gmsh runtime files in %s\n' "$destination"
