from collections.abc import Callable
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import WINDOW, FakeAgent
from tests.support.tmux import TmuxServer

THINKING = "Thinking"
BUILDING = "Building"
SYMBOL_TITLE = claude_code.titled(THINKING)
ANIMATED_SYMBOL = "✶"
ANIMATED_TITLE = f"{ANIMATED_SYMBOL} {THINKING}"
CHANGED_TITLE = claude_code.titled(BUILDING)
PLAIN_TITLE = "sh"
WAITING_TREE = "@agent_tree_waiting"
WORKING_TREE = "@agent_tree_working"


@dataclass(frozen=True)
class Titles:
    at_marking: str
    thinking: str
    animated_pane_title: str
    animated: str
    building: str
    plain_pane_title: str
    plain: str
    suffix: str
    tree: str


@dataclass(frozen=True)
class EarlyTitle:
    pane_title: str
    unmarked: str
    marked: str


def pane_title(fake: FakeAgent) -> str:
    return fake.option("pane_title")


def title_hook_fires(server: TmuxServer) -> int:
    return server.global_hook_fire_count(plugin.TITLE_HOOK, window_scope=True)


def titled(fake: FakeAgent, change: Callable[[], None], expected: str) -> str:
    fires = title_hook_fires(fake.server)
    change()
    fake.server.wait_until(lambda: pane_title(fake) == expected and title_hook_fires(fake.server) > fires)
    return fake.option("@agent_title")


def follow_titles(fake: FakeAgent, tree: str) -> Titles:
    at_marking = fake.option("@agent_title")
    thinking = titled(fake, lambda: fake.title(SYMBOL_TITLE), SYMBOL_TITLE)
    animated = titled(fake, lambda: fake.symbol(ANIMATED_SYMBOL), ANIMATED_TITLE)
    animated_pane_title = pane_title(fake)
    building = titled(fake, lambda: fake.title(CHANGED_TITLE), CHANGED_TITLE)
    plain = titled(fake, lambda: fake.title(PLAIN_TITLE), PLAIN_TITLE)
    suffix = fake.expanded("@agent_window_suffix")
    return Titles(
        at_marking,
        thinking,
        animated_pane_title,
        animated,
        building,
        pane_title(fake),
        plain,
        suffix,
        fake.expanded(tree),
    )


class TitlesBehaviour:
    def test_should_record_no_title_when_the_pane_is_marked_under_a_title_without_a_symbol(
        self, titles: Titles
    ) -> None:
        assert_that(titles.at_marking).is_empty()

    def test_should_record_the_text_after_the_symbol_when_the_agent_sets_a_title(self, titles: Titles) -> None:
        assert_that(titles.thinking).is_equal_to(THINKING)

    def test_should_change_the_pane_title_when_only_the_symbol_animates(self, titles: Titles) -> None:
        assert_that(titles.animated_pane_title).is_equal_to(ANIMATED_TITLE)

    def test_should_keep_the_title_when_only_the_symbol_animates(self, titles: Titles) -> None:
        assert_that(titles.animated).is_equal_to(THINKING)

    def test_should_update_the_title_when_the_text_after_the_symbol_changes(self, titles: Titles) -> None:
        assert_that(titles.building).is_equal_to(BUILDING)

    def test_should_show_the_plain_title_on_the_pane_when_the_agent_sets_a_title_without_a_symbol(
        self, titles: Titles
    ) -> None:
        assert_that(titles.plain_pane_title).is_equal_to(PLAIN_TITLE)

    def test_should_keep_the_last_title_when_the_new_title_has_no_symbol(self, titles: Titles) -> None:
        assert_that(titles.plain).is_equal_to(BUILDING)


class TestTitlesWhileWaiting(TitlesBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def titles(cls, server: TmuxServer) -> Titles:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        return follow_titles(fake, WAITING_TREE)

    def test_should_show_the_title_in_the_window_suffix_when_the_agent_is_waiting(self, titles: Titles) -> None:
        assert_that(titles.suffix).is_equal_to(" (Building waiting...)")

    def test_should_show_the_title_in_the_tree_when_the_agent_is_waiting(self, titles: Titles) -> None:
        assert_that(titles.tree).is_equal_to(" (Building waiting 0m)")


class TestTitlesWhileWorking(TitlesBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def titles(cls, server: TmuxServer) -> Titles:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.prompt(fake)
        return follow_titles(fake, WORKING_TREE)

    def test_should_show_the_title_in_the_tree_when_the_agent_is_working(self, titles: Titles) -> None:
        assert_that(titles.tree).is_equal_to(" (Building working 0m)")


class TestTitlesBeforeMarking:
    @pytest.fixture(scope="class")
    @classmethod
    def early_title(cls, server: TmuxServer) -> EarlyTitle:
        fake = agent.start_in_window(server, WINDOW)
        unmarked = titled(fake, lambda: fake.title(SYMBOL_TITLE), SYMBOL_TITLE)
        claude_code.start_session(fake)
        return EarlyTitle(pane_title(fake), unmarked, fake.option("@agent_title"))

    def test_should_show_the_symbol_title_on_the_pane_when_the_pane_is_not_marked(
        self, early_title: EarlyTitle
    ) -> None:
        assert_that(early_title.pane_title).is_equal_to(SYMBOL_TITLE)

    def test_should_record_no_title_when_the_pane_is_not_marked(self, early_title: EarlyTitle) -> None:
        assert_that(early_title.unmarked).is_empty()

    def test_should_record_the_existing_title_when_the_pane_is_marked(self, early_title: EarlyTitle) -> None:
        assert_that(early_title.marked).is_equal_to(THINKING)
