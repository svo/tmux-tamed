import os
import re
import signal
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WAITING_WINDOW, WINDOW, FakeAgent
from tests.support.claude_code import LABEL, MESSAGE
from tests.support.screen import GRACE, STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

SHORT_QUIET_SECONDS = 3
QUIET_TIMEOUT = 15.0
SEMICOLON_LABEL = "Agent;"
TICKER_WINDOW = "ticker"
TICKER = "i=0; while :; do i=$((i+1)); echo tick $i; sleep 0.2; done"
TICK = re.compile(r"tick (\d+)")
TICKS_TO_DRAW = 2
DRAW_TIMEOUT = 2.5
TYPED = "typedwhilethemessageshows"
KEY_TIMEOUT = 1.5
FILLING_SIZES = (4096, 1)
MOST_FILLING = 1 << 20
FULL_TIMEOUT = 5.0
FULL_INTERVAL = 0.2
OTHER_SESSION = "other"
HOOK_TIMEOUT = 3.0
LINES_AFTER_HOOK = 7
SIGNALLED_WINDOWS = ("signalled", "next")


@dataclass(frozen=True)
class Started:
    waiting: str
    label: str
    bells: int
    screen: str


@dataclass(frozen=True)
class Prompted:
    working: str
    waiting: str


@dataclass(frozen=True)
class Stopped:
    waiting: str
    working: str
    screen: str
    status: str
    bells: int


@dataclass(frozen=True)
class SemicolonLabels:
    started: str
    stopped: str
    went_quiet: bool
    stopped_after_quiet: str


@dataclass(frozen=True)
class MessageOverWork:
    first_tick: int
    later_tick: int
    later_screen: str
    closed_by_key: bool
    keys_reached: bool


@dataclass(frozen=True)
class StalledTerminal:
    filled: bool
    hook_finished: bool
    other_screen: str
    next_signal_applied: bool
    bells_after_reading: int


@dataclass(frozen=True)
class LifeCycle:
    started: Started
    prompted: Prompted
    stopped: Stopped


@dataclass(frozen=True)
class InterruptedTurn:
    waiting: str
    working: str
    label: str
    screen: str
    bells: int


def start_session(screen: Screen, fake: FakeAgent) -> Started:
    waiting = claude_code.start_session(fake)
    bells = screen.settled_bells(0)
    return Started(waiting, fake.option("@agent_label"), bells, screen.capture())


def submit_prompt(fake: FakeAgent) -> Prompted:
    working = claude_code.prompt(fake)
    return Prompted(working, fake.option("@agent_waiting"))


def stop(screen: Screen, fake: FakeAgent, expected_bells: int) -> Stopped:
    waiting = claude_code.stop(fake)
    shown = screen.wait_for_text(MESSAGE)
    bells = screen.settled_bells(expected_bells)
    status = screen.wait_for_text(WAITING_WINDOW, STATUS_TIMEOUT)
    return Stopped(waiting, fake.option("@agent_working"), shown, status, bells)


def run_life_cycle(screen: Screen, fake: FakeAgent, expected_bells: int) -> LifeCycle:
    started = start_session(screen, fake)
    prompted = submit_prompt(fake)
    return LifeCycle(started, prompted, stop(screen, fake, expected_bells))


class LifeCycleBehaviour:
    def test_should_mark_the_pane_waiting_when_the_session_starts(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.started.waiting).matches(EPOCH)

    def test_should_label_the_pane_when_the_session_starts(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.started.label).is_equal_to(LABEL)

    def test_should_ring_no_bell_when_the_session_starts(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.started.bells).is_equal_to(0)

    def test_should_show_no_message_when_the_session_starts(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.started.screen).does_not_contain(MESSAGE)

    def test_should_mark_the_pane_working_when_a_prompt_is_submitted(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.prompted.working).matches(EPOCH)

    def test_should_stop_waiting_when_a_prompt_is_submitted(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.prompted.waiting).is_empty()

    def test_should_mark_the_pane_waiting_when_the_agent_stops(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.stopped.waiting).matches(EPOCH)

    def test_should_stop_working_when_the_agent_stops(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.stopped.working).is_empty()

    def test_should_show_the_waiting_message_when_the_agent_stops(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.stopped.screen).contains(MESSAGE)

    def test_should_show_the_waiting_suffix_in_the_window_name_when_the_agent_stops(
        self, life_cycle: LifeCycle
    ) -> None:
        assert_that(life_cycle.stopped.status).contains(WAITING_WINDOW)


