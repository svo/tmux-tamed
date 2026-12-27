from collections.abc import Callable
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import WINDOW, FakeAgent
from tests.support.screen import STATUS_TIMEOUT, Screen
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
LONG_TITLE = (
    "Rework the status line formats so that a long agent title can never push"
    " the window number, its name and the waiting mark out of the tmux window list."
)
SHORTENED_TITLE = "Rework the status line formats s…"
FULL_TITLE = "Keep the window list in its room"
STYLED_TITLE = "#[fg=red]Fix the parser in the status line formats"
SHORTENED_STYLED_TITLE = "##[fg=red]Fix the parser in the s…"
LONG_WINDOW = "long"
FULL_WINDOW = "full"
STYLED_WINDOW = "styled"
SUFFIX_END = "… waiting...)*"
NAMES_LABEL = "waiting:"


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


@dataclass(frozen=True)
class LongTitleSuffixes:
    long: str
    full: str
    styled: str


@dataclass(frozen=True)
class LongTitleWindowList:
    window_number: str
    line: str


def pane_title(fake: FakeAgent) -> str:
    return fake.option("pane_title")


def titled(fake: FakeAgent, change: Callable[[], None], expected: str) -> str:
    fires = plugin.title_hook_fires(fake.server)
    change()
    fake.server.wait_until(lambda: pane_title(fake) == expected and plugin.title_hook_fires(fake.server) > fires)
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


def waiting_under(server: TmuxServer, window: str, title: str) -> FakeAgent:
    fake = agent.start_in_window(server, window)
    fake.retitle(claude_code.titled(title))
    claude_code.start_session(fake)
    return fake


def suffix_under(server: TmuxServer, window: str, title: str) -> str:
    return waiting_under(server, window, title).expanded("@agent_window_suffix")


def status_line_of(capture: str) -> str:
    return capture.rsplit("\n", 1)[-1]


class TestLongTitleInTheWindowName:
    @pytest.fixture(scope="class")
    @classmethod
    def suffixes(cls, server: TmuxServer) -> LongTitleSuffixes:
        return LongTitleSuffixes(
            suffix_under(server, LONG_WINDOW, LONG_TITLE),
            suffix_under(server, FULL_WINDOW, FULL_TITLE),
            suffix_under(server, STYLED_WINDOW, STYLED_TITLE),
        )

    def test_should_shorten_the_title_in_the_window_suffix_when_the_title_is_long(
        self, suffixes: LongTitleSuffixes
    ) -> None:
        assert_that(suffixes.long).is_equal_to(f" ({SHORTENED_TITLE} waiting...)")

    def test_should_keep_the_whole_title_in_the_window_suffix_when_the_title_takes_32_columns(
        self, suffixes: LongTitleSuffixes
    ) -> None:
        assert_that(suffixes.full).is_equal_to(f" ({FULL_TITLE} waiting...)")

    def test_should_count_style_markup_as_the_text_it_shows_when_a_long_title_is_shortened_in_the_window_suffix(
        self, suffixes: LongTitleSuffixes
    ) -> None:
        assert_that(suffixes.styled).is_equal_to(f" ({SHORTENED_STYLED_TITLE} waiting...)")


class TestLongTitleInTheWindowList:
    @pytest.fixture(scope="class")
    @classmethod
    def window_list(cls, request: pytest.FixtureRequest, server: TmuxServer) -> LongTitleWindowList:
        fake = waiting_under(server, WINDOW, LONG_TITLE)
        server.tmux("select-window", "-t", fake.window)
        screen = Screen.attach(server)
        request.addfinalizer(screen.kill)
        drawn = screen.wait_for_capture(lambda capture: NAMES_LABEL in status_line_of(capture), STATUS_TIMEOUT)
        return LongTitleWindowList(fake.option("window_index"), status_line_of(drawn))

    def test_should_show_the_window_number_and_name_in_the_window_list_when_the_title_is_long(
        self, window_list: LongTitleWindowList
    ) -> None:
        assert_that(window_list.line).contains(f"{window_list.window_number}:{WINDOW} (")

    def test_should_show_the_end_of_the_window_suffix_in_the_window_list_when_the_title_is_long(
        self, window_list: LongTitleWindowList
    ) -> None:
        assert_that(window_list.line).contains(SUFFIX_END)
