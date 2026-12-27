import os
import signal
import time
from dataclasses import dataclass
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, processes
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.screen import GRACE, Screen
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
FIRST_WAKE_AT = 12.0
SECOND_WAKE_AT = 22.0
PAST_THE_PERIOD_AFTER_THE_FIRST_WAKE_AT = 32.0
SECOND_WAKE_DEADLINE = 55.0
PASSED_QUIET_SECONDS = 10
WAKE_SOON_AFTER_THE_OUTPUT_AT = 1.2
WAKE_BEFORE_THE_OUTPUT_SECONDS = 1
MARKED_AT_ONCE_WITHIN = 19.0
AT_ONCE_DEADLINE = 30.0
STALE_WINDOW = "stale"
LATER_WINDOW = "later"
STALE_KILLED_AT = plugin.CHECK_DELAY + 2.0
WAKE_BEFORE_THE_SHORT_PERIOD_AT = SHORT_QUIET_SECONDS - 1.0
LATER_WINDOW_AT = SHORT_QUIET_SECONDS + 1.0
REAPED_TIMEOUT = 5.0


@dataclass(frozen=True)
class Slept:
    output: int
    working_within_the_period: str
    marked_after_wake: float
    waiting: str
    working: str
    shown: str
    bells: int


@dataclass(frozen=True)
class WokeTwice:
    output: int
    working_past_the_period_after_the_first_wake: str
    marked_after_the_second_wake: float
    waiting: str
    working: str


@dataclass(frozen=True)
class MarkedAtOnce:
    output: int
    marked_after_output: float
    waiting: str
    working: str


@dataclass(frozen=True)
class LaterOutput:
    later_output: int
    working_past_the_period: str
    waiting: str
    working: str


@dataclass(frozen=True)
class CheckedBesideAWake:
    output: int
    parked_before: str
    remaining: dict[str, str]
    working_when_forgotten: str
    marked_after_wake: float
    waiting: str


@dataclass(frozen=True)
class Timeline:
    fake: FakeAgent
    clock: float
    output: int

    @classmethod
    def start(cls, server: TmuxServer) -> Self:
        return cls.working(agent.start_in_window(server, WINDOW))

    @classmethod
    def working(cls, fake: FakeAgent) -> Self:
        claude_code.prompt(fake)
        output = int(fake.print_and_wait())
        return cls(fake, time.monotonic(), output)

    def left(self, offset: float) -> float:
        return max(0.0, self.clock + offset - time.monotonic())

    def at(self, offset: float) -> None:
        time.sleep(self.left(offset))

    def read(self, name: str) -> str:
        return self.fake.option(name)

    def wake(self, offset: float) -> int:
        self.at(offset)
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
        self.fake.server.wait_until(lambda: self.read("@agent_working") == "", self.left(deadline))
        return time.time()


def sleep_across_a_wake(server: TmuxServer, screen: Screen, within_the_period_at: float, deadline: float) -> Slept:
    timeline = Timeline.start(server)
    wake = timeline.wake(WAKE_AT)
    working_within_the_period = timeline.working_at(within_the_period_at)
    marked_after_wake = timeline.wait_for_waiting(deadline) - wake
    waiting = timeline.read("@agent_waiting")
    working = timeline.read("@agent_working")
    shown = screen.wait_for_text(plugin.MESSAGE_MARK, GRACE)
    bells = screen.wait_for_bells(1, GRACE)
    return Slept(timeline.output, working_within_the_period, marked_after_wake, waiting, working, shown, bells)


def marked_at_once(timeline: Timeline) -> MarkedAtOnce:
    marked_after_output = timeline.wait_for_waiting(AT_ONCE_DEADLINE) - timeline.output
    waiting = timeline.read("@agent_waiting")
    working = timeline.read("@agent_working")
    return MarkedAtOnce(timeline.output, marked_after_output, waiting, working)


def has_died(pid: int) -> bool:
    state = processes.state_of(pid)
    return state == "" or state.startswith("Z")


