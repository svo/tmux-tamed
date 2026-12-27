import os
import re
import shlex
import signal
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, processes
from tests.support.agent import WINDOW, AgentState, FakeAgent
from tests.support.claude_code import DEPTH, LABEL, PATTERN, REQUEST
from tests.support.screen import GRACE, Screen
from tests.support.tmux import TmuxServer

SECOND = "second"
LONG_COMMAND = "agent-with-a-long-command-name"
MONITOR_TIMEOUT = 10.0
REACTION_TIMEOUT = 5.0
BELL_TIMEOUT = 10.0
SEMICOLON_LABEL = "Agent;"
SEMICOLON_PATTERN = f"{PATTERN};"
SEMICOLON_REQUEST = rf"^\d+ {re.escape(DEPTH)} {re.escape(SEMICOLON_PATTERN)}$"
OBSERVE = "observe"
NAMESAKE = "import time; time.sleep(3)"
NAMESAKE_TIMEOUT = 10.0
SHORT_QUIET_SECONDS = 3
QUIET_CHECK_TIMEOUT = 15.0


@dataclass(frozen=True)
class Suspension:
    pid: int
    since: str
    bells: int
    marked: AgentState
    parked: AgentState
    with_second: AgentState
    resumed: AgentState
    bells_after_resume: int
    parked_again: AgentState
    forgotten: AgentState
    remaining: dict[str, str]


@dataclass(frozen=True)
class SemicolonSuspension:
    pid: int
    since: str
    parked: AgentState
    resumed: AgentState


@dataclass(frozen=True)
class OvertakenSuspension:
    held: bool
    back: bool
    since: str
    marked: dict[str, str]
    resumed: AgentState
    remaining: dict[str, str]


@dataclass(frozen=True)
class QuietSuspension:
    held: bool
    pid: int
    since: str
    command: str
    parked: AgentState
    parked_command: str
    resumed: AgentState
    remaining: dict[str, str]


@dataclass(frozen=True)
class NamesakeSuspension:
    back: bool
    since: str
    resumed: AgentState


def has_died(pid: int) -> bool:
    state = processes.state_of(pid)
    return state == "" or state.startswith("Z")


def stop_with_bell(fake: FakeAgent, screen: Screen) -> str:
    since = claude_code.stop(fake)
    screen.wait_for_bells(1, BELL_TIMEOUT)
    return since


def ask_with_bell(fake: FakeAgent, screen: Screen) -> str:
    claude_code.prompt(fake)
    fake.dialog()
    claude_code.ask_permission(fake)
    plugin.wait_for_watchers(fake.server, 1)
    screen.wait_for_bells(1, BELL_TIMEOUT)
    return fake.option("@agent_waiting")


def run_second_python(fake: FakeAgent) -> AgentState:
    server = fake.server
    second = agent.start_in_shell(server, SECOND, pane=fake.pane)
    before_sampled = plugin.observation_counts(server)
    plugin.observers_since(server, before_sampled)
    plugin.run(server, "check")
    with_second = fake.state()
    before_exit = plugin.observation_counts(server)
    second.exit()
    server.wait_until(lambda: agent.is_shell(fake.command), REACTION_TIMEOUT)
    plugin.observers_since(server, before_exit)
    return with_second


def resume(fake: FakeAgent, watchers: int) -> AgentState:
    fake.foreground()
    fake.server.wait_until(lambda: fake.option("@agent_suspended") == "", MONITOR_TIMEOUT)
    plugin.wait_for_watchers(fake.server, watchers)
    return fake.state()


def kill_and_check(fake: FakeAgent) -> AgentState:
    server = fake.server
    os.kill(fake.pid, signal.SIGKILL)
    server.wait_until(lambda: has_died(fake.pid), REACTION_TIMEOUT)
    server.tmux("send-keys", "-t", fake.pane, "Enter")
    server.wait_until(lambda: processes.state_of(fake.pid) == "", REACTION_TIMEOUT)
    plugin.run(server, "check")
    plugin.wait_for_watchers(server, 0)
    return fake.state()


