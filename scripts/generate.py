"""Validate catalogues and generate syntax definitions and VS Code snippets."""

import argparse
from collections import defaultdict
from collections.abc import Iterable
import json
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from catalogue import json_text

ROOT = Path(__file__).resolve().parents[1]
ASTER_SCOPES = {
    "procedure": "support.function.procedure.aster",
    "computation": "support.function.computation.aster",
    "definition": "support.function.definition.aster",
    "assignment": "support.function.assignment.aster",
    "io": "support.function.io.aster",
    "macro": "support.function.macro.aster",
    "constructor": "support.function.factor.aster",
}
GMSH_SCOPES = {
    "control": "keyword.control.gmsh",
    "command": "keyword.other.command.gmsh",
    "io": "keyword.control.import.gmsh",
    "geometry": "storage.type.geometry.gmsh",
    "boolean": "keyword.operator.boolean.gmsh",
    "mesh": "keyword.other.mesh.gmsh",
    "math": "support.function.math.gmsh",
    "builtin": "support.constant.builtin.gmsh",
}
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"
OPTION = rf"{IDENTIFIER}(?:\.{IDENTIFIER}){{1,2}}"
OPERAND_CLASSES = {"simple", "factor", "both"}
COMMAND_CONSTRUCTORS = {"OPER", "PROC", "FIN_PROC", "MACRO", "FORM", "VariableSupport"}


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate JSON object keys before the decoder can discard them."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def word_list(words: object, label: str, pattern: str = IDENTIFIER) -> set[str]:
    """Validate a list of distinct names in one lexical class."""
    if not isinstance(words, list) or not words:
        raise ValueError(f"{label}: expected a non-empty list")
    result = set()
    for word in words:
        if not isinstance(word, str) or not re.fullmatch(pattern, word):
            raise ValueError(f"{label}: invalid name {word!r}")
        if word in result:
            raise ValueError(f"{label}: duplicate name {word!r}")
        result.add(word)
    return result


def disjoint(groups: dict, label: str) -> set[str]:
    """Reject overlapping names across mutually exclusive groups."""
    seen: set[str] = set()
    for name, words in groups.items():
        overlap = seen.intersection(words)
        if overlap:
            raise ValueError(f"{label}.{name}: conflicting names {', '.join(sorted(overlap))}")
        seen.update(words)
    return seen


def load_catalogue(path: Path, language: str) -> dict:
    """Load a versioned catalogue and validate its editor-independent vocabulary."""
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    common_keys = {"schema_version", "language", "source"}
    language_keys = (
        {"commands", "constructors", "operands"} if language == "aster"
        else {"keywords", "contextual", "options", "fields", "field_properties", "geometry_phrases"}
    )
    if not isinstance(data, dict) or set(data) != common_keys | language_keys:
        raise ValueError(f"{path.name}: invalid catalogue properties")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or data["language"] != language:
        raise ValueError(f"{path.name}: invalid schema version or language")
    source = data["source"]
    if not isinstance(source, dict) or set(source) != {"version", "url", "licence", "files"}:
        raise ValueError(f"{path.name}: invalid source provenance")
    if (not all(isinstance(source[key], str) and source[key].strip()
                for key in ("version", "url", "licence"))
        or not source["url"].startswith("https://")
        or not isinstance(source["files"], list) or not source["files"]
        or not all(isinstance(path, str) and path.strip() for path in source["files"])):
        raise ValueError(f"{path.name}: incomplete source provenance")

    if language == "aster":
        commands = data["commands"]
        operands = data["operands"]
        if not isinstance(commands, dict) or commands.keys() != ASTER_SCOPES.keys() - {"constructor"}:
            raise ValueError("aster.commands: invalid command classes")
        for group, definitions in commands.items():
            label = f"aster.commands.{group}"
            if not isinstance(definitions, dict):
                raise ValueError(f"{label}: expected command-to-constructor mapping")
            word_list(list(definitions), label)
            if any(not isinstance(kind, str) or kind not in COMMAND_CONSTRUCTORS
                   for kind in definitions.values()):
                raise ValueError(f"{label}: unknown upstream command constructor")
        constructors = word_list(data["constructors"], "aster.constructors")
        disjoint({**commands, "constructor": constructors}, "aster.commands")
        if not isinstance(operands, dict) or operands.keys() != OPERAND_CLASSES:
            raise ValueError("aster.operands: invalid operand classes")
        disjoint({key: word_list(words, f"aster.operands.{key}")
                  for key, words in operands.items()}, "aster.operands")
    else:
        groups = {}
        for label in ("keywords", "contextual"):
            values = data[label]
            if not isinstance(values, dict) or not values or values.keys() - GMSH_SCOPES.keys():
                raise ValueError(f"gmsh.{label}: invalid keyword classes")
            groups.update({f"{label}.{key}": word_list(words, f"gmsh.{label}.{key}")
                           for key, words in values.items()})
        disjoint(groups, "gmsh")
        for label, pattern in (("options", OPTION), ("fields", IDENTIFIER),
                               ("field_properties", IDENTIFIER),
                               ("geometry_phrases", rf"{IDENTIFIER} {IDENTIFIER}")):
            word_list(data[label], f"gmsh.{label}", pattern)
    return data


