#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

usage() {
    cat <<'EOF'
Usage: bash build.sh [--interactive]

Set ASTER_ARCHIVE and GMSH_ARCHIVE for the default build.
Set ASTER_VERSION and GMSH_VERSION to override the default version of 0.0.0.
Bare archive names are resolved under ~/Downloads/src/.
EOF
}

source_archive() {
    local name=$1 archive=$2
    case $archive in
        '') printf 'Specify the %s source archive.\n' "$name" >&2; return 1 ;;
        '~/'*) archive="${HOME:?Set HOME or provide an explicit archive path}/${archive#\~/}" ;;
        */*) ;;
        *) archive="${HOME:?Set HOME or provide an explicit archive path}/Downloads/src/$archive" ;;
    esac
    if [[ ! -f $archive || ! -r $archive ]]; then
        printf 'The %s source archive is missing or unreadable: %s\n' "$name" "$archive" >&2
        return 1
    fi
    printf '%s\n' "$archive"
}

run_step() {
    local step=$1 status
    shift
    printf '%s\n' "$step"
    "$@" || {
        status=$?
        printf '%s failed (exit %d).\n' "$step" "$status" >&2
        return "$status"
    }
}

extract() {
    run_step "Extract $1 catalogue" python3 -B "$root/scripts/extract_$1.py" -- "$2" "$3"
}

generate() {
    run_step 'Generate syntax and completion' python3 -B "$root/scripts/generate.py" "$@"
    run_step 'Check reproducibility' python3 -B "$root/scripts/generate.py" --check "$@"
}

regression_tests() {
    run_step 'Run regression tests' python3 -B "$root/tests/test_project.py" "$@" ProjectTests
    if [[ -n ${VSCODE_ELECTRON:-} ]]; then
        run_step 'Run TextMate regression tests' env ELECTRON_RUN_AS_NODE=1 \
            "$VSCODE_ELECTRON" "$root/tests/test_textmate.cjs" "$@"
    else
        printf 'TextMate regression tests require VSCODE_ELECTRON.\n'
    fi
}

package() {
    local language=$1 extension
    case $language in
        aster) extension=codeastersyntax ;;
        gmsh) extension=gmshsyntax ;;
    esac
    run_step "Build $language VSIX" python3 -B "$root/scripts/package_vscode.py" "$extension"
    run_step "Build $language Vim ZIP" python3 -B "$root/scripts/package_vim.py" "$language"
}

confirm() {
    local answer
    printf '%s ' "$1"
    IFS= read -r answer && [[ $answer == [yY] ]]
}

interactive() {
    local choice language name archive version
    while true; do
        printf 'Select language:\n\n1) Code_Aster\n2) Gmsh\n0) Exit\n'
        IFS= read -r choice || return 0
        case $choice in
            1) language=aster; name=Code_Aster ;;
            2) language=gmsh; name=Gmsh ;;
            0) return 0 ;;
            *) printf 'Enter 1, 2, or 0.\n' >&2; continue ;;
        esac
        printf 'Source archive path [directory ~/Downloads/src/]: '
        IFS= read -r archive || archive=
        archive=$(source_archive "$name" "$archive")
        printf 'Upstream version [0.0.0]: '
        if ! IFS= read -r version; then
            printf 'Could not read the upstream version.\n' >&2
            return 1
        fi
        extract "$language" "$archive" "${version:-0.0.0}"
        generate --language "$language"
        if confirm 'Run regression tests? [y/N]'; then
            regression_tests --language "$language"
        fi
        if confirm 'Build distribution packages? [y/N]'; then
            package "$language"
        fi
        if ! confirm 'Work on another language? [y/N]'; then
            return 0
        fi
    done
}

if (( $# == 0 )); then
    aster_archive=$(source_archive Code_Aster "${ASTER_ARCHIVE:-}")
    gmsh_archive=$(source_archive Gmsh "${GMSH_ARCHIVE:-}")
    extract aster "$aster_archive" "${ASTER_VERSION:-0.0.0}"
    extract gmsh "$gmsh_archive" "${GMSH_VERSION:-0.0.0}"
    generate
    regression_tests
    package aster
    package gmsh
elif (( $# == 1 )) && [[ $1 == --interactive ]]; then
    interactive
elif (( $# == 1 )) && [[ $1 == --help || $1 == -h ]]; then
    usage
else
    usage >&2
    exit 2
fi
