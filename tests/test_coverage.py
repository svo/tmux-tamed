import ast
import re
from collections.abc import Callable, Iterator, Sequence
from functools import cache
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import adapters, plugin, source

THIS_MODULE = Path(__file__).resolve()
TESTS = THIS_MODULE.parent
ALPHANUMERIC = "A-Za-z0-9"
OPTION_SIGIL = "@"
TEST_PREFIX = "test_"
COMMAND = "command"
OBSERVE_VALUE = "observe-value"
HOOK_EVENT = "hook-event"
OPTION = "option"
TOOL_ACTION = "tool-action"
MADE_UP_EVENT = "Mused"


def items_of(kind: str, names: list[str]) -> list[tuple[str, str]]:
    if not names:
        raise ValueError(f"the source defines no {kind}")
    return [(kind, name) for name in names]


def coverage_items(listed: Sequence[plugin.Adapter]) -> list[tuple[str, str]]:
    return [
        *items_of(COMMAND, source.commands()),
        *items_of(OBSERVE_VALUE, source.observe_values()),
        *items_of(HOOK_EVENT, adapters.hook_events(listed)),
        *items_of(OPTION, source.options()),
        *items_of(TOOL_ACTION, source.tool_actions()),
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


ITEMS = coverage_items(adapters.ADAPTERS)


@pytest.mark.parametrize(("kind", "item"), ITEMS)
def test_should_have_a_test_when_the_source_defines_an_item(kind: str, item: str) -> None:
    assert_that(modules_mentioning(item)).described_as(f"test modules mentioning the {kind} {item!r}").is_not_empty()


def mused() -> list[str]:
    return [MADE_UP_EVENT]


def nothing() -> list[str]:
    return []


def made_up(reader: Callable[[], list[str]]) -> plugin.Adapter:
    return plugin.Adapter(Path("tamed-daydream"), ("daydream",), reader, ("Signal", "Does"))


def test_should_list_an_event_when_a_listed_adapter_defines_it() -> None:
    assert_that(coverage_items([made_up(mused)])).contains((HOOK_EVENT, MADE_UP_EVENT))


def test_should_list_an_event_once_when_two_adapters_share_it() -> None:
    items = coverage_items([made_up(mused), made_up(mused)])

    assert_that(items.count((HOOK_EVENT, MADE_UP_EVENT))).is_equal_to(1)


def test_should_find_no_module_when_no_test_names_an_event() -> None:
    assert_that(modules_mentioning(MADE_UP_EVENT)).is_empty()


def test_should_refuse_the_adapter_when_its_reader_returns_no_event() -> None:
    assert_that(coverage_items).raises(ValueError).when_called_with([made_up(mused), made_up(nothing)])