def suspension_of(screen: Screen, fake: FakeAgent, since: str) -> Suspension:
    marked = fake.state()
    bells = screen.bells()
    parked = fake.suspend_until_parked()
    with_second = run_second_python(fake)
    resumed = resume(fake, marked.watchers)
    bells_after_resume = screen.wait_for_bells(bells + 1, GRACE)
    parked_again = fake.suspend_until_parked()
    forgotten = kill_and_check(fake)
    return Suspension(
        pid=fake.pid,
        since=since,
        bells=bells,
        marked=marked,
        parked=parked,
        with_second=with_second,
        resumed=resumed,
        bells_after_resume=bells_after_resume,
        parked_again=parked_again,
        forgotten=forgotten,
        remaining=fake.marks(),
    )


class SuspendBehaviour:
    def test_should_hide_the_waiting_mark_when_the_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked.waiting).is_empty()

    def test_should_hide_the_working_mark_when_the_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked.working).is_empty()

    def test_should_hide_the_label_when_the_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked.label).is_empty()

    def test_should_keep_the_parked_record_when_a_second_python_runs_in_the_shell(self, suspension: Suspension) -> None:
        assert_that(suspension.with_second.suspended).is_equal_to(suspension.parked.suspended)

    def test_should_leave_the_pane_not_waiting_when_a_second_python_runs_in_the_shell(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.with_second.waiting).is_empty()

    def test_should_leave_the_pane_not_working_when_a_second_python_runs_in_the_shell(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.with_second.working).is_empty()

    def test_should_drop_the_parked_record_when_the_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.suspended).is_empty()

    def test_should_ring_no_bell_when_the_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.bells_after_resume).is_equal_to(suspension.bells)

    def test_should_park_the_same_record_when_the_resumed_agent_is_suspended_again(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.parked_again.suspended).is_equal_to(suspension.parked.suspended)

    def test_should_forget_the_pane_when_check_runs_after_the_stopped_agent_is_killed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.remaining).is_empty()


class WorkingSuspendBehaviour(SuspendBehaviour):
    def test_should_record_the_pid_the_state_and_the_time_when_the_working_agent_is_suspended(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.parked.suspended).is_equal_to(f"{suspension.pid} working {suspension.since}")

    def test_should_restore_the_working_mark_with_its_original_time_when_the_working_agent_is_resumed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.resumed.working).is_equal_to(suspension.since)

    def test_should_leave_the_pane_not_waiting_when_the_working_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.waiting).is_empty()


