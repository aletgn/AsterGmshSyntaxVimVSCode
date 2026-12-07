"""Shared serialization and upstream source access."""

from collections.abc import Iterator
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
