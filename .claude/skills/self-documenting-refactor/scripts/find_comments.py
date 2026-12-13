#!/usr/bin/env python3

import os
import sys
from collections.abc import Iterator
from pathlib import Path

HASH_COMMENT_SUFFIXES = frozenset(
    {".sh", ".py", ".yml", ".yaml", ".jq", ".tmux", ".conf", ".ini", ".cfg", ".toml", ".rb"}
)
HASH_AND_SLASH_COMMENT_SUFFIXES = frozenset({".hcl"})
HASH_COMMENT_FILE_NAMES = frozenset({"Vagrantfile", ".gitignore", ".shellcheckrc", "requirements.txt"})
SKIPPED_DIRECTORY_NAMES = frozenset(
    {".git", ".tox", ".venv", "venv", ".vagrant", "__pycache__", "build", ".mypy_cache", ".pytest_cache", ".hypothesis"}
)
SHEBANG = "#!"
HASH_MARKER = ("#",)
HASH_AND_SLASH_MARKERS = ("#", "//")
NO_MARKERS: tuple[str, ...] = ()


def is_skipped_directory(directory: Path) -> bool:
    is_skill_folder = directory.name == "skills" and directory.parent.name == ".claude"
    return directory.name in SKIPPED_DIRECTORY_NAMES or is_skill_folder


def starts_with_shebang(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8", errors="replace") as lines:
            return lines.readline().startswith(SHEBANG)
    except OSError:
        return False


def uses_hash_comments(path: Path) -> bool:
    if path.suffix in HASH_COMMENT_SUFFIXES or path.name in HASH_COMMENT_FILE_NAMES:
        return True
    return path.suffix == "" and starts_with_shebang(path)


def comment_markers_for(path: Path) -> tuple[str, ...]:
    if path.suffix in HASH_AND_SLASH_COMMENT_SUFFIXES:
        return HASH_AND_SLASH_MARKERS
    if uses_hash_comments(path):
        return HASH_MARKER
    return NO_MARKERS


def is_comment(line: str, line_number: int, markers: tuple[str, ...]) -> bool:
    stripped = line.lstrip()
    if line_number == 1 and stripped.startswith(SHEBANG):
        return False
    return stripped.startswith(markers)


def comment_lines_in(path: Path, markers: tuple[str, ...]) -> list[tuple[int, str]]:
    with path.open(encoding="utf-8", errors="replace") as lines:
        return [
            (line_number, line.rstrip("\n"))
            for line_number, line in enumerate(lines, start=1)
            if is_comment(line, line_number, markers)
        ]


def kept_directory_names(parent: Path, names: list[str]) -> list[str]:
    return sorted(name for name in names if not is_skipped_directory(parent / name))


def scanned_files(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
        return
    for directory, directory_names, file_names in os.walk(root):
        directory_names[:] = kept_directory_names(Path(directory), directory_names)
        yield from (Path(directory, file_name) for file_name in sorted(file_names))


def report_comments_under(root: Path) -> int:
    found = 0
    for path in scanned_files(root):
        markers = comment_markers_for(path)
        if not markers:
            continue
        for line_number, line in comment_lines_in(path, markers):
            print(f"{path}:{line_number}: {line}")
            found += 1
    return found


def roots_from(arguments: list[str]) -> list[Path]:
    if arguments:
        return [Path(argument) for argument in arguments]
    return [Path(".")]


def missing_roots(roots: list[Path]) -> list[Path]:
    return [root for root in roots if not root.exists()]


def main(arguments: list[str]) -> int:
    roots = roots_from(arguments)
    missing = missing_roots(roots)
    if missing:
        print("Not found: " + " ".join(str(root) for root in missing), file=sys.stderr)
        return 2
    found = sum(report_comments_under(root) for root in roots)
    print(f"{found} comment lines found")
    return min(found, 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