def chunks(words: Iterable[str], size: int = 70) -> Iterable[list[str]]:
    """Bound regex sizes for both editors and keep alternatives deterministic."""
    ordered = sorted(words)
    for start in range(0, len(ordered), size):
        yield ordered[start:start + size]


def tm_words(words: Iterable[str]) -> str:
    """Build a TextMate alternation for literal words."""
    return "(?:" + "|".join(re.escape(word) for word in words) + ")"


def vim_words(words: Iterable[str]) -> str:
    """Build a Vim alternation for literal words."""
    return r"\%(" + r"\|".join(re.sub(r"([.\[\]\\/*^$~])", r"\\\1", word) for word in words) + r"\)"


def vim_template(language: str, lines: list[str]) -> str:
    """Insert generated rules into a Vim template."""
    base = (ROOT / "templates" / f"{language}.vim").read_text(encoding="utf-8")
    return base.replace("@GENERATED@", "\n".join(lines))


def tm_template(language: str) -> dict:
    """Read the fixed TextMate rules for a language."""
    path = ROOT / "templates" / f"{language}.tmLanguage.json"
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def render_aster(data: dict) -> tuple[str, str]:
    """Render Aster calls and operands using each editor's Python grammar."""
    vim = []
    tm = tm_template("aster")
    calls = tm["repository"]["calls"]["patterns"]
    operands = tm["repository"]["operands"]["patterns"]
    for group, names in sorted({**data["commands"], "constructor": data["constructors"]}.items()):
        for words in chunks(names):
            vim.append(fr"syntax match aster{group.title()} /\<{vim_words(words)}\>\ze[ \t]*(/"
                       " nextgroup=asterArguments skipwhite")
            calls.append({
                "name": "meta.function-call.aster",
                "begin": fr"\b({tm_words(words)})[ \t]*(\()",
                "beginCaptures": {
                    "1": {"name": ASTER_SCOPES[group]},
                    "2": {"name": "punctuation.definition.arguments.begin.python"},
                },
                "end": r"\)",
                "endCaptures": {"0": {"name": "punctuation.definition.arguments.end.python"}},
                "patterns": [{"include": "#operands"}, {"include": "#calls"},
                             {"include": "source.python"}],
            })

    for group in ("simple", "factor", "both"):
        for words in chunks(data["operands"][group]):
            variants = ("simple", "factor") if group == "both" else (group,)
            for variant in variants:
                factor_value = group == "both" and variant == "factor"
                vim_tail = r"[ \t]*=\%([=]\)\@!"
                tm_tail = r"[ \t]*=(?!=)"
                if factor_value:
                    vim_tail += r"[ \t]*\%(([ \t]*\)\?_F[ \t]*("
                    tm_tail += r"[ \t]*(?:\([ \t]*)?_F[ \t]*\("
                vim.append(fr"syntax match aster{variant.title()} /\<{vim_words(words)}\>\ze{vim_tail}/"
                           " contained containedin=asterArguments")
                rule = {
                    "name": f"variable.parameter.{'factor' if variant == 'factor' else 'simple'}.aster",
                    "match": fr"\b{tm_words(words)}\b(?={tm_tail})",
                }
                if factor_value:
                    operands.insert(0, rule)
                else:
                    operands.append(rule)
    return vim_template("aster", vim), json_text(tm)