class TestLifeCycleSeen(LifeCycleBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def life_cycle(cls, server: TmuxServer, screen: Screen) -> LifeCycle:
        server.set_front_pid(screen.terminal_pid)
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        return run_life_cycle(screen, fake, 0)

    def test_should_ring_no_bell_when_the_agent_stops_on_screen_in_the_frontmost_application(
        self, life_cycle: LifeCycle
    ) -> None:
        assert_that(life_cycle.stopped.bells).is_equal_to(0)


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestLifeCycleUnseen(LifeCycleBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def life_cycle(cls, server: TmuxServer, screen: Screen) -> LifeCycle:
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        return run_life_cycle(screen, fake, 1)

    def test_should_ring_one_bell_when_the_agent_stops_behind_another_application(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.stopped.bells).is_equal_to(1)


class TestLifeCycleOtherWindow(LifeCycleBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def life_cycle(cls, server: TmuxServer, screen: Screen) -> LifeCycle:
        server.set_front_pid(screen.terminal_pid)
        fake = agent.start_in_window(server, WINDOW)
        return run_life_cycle(screen, fake, 1)

    def test_should_ring_a_bell_when_the_agent_stops_in_a_window_the_client_does_not_show(
        self, life_cycle: LifeCycle
    ) -> None:
        assert_that(life_cycle.stopped.bells).is_equal_to(1)


@pytest.mark.server_without(*tmux.MACOS_ONLY_COMMANDS)
class TestLifeCycleSeenWithoutLsappinfo(LifeCycleBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def life_cycle(cls, server: TmuxServer, screen: Screen) -> LifeCycle:
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        return run_life_cycle(screen, fake, 0)

    def test_should_find_no_lsappinfo_when_the_server_leaves_out_the_macos_only_commands(
        self, server: TmuxServer
    ) -> None:
        assert_that(server.finds("lsappinfo")).is_false()

    def test_should_ring_no_bell_when_the_agent_stops_on_screen_without_lsappinfo(self, life_cycle: LifeCycle) -> None:
        assert_that(life_cycle.stopped.bells).is_equal_to(0)


@pytest.mark.server_without(*tmux.MACOS_ONLY_COMMANDS)
class TestLifeCycleOtherWindowWithoutLsappinfo(LifeCycleBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def life_cycle(cls, server: TmuxServer, screen: Screen) -> LifeCycle:
        fake = agent.start_in_window(server, WINDOW)
        return run_life_cycle(screen, fake, 1)

    def test_should_ring_a_bell_when_the_agent_stops_in_a_window_the_client_does_not_show_without_lsappinfo(
        self, life_cycle: LifeCycle
    ) -> None:
        assert_that(life_cycle.stopped.bells).is_equal_to(1)


def interrupt_turn(screen: Screen, fake: FakeAgent) -> InterruptedTurn:
    claude_code.interrupt(fake)
    waiting = fake.wait_for_option("@agent_waiting")
    shown = screen.wait_for_text(MESSAGE)
    bells = screen.settled_bells(0)
    return InterruptedTurn(waiting, fake.option("@agent_working"), fake.option("@agent_label"), shown, bells)


class TestTurnInterrupted:
    @pytest.fixture(scope="class")
    @classmethod
    def interrupted(cls, server: TmuxServer, screen: Screen) -> InterruptedTurn:
        server.set_front_pid(screen.terminal_pid)
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        claude_code.start_session(fake)
        claude_code.prompt(fake)
        return interrupt_turn(screen, fake)

    def test_should_mark_the_pane_waiting_when_the_turn_is_interrupted(self, interrupted: InterruptedTurn) -> None:
        assert_that(interrupted.waiting).matches(EPOCH)

    def test_should_stop_working_when_the_turn_is_interrupted(self, interrupted: InterruptedTurn) -> None:
        assert_that(interrupted.working).is_empty()

    def test_should_label_the_pane_when_the_turn_is_interrupted(self, interrupted: InterruptedTurn) -> None:
        assert_that(interrupted.label).is_equal_to(LABEL)

    def test_should_show_the_waiting_message_when_the_turn_is_interrupted(self, interrupted: InterruptedTurn) -> None:
        assert_that(interrupted.screen).contains(MESSAGE)

    def test_should_ring_no_bell_when_the_turn_is_interrupted_on_screen_in_the_frontmost_application(
        self, interrupted: InterruptedTurn
    ) -> None:
        assert_that(interrupted.bells).is_equal_to(0)


def last_tick(text: str) -> int:
    ticks = TICK.findall(text)
    return int(ticks[-1]) if ticks else 0


def typed_into(server: TmuxServer, pane: str) -> bool:
    history = server.tmux("capture-pane", "-p", "-J", "-S", "-", "-t", pane)
    return TYPED in "".join(TICK.sub("", history).split())


def start_ticker(server: TmuxServer) -> str:
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", TICKER_WINDOW, TICKER)
    if not server.wait_until(lambda: last_tick(server.tmux("capture-pane", "-p", "-t", pane)) > 0):
        raise TimeoutError(f"pane {pane} printed no tick")
    return pane


class TestWaitingMessageOverWorkOnScreen:
    @pytest.fixture(scope="class")
    @classmethod
    def message_over_work(cls, server: TmuxServer, screen: Screen) -> MessageOverWork:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        claude_code.prompt(fake)
        ticker = start_ticker(server)
        screen.show(ticker)
        claude_code.stop(fake)
        first_tick = last_tick(screen.wait_for_text(MESSAGE))
        later = screen.wait_for_capture(lambda capture: last_tick(capture) > first_tick + TICKS_TO_DRAW, DRAW_TIMEOUT)
        screen.send("-l", TYPED)
        closed_by_key = MESSAGE not in screen.wait_for_text_gone(MESSAGE, KEY_TIMEOUT)
        keys_reached = server.wait_until(lambda: typed_into(server, ticker))
        return MessageOverWork(first_tick, last_tick(later), later, closed_by_key, keys_reached)

    def test_should_keep_drawing_the_pane_on_screen_when_the_waiting_message_shows(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.later_tick).is_greater_than(message_over_work.first_tick)

    def test_should_still_show_the_waiting_message_when_the_pane_under_it_is_drawn_again(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.later_screen).contains(MESSAGE)

    def test_should_close_the_waiting_message_when_a_key_is_typed_in_the_client(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.closed_by_key).is_true()

    def test_should_pass_the_keys_to_the_pane_when_they_are_typed_while_the_waiting_message_shows(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.keys_reached).is_true()


def written_until_refused(descriptor: int, size: int) -> int:
    written = 0
    try:
        while written < MOST_FILLING:
            written += os.write(descriptor, bytes(size))
    except BlockingIOError:
        pass
    return written


def accepted(terminal: str) -> int:
    descriptor = os.open(terminal, os.O_WRONLY | os.O_NONBLOCK | os.O_NOCTTY)
    try:
        return sum(written_until_refused(descriptor, size) for size in FILLING_SIZES)
    finally:
        os.close(descriptor)


def stall_and_stop(server: TmuxServer, screen: Screen, fake: FakeAgent) -> StalledTerminal:
    signalled, following = (agent.new_shell_window(server, name) for name in SIGNALLED_WINDOWS)
    server.tmux("new-session", "-d", "-s", OTHER_SESSION)
    other = Screen.attach(server, OTHER_SESSION)
    terminal = screen.terminal_pid
    os.kill(terminal, signal.SIGSTOP)
    try:
        full = server.wait_until(lambda: accepted(screen.client) == 0, FULL_TIMEOUT, FULL_INTERVAL)
        claude_code.stop(fake)
        fake.print(LINES_AFTER_HOOK)
        hook_finished = server.wait_until(lambda: fake.shows(f"line {LINES_AFTER_HOOK}"), HOOK_TIMEOUT)
        other_screen = other.wait_for_text(MESSAGE, HOOK_TIMEOUT)
        plugin.signal_by_title(server, signalled, f"waiting {LABEL}")
        plugin.signal_by_title(server, following, "working")
        applied = server.wait_until(lambda: server.display("#{@agent_working}", following) != "", HOOK_TIMEOUT)
    finally:
        os.kill(terminal, signal.SIGCONT)
        other.kill()
    return StalledTerminal(full, hook_finished, other_screen, applied, screen.wait_for_bells(1))


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestWaitingWhileATerminalHasStoppedReading:
    @pytest.fixture(scope="class")
    @classmethod
    def stalled(cls, server: TmuxServer, screen: Screen) -> StalledTerminal:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        claude_code.prompt(fake)
        return stall_and_stop(server, screen, fake)

    def test_should_fill_the_terminal_of_the_first_client_when_it_stops_reading(self, stalled: StalledTerminal) -> None:
        assert_that(stalled.filled).is_true()

    def test_should_finish_the_hook_when_a_client_terminal_has_stopped_reading(self, stalled: StalledTerminal) -> None:
        assert_that(stalled.hook_finished).is_true()

    def test_should_show_the_waiting_message_to_the_next_client_when_a_client_terminal_has_stopped_reading(
        self, stalled: StalledTerminal
    ) -> None:
        assert_that(stalled.other_screen).contains(MESSAGE)

    def test_should_apply_the_next_title_signal_when_a_client_terminal_has_stopped_reading(
        self, stalled: StalledTerminal
    ) -> None:
        assert_that(stalled.next_signal_applied).is_true()

    def test_should_ring_the_bell_of_the_first_client_when_its_terminal_reads_again(
        self, stalled: StalledTerminal
    ) -> None:
        assert_that(stalled.bells_after_reading).is_greater_than_or_equal_to(1)


def label_on_start(server: TmuxServer) -> str:
    fake = agent.start_in_window(server, "started")
    claude_code.start_session(fake, SEMICOLON_LABEL)
    return fake.option("@agent_label")


def label_on_stop(server: TmuxServer) -> str:
    fake = agent.start_in_window(server, "stopped")
    claude_code.prompt(fake)
    claude_code.stop(fake, SEMICOLON_LABEL)
    return fake.option("@agent_label")


def label_on_stop_after_quiet(server: TmuxServer) -> tuple[bool, str]:
    fake = agent.start_in_window(server, "quiet")
    claude_code.prompt(fake)
    fake.print_and_wait()
    went_quiet = server.wait_until(lambda: fake.option("@agent_waiting") != "", QUIET_TIMEOUT)
    claude_code.stop(fake, SEMICOLON_LABEL)
    return went_quiet, fake.wait_for_option("@agent_label")


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestLabelsEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def labels(cls, server: TmuxServer) -> SemicolonLabels:
        return SemicolonLabels(label_on_start(server), label_on_stop(server), *label_on_stop_after_quiet(server))

    def test_should_keep_the_trailing_semicolon_of_the_label_when_the_session_starts(
        self, labels: SemicolonLabels
    ) -> None:
        assert_that(labels.started).is_equal_to(SEMICOLON_LABEL)

    def test_should_keep_the_trailing_semicolon_of_the_label_when_the_agent_stops(
        self, labels: SemicolonLabels
    ) -> None:
        assert_that(labels.stopped).is_equal_to(SEMICOLON_LABEL)

    def test_should_mark_the_pane_waiting_before_the_agent_stops_when_the_agent_goes_quiet(
        self, labels: SemicolonLabels
    ) -> None:
        assert_that(labels.went_quiet).is_true()

    def test_should_keep_the_trailing_semicolon_of_the_label_when_the_agent_stops_after_going_quiet(
        self, labels: SemicolonLabels
    ) -> None:
        assert_that(labels.stopped_after_quiet).is_equal_to(SEMICOLON_LABEL)


DEFAULT_LABEL = "Agent"
SPACES_LABEL = "  "
SPACES_TITLE_WINDOW = "spaced"
SPACES_READY_WINDOW = "ready"


@dataclass(frozen=True)
class SpacesLabels:
    signalled: str
    message: str
    ready: str


def labels_of_only_spaces(server: TmuxServer, screen: Screen) -> SpacesLabels:
    signalled = agent.new_shell_window(server, SPACES_TITLE_WINDOW)
    plugin.signal_by_title(server, signalled, f"waiting {SPACES_LABEL}")
    server.wait_until(lambda: server.display("#{@agent_waiting}", signalled) != "")
    message = screen.wait_for_line(f"{plugin.MESSAGE_MARK} {SPACES_TITLE_WINDOW}")
    ready = agent.new_shell_window(server, SPACES_READY_WINDOW)
    plugin.run(server, "ready", SPACES_LABEL, pane=ready)
    return SpacesLabels(server.expand("#{@agent_label}", signalled), message, server.expand("#{@agent_label}", ready))


class TestLabelOfOnlySpaces:
    @pytest.fixture(scope="class")
    @classmethod
    def labels(cls, server: TmuxServer, screen: Screen) -> SpacesLabels:
        return labels_of_only_spaces(server, screen)

    def test_should_label_the_pane_agent_when_a_title_gives_a_label_of_only_spaces(self, labels: SpacesLabels) -> None:
        assert_that(labels.signalled).is_equal_to(DEFAULT_LABEL)

    def test_should_announce_the_agent_as_agent_when_the_label_holds_only_spaces(self, labels: SpacesLabels) -> None:
        assert_that(labels.message).is_equal_to(f"{DEFAULT_LABEL} {plugin.MESSAGE_MARK} {SPACES_TITLE_WINDOW}")

    def test_should_label_the_pane_agent_when_ready_is_given_a_label_of_only_spaces(self, labels: SpacesLabels) -> None:
        assert_that(labels.ready).is_equal_to(DEFAULT_LABEL)


BACKGROUND_MARK = " · "
MESSAGE_SEPARATOR = "›"
ALONE_WINDOW = "alone"
BESIDE_WORK_WINDOW = "beside"
SECOND_WINDOW = "second"
THIRD_WINDOW = "third"
ONE_OTHER = plugin.OTHERS_WAITING.format(1)
TWO_OTHERS = plugin.OTHERS_WAITING.format(2)


@dataclass(frozen=True)
class MessageCounts:
    alone: str
    beside_work: str
    one_other: str
    two_others: str


def message_mark(window: str) -> str:
    return f"{LABEL} {plugin.MESSAGE_MARK} {window}"


def message_of(screen: Screen, window: str, count: str = "") -> str:
    return screen.wait_for_line(message_mark(window), count)


def stopped_in(server: TmuxServer, window: str) -> FakeAgent:
    fake = agent.start_in_window(server, window)
    claude_code.stop(fake)
    return fake


class TestWaitingMessageCountsTheOtherWaitingAgents:
    @pytest.fixture(scope="class")
    @classmethod
    def counts(cls, server: TmuxServer, screen: Screen) -> MessageCounts:
        alone = stopped_in(server, ALONE_WINDOW)
        shown_alone = message_of(screen, ALONE_WINDOW)
        claude_code.prompt(alone)
        stopped_in(server, BESIDE_WORK_WINDOW)
        shown_beside_work = message_of(screen, BESIDE_WORK_WINDOW)
        stopped_in(server, SECOND_WINDOW)
        shown_one_other = message_of(screen, SECOND_WINDOW, ONE_OTHER)
        stopped_in(server, THIRD_WINDOW)
        return MessageCounts(
            shown_alone, shown_beside_work, shown_one_other, message_of(screen, THIRD_WINDOW, TWO_OTHERS)
        )

    def test_should_show_no_count_in_the_waiting_message_when_no_other_agent_is_waiting(
        self, counts: MessageCounts
    ) -> None:
        assert_that(counts.alone).is_equal_to(message_mark(ALONE_WINDOW))

    def test_should_leave_working_agents_out_of_the_waiting_message_when_the_only_other_agent_is_working(
        self, counts: MessageCounts
    ) -> None:
        assert_that(counts.beside_work).is_equal_to(message_mark(BESIDE_WORK_WINDOW))

    def test_should_leave_the_announcing_agent_out_of_the_count_when_one_other_agent_is_waiting(
        self, counts: MessageCounts
    ) -> None:
        assert_that(counts.one_other).is_equal_to(message_mark(SECOND_WINDOW) + ONE_OTHER)

    def test_should_count_the_other_waiting_agents_in_the_waiting_message_when_two_others_are_waiting(
        self, counts: MessageCounts
    ) -> None:
        assert_that(counts.two_others).is_equal_to(message_mark(THIRD_WINDOW) + TWO_OTHERS)


RUNNING_SHELL = f"{BACKGROUND_MARK}1 shell running"
TITLED_WINDOW = "titled"
NARROW_WINDOW = "narrow"
SIGNALLED_WINDOW = "signalled"
SIGNALLED_LABEL = "Container"
AGENT_TITLE = "Fix the tests"


@dataclass(frozen=True)
class BackgroundMessages:
    alone: str
    beside_another: str
    titled: str
    narrow: str
    signalled: str


def ended_with_a_shell(fake: FakeAgent) -> FakeAgent:
    claude_code.prompt(fake)
    claude_code.end_turn_with(fake, claude_code.background_task(claude_code.SHELL))
    fake.wait_for_option("@agent_waiting")
    return fake


def titled_beside_a_pane(server: TmuxServer) -> FakeAgent:
    fake = agent.start_in_window(server, TITLED_WINDOW)
    server.tmux("split-window", "-d", "-t", fake.pane)
    fake.retitle(claude_code.titled(AGENT_TITLE))
    return ended_with_a_shell(fake)


def signalled_message(server: TmuxServer, screen: Screen) -> str:
    pane = agent.new_shell_window(server, SIGNALLED_WINDOW)
    plugin.signal_by_title(server, pane, f"waiting {SIGNALLED_LABEL}")
    message = screen.wait_for_line(f"{plugin.MESSAGE_MARK} {SIGNALLED_WINDOW}")
    plugin.run(server, "clear", pane=pane)
    return message


class TestWaitingMessageNamesTheBackgroundWork:
    @pytest.fixture(scope="class")
    @classmethod
    def messages(cls, server: TmuxServer, screen: Screen) -> BackgroundMessages:
        signalled = signalled_message(server, screen)
        ended_with_a_shell(agent.start_in_window(server, ALONE_WINDOW))
        alone = message_of(screen, ALONE_WINDOW)
        ended_with_a_shell(agent.start_in_window(server, SECOND_WINDOW))
        beside_another = message_of(screen, SECOND_WINDOW, ONE_OTHER)
        titled_beside_a_pane(server)
        titled = message_of(screen, TITLED_WINDOW, TWO_OTHERS)
        narrow = agent.start_in_window(server, NARROW_WINDOW)
        screen.resize(str(len(message_mark(NARROW_WINDOW) + RUNNING_SHELL)))
        ended_with_a_shell(narrow)
        return BackgroundMessages(alone, beside_another, titled, message_of(screen, NARROW_WINDOW), signalled)

    def test_should_name_the_running_shell_in_the_waiting_message_when_the_turn_ends_beside_it(
        self, messages: BackgroundMessages
    ) -> None:
        assert_that(messages.alone).is_equal_to(message_mark(ALONE_WINDOW) + RUNNING_SHELL)

    def test_should_name_the_running_shell_before_the_count_when_another_agent_is_waiting(
        self, messages: BackgroundMessages
    ) -> None:
        assert_that(messages.beside_another).is_equal_to(message_mark(SECOND_WINDOW) + RUNNING_SHELL + ONE_OTHER)

    def test_should_name_the_running_shell_after_the_title_when_the_message_shows_a_title(
        self, messages: BackgroundMessages
    ) -> None:
        assert_that(messages.titled).is_equal_to(
            f"{message_mark(TITLED_WINDOW)} {MESSAGE_SEPARATOR} {AGENT_TITLE}{RUNNING_SHELL}{TWO_OTHERS}"
        )

    def test_should_lose_the_count_before_the_running_shell_when_the_client_is_too_narrow_for_both(
        self, messages: BackgroundMessages
    ) -> None:
        assert_that(messages.narrow).is_equal_to(message_mark(NARROW_WINDOW) + RUNNING_SHELL)

    def test_should_name_no_background_work_in_the_waiting_message_when_a_title_marks_the_pane(
        self, messages: BackgroundMessages
    ) -> None:
        assert_that(messages.signalled).is_equal_to(f"{SIGNALLED_LABEL} {plugin.MESSAGE_MARK} {SIGNALLED_WINDOW}")


HASH_TEXT = "3 jobs #12 ##34"
STYLED_TEXT = "#[fg=red]2 jobs"
SEMICOLON_TEXT = "2 jobs;"
ZERO_TEXT = "0"


@dataclass(frozen=True)
class HardToShow:
    hashes: str
    styled: str
    semicolon: str
    zero: str


def message_with(server: TmuxServer, screen: Screen, window: str, text: str) -> str:
    fake = agent.start_in_window(server, window)
    agent.describe_background(fake, text)
    plugin.run(server, "waiting", LABEL, pane=fake.pane)
    message = message_of(screen, window)
    plugin.run(server, "clear", pane=fake.pane)
    return message.removeprefix(message_mark(window))


class TestWaitingMessageWithBackgroundTextsHardToShow:
    @pytest.fixture(scope="class")
    @classmethod
    def texts(cls, server: TmuxServer, screen: Screen) -> HardToShow:
        return HardToShow(
            message_with(server, screen, "hashes", HASH_TEXT),
            message_with(server, screen, "styled", STYLED_TEXT),
            message_with(server, screen, "semicolon", SEMICOLON_TEXT),
            message_with(server, screen, "zero", ZERO_TEXT),
        )

    def test_should_show_each_hash_in_the_waiting_message_when_the_background_text_holds_them(
        self, texts: HardToShow
    ) -> None:
        assert_that(texts.hashes).is_equal_to(f"{BACKGROUND_MARK}{HASH_TEXT} running")

    def test_should_show_style_markup_as_written_in_the_waiting_message_when_the_background_text_holds_it(
        self, texts: HardToShow
    ) -> None:
        assert_that(texts.styled).is_equal_to(f"{BACKGROUND_MARK}{STYLED_TEXT} running")

    def test_should_keep_the_trailing_semicolon_in_the_waiting_message_when_the_background_text_ends_in_one(
        self, texts: HardToShow
    ) -> None:
        assert_that(texts.semicolon).is_equal_to(f"{BACKGROUND_MARK}{SEMICOLON_TEXT} running")

    def test_should_show_the_background_text_in_the_waiting_message_when_it_is_zero(self, texts: HardToShow) -> None:
        assert_that(texts.zero).is_equal_to(f"{BACKGROUND_MARK}{ZERO_TEXT} running")


EARLIER_WINDOW = "earlier"
LATE_WINDOW = "late"


@dataclass(frozen=True)
class OvertakenAnnouncement:
    held: bool
    waiting_when_shown: str
    message: str


def working_before_its_message(server: TmuxServer, screen: Screen) -> OvertakenAnnouncement:
    stopped_in(server, EARLIER_WINDOW)
    message_of(screen, EARLIER_WINDOW)
    late = agent.start_in_window(server, LATE_WINDOW)
    server.hold_front()
    claude_code.stop(late)
    with server.front_held() as held:
        plugin.run(server, "working", pane=late.pane)
    message = screen.wait_for_line(f"{plugin.MESSAGE_MARK} {LATE_WINDOW}", ONE_OTHER)
    return OvertakenAnnouncement(held, late.option("@agent_waiting"), message)


class TestWaitingMessageOfAnAgentWorkingAgainBeforeItShows:
    @pytest.fixture(scope="class")
    @classmethod
    def overtaken(cls, server: TmuxServer, screen: Screen) -> OvertakenAnnouncement:
        return working_before_its_message(server, screen)

    def test_should_hold_the_announcement_after_marking_the_pane_when_the_core_asks_for_the_frontmost_application(
        self, overtaken: OvertakenAnnouncement
    ) -> None:
        assert_that(overtaken.held).is_true()

    def test_should_no_longer_mark_the_announced_pane_waiting_when_its_message_shows(
        self, overtaken: OvertakenAnnouncement
    ) -> None:
        assert_that(overtaken.waiting_when_shown).is_empty()

    def test_should_count_the_other_waiting_agent_in_the_message_when_the_announced_agent_works_again_before_it_shows(
        self, overtaken: OvertakenAnnouncement
    ) -> None:
        assert_that(overtaken.message).ends_with(ONE_OTHER)


CLOSING_WINDOWS = ("closing", "after")
CLOSED_WINDOW = "closed"
NO_SUCH_PANE = "no such pane"


@dataclass(frozen=True)
class ClosedAnnouncement:
    held: bool
    next_signal_applied: bool
    screen: str
    bells: int


def closed_before_its_message(server: TmuxServer, screen: Screen) -> ClosedAnnouncement:
    closing, following = (agent.new_shell_window(server, name) for name in CLOSING_WINDOWS)
    server.hold_front()
    plugin.signal_by_title(server, closing, f"waiting {LABEL}")
    with server.front_held() as held:
        server.tmux("kill-pane", "-t", closing)
        plugin.signal_by_title(server, following, "working")
    applied = server.wait_until(lambda: server.display("#{@agent_working}", following) != "")
    shown = screen.wait_for_text(MESSAGE_SEPARATOR, GRACE)
    return ClosedAnnouncement(held, applied, shown, screen.settled_bells(0))


class TestWaitingMessageOfAPaneClosedBeforeItShows:
    @pytest.fixture(scope="class")
    @classmethod
    def closed(cls, server: TmuxServer, screen: Screen) -> ClosedAnnouncement:
        return closed_before_its_message(server, screen)

    def test_should_hold_the_announcement_after_marking_the_pane_when_the_pane_is_about_to_close(
        self, closed: ClosedAnnouncement
    ) -> None:
        assert_that(closed.held).is_true()

    def test_should_apply_the_next_title_signal_when_the_pane_closes_before_its_message_shows(
        self, closed: ClosedAnnouncement
    ) -> None:
        assert_that(closed.next_signal_applied).is_true()

    def test_should_show_no_message_when_the_pane_closes_before_its_message_shows(
        self, closed: ClosedAnnouncement
    ) -> None:
        assert_that(closed.screen).does_not_contain(MESSAGE_SEPARATOR)

    def test_should_ring_no_bell_when_the_pane_closes_before_its_message_shows(
        self, closed: ClosedAnnouncement
    ) -> None:
        assert_that(closed.bells).is_equal_to(0)


def waiting_after_closing(server: TmuxServer) -> str:
    closed = agent.new_shell_window(server, CLOSED_WINDOW)
    server.tmux("kill-pane", "-t", closed)
    plugin.run(server, "waiting", LABEL, pane=closed)
    return server.tmux("show-messages")


class TestWaitingForAPaneThatHasClosed:
    @pytest.fixture(scope="class")
    @classmethod
    def messages(cls, server: TmuxServer) -> str:
        return waiting_after_closing(server)

    def test_should_log_no_error_about_the_pane_when_waiting_runs_for_a_pane_that_has_closed(
        self, messages: str
    ) -> None:
        assert_that(messages).does_not_contain(NO_SUCH_PANE)
