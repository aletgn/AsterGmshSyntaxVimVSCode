"""Extract Code_Aster syntax names without importing Code_Aster."""

import argparse
import ast
from collections import defaultdict
from pathlib import Path

from catalogue import json_text, upstream_files

COMMANDS = "code_aster/Cata/Commands/"
COMMONS = "code_aster/Cata/Commons/"
SYNTAX = "code_aster/Cata/Syntax.py"
CONSTRUCTORS = {"OPER", "PROC", "FIN_PROC", "MACRO", "FORM", "VariableSupport"}
PROCEDURES = {"DEBUT", "POURSUITE", "FIN"}


def call_name(value: ast.AST | None) -> str | None:
    """Return the directly called name, if present."""
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
        return value.func.id
    return None


def command_class(name: str, kind: str) -> str:
    """Classify a command while retaining its upstream constructor separately."""
    if name in PROCEDURES:
        return "procedure"
    if name.startswith(("LIRE_", "IMPR_", "INCLUDE", "DEFI_FICHIER")):
        return "io"
    if kind in {"PROC", "FIN_PROC", "VariableSupport"}:
        return "procedure"
    if name.startswith(("AFFE_", "ASSE_")):
        return "assignment"
    if name.startswith(("DEFI_", "CREA_")) or kind == "FORM":
        return "definition"
    if kind == "MACRO":
        return "macro"
    return "computation"


def extract(source: Path, version: str) -> dict:
    """Extract public catalogue bindings and statically named SIMP/FACT operands."""
    commands: dict[str, dict[str, str]] = defaultdict(dict)
    seen_commands = set()
    operands: dict[str, set[str]] = defaultdict(set)

    factor_constructor = False
    for name, content in upstream_files(source, (COMMANDS, COMMONS, SYNTAX)):
        if not name.endswith(".py"):
            continue
        tree = ast.parse(content, filename=name)
        if name == SYNTAX:
            factor_constructor = any(isinstance(node, ast.ImportFrom)
                                     and any(alias.name == "_F" for alias in node.names)
                                     for node in tree.body)
            continue
        if name.startswith(COMMANDS):
            for node in tree.body:
                if not isinstance(node, ast.Assign):
                    continue
                kind = call_name(node.value)
                if kind not in CONSTRUCTORS:
                    continue
                for target in node.targets:
                    if not isinstance(target, ast.Name) or not target.id.isupper():
                        continue
                    command = target.id
                    if command in seen_commands:
                        raise ValueError(f"{name}: duplicate command {command}")
                    seen_commands.add(command)
                    commands[command_class(command, kind)][command] = kind
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg is not None:
                key, value = node.arg, node.value
            elif isinstance(node, ast.Dict):
                for key_node, value in zip(node.keys, node.values):
                    if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                        kind = call_name(value)
                        if kind in {"SIMP", "FACT"} and key_node.value.isidentifier():
                            operands[key_node.value].add(kind)
                continue
            else:
                continue
            kind = call_name(value)
            if kind in {"SIMP", "FACT"} and key.isidentifier():
                operands[key].add(kind)

    if not factor_constructor or not PROCEDURES <= seen_commands or not {"E", "ELAS", "NU"} <= operands.keys():
        raise ValueError("The source is missing expected Code_Aster catalogue declarations.")
    return {
        "schema_version": 1,
        "language": "aster",
        "source": {
            "version": version,
            "url": f"https://gitlab.com/codeaster/src/-/tags/{version}",
            "licence": "GPL-3.0-or-later",
            "files": [COMMANDS + "*.py", COMMONS + "*.py", SYNTAX],
        },
        "commands": dict(commands),
        "constructors": ["_F"],
        "operands": {
            "simple": sorted(name for name, kinds in operands.items() if kinds == {"SIMP"}),
            "factor": sorted(name for name, kinds in operands.items() if kinds == {"FACT"}),
            "both": sorted(name for name, kinds in operands.items() if kinds == {"SIMP", "FACT"}),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="official source tar archive or unpacked directory")
    parser.add_argument("version", help="source tag, e.g. 16.8.0")
    args = parser.parse_args()
    print(json_text(extract(args.source, args.version)), end="")