class WaitingSuspendBehaviour(SuspendBehaviour):
    def test_should_record_the_pid_the_state_the_time_and_the_label_when_the_waiting_agent_is_suspended(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.parked.suspended).is_equal_to(f"{suspension.pid} waiting {suspension.since} {LABEL}")

    def test_should_restore_the_waiting_mark_with_its_original_time_when_the_waiting_agent_is_resumed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.resumed.waiting).is_equal_to(suspension.since)

    def test_should_restore_the_label_when_the_waiting_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.label).is_equal_to(LABEL)

    def test_should_leave_the_pane_not_working_when_the_waiting_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.working).is_empty()


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSuspendedWhileWorking(WorkingSuspendBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer, screen: Screen) -> Suspension:
        fake = agent.start_in_shell(server, WINDOW)
        return suspension_of(screen, fake, claude_code.prompt(fake))


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSuspendedWithALongCommandName(WorkingSuspendBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer, screen: Screen) -> Suspension:
        fake = agent.start_in_shell(server, WINDOW, program=agent.python_named(server, LONG_COMMAND))
        return suspension_of(screen, fake, claude_code.prompt(fake))

    def test_should_park_the_marks_when_an_agent_with_a_long_command_name_is_suspended(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.parked.suspended).is_not_empty()


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSuspendedWhileWaiting(WaitingSuspendBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer, screen: Screen) -> Suspension:
        fake = agent.start_in_shell(server, WINDOW)
        return suspension_of(screen, fake, stop_with_bell(fake, screen))

    def test_should_set_no_request_when_a_waiting_agent_without_a_request_is_resumed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.resumed.asking).is_empty()

    def test_should_start_no_approval_watcher_when_a_waiting_agent_without_a_request_is_resumed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.resumed.watchers).is_equal_to(0)


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSuspendedWithDialogOpen(WaitingSuspendBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer, screen: Screen) -> Suspension:
        fake = agent.start_in_shell(server, WINDOW)
        return suspension_of(screen, fake, ask_with_bell(fake, screen))

    def test_should_keep_the_open_request_when_the_asking_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked.asking).is_equal_to(suspension.marked.asking)

    def test_should_stop_the_approval_watcher_when_the_asking_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked.watchers).is_equal_to(0)

    def test_should_set_the_request_again_when_the_asking_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.asking).matches(REQUEST)

    def test_should_give_the_request_a_new_token_when_the_asking_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.token).is_not_equal_to(suspension.marked.token)

    def test_should_restart_the_approval_watcher_when_the_asking_agent_is_resumed(self, suspension: Suspension) -> None:
        assert_that(suspension.resumed.watchers).is_equal_to(1)

    def test_should_leave_no_approval_watcher_when_check_runs_after_the_stopped_asking_agent_is_killed(
        self, suspension: Suspension
    ) -> None:
        assert_that(suspension.forgotten.watchers).is_equal_to(0)


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSuspendedWithALabelAndAPatternEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer) -> SemicolonSuspension:
        fake = agent.start_in_shell(server, WINDOW)
        claude_code.prompt(fake)
        fake.dialog()
        claude_code.ask_permission(fake, SEMICOLON_LABEL, SEMICOLON_PATTERN)
        since = fake.option("@agent_waiting")
        plugin.wait_for_watchers(server, 1)
        parked = fake.suspend_until_parked()
        return SemicolonSuspension(fake.pid, since, parked, resume(fake, 1))

    def test_should_park_the_label_with_its_trailing_semicolon_when_the_asking_agent_is_suspended(
        self, suspension: SemicolonSuspension
    ) -> None:
        assert_that(suspension.parked.suspended).is_equal_to(
            f"{suspension.pid} waiting {suspension.since} {SEMICOLON_LABEL}"
        )

    def test_should_restore_the_label_with_its_trailing_semicolon_when_the_asking_agent_is_resumed(
        self, suspension: SemicolonSuspension
    ) -> None:
        assert_that(suspension.resumed.label).is_equal_to(SEMICOLON_LABEL)

    def test_should_set_the_request_again_with_its_trailing_semicolon_when_the_asking_agent_is_resumed(
        self, suspension: SemicolonSuspension
    ) -> None:
        assert_that(suspension.resumed.asking).matches(SEMICOLON_REQUEST)


def resumed_while_its_suspension_is_handled(server: TmuxServer) -> OvertakenSuspension:
    fake = agent.start_in_shell(server, WINDOW)
    since = claude_code.stop(fake)
    marked = fake.marks()
    server.hold_ps()
    fake.suspend()
    with server.ps_held() as held:
        fake.foreground()
        back = server.wait_until(lambda: not agent.is_shell(fake.command), REACTION_TIMEOUT)
    server.wait_until(lambda: plugin.pids_running(server, OBSERVE) == [], REACTION_TIMEOUT)
    return OvertakenSuspension(held, back, since, marked, fake.state(), fake.marks())


class TestResumedWhileItsSuspensionIsHandled:
    @pytest.fixture(scope="class")
    @classmethod
    def overtaken(cls, server: TmuxServer) -> OvertakenSuspension:
        return resumed_while_its_suspension_is_handled(server)

    def test_should_hold_the_look_for_a_stopped_agent_when_the_agent_is_suspended(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.held).is_true()

    def test_should_bring_the_agent_back_to_the_front_when_fg_comes_while_its_suspension_is_handled(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.back).is_true()

    def test_should_keep_the_waiting_mark_when_the_agent_is_resumed_before_its_suspension_is_handled(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.resumed.waiting).is_equal_to(overtaken.since)

    def test_should_keep_the_label_when_the_agent_is_resumed_before_its_suspension_is_handled(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.resumed.label).is_equal_to(LABEL)

    def test_should_park_nothing_when_the_agent_is_resumed_before_its_suspension_is_handled(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.resumed.suspended).is_empty()

    def test_should_keep_every_mark_when_the_agent_is_resumed_before_its_suspension_is_handled(
        self, overtaken: OvertakenSuspension
    ) -> None:
        assert_that(overtaken.remaining).is_equal_to(overtaken.marked)