def parked(server: TmuxServer) -> FakeAgent:
    stale = agent.start_in_shell(server, STALE_WINDOW)
    claude_code.stop(stale)
    stale.suspend_until_parked()
    return stale


def kill_while_parked(stale: FakeAgent) -> None:
    server = stale.server
    os.kill(stale.pid, signal.SIGKILL)
    server.wait_until(lambda: has_died(stale.pid), REAPED_TIMEOUT)
    server.tmux("send-keys", "-t", stale.pane, "Enter")
    server.wait_until(lambda: processes.state_of(stale.pid) == "", REAPED_TIMEOUT)


def check_beside_a_wake(server: TmuxServer) -> CheckedBesideAWake:
    waking = agent.start_in_window(server, WINDOW)
    stale = parked(server)
    timeline = Timeline.working(waking)
    timeline.at(STALE_KILLED_AT)
    kill_while_parked(stale)
    wake = timeline.wake(WAKE_BEFORE_THE_SHORT_PERIOD_AT)
    timeline.at(LATER_WINDOW_AT)
    parked_before = stale.option("@agent_suspended")
    server.tmux("new-window", "-d", "-n", LATER_WINDOW)
    server.wait_until(lambda: stale.marks() == {}, timeline.left(SHORT_WAKE_DEADLINE))
    working_when_forgotten = timeline.read("@agent_working")
    remaining = stale.marks()
    marked_after_wake = timeline.wait_for_waiting(SHORT_WAKE_DEADLINE) - wake
    return CheckedBesideAWake(
        timeline.output,
        parked_before,
        remaining,
        working_when_forgotten,
        marked_after_wake,
        timeline.read("@agent_waiting"),
    )


class TestSleep:
    @pytest.fixture(scope="class")
    @classmethod
    def slept(cls, server: TmuxServer, screen: Screen) -> Slept:
        return sleep_across_a_wake(server, screen, WITHIN_THE_PERIOD_AT, WAKE_DEADLINE)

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

    def test_should_show_no_message_when_the_quiet_period_after_the_wake_passes(self, slept: Slept) -> None:
        assert_that(slept.shown).does_not_contain(plugin.MESSAGE_MARK)

    def test_should_ring_no_bell_when_the_quiet_period_after_the_wake_passes(self, slept: Slept) -> None:
        assert_that(slept.bells).is_equal_to(0)


class TestSleepWithLaterOutput:
    @pytest.fixture(scope="class")
    @classmethod
    def later_output(cls, server: TmuxServer) -> LaterOutput:
        timeline = Timeline.start(server)
        timeline.wake(WAKE_AT)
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
    def slept(cls, server: TmuxServer, screen: Screen) -> Slept:
        return sleep_across_a_wake(server, screen, WITHIN_THE_SHORT_PERIOD_AT, SHORT_WAKE_DEADLINE)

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


class TestSleepWithASecondWake:
    @pytest.fixture(scope="class")
    @classmethod
    def woke_twice(cls, server: TmuxServer) -> WokeTwice:
        timeline = Timeline.start(server)
        timeline.wake(FIRST_WAKE_AT)
        second_wake = timeline.wake(SECOND_WAKE_AT)
        working = timeline.working_at(PAST_THE_PERIOD_AFTER_THE_FIRST_WAKE_AT)
        marked_after_the_second_wake = timeline.wait_for_waiting(SECOND_WAKE_DEADLINE) - second_wake
        return WokeTwice(
            timeline.output,
            working,
            marked_after_the_second_wake,
            timeline.read("@agent_waiting"),
            timeline.read("@agent_working"),
        )

    def test_should_keep_the_pane_working_past_the_quiet_period_after_the_first_wake_when_a_second_wake_comes_during_it(
        self, woke_twice: WokeTwice
    ) -> None:
        assert_that(woke_twice.working_past_the_period_after_the_first_wake).matches(EPOCH)

    def test_should_wait_the_full_quiet_period_after_the_second_wake_when_it_comes_during_the_wait(
        self, woke_twice: WokeTwice
    ) -> None:
        assert_that(woke_twice.marked_after_the_second_wake).is_greater_than_or_equal_to(plugin.QUIET_SECONDS)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_quiet_period_after_the_second_wake_passes(
        self, woke_twice: WokeTwice
    ) -> None:
        assert_that(woke_twice.waiting).is_equal_to(str(woke_twice.output))

    def test_should_stop_working_when_the_quiet_period_after_the_second_wake_passes(
        self, woke_twice: WokeTwice
    ) -> None:
        assert_that(woke_twice.working).is_empty()


