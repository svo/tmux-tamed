from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, FakeAgent
from tests.support.claude_code import LABEL
from tests.support.screen import STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

WINDOW = "pair"
SECOND_LABEL = "Second Agent"
FIRST_TITLE = claude_code.titled("Alpha")
SECOND_TITLE = claude_code.titled("Beta")
ONE_WAITING_SUFFIX = " (Alpha waiting...)"
TWO_WAITING_SUFFIX = " (2 waiting...)"
MESSAGE = f"{SECOND_LABEL} {plugin.MESSAGE_MARK} {WINDOW} › Beta"
WINDOW_NAME = f"{WINDOW}{TWO_WAITING_SUFFIX}"


@dataclass(frozen=True)
class PaneMarks:
    waiting: str
    label: str
    title: str
    suffix: str


@dataclass(frozen=True)
class TwoPanes:
    window_panes: str
    one_waiting_suffix: str
    first: PaneMarks
    second: PaneMarks
    waiting_count: str
    message: str
    status: str


def pane_marks(fake: FakeAgent) -> PaneMarks:
    return PaneMarks(
        fake.option("@agent_waiting"),
        fake.option("@agent_label"),
        fake.option("@agent_title"),
        fake.expanded("@agent_window_suffix"),
    )


def wait_in_two_panes(screen: Screen, first: FakeAgent, second: FakeAgent) -> TwoPanes:
    first.retitle(FIRST_TITLE)
    second.retitle(SECOND_TITLE)
    claude_code.start_session(first)
    one_waiting_suffix = first.expanded("@agent_window_suffix")
    claude_code.stop(second, SECOND_LABEL)
    message = screen.wait_for_text(MESSAGE)
    status = screen.wait_for_text(WINDOW_NAME, STATUS_TIMEOUT)
    waiting_count = first.expanded("@agent_window_waiting")
    return TwoPanes(
        first.option("window_panes"),
        one_waiting_suffix,
        pane_marks(first),
        pane_marks(second),
        waiting_count,
        message,
        status,
    )


class TestTwoWaitingAgentsInOneWindow:
    @pytest.fixture(scope="class")
    @classmethod
    def two_panes(cls, server: TmuxServer, screen: Screen) -> TwoPanes:
        first = agent.start_in_window(server, WINDOW)
        second = agent.start_in_split(server, first.pane, "second")
        screen.show(first.pane)
        return wait_in_two_panes(screen, first, second)

    def test_should_hold_two_panes_when_the_second_agent_is_split_from_the_first(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.window_panes).is_equal_to("2")

    def test_should_show_the_title_in_the_window_suffix_when_one_pane_is_waiting(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.one_waiting_suffix).is_equal_to(ONE_WAITING_SUFFIX)

    def test_should_count_the_waiting_panes_in_the_window_suffix_when_both_panes_are_waiting(
        self, two_panes: TwoPanes
    ) -> None:
        assert_that(two_panes.first.suffix).is_equal_to(TWO_WAITING_SUFFIX)

    def test_should_show_the_same_window_suffix_from_the_second_pane_when_both_panes_are_waiting(
        self, two_panes: TwoPanes
    ) -> None:
        assert_that(two_panes.second.suffix).is_equal_to(TWO_WAITING_SUFFIX)

    def test_should_count_two_waiting_panes_when_both_panes_are_waiting(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.waiting_count).is_equal_to("2")

    def test_should_mark_the_first_pane_waiting_when_both_agents_wait(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.first.waiting).matches(EPOCH)

    def test_should_mark_the_second_pane_waiting_when_both_agents_wait(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.second.waiting).matches(EPOCH)

    def test_should_keep_the_first_label_when_the_second_pane_is_marked(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.first.label).is_equal_to(LABEL)

    def test_should_keep_the_first_title_when_the_second_pane_is_marked(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.first.title).is_equal_to("Alpha")

    def test_should_label_the_second_pane_with_its_own_label_when_it_is_marked(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.second.label).is_equal_to(SECOND_LABEL)

    def test_should_record_the_second_title_on_its_own_pane_when_it_is_marked(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.second.title).is_equal_to("Beta")

    def test_should_name_the_title_in_the_message_when_the_window_holds_two_panes(self, two_panes: TwoPanes) -> None:
        assert_that(two_panes.message).contains(MESSAGE)

    def test_should_show_the_waiting_count_in_the_window_name_when_both_panes_are_waiting(
        self, two_panes: TwoPanes
    ) -> None:
        assert_that(two_panes.status).contains(WINDOW_NAME)
