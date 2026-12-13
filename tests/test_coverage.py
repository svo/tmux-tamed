import ast
import re
from collections.abc import Callable, Iterable, Iterator
from itertools import takewhile
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin

THIS_MODULE = Path(__file__).resolve()
TESTS = THIS_MODULE.parent
SCRIPT = plugin.SCRIPT
HOOK_FILTER = plugin.HOOK_FILTER
DISPATCH = "case $1 in"
CASE_LINE = re.compile(r"\s*case\s.*\sin$")
ESAC_LINE = re.compile(r"\s*esac\b")
LABEL = re.compile(r"^\s*(\w[\w-]*(?:\s*\|\s*\w[\w-]*)*)\)", re.MULTILINE)
CONDITION_LINE = re.compile(r'^\s*condition="(.*)"$', re.MULTILINE)
FORMAT_SYNTAX = re.compile(r"[#{}?,]")
LITERAL = re.compile(r"[a-z]\w*")
OURS = "def ours:"
TABLE_MARK = re.compile(r"[{}]|\w+(?=\s*:)")
BRACES = ("{", "}")
WORD = re.compile(r"[A-Za-z0-9]+")
TEST_PREFIX = "test_"
COMMAND = "command"
OBSERVE_VALUE = "observe-value"
HOOK_EVENT = "hook-event"


def unique(names: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(names))


def text_after(text: str, marker: str, source: Path) -> str:
    _, found, rest = text.partition(marker)
    if not found:
        raise ValueError(f"{source} has no {marker!r}")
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
    rest = text_after(script, DISPATCH, SCRIPT).splitlines()
    dispatch = takewhile(lambda entry: entry[0] >= 0, nesting(rest, is_case, is_esac))
    return (line for depth, line in dispatch if depth == 0)


def commands(script: str) -> list[str]:
    groups: list[str] = LABEL.findall("\n".join(dispatch_lines(script)))
    return unique(label.strip() for group in groups for label in group.split("|"))


def condition_values(script: str) -> list[str]:
    found = CONDITION_LINE.search(script)
    if found is None:
        raise ValueError(f"{SCRIPT} has no condition= line")
    return unique(piece for piece in FORMAT_SYNTAX.split(found.group(1)) if LITERAL.fullmatch(piece))


def hook_events(filter_text: str) -> list[str]:
    marks: list[str] = TABLE_MARK.findall(text_after(filter_text, OURS, HOOK_FILTER))
    table = takewhile(lambda entry: entry[0] > 0, nesting(marks, opens_brace, closes_brace))
    return [mark for depth, mark in table if depth == 1 and mark not in BRACES]


def items_of(kind: str, names: list[str]) -> list[tuple[str, str]]:
    if not names:
        raise ValueError(f"the source defines no {kind}")
    return [(kind, name) for name in names]


def coverage_items() -> list[tuple[str, str]]:
    script = SCRIPT.read_text(encoding="utf-8")
    hook_filter = HOOK_FILTER.read_text(encoding="utf-8")
    return [
        *items_of(COMMAND, commands(script)),
        *items_of(OBSERVE_VALUE, condition_values(script)),
        *items_of(HOOK_EVENT, hook_events(hook_filter)),
    ]


def other_modules() -> list[Path]:
    return sorted(path for path in TESTS.rglob("test_*.py") if path != THIS_MODULE)


def names_of_tests(module: ast.Module) -> Iterator[str]:
    for node in ast.walk(module):
        if isinstance(node, ast.FunctionDef) and node.name.startswith(TEST_PREFIX):
            yield node.name


def quoted_strings(module: ast.Module) -> Iterator[str]:
    for node in ast.walk(module):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value


def words_of(path: Path) -> set[str]:
    module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    texts = [*names_of_tests(module), *quoted_strings(module)]
    return {found.group() for text in texts for found in WORD.finditer(text)}


def modules_mentioning(item: str) -> list[str]:
    found = (path for path in other_modules() if item in words_of(path))
    return [str(path.relative_to(TESTS)) for path in found]


ITEMS = coverage_items()


@pytest.mark.parametrize(("kind", "item"), ITEMS)
def test_should_have_a_test_when_the_source_defines_an_item(kind: str, item: str) -> None:
    assert_that(modules_mentioning(item)).described_as(f"test modules mentioning the {kind} {item!r}").is_not_empty()
