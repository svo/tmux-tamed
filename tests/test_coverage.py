import ast
import re
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import source

THIS_MODULE = Path(__file__).resolve()
TESTS = THIS_MODULE.parent
ALPHANUMERIC = "A-Za-z0-9"
OPTION_SIGIL = "@"
TEST_PREFIX = "test_"
COMMAND = "command"
OBSERVE_VALUE = "observe-value"
HOOK_EVENT = "hook-event"
OPTION = "option"


def items_of(kind: str, names: list[str]) -> list[tuple[str, str]]:
    if not names:
        raise ValueError(f"the source defines no {kind}")
    return [(kind, name) for name in names]


def coverage_items() -> list[tuple[str, str]]:
    return [
        *items_of(COMMAND, source.commands()),
        *items_of(OBSERVE_VALUE, source.observe_values()),
        *items_of(HOOK_EVENT, source.hook_events()),
        *items_of(OPTION, source.options()),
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


@cache
def texts_of(path: Path) -> tuple[str, ...]:
    module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return (*names_of_tests(module), *quoted_strings(module))


def mention_of(item: str) -> re.Pattern[str]:
    name = re.escape(item.removeprefix(OPTION_SIGIL))
    return re.compile(rf"(?<![{ALPHANUMERIC}]){name}(?![{ALPHANUMERIC}])")


def mentions(path: Path, item: str) -> bool:
    mention = mention_of(item)
    return any(mention.search(text) for text in texts_of(path))


def modules_mentioning(item: str) -> list[str]:
    found = (path for path in other_modules() if mentions(path, item))
    return [str(path.relative_to(TESTS)) for path in found]


ITEMS = coverage_items()


@pytest.mark.parametrize(("kind", "item"), ITEMS)
def test_should_have_a_test_when_the_source_defines_an_item(kind: str, item: str) -> None:
    assert_that(modules_mentioning(item)).described_as(f"test modules mentioning the {kind} {item!r}").is_not_empty()
