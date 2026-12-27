import re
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
ZERO = "0"
ZERO_TITLE = claude_code.titled(ZERO)
ZERO_WINDOW = "zero"
BUSY_WINDOW = "busy"
UNTITLED_WINDOW = "untitled"
LONE_WINDOW = "lone"
TITLED_PROGRAM = "cat"
BESIDE = f"exec {TITLED_PROGRAM}"
TREE_FORMAT = "#{E:@agent_session_tree_format}"
TREE_ROWS = (TITLED_PROGRAM, LONE_WINDOW)
TREE_TIMEOUT = 10.0
ONE_OTHER = plugin.OTHERS_WAITING.format(1)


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


@dataclass(frozen=True)
class ZeroTitles:
    suffix: str
    message: str
    untitled_message: str
    waiting_tree: str
    working_tree: str
    tree: str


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


def message_of(window: str) -> str:
    return f"{claude_code.LABEL} {plugin.MESSAGE_MARK} {window}"


def tree_row(capture: str, name: str) -> str:
    found = (re.search(rf"(?<=\d: ){re.escape(name)}\b.*", line) for line in capture.splitlines())
    return next((match.group(0).rstrip() for match in found if match), "")


def titled_zero(server: TmuxServer, pane: str) -> None:
    server.tmux("select-pane", "-t", pane, "-T", ZERO)
    server.wait_until(lambda: server.display("#{pane_title}", pane) == ZERO)


def opened_tree(server: TmuxServer, screen: Screen) -> str:
    shell = screen.shown_pane
    server.tmux("choose-tree", "-t", shell, "-F", TREE_FORMAT)
    shown = screen.wait_for_capture(lambda capture: all(tree_row(capture, row) for row in TREE_ROWS), TREE_TIMEOUT)
    screen.send("q")
    server.wait_until(lambda: server.display("#{pane_mode}", shell) == "")
    return shown


class TestTitleThatIsZero:
    @pytest.fixture(scope="class")
    @classmethod
    def zero(cls, server: TmuxServer, screen: Screen) -> ZeroTitles:
        working = agent.start_in_window(server, BUSY_WINDOW)
        working.retitle(ZERO_TITLE)
        claude_code.prompt(working)
        waiting = agent.start_in_window(server, ZERO_WINDOW)
        titled_zero(server, server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", waiting.pane, BESIDE))
        titled_zero(server, server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", LONE_WINDOW))
        waiting.retitle(ZERO_TITLE)
        claude_code.stop(waiting)
        message = screen.wait_for_line(message_of(ZERO_WINDOW), f" › {ZERO}")
        untitled = agent.start_in_window(server, UNTITLED_WINDOW)
        server.tmux("split-window", "-d", "-t", untitled.pane)
        claude_code.stop(untitled)
        untitled_message = screen.wait_for_line(message_of(UNTITLED_WINDOW), ONE_OTHER)
        return ZeroTitles(
            waiting.expanded("@agent_window_suffix"),
            message,
            untitled_message,
            waiting.expanded(WAITING_TREE),
            working.expanded(WORKING_TREE),
            opened_tree(server, screen),
        )

    def test_should_show_the_title_in_the_window_suffix_when_the_title_is_0(self, zero: ZeroTitles) -> None:
        assert_that(zero.suffix).is_equal_to(f" ({ZERO} waiting...)")

    def test_should_name_the_title_in_the_waiting_message_when_the_title_is_0(self, zero: ZeroTitles) -> None:
        assert_that(zero.message).is_equal_to(f"{message_of(ZERO_WINDOW)} › {ZERO}")

    def test_should_end_the_waiting_message_at_the_window_when_the_waiting_pane_of_two_has_no_title(
        self, zero: ZeroTitles
    ) -> None:
        assert_that(zero.untitled_message).is_equal_to(f"{message_of(UNTITLED_WINDOW)}{ONE_OTHER}")

    def test_should_show_the_title_in_the_tree_when_the_title_of_a_waiting_agent_is_0(self, zero: ZeroTitles) -> None:
        assert_that(zero.waiting_tree).is_equal_to(f" ({ZERO} waiting 0m)")

    def test_should_show_the_title_in_the_tree_when_the_title_of_a_working_agent_is_0(self, zero: ZeroTitles) -> None:
        assert_that(zero.working_tree).is_equal_to(f" ({ZERO} working 0m)")

    def test_should_show_the_pane_title_on_the_pane_row_of_the_tree_when_the_pane_title_is_0(
        self, zero: ZeroTitles
    ) -> None:
        assert_that(tree_row(zero.tree, TITLED_PROGRAM)).is_equal_to(f'{TITLED_PROGRAM}: "{ZERO}"')

    def test_should_show_the_pane_title_on_the_window_row_of_the_tree_when_the_title_of_its_only_pane_is_0(
        self, zero: ZeroTitles
    ) -> None:
        assert_that(tree_row(zero.tree, LONE_WINDOW)).is_equal_to(f'{LONE_WINDOW}: "{ZERO}"')
