import time
from dataclasses import dataclass
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.tmux import TmuxServer

WAKE_AT = 5.0
WITHIN_THE_PERIOD_AT = 17.0
LATER_OUTPUT_AT = 18.0
PAST_THE_PERIOD_AT = 24.0
WAKE_DEADLINE = 30.0
LATER_OUTPUT_DEADLINE = 45.0
SHORT_QUIET_SECONDS = 10
WITHIN_THE_SHORT_PERIOD_AT = 12.0
SHORT_WAKE_DEADLINE = 25.0


@dataclass(frozen=True)
class Slept:
    output: int
    working_within_the_period: str
    marked_after_wake: float
    waiting: str
    working: str


@dataclass(frozen=True)
class LaterOutput:
    later_output: int
    working_past_the_period: str
    waiting: str
    working: str


@dataclass(frozen=True)
class Timeline:
    fake: FakeAgent
    clock: float
    output: int

    @classmethod
    def start(cls, server: TmuxServer) -> Self:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.prompt(fake)
        output = int(fake.print_and_wait())
        return cls(fake, time.monotonic(), output)

    def at(self, offset: float) -> None:
        time.sleep(max(0.0, self.clock + offset - time.monotonic()))

    def read(self, name: str) -> str:
        return self.fake.option(name)

    def wake(self) -> int:
        self.at(WAKE_AT)
        wake = int(time.time())
        self.fake.server.set_wake_time(wake)
        return wake

    def working_at(self, offset: float) -> str:
        self.at(offset)
        return self.read("@agent_working")

    def print_at(self, offset: float) -> int:
        self.at(offset)
        return int(self.fake.print_and_wait(2))

    def wait_for_waiting(self, deadline: float) -> float:
        timeout = max(0.0, self.clock + deadline - time.monotonic())
        self.fake.server.wait_until(lambda: self.read("@agent_working") == "", timeout)
        return time.time()


def sleep_across_a_wake(server: TmuxServer, within_the_period_at: float, deadline: float) -> Slept:
    timeline = Timeline.start(server)
    wake = timeline.wake()
    working_within_the_period = timeline.working_at(within_the_period_at)
    marked_after_wake = timeline.wait_for_waiting(deadline) - wake
    waiting = timeline.read("@agent_waiting")
    working = timeline.read("@agent_working")
    return Slept(timeline.output, working_within_the_period, marked_after_wake, waiting, working)


class TestSleep:
    @pytest.fixture(scope="class")
    @classmethod
    def slept(cls, server: TmuxServer) -> Slept:
        return sleep_across_a_wake(server, WITHIN_THE_PERIOD_AT, WAKE_DEADLINE)

    def test_should_keep_the_pane_working_when_the_quiet_period_after_the_wake_has_not_passed(
        self, slept: Slept
    ) -> None:
        assert_that(slept.working_within_the_period).matches(EPOCH)

    def test_should_wait_the_full_quiet_period_after_the_wake_when_the_pane_was_quiet_across_it(
        self, slept: Slept
    ) -> None:
        assert_that(slept.marked_after_wake).is_greater_than_or_equal_to(plugin.QUIET_SECONDS)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_quiet_period_after_the_wake_passes(
        self, slept: Slept
    ) -> None:
        assert_that(slept.waiting).is_equal_to(str(slept.output))

    def test_should_stop_working_when_the_quiet_period_after_the_wake_passes(self, slept: Slept) -> None:
        assert_that(slept.working).is_empty()


class TestSleepWithLaterOutput:
    @pytest.fixture(scope="class")
    @classmethod
    def later_output(cls, server: TmuxServer) -> LaterOutput:
        timeline = Timeline.start(server)
        timeline.wake()
        later = timeline.print_at(LATER_OUTPUT_AT)
        working_past_the_period = timeline.working_at(PAST_THE_PERIOD_AT)
        timeline.wait_for_waiting(LATER_OUTPUT_DEADLINE)
        waiting = timeline.read("@agent_waiting")
        working = timeline.read("@agent_working")
        return LaterOutput(later, working_past_the_period, waiting, working)

    def test_should_keep_the_pane_live_past_the_quiet_period_after_the_wake_when_the_agent_prints_during_it(
        self, later_output: LaterOutput
    ) -> None:
        assert_that(later_output.working_past_the_period).matches(EPOCH)

    def test_should_mark_the_pane_waiting_from_the_later_output_when_the_output_stops_again(
        self, later_output: LaterOutput
    ) -> None:
        assert_that(later_output.waiting).is_equal_to(str(later_output.later_output))

    def test_should_stop_working_when_the_output_stops_again(self, later_output: LaterOutput) -> None:
        assert_that(later_output.working).is_empty()


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestSleepWithShortQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def slept(cls, server: TmuxServer) -> Slept:
        return sleep_across_a_wake(server, WITHIN_THE_SHORT_PERIOD_AT, SHORT_WAKE_DEADLINE)

    def test_should_keep_the_pane_working_when_the_shorter_quiet_period_after_the_wake_has_not_passed(
        self, slept: Slept
    ) -> None:
        assert_that(slept.working_within_the_period).matches(EPOCH)

    def test_should_wait_the_full_shorter_quiet_period_after_the_wake_when_tamed_quiet_is_set(
        self, slept: Slept
    ) -> None:
        assert_that(slept.marked_after_wake).is_greater_than_or_equal_to(SHORT_QUIET_SECONDS)

    def test_should_mark_the_pane_before_the_default_quiet_period_after_the_wake_when_tamed_quiet_is_shorter(
        self, slept: Slept
    ) -> None:
        assert_that(slept.marked_after_wake).is_less_than(plugin.QUIET_SECONDS)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_shorter_quiet_period_after_the_wake_passes(
        self, slept: Slept
    ) -> None:
        assert_that(slept.waiting).is_equal_to(str(slept.output))
