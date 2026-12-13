import time
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WAITING_WINDOW, WINDOW, FakeAgent
from tests.support.screen import GRACE, STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

QUIET_TIMEOUT = 25.0


@dataclass(frozen=True)
class Quiet:
    last_output: str
    working_after_output: str
    silence: float
    waiting: str
    working: str
    label: str
    screen: str
    bells: int
    status: str


def wait_for_silence(fake: FakeAgent, last_output: str) -> float:
    fake.server.wait_until(lambda: fake.option("@agent_working") == "", QUIET_TIMEOUT)
    return time.time() - int(last_output)


class TestQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer, screen: Screen) -> Quiet:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.prompt(fake)
        last_output = fake.print_and_wait()
        working_after_output = fake.option("@agent_working")
        silence = wait_for_silence(fake, last_output)
        waiting = fake.option("@agent_waiting")
        working = fake.option("@agent_working")
        label = fake.option("@agent_label")
        shown = screen.wait_for_text(plugin.MESSAGE_MARK, GRACE)
        bells = screen.wait_for_bells(1, GRACE)
        status = screen.wait_for_text(WAITING_WINDOW, STATUS_TIMEOUT)
        return Quiet(last_output, working_after_output, silence, waiting, working, label, shown, bells, status)

    def test_should_keep_the_pane_working_when_the_agent_has_just_printed(self, quiet: Quiet) -> None:
        assert_that(quiet.working_after_output).matches(EPOCH)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.waiting).is_equal_to(quiet.last_output)

    def test_should_stop_working_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.working).is_empty()

    def test_should_leave_the_label_empty_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.label).is_empty()

    def test_should_wait_the_full_quiet_period_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.silence).is_greater_than_or_equal_to(plugin.QUIET_SECONDS)

    def test_should_show_no_message_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.screen).does_not_contain(plugin.MESSAGE_MARK)

    def test_should_ring_no_bell_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.bells).is_equal_to(0)

    def test_should_show_the_waiting_suffix_in_the_window_name_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.status).contains(WAITING_WINDOW)

    def test_should_list_the_session_in_the_status_line_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.status).contains(plugin.WAITING_SESSION)