@pytest.mark.server_settings(f"set -g @tamed_quiet {PASSED_QUIET_SECONDS}")
class TestSleepWithTheQuietPeriodPassedSinceTheWake:
    @pytest.fixture(scope="class")
    @classmethod
    def marked(cls, server: TmuxServer) -> MarkedAtOnce:
        timeline = Timeline.start(server)
        timeline.wake(WAKE_SOON_AFTER_THE_OUTPUT_AT)
        return marked_at_once(timeline)

    def test_should_mark_the_pane_without_a_further_wait_when_the_quiet_period_has_passed_since_the_wake(
        self, marked: MarkedAtOnce
    ) -> None:
        assert_that(marked.marked_after_output).is_less_than(MARKED_AT_ONCE_WITHIN)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_quiet_period_has_passed_since_the_wake(
        self, marked: MarkedAtOnce
    ) -> None:
        assert_that(marked.waiting).is_equal_to(str(marked.output))

    def test_should_stop_working_when_the_quiet_period_has_passed_since_the_wake(self, marked: MarkedAtOnce) -> None:
        assert_that(marked.working).is_empty()


@pytest.mark.server_settings(f"set -g @tamed_quiet {PASSED_QUIET_SECONDS}")
class TestQuietAfterAWake:
    @pytest.fixture(scope="class")
    @classmethod
    def marked(cls, server: TmuxServer) -> MarkedAtOnce:
        server.set_wake_time(int(time.time()) - WAKE_BEFORE_THE_OUTPUT_SECONDS)
        return marked_at_once(Timeline.start(server))

    def test_should_mark_the_pane_without_a_further_wait_when_its_last_output_came_after_the_wake(
        self, marked: MarkedAtOnce
    ) -> None:
        assert_that(marked.marked_after_output).is_less_than(MARKED_AT_ONCE_WITHIN)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_it_came_after_the_wake(
        self, marked: MarkedAtOnce
    ) -> None:
        assert_that(marked.waiting).is_equal_to(str(marked.output))

    def test_should_stop_working_when_its_last_output_came_after_the_wake(self, marked: MarkedAtOnce) -> None:
        assert_that(marked.working).is_empty()


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestCheckWhileAPaneWaitsOutAWake:
    @pytest.fixture(scope="class")
    @classmethod
    def checked(cls, server: TmuxServer) -> CheckedBesideAWake:
        return check_beside_a_wake(server)

    def test_should_keep_the_stale_parked_record_until_a_check_when_the_parked_agent_was_killed(
        self, checked: CheckedBesideAWake
    ) -> None:
        assert_that(checked.parked_before).is_not_empty()

    def test_should_forget_a_stale_parked_pane_when_another_pane_waits_out_a_wake_during_a_check(
        self, checked: CheckedBesideAWake
    ) -> None:
        assert_that(checked.remaining).is_empty()

    def test_should_forget_a_stale_parked_pane_while_another_pane_still_waits_out_its_wake_when_a_check_runs(
        self, checked: CheckedBesideAWake
    ) -> None:
        assert_that(checked.working_when_forgotten).matches(EPOCH)

    def test_should_wait_the_full_quiet_period_after_the_wake_when_a_check_runs_during_it(
        self, checked: CheckedBesideAWake
    ) -> None:
        assert_that(checked.marked_after_wake).is_greater_than_or_equal_to(SHORT_QUIET_SECONDS)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_a_check_ran_during_the_quiet_period_after_the_wake(
        self, checked: CheckedBesideAWake
    ) -> None:
        assert_that(checked.waiting).is_equal_to(str(checked.output))
