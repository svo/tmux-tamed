import re
from collections.abc import Callable, Iterable, Iterator
from itertools import takewhile
from pathlib import Path

from tests.support import plugin

DISPATCH = "\ncase $1 in\n"
CASE_LINE = re.compile(r"\s*case\s.*\sin$")
ESAC_LINE = re.compile(r"\s*esac\b")
LABEL = re.compile(r"^\s*(\w[\w-]*(?:\s*\|\s*\w[\w-]*)*)\)", re.MULTILINE)
CONDITION_LINE = re.compile(r'^\s*condition="(.*)"$', re.MULTILINE)
FORMAT_SYNTAX = re.compile(r"[#{}?,]")
LITERAL = re.compile(r"[a-z]\w*")
OURS = "def ours:"
TABLE_MARK = re.compile(r"[{}]|\w+(?=\s*:)")
BRACES = ("{", "}")
OPTION = re.compile(r"@tamed_\w+")
FORMAT = re.compile(r"^set -g (@agent_\w+) ", re.MULTILINE)
PANE_OPTION = re.compile(r"set-option -p\b[^@\n]*(@agent_\w+)")
USAGE = re.compile(r"usage: %s (.*?)\\n")
OPTION_FILES = (plugin.ENTRY, plugin.CONF, plugin.SCRIPT)
PANE_OPTION_FILES = (plugin.SCRIPT, plugin.ADAPTER, plugin.CONF)


def unique(names: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(names))


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def text_after(text: str, marker: str, path: Path) -> str:
    _, found, rest = text.partition(marker)
    if not found:
        raise ValueError(f"{path} has no {marker!r}")
    return rest


def nesting(
    items: Iterable[str], opens: Callable[[str], bool], closes: Callable[[str], bool]
) -> Iterator[tuple[int, str]]:
    depth = 0
    for item in items:
        depth += opens(item)
        yield depth, item
        depth -= closes(item)


def is_case(line: str) -> bool:
    return CASE_LINE.match(line) is not None


def is_esac(line: str) -> bool:
    return ESAC_LINE.match(line) is not None


def opens_brace(mark: str) -> bool:
    return mark == "{"


def closes_brace(mark: str) -> bool:
    return mark == "}"


def dispatch_lines(script: str) -> Iterator[str]:
    rest = text_after(script, DISPATCH, plugin.SCRIPT).splitlines()
    dispatch = takewhile(lambda entry: entry[0] >= 0, nesting(rest, is_case, is_esac))
    return (line for depth, line in dispatch if depth == 0)


def commands() -> list[str]:
    groups: list[str] = LABEL.findall("\n".join(dispatch_lines(text_of(plugin.SCRIPT))))
    return unique(label.strip() for group in groups for label in group.split("|"))


def observe_values() -> list[str]:
    found = CONDITION_LINE.search(text_of(plugin.SCRIPT))
    if found is None:
        raise ValueError(f"{plugin.SCRIPT} has no condition= line")
    return unique(piece for piece in FORMAT_SYNTAX.split(found.group(1)) if LITERAL.fullmatch(piece))


def hook_events() -> list[str]:
    marks: list[str] = TABLE_MARK.findall(text_after(text_of(plugin.HOOK_FILTER), OURS, plugin.HOOK_FILTER))
    table = takewhile(lambda entry: entry[0] > 0, nesting(marks, opens_brace, closes_brace))
    return [mark for depth, mark in table if depth == 1 and mark not in BRACES]


def options() -> list[str]:
    return unique(name for path in OPTION_FILES for name in OPTION.findall(text_of(path)))


def formats() -> list[str]:
    return unique(FORMAT.findall(text_of(plugin.CONF)))


def pane_options() -> list[str]:
    return unique(name for path in PANE_OPTION_FILES for name in PANE_OPTION.findall(text_of(path)))


def adapter_usage() -> str:
    found = USAGE.search(text_of(plugin.ADAPTER))
    if found is None:
        raise ValueError(f"{plugin.ADAPTER} prints no usage")
    return found.group(1)
