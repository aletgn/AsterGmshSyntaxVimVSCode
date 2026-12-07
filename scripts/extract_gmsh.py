"""Extract Gmsh vocabulary from its lexer, parser, options and field registry."""

import argparse
from collections import defaultdict
from itertools import product
from pathlib import Path
import re

from catalogue import json_text, upstream_files

LEXER = "src/parser/Gmsh.l"
PARSER = "src/parser/Gmsh.y"
OPTIONS = "src/common/DefaultOptions.h"
FIELDS = "src/mesh/Field.cpp"
MANUAL = "doc/texinfo/gmsh.texi"
FILES = (LEXER, PARSER, OPTIONS, FIELDS, MANUAL)

# Use token names so every lexer alias inherits its token's classification.
TOKEN_CLASSES = {
    "control": """
        Abort Call Else ElseIf EndFor EndIf Error Exit For If In Macro Return Warning
    """,
    "geometry": """
        Affine BSpline Bezier Box Catenary Circle Coherence Compound Cone Coordinates Curve
        Cylinder Degenerated Delete Dilate Disk Ellipse Ellipsoid Elliptic Extrude
        Fillet Chamfer GeoEntity HealShapes Hole Intersect Layers Nurbs NurbsKnots
        NurbsOrder Parametric Physical Plane Point PolarSphere Quadric Rectangle Rotate
        Ruled ScaleLast SetFactory SetTag SetMaxTag Sewing ShapeFromFile Slide Sphere
        Spline Split Surface Symmetry ThickSolid ThruSections Torus Translate Volume Wedge Wire
    """,
    "mesh": """
        AdaptMesh Betti Characteristic ClassifySurfaces Cohomology CreateGeometry
        CreateTopology Field Homology MeshAlgorithm MeshSize MeshSizeFromBoundary Periodic
        QuadTriAddVerts QuadTriNoNewVerts RecombLaterals Recombine RecombineMesh RefineMesh
        RelocateMesh RenumberMeshElements RenumberMeshNodes ReorientMesh ReverseMesh
        Smoother TransformMesh TransfQuadTri Transfinite
    """,
    "math": """
        Abs Acos Asin Atan Atan2 Ceil Cos Cosh Euclidian Exp Fabs Floor Fmod Hypot Log
        Log10 Max Min Modulo Normal Rand Round Sin Sinh Sqrt Tan Tanh
    """,
    "builtin": """
        DOUBLE Cpu GMSH_MAJOR_VERSION GMSH_MINOR_VERSION GMSH_PATCH_VERSION Memory
        MPI_Rank MPI_Size Pi Time Today TotalMemory CurrentDirectory CurrentFileName
        CodeName GmshExecutableName
    """,
}
SOFT_WORDS = {
    "io": "CreateDir Include Merge MergeWithBoundingBox Print Save",
    "mesh": """
        AlternateLeft AlternateRight Background Beta Beta_HWall Beta_Symmetrical
        Beta_Symmetrical_HWall BoundaryLayer Bump Bump_HWall CutMesh CutMeshTri
        Embedded Left Mesh OptimizeMesh PartitionMesh Power Progression Progression_HWall
        Remesh Right SetOrder SplitMesh
    """,
    "geometry": "All all Cut Intersection Union",
    "command": """
        NonBlockingSystemCall SendToServer SetCurrentWindow SetName Sleep
        SplitCurrentWindowHorizontal SplitCurrentWindowVertical System SystemCall View
    """,
}


def expand_rule(rule: str) -> list[str]:
    """Expand a lexer keyword with character classes for explicit case aliases."""
    pieces = re.findall(r"\[([a-zA-Z]+)\]|([a-zA-Z0-9_])", rule)
    return ["".join(chars) for chars in product(*(choices or char for choices, char in pieces))]


def extract(source: Path, version: str) -> dict:
    """Extract case-sensitive keywords, dotted option names and field vocabulary."""
    files = {name: content.decode() for name, content in upstream_files(source, FILES)
             if name in FILES}
    if set(files) != set(FILES):
        raise ValueError(f"Missing Gmsh source files: {', '.join(sorted(set(FILES) - files.keys()))}")

    classes = {token: group for group, tokens in TOKEN_CLASSES.items() for token in tokens.split()}
    keywords: dict[str, set[str]] = defaultdict(set)
    reserved: set[str] = set()
    lexer_pattern = r"^((?:[A-Za-z_0-9]|\[[A-Za-z]+\])+)[ \t]+return t(\w+);"
    for rule, token in re.findall(lexer_pattern, files[LEXER], re.MULTILINE):
        category = "boolean" if token.startswith("Boolean") else classes.get(token, "command")
        words = expand_rule(rule)
        keywords[category].update(words)
        reserved.update(words)
    for word in re.findall(r'^"(new\w+)"[ \t]+\{[^\n]+return tDOUBLE;', files[LEXER], re.MULTILINE):
        keywords["builtin"].add(word)
        reserved.add(word)

    geometry_phrases = ["Curve Loop", "Surface Loop"]
    if any(f"@item {phrase} " not in files[MANUAL] for phrase in geometry_phrases):
        raise ValueError("An expected geometry phrase is missing from the Gmsh manual.")
    if "Line" in reserved:  # The lexer returns tCurve for the legacy spelling.
        geometry_phrases.append("Line Loop")

    soft = set(re.findall(r'strcmp\(\$\d+,\s*"([A-Za-z_]\w*)"', files[PARSER]))
    contextual = {}
    for group, names in SOFT_WORDS.items():
        missing = set(names.split()) - soft - reserved
        if missing:
            raise ValueError(f"Selected parser vocabulary missing upstream: {', '.join(sorted(missing))}")
        contextual[group] = sorted(set(names.split()) - reserved)

    options = set()
    option_lists = re.findall(r"^StringX\w+ (\w+)Options_(String|Number|Color)\[\] = \{\n(.*?)^\}[ \t]*;",
                              files[OPTIONS], flags=re.MULTILINE | re.DOTALL)
    for category, kind, definitions in option_lists:
        prefix = category + (".Color." if kind == "Color" else ".")
        options.update(prefix + name for name in re.findall(r'^\s*\{ [^,\n]+,\s*"(\w+)"',
                                                            definitions, re.MULTILINE))

    fields = set(re.findall(r'mapTypeName\["(\w+)"\]\s*=\s*new FieldFactory', files[FIELDS]))
    properties = set(re.findall(r'\b(?:options|deprecatedOptions)\["(\w+)"\]', files[FIELDS]))
    if not {"For", "Box", "SetFactory", "newp"} <= reserved or not {
        "Mesh.MeshSizeMin", "Geometry.OCCBooleanPreserveNumbering", "Geometry.Color.Points"
    } <= options or "Distance" not in fields or "InField" not in properties:
        raise ValueError("The Gmsh source is missing expected lexer, option or field declarations.")

    return {
        "schema_version": 1,
        "language": "gmsh",
        "source": {
            "version": version,
            "url": f"https://gmsh.info/src/gmsh-{version}-source.tgz",
            "licence": "GPL-2.0-or-later WITH Gmsh-exception",
            "files": list(FILES),
        },
        "keywords": {group: sorted(words) for group, words in keywords.items()},
        "contextual": {group: words for group, words in contextual.items() if words},
        "options": sorted(options),
        "fields": sorted(fields),
        "geometry_phrases": sorted(geometry_phrases),
        "field_properties": sorted(properties),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="official source tar archive or unpacked directory")
    parser.add_argument("version", help="source version, e.g. 4.15.2")
    args = parser.parse_args()
    print(json_text(extract(args.source, args.version)), end="")
