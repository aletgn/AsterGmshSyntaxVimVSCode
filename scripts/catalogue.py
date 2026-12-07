"""Shared serialization and upstream source access."""

import argparse
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath
import json
import tarfile


def upstream_files(source: Path, prefixes: tuple[str, ...]) -> Iterator[tuple[str, bytes]]:
    """Read selected files from an unpacked release or its source tar archive."""
    if source.is_dir():
        for path in sorted(source.rglob("*")):
            name = path.relative_to(source).as_posix()
            if name.startswith(prefixes) and path.is_file():
                yield name, path.read_bytes()
        return

    with tarfile.open(source, "r|*") as archive:
        for member in archive:
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2:
                continue
            name = "/".join(parts[1:])
            if name.startswith(prefixes) and member.isfile():
                stream = archive.extractfile(member)
                if stream is not None:
                    with stream:
                        yield name, stream.read()


def json_text(data: object) -> str:
    """Serialize a catalogue or grammar with stable ordering and newlines."""
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def extract_catalogue(language: str, extract: Callable[[Path, str], dict], description: str) -> None:
    """Run an extractor and write its catalogue relative to the repository root."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("source", help="source tar archive or unpacked directory; bare names use ~/Downloads/src/")
    parser.add_argument("version", nargs="?", default="0.0.0", help="upstream version (default: 0.0.0)")
    args = parser.parse_args()
    try:
        source = Path(args.source).expanduser()
        if source.name == args.source:
            source = Path("~/Downloads/src").expanduser() / source
        content = json_text(extract(source, args.version))
        destination = Path(__file__).resolve().parents[1] / "catalogues" / f"{language}.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content.encode("utf-8"))
    except (OSError, RuntimeError, SyntaxError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"Could not extract {language} catalogue: {error}\n")
    print(destination)
