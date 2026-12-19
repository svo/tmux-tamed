from collections.abc import Iterable
from pathlib import Path

from tests.support import claude_code
from tests.support import plugin, source

ADAPTERS: list[plugin.Adapter] = [
    claude_code.DESCRIPTION,
]


def links(listed: Iterable[plugin.Adapter]) -> dict[str, Path]:
    return {adapter.wrapper.name: adapter.wrapper for adapter in listed}


def wrappers(listed: Iterable[plugin.Adapter]) -> list[Path]:
    return [adapter.wrapper for adapter in listed]


def words_of(adapter: plugin.Adapter) -> tuple[str, ...]:
    if not adapter.words:
        raise ValueError(f"{adapter.wrapper.name} declares no word for its agent")
    return adapter.words


def words(listed: Iterable[plugin.Adapter]) -> list[str]:
    return [word for adapter in listed for word in words_of(adapter)]


def events_of(adapter: plugin.Adapter) -> list[str]:
    events = adapter.hook_events()
    if not events:
        raise ValueError(f"{adapter.wrapper.name} has no hook event")
    return events


def hook_events(listed: Iterable[plugin.Adapter]) -> list[str]:
    return source.unique(event for adapter in listed for event in events_of(adapter))