def suspended_while_the_quiet_check_marks_the_pane(server: TmuxServer) -> QuietSuspension:
    fake = agent.start_in_shell(server, WINDOW)
    server.hold_wake()
    since = claude_code.prompt(fake)
    command = fake.option("@agent_command")
    with server.wake_held(QUIET_CHECK_TIMEOUT) as held:
        fake.suspend()
        fake.wait_for_option("@agent_suspended")
    server.wait_until(lambda: plugin.pids_running(server, OBSERVE) == [], REACTION_TIMEOUT)
    parked = fake.state()
    parked_command = fake.option("@agent_command")
    resumed = resume(fake, 0)
    fake.exit()
    server.wait_until(lambda: fake.marks() == {}, REACTION_TIMEOUT)
    return QuietSuspension(held, fake.pid, since, command, parked, parked_command, resumed, fake.marks())


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestSuspendedWhileTheQuietCheckMarksThePane:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet_suspension(cls, server: TmuxServer) -> QuietSuspension:
        return suspended_while_the_quiet_check_marks_the_pane(server)

    def test_should_hold_the_quiet_check_at_its_look_for_a_wake_when_the_working_pane_goes_quiet(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.held).is_true()

    def test_should_keep_the_marks_parked_when_the_agent_is_suspended_while_the_quiet_check_marks_the_pane(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.parked.suspended).is_equal_to(
            f"{quiet_suspension.pid} working {quiet_suspension.since}"
        )

    def test_should_leave_the_pane_not_waiting_when_the_agent_is_suspended_while_the_quiet_check_marks_the_pane(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.parked.waiting).is_empty()

    def test_should_keep_the_agents_command_when_the_agent_is_suspended_while_the_quiet_check_marks_the_pane(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.parked_command).is_equal_to(quiet_suspension.command)

    def test_should_restore_the_working_mark_when_the_agent_suspended_while_the_quiet_check_marked_the_pane_is_resumed(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.resumed.working).is_equal_to(quiet_suspension.since)

    def test_should_forget_the_pane_when_the_agent_suspended_while_the_quiet_check_marked_the_pane_exits(
        self, quiet_suspension: QuietSuspension
    ) -> None:
        assert_that(quiet_suspension.remaining).is_empty()


def namesake_then_foreground(server: TmuxServer) -> str:
    namesake = shlex.join([agent.PYTHON, "-c", NAMESAKE])
    return f"PATH={shlex.quote(server.environment['PATH'])} {namesake}; fg"


def resumed_right_after_a_namesake_exits(server: TmuxServer) -> NamesakeSuspension:
    fake = agent.start_in_shell(server, WINDOW)
    since = claude_code.stop(fake)
    fake.suspend_until_parked()
    server.tmux("send-keys", "-t", fake.pane, namesake_then_foreground(server), "Enter")
    back = server.wait_until(lambda: "+" in processes.state_of(fake.pid), NAMESAKE_TIMEOUT)
    plugin.run(server, "check")
    return NamesakeSuspension(back, since, fake.state())


class TestResumedRightAfterANamesakeExits:
    @pytest.fixture(scope="class")
    @classmethod
    def namesake(cls, server: TmuxServer) -> NamesakeSuspension:
        return resumed_right_after_a_namesake_exits(server)

    def test_should_bring_the_agent_back_to_the_front_when_fg_follows_the_exit_of_a_program_of_the_same_name(
        self, namesake: NamesakeSuspension
    ) -> None:
        assert_that(namesake.back).is_true()

    def test_should_restore_the_waiting_mark_at_the_next_check_when_fg_follows_the_exit_of_a_program_of_the_same_name(
        self, namesake: NamesakeSuspension
    ) -> None:
        assert_that(namesake.resumed.waiting).is_equal_to(namesake.since)

    def test_should_restore_the_label_at_the_next_check_when_fg_follows_the_exit_of_a_program_of_the_same_name(
        self, namesake: NamesakeSuspension
    ) -> None:
        assert_that(namesake.resumed.label).is_equal_to(LABEL)

    def test_should_drop_the_parked_record_at_the_next_check_when_fg_follows_the_exit_of_a_program_of_the_same_name(
        self, namesake: NamesakeSuspension
    ) -> None:
        assert_that(namesake.resumed.suspended).is_empty()
