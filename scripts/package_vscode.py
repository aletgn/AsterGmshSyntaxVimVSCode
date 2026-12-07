"""Package an independently installable, declarative VS Code extension."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = ("codeastersyntax", "gmshsyntax")
VSIX_NS = "http://schemas.microsoft.com/developer/vsx-schema/2011"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"


def vsix_manifest(manifest: dict) -> bytes:
    """Build the VSIX metadata for a syntax-only extension."""
    document = ET.Element("PackageManifest", Version="2.0.0", xmlns=VSIX_NS)
    metadata = ET.SubElement(document, "Metadata")
    ET.SubElement(metadata, "Identity", Id=manifest["name"], Publisher=manifest["publisher"],
                  Version=manifest["version"], Language="en-US")
    ET.SubElement(metadata, "DisplayName").text = manifest["displayName"]
    description = ET.SubElement(metadata, "Description")
    description.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    description.text = manifest["description"]
    ET.SubElement(metadata, "Categories").text = ",".join(manifest["categories"])
    ET.SubElement(metadata, "Tags").text = ",".join(manifest["keywords"])
    properties = ET.SubElement(metadata, "Properties")
    ET.SubElement(properties, "Property", Id="Microsoft.VisualStudio.Code.Engine",
                  Value=manifest["engines"]["vscode"])
    ET.SubElement(properties, "Property", Id="Microsoft.VisualStudio.Code.ExecutesCode",
                  Value="false")
    ET.SubElement(metadata, "License").text = "extension/LICENSE"
    ET.SubElement(ET.SubElement(document, "Installation"), "InstallationTarget",
                  Id="Microsoft.VisualStudio.Code")
    ET.SubElement(document, "Dependencies")
    assets = ET.SubElement(document, "Assets")
    for kind, filename in (
        ("Microsoft.VisualStudio.Code.Manifest", "package.json"),
        ("Microsoft.VisualStudio.Services.Content.Details", "README.md"),
        ("Microsoft.VisualStudio.Services.Content.Changelog", "CHANGELOG.md"),
        ("Microsoft.VisualStudio.Services.Content.License", "LICENSE"),
    ):
        ET.SubElement(assets, "Asset", Type=kind, Path=f"extension/{filename}", Addressable="true")
    return ET.tostring(document, encoding="utf-8", xml_declaration=True)


def content_types() -> bytes:
    """Declare the content types used by the package archive."""
    document = ET.Element("Types", xmlns=CONTENT_NS)
    for extension, content_type in (
        ("json", "application/json"), ("md", "text/markdown"), ("vsixmanifest", "text/xml"),
    ):
        ET.SubElement(document, "Default", Extension=extension, ContentType=content_type)
    ET.SubElement(document, "Override", PartName="/extension/LICENSE", ContentType="text/plain")
    return ET.tostring(document, encoding="utf-8", xml_declaration=True)


def write_archive(output: Path, files: dict[str, bytes]) -> Path:
    """Write a deterministic ZIP and replace the output only on success."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        candidate = Path(temporary) / output.name
        with ZipFile(candidate, "w") as archive:
            for name, content in sorted(files.items()):
                entry = ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, content, compress_type=ZIP_DEFLATED)
        candidate.replace(output)
    return output


def package(extension: str, output_dir: Path) -> Path:
    """Create one reproducible VSIX and replace an existing package atomically."""
    if extension not in EXTENSIONS:
        raise ValueError(f"Unknown extension: {extension}")
    folder = ROOT / "vscode" / extension
    manifest_bytes = (folder / "package.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    contributes = manifest["contributes"]
    paths = {"README.md", "CHANGELOG.md", "LICENSE"}
    paths.update(item["configuration"] for item in contributes["languages"])
    paths.update(item["path"] for item in contributes["grammars"])
    paths.update(item["path"] for item in contributes["snippets"])
    files = {
        "[Content_Types].xml": content_types(),
        "extension.vsixmanifest": vsix_manifest(manifest),
        "extension/package.json": manifest_bytes,
    }
    for path in sorted(Path(entry) for entry in paths):
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Invalid extension file path: {path}")
        files[f"extension/{path.as_posix()}"] = (folder / path).read_bytes()

    return write_archive(output_dir / f'{extension}-{manifest["version"]}.vsix', files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extension", choices=EXTENSIONS)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "release")
    args = parser.parse_args()
    try:
        print(package(args.extension, args.out_dir))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not package {args.extension}: {error}\n")