def render_gmsh(data: dict) -> tuple[str, str]:
    """Render Gmsh vocabulary with dedicated option and field contexts."""
    vim = []
    tm = tm_template("gmsh")
    rules = {name: item["patterns"] for name, item in tm["repository"].items()}
    for label in ("keywords", "contextual"):
        for group, names in sorted(data[label].items()):
            for words in chunks(names):
                vim_tail = r"\%([ \t]*[.=[]\)\@!" if label == "contextual" else ""
                tm_tail = r"(?![ \t]*[.=\[])" if label == "contextual" else ""
                vim.append(fr"syntax match gmsh{group.title()} /\<{vim_words(words)}\>{vim_tail}/")
                rules["keywords"].append({
                    "name": GMSH_SCOPES[group],
                    "match": fr"\b{tm_words(words)}\b{tm_tail}",
                })

    for phrase in data["geometry_phrases"]:
        first, second = phrase.split()
        vim.append(fr"syntax match gmshGeometry /\%(\<{first}[ \t]\+\)\@50<=\<{second}\>/")
        rules["keywords"].insert(0, {"name": GMSH_SCOPES["geometry"],
                                    "match": fr"\b{first}[ \t]+{second}\b"})

    options = defaultdict(list)
    for option in data["options"]:
        prefix, name = option.rsplit(".", 1)
        options[prefix].append(name)
    for prefix, names in sorted(options.items()):
        namespace, _, rest = prefix.partition(".")
        tm_prefix = re.escape(namespace) + r"(?:[ \t]*\[[^\[\]\n]*\])?" + (r"\.Color" if rest else "")
        vim_prefix = namespace + r"\%([ \t]*\[[^][]*\]\)\?" + (r"\.Color" if rest else "")
        for words in chunks(names):
            vim.append(fr"syntax match gmshOption /\%(\k\|\.\)\@<!{vim_prefix}\.{vim_words(words)}\>/")
            rules["options"].append({
                "name": "variable.other.option.gmsh",
                "match": fr"(?<![\w.]){tm_prefix}\.{tm_words(words)}\b",
            })

    for label, action, scope, group in (
        ("fields", "=", "support.type.field.gmsh", "gmshFieldType"),
        ("field_properties", ".", "variable.other.field.gmsh", "gmshFieldProperty"),
    ):
        for words in chunks(data[label]):
            tm_prefix = fr"[ \t]*\[[^\[\]\n]*\][ \t]*{re.escape(action)}[ \t]*"
            vim_prefix = r"\<Field[ \t]*\[[^][]*\][ \t]*" + (r"\." if action == "." else "=") + r"[ \t]*"
            vim.append(fr"syntax match {group} /\%({vim_prefix}\)\@120<=\<{vim_words(words)}\>/")
            rules["fields"].append({
                "match": fr"\b(Field)({tm_prefix})({tm_words(words)})\b",
                "captures": {
                    "1": {"name": GMSH_SCOPES["mesh"]},
                    "2": {"patterns": [{"include": "#lexical"}]},
                    "3": {"name": scope},
                },
            })
    return vim_template("gmsh", vim), json_text(tm)


def render_snippets(data: dict) -> str:
    """Use each distinct catalogue spelling as both the prefix and insert text."""
    if data["language"] == "aster":
        groups = [*data["commands"].values(), data["constructors"], *data["operands"].values()]
    else:
        groups = [*data["keywords"].values(), *data["contextual"].values(), data["options"],
                  data["fields"], data["field_properties"], data["geometry_phrases"]]
    names = {name for group in groups for name in group}
    return json_text({name: {"prefix": name, "body": name} for name in names})


def generated_files(root: Path = ROOT, *, language: str | None = None) -> dict[Path, str]:
    """Return the selected editor output paths and their generated content."""
    result = {}
    for name, runtime, extension, renderer in (
        ("aster", "codeaster", "codeastersyntax", render_aster),
        ("gmsh", "gmsh", "gmshsyntax", render_gmsh),
    ):
        if language is not None and name != language:
            continue
        data = load_catalogue(root / "catalogues" / f"{name}.json", name)
        vim, tm = renderer(data)
        result[root / "vim" / runtime / "syntax" / f"{name}.vim"] = vim
        folder = root / "vscode" / extension
        result[folder / "syntaxes" / f"{name}.tmLanguage.json"] = tm
        result[folder / f"{name}.snippets.json"] = render_snippets(data)
    return result


def main() -> int:
    """Generate files or report paths whose generated contents have changed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=("aster", "gmsh"), help="generate or check one language")
    parser.add_argument("--check", action="store_true", help="report missing or stale generated files")
    args = parser.parse_args()
    outdated = []
    try:
        for path, content in generated_files(language=args.language).items():
            encoded = content.encode("utf-8")
            if path.is_file() and path.read_bytes() == encoded:
                continue
            if args.check:
                outdated.append(path.relative_to(ROOT))
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(encoded)
    except (OSError, ValueError) as error:
        print(f"Catalogue generation: {error}", file=sys.stderr)
        return 1
    if outdated:
        for path in outdated:
            print(f"Out of date: {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
